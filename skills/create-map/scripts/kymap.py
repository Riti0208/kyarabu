"""KYARABU のマップを検査し、1つの .kymap にまとめる。ゲームがなくても動く。

  kymap.py check   <マップのフォルダ | xxx.kymap>
  kymap.py preview <マップのフォルダ> [-o 見本.png] [--at 0,600,1200]   動きと危険な場所を、時刻ごとに並べた絵
  kymap.py pack    <マップのフォルダ> [-o xxx.kymap]                    version は中身が変わると自動で上がる
  kymap.py art     <元の絵> <マップのフォルダ> <名前> [bg|floor|object] [--key #ff00ff]   余白を切り、大きさを整えて images/ に入れる
  kymap.py unpack  <xxx.kymap> <新しいフォルダ>

フォルダの中身: map.json, images/<名前>.png|webp, music/<名前>.ogg|mp3|wav|m4a, video/<名前>.mp4|webm|ogv|mov, sounds/<名前>.wav|mp3|ogg
"""
import hashlib, io, json, os, re, shutil, struct, subprocess, sys, tempfile
for stream in (sys.stdout, sys.stderr): stream.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "schema.json"), encoding="utf-8") as f: SCHEMA = json.load(f)
U, VIEW, BLAST, GLIDE = 100, [0, 0, 1280, 720], [-160, -160, 1440, 900], 120
SPAN, STEP, MIN_SAFE = 14400, 20, 240
MAX_BYTES, MAX_JSON, MAX_SIDE, MAX_PIXELS = 12 << 20, 64 << 10, 2048, 16 << 20
MAX_MUSIC, MAX_VIDEO, SOUND_RATE, MAX_SOUND = 3 << 20, 6 << 20, 22050, 22050 * 2 * 4
NEEDS = {"hurt": ["damage", "kb"], "wind": ["push"], "water": [], "gravity": ["percent"], "spring": ["launch"], "warp": ["to"], "heal": ["damage"]}
ONLY = {"damage": ["hurt", "heal"], "kb": ["hurt"], "growth": ["hurt"], "dir": ["hurt"], "away": ["hurt"], "every": ["hurt", "heal"],
        "push": ["wind"], "percent": ["gravity"], "launch": ["spring"], "to": ["warp"]}
LISTS = ("floors", "zones", "layers")


def q(a, b):
    """ゲームと同じ、0 に向けて切り捨てる割り算"""
    return a // b if (a >= 0) == (b > 0) else -(-a // b)


# ---- 時刻から仕掛けを計算する (ゲームの field.gd と同じ) ----

class Field:
    def __init__(self, data, seed=0):
        self.data, self.floors, self.zones = data, data["floors"], data.get("zones", [])
        self.seed, self.phases, self.starts, self.frames = seed % 2147483647, data.get("phases", []), [(0, 0)], {}

    def roll(self, n):
        x = (self.seed + n * 7919 + 1) % 2147483647
        x = x * 48271 % 2147483647
        return (x ^ (x >> 13)) * 69621 % 2147483647

    def slot(self, clock):
        if not self.phases: return 0
        count = len(self.phases)
        while self.starts[-1][0] + self.phases[self.starts[-1][1]]["time"] <= clock:
            now = self.starts[-1][1]
            step = 1 + self.roll(len(self.starts)) % (count - 1) if self.data.get("order") == "random" else 1
            self.starts.append((self.starts[-1][0] + self.phases[now]["time"], (now + step) % count))
        i = len(self.starts) - 1
        while self.starts[i][0] > clock: i -= 1
        return i

    def phase_at(self, i): return self.phases[self.starts[i][1]]["id"]

    def since(self, o, clock):
        if "phases" not in o or not self.phases: return clock
        i = self.slot(clock)
        if self.phase_at(i) not in o["phases"]: return -1
        while i > 0 and self.phase_at(i - 1) in o["phases"]: i -= 1
        return clock - self.starts[i][0]

    def state(self, o, clock):
        t = self.since(o, clock)
        if t < 0: return 0
        if "beat" not in o: return 2
        b = o["beat"]; warn = b.get("warn", 0); t -= b.get("at", 0)
        if t < 0: return 1 if t >= -warn else 0
        t %= b["every"]
        return 2 if t < b["on"] else 1 if t >= b["every"] - warn else 0

    def offset(self, o, clock):
        out = track(o["move"], max(0, self.since(o, clock))) if "move" in o else [0, 0, 0]
        if "poses" in o and self.phases:
            i = self.slot(clock); rest = [0, 0, 0]
            to = o["poses"].get(self.phase_at(i), rest)
            was = o["poses"].get(self.phase_at(i - 1), rest) if i > 0 else to
            out = [a + b for a, b in zip(out, mix(was, to, clock - self.starts[i][0], o.get("glide", GLIDE), True))]
        return out

    def frame(self, clock):
        if clock in self.frames: return self.frames[clock]
        floors, zones, by = [], [], {}
        for i, f in enumerate(self.floors):
            if self.state(f, clock) != 2: continue
            d = self.offset(f, clock); left, top = f["x"] * U + d[0], f["y"] * U + d[1]
            row = [left, left + f["w"] * U, top, int(f["kind"] == "soft"), i, f.get("rise", 0) * U + d[2], top + f["h"] * U if f["kind"] == "block" else 0]
            floors.append(row)
            if "id" in f: by[f["id"]] = row
        for i, z in enumerate(self.zones):
            on = self.state(z, clock)
            if on == 0 or "on" in z and z["on"] not in by: continue
            d = self.offset(z, clock)
            if "on" in z: d = [d[0] + by[z["on"]][0], d[1] + by[z["on"]][2], d[2]]
            zones.append([z["x"] * U + d[0], z["y"] * U + d[1], z["w"] * U, z["h"] * U, i, on])
        shift = track(self.data["scroll"], clock) if "scroll" in self.data else [0, 0, 0]
        v, b = self.data.get("view", VIEW), self.data.get("blast", BLAST)
        out = {"floors": floors, "zones": zones, "shift": shift, "view": [v[0] * U + shift[0], v[1] * U + shift[1], v[2] * U, v[3] * U],
               "blast": [b[0] * U + shift[0], b[1] * U + shift[1], b[2] * U + shift[0], b[3] * U + shift[1]]}
        self.frames[clock] = out
        return out


def track(t, clock):
    clock %= t["loop"]; keys = t["keys"]
    for a, b in zip(keys, keys[1:]):
        if clock < b[0]: return mix(a[1:], b[1:], clock - a[0], b[0] - a[0], "ease" in t)
    return mix(keys[-1][1:], keys[-1][1:], 1, 1, False)


def mix(a, b, t, span, ease):
    p = min(t, span) * 10000 // span
    if ease: p = p * p // 10000 * (30000 - 2 * p) // 10000
    a, b = (list(x) + [0] * (3 - len(x)) for x in (a, b))
    return [a[k] * U + q((b[k] - a[k]) * U * p, 10000) for k in range(3)]


def height(row, x):
    return row[2] if row[5] == 0 else row[2] + q(row[5] * (min(max(x, row[0]), row[1]) - row[0]), row[1] - row[0])


# ---- 検査 (ゲームの map_rules.gd と同じ) ----

def uses(d):
    out = [(o[kind], kind) for key in ("floors", "zones", "layers", "phases") for o in d.get(key, []) for kind in ("image", "video", "sound") if kind in o]
    return out + [(d["music"][k], "music") for k in ("battle", "final") if k in d.get("music", {})]


def is_int(v): return type(v) is int
def is_id(v): return type(v) is str and re.fullmatch(r"[a-z0-9_]{1,24}", v) is not None and "\n" not in v


def shape(v, rule, at, e):
    kind = rule[0]; bad = e.append
    if kind == "int":
        if not is_int(v) or not rule[1] <= v <= rule[2]: bad(f"{at}: {rule[1]}〜{rule[2]} の整数にしてください")
    elif kind == "license":
        if type(v) is not str or len(v) > 500: bad("license は0〜500字にしてください")
        elif re.search("[\x00-\x09\x0b-\x1f\x7f-\x9f\u061c\u200b-\u200f\u2028-\u202e\u2060-\u206f\ufeff]", v): bad("license に使えない文字が入っています")
    elif kind == "text":
        if type(v) is not str or not rule[1] <= len(v) <= rule[2] or any(ord(c) < 32 or ord(c) == 127 for c in v): bad(f"{at}: {rule[1]}〜{rule[2]}字の1行にしてください")
    elif kind == "id":
        if not is_id(v): bad(f"{at}: 英小文字・数字・_ の1〜24字にしてください")
    elif kind == "color":
        if type(v) is not str or not re.fullmatch(r"#[0-9a-fA-F]{6}", v) or "\n" in v: bad(f"{at}: #rrggbb の形にしてください")
    elif kind == "enum":
        if type(v) is not str or v not in rule[1:]: bad(f"{at}: {' '.join(rule[1:])} のどれかにしてください")
    elif kind == "list":
        if type(v) is not list or not rule[1] <= len(v) <= rule[2]: return bad(f"{at}: {rule[1]}〜{rule[2]}個の並びにしてください")
        for i, x in enumerate(v): shape(x, rule[3], f"{at}[{i}]", e)
    elif kind == "tuple":
        if type(v) is not list or len(v) != len(rule) - 1: return bad(f"{at}: {len(rule) - 1}個の並びにしてください")
        for i, x in enumerate(v): shape(x, rule[i + 1], f"{at}[{i}]", e)
    elif kind == "keys":
        if type(v) is not list or not 3 <= len(v) <= 4: return bad(f"{at}: [tick, x, y] か [tick, x, y, 傾き] にしてください")
        for i, x in enumerate(v): shape(x, ["int", 0, 14400] if i == 0 else ["int", -12000, 12000] if i < 3 else ["int", -600, 600], f"{at}[{i}]", e)
    elif kind == "map":
        if type(v) is not dict or not 1 <= len(v) <= 8: return bad(f"{at}: 1〜8組の {{}} にしてください")
        for key, x in v.items():
            if not is_id(key): bad(f"{at}: 名前が正しくありません")
            else: shape(x, rule[1], f"{at}.{key}", e)
    elif kind == "obj":
        if type(v) is not dict: return bad(f"{at}: {{}} で書いてください")
        form, dot = SCHEMA[rule[1]], at + "." if at else ""
        for key, sub in form.items():
            name = key.removesuffix("?")
            if name in v: shape(v[name], sub, dot + name, e)
            elif name == key: bad(f"{dot}{name} がありません")
        for key in v:
            if key.endswith("?") or not (key in form or key + "?" in form): bad(f"{at or 'map'}: 知らない項目があります")


def tilts(o):
    return any(len(k) == 4 and k[3] for k in o.get("move", {}).get("keys", [])) or any(p[2] for p in o.get("poses", {}).values())


def check_track(t, at, e, closed):
    keys, top = t["keys"], 8 if closed else 16
    if keys[0][0] != 0: e.append(f"{at}: 最初の key は tick 0 にしてください")
    for i in range(1, len(keys)):
        a, b = keys[i - 1], keys[i]
        if b[0] <= a[0]: return e.append(f"{at}: key は tick の順に並べてください")
        if max(abs(b[k] - a[k]) * (3 if "ease" in t else 2) // (2 * (b[0] - a[0])) for k in (1, 2)) > top:
            e.append(f"{at}: key[{i}] までの動きが速すぎます。1tick {top}px 以下にしてください")
    if keys[-1][0] > t["loop"]: e.append(f"{at}: 最後の key が loop を超えています")
    if closed and keys[0][1:3] != keys[-1][1:3]: e.append(f"{at}: 最後の key を最初と同じ場所に戻してください")


def sense(d, e):
    phases, ids = set(), set()
    for p in d.get("phases", []):
        if p["id"] in phases: e.append(f"phases: 同じ id {p['id']} が2つあります")
        phases.add(p["id"])
    if "order" in d and not phases: e.append("order: phases がないと使えません")
    for f in d["floors"]:
        if "id" in f:
            if f["id"] in ids: e.append(f"floors: 同じ id {f['id']} が2つあります")
            ids.add(f["id"])
    if "scroll" in d: check_track(d["scroll"], "scroll", e, True)
    for key in LISTS:
        for i, o in enumerate(d.get(key, [])):
            at = f"{key}[{i}]"
            for p in o.get("phases", []) + list(o.get("poses", {})):
                if p not in phases: e.append(f"{at}: 場面 {p} は phases にありません")
            if "move" in o: check_track(o["move"], at + ".move", e, False)
            beat = o.get("beat", {}); warn = beat.get("warn", 0)
            if beat and beat["on"] + warn > beat["every"]: e.append(f"{at}.beat: on と warn の合計を every 以下にしてください")
            if "glide" in o and "poses" not in o: e.append(f"{at}.glide: poses がないと使えません")
            if "frames" in o and "image" not in o: e.append(f"{at}.frames: image がないと使えません")
            if key == "floors":
                if (o["kind"] == "block") != ("h" in o): e.append(f"{at}: h は block にだけ、必ず書いてください")
                if o["kind"] == "block" and ("rise" in o or tilts(o)): e.append(f"{at}: block は傾けられません")
                if o["kind"] == "soft" and o.get("ledge") == 0: e.append(f"{at}.ledge: soft には初めから崖がありません")
            elif key == "layers":
                if sum(k in o for k in ("image", "video", "color")) != 1: e.append(f"{at}: image, video, color のどれか1つを書いてください")
            else:
                kind = o["kind"]
                for need in NEEDS[kind]:
                    if need not in o: e.append(f"{at}: {kind} には {need} が必要です")
                for part, kinds in ONLY.items():
                    if part in o and kind not in kinds: e.append(f"{at}: {kind} に {part} は使えません")
                if "on" in o and o["on"] not in ids: e.append(f"{at}: 足場 {o['on']} がありません")
                if "aim" in o and ("on" in o or warn < 30): e.append(f"{at}: aim には warn が30以上の beat が必要で、on とは一緒に使えません")
                if kind == "hurt" and beat and warn < 30: e.append(f"{at}: 出たり消えたりする hurt は、beat.warn を30以上にして予告してください")
                if "dir" in o and not 8100 <= o["dir"][0] ** 2 + o["dir"][1] ** 2 <= 12100: e.append(f"{at}.dir: 長さをほぼ100にしてください")
    if sum("video" in o for o in d.get("layers", [])) > 1: e.append("layers: video は1つまでです")
    kinds = {}
    for name, kind in uses(d):
        if kinds.get(name, kind) != kind: e.append(f"素材の名前 {name} が、違う種類で重なっています")
        kinds[name] = kind


def in_zone(zones, x, y): return any(z[0] <= x <= z[0] + z[2] and z[1] <= y <= z[1] + z[3] for z in zones)
def in_block(floors, x, y): return any(p[6] and p[0] < x < p[1] and y > p[2] and y - 60 * U < p[6] for p in floors)


def safe_width(field, now, hurt):
    total, v = 0, now["view"]
    for p in now["floors"]:
        f = field.floors[p[4]]
        if "crumble" in f or "break" in f: continue
        left, right = max(p[0], v[0]), min(p[1], v[0] + v[2])
        if right <= left: continue
        for part in range(8):
            x = left + (right - left) * (2 * part + 1) // 16; y = height(p, x)
            if v[1] + 60 * U <= y <= v[1] + v[3] and not in_zone(hurt, x, y - 5 * U): total += (right - left) // 8
    return total


def playable(d, e):
    v, b = d.get("view", VIEW), d.get("blast", BLAST)
    if v[2] * 9 != v[3] * 16: e.append("view: 横と縦を 16:9 にしてください")
    if b[0] > v[0] - 100 or b[1] > v[1] - 100 or b[2] < v[0] + v[2] + 100 or b[3] < v[1] + v[3] + 100: e.append("blast: view より上下左右とも100px以上外にしてください")
    if b[0] < v[0] - 500 or b[1] < v[1] - 500 or b[2] > v[0] + v[2] + 500 or b[3] > v[1] + v[3] + 500: e.append("blast: view から500px以内にしてください")
    if e: return
    field = Field(d); first = field.frame(0)["floors"]
    for i, (x, y) in enumerate(d["start"]):
        if not any(p[0] <= x * U <= p[1] and height(p, x * U) == y * U for p in first): e.append(f"start[{i}]: 足場の上面にぴったり置いてください")
        if in_block(first, x * U, y * U): e.append(f"start[{i}]: 壁の中です")
    worst, narrow, drop, burnt, stuck = 1 << 40, -1, -1, -1, -1
    for clock in range(0, SPAN + 1, STEP):
        now = field.frame(clock)
        hurt = [z for z in now["zones"] if field.zones[z[4]]["kind"] == "hurt" and "aim" not in field.zones[z[4]]]
        safe = safe_width(field, now, hurt)
        if safe < worst: worst, narrow = safe, clock
        if clock <= 120 and burnt < 0 and any(in_zone(hurt, x * U, y * U - 10 * U) for x, y in d["start"]): burnt = clock
        for sx, _ in d["start"]:
            x, y = q(sx + d["respawn"][0], 2) * U + now["shift"][0], d["respawn"][1] * U + now["shift"][1]
            if stuck < 0 and (in_zone(hurt, x, y) or in_block(now["floors"], x, y)): stuck = clock
            if drop < 0 and not any(p[0] - 150 * U <= x <= p[1] + 150 * U and height(p, x) >= y for p in now["floors"]): drop = clock
    if worst < MIN_SAFE * U: e.append(f"{narrow} tick ({narrow // 60}秒) で、画面内の安全な足場が {worst // U}px しかありません。いつでも合計 {MIN_SAFE}px 以上残してください")
    if burnt >= 0: e.append(f"{burnt} tick で、開始位置が危険な領域に入っています。開始から120tick は安全にしてください")
    if stuck >= 0: e.append(f"{stuck} tick ({stuck // 60}秒) で、復活位置が危険な領域か壁の中です")
    if drop >= 0: e.append(f"{drop} tick ({drop // 60}秒) で、復活位置の下 (左右150px以内) に足場がありません")


def check(d):
    e = []
    shape(d, ["obj", "root"], "", e)
    if not e: sense(d, e)
    if not e: playable(d, e)
    return e


# ---- 素材 ----

def ffmpeg():
    """Theora と Vorbis で書き出せる ffmpeg を探す。"""
    found = [shutil.which("ffmpeg")]
    try:
        import imageio_ffmpeg
        found.append(imageio_ffmpeg.get_ffmpeg_exe())
    except Exception: pass
    for exe in filter(None, found):
        text = subprocess.run([exe, "-hide_banner", "-encoders"], capture_output=True, text=True, errors="replace").stdout
        if "libtheora" in text and "libvorbis" in text: return exe
    sys.exit("曲や動画の変換に使う ffmpeg が見つかりません。requirements.txt の中身を pip install してください")


def convert(path, args, ext):
    """変換結果は同じ中身なら使い回す。"""
    with open(path, "rb") as f: key = hashlib.sha256(f.read() + repr(args).encode()).hexdigest()[:24]
    folder = os.path.join(tempfile.gettempdir(), "kymap-cache"); os.makedirs(folder, exist_ok=True)
    out = os.path.join(folder, key + ext)
    if not os.path.exists(out):
        part = os.path.join(folder, f"{key}.{os.getpid()}{ext}")
        run = subprocess.run([ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-i", path, *args, part], capture_output=True, text=True, errors="replace")
        if run.returncode: sys.exit(f"{path} を変換できません\n{run.stderr[-800:]}")
        os.replace(part, out)
    with open(out, "rb") as f: return f.read()


FOLDERS = {"image": ("images", ("png", "webp", "jpg", "jpeg")), "music": ("music", ("ogg", "mp3", "wav", "m4a", "flac")),
           "video": ("video", ("mp4", "webm", "mov", "ogv", "gif")), "sound": ("sounds", ("wav", "mp3", "ogg", "m4a"))}


def find(folder, name, kind):
    sub, exts = FOLDERS[kind]
    for ext in exts:
        path = os.path.join(folder, sub, f"{name}.{ext}")
        if os.path.exists(path): return path
    return None


def open_image(path):
    from PIL import Image
    with Image.open(path) as im: return im.convert("RGBA")


def load_asset(folder, name, kind):
    path = find(folder, name, kind)
    if not path: sys.exit(f"素材 {name} がありません。{FOLDERS[kind][0]}/{name}.({'|'.join(FOLDERS[kind][1])}) を置いてください")
    if kind == "image":
        im = open_image(path)
        if max(im.size) > MAX_SIDE: sys.exit(f"素材 {name}: 大きさが {im.size[0]}x{im.size[1]} です。各辺{MAX_SIDE}px以下にしてください (kymap.py art で整えられます)")
        if im.getextrema()[3][0] == 255: im = im.convert("RGB")
        out = io.BytesIO(); im.save(out, "WEBP", quality=88, method=4)
        return out.getvalue(), im.size[0] * im.size[1]
    if kind == "music": blob, top = convert(path, ["-vn", "-map_metadata", "-1", "-ac", "2", "-ar", "44100", "-c:a", "libvorbis", "-q:a", "3"], ".ogg"), MAX_MUSIC
    elif kind == "video":
        # 端末の負担が大きいので、小さめに作って引き伸ばす
        size = "scale='min(960,iw)':'min(540,ih)':force_original_aspect_ratio=decrease,pad=ceil(iw/16)*16:ceil(ih/16)*16"
        blob, top = convert(path, ["-an", "-map_metadata", "-1", "-vf", size, "-r", "24", "-pix_fmt", "yuv420p", "-c:v", "libtheora", "-q:v", "6", "-g", "48"], ".ogv"), MAX_VIDEO
    else: blob, top = convert(path, ["-vn", "-ac", "1", "-ar", str(SOUND_RATE), "-f", "s16le"], ".pcm"), MAX_SOUND
    if len(blob) > top:
        sys.exit(f"素材 {name}: 音が {len(blob) / 2 / SOUND_RATE:.1f}秒あります。4秒以下にしてください" if kind == "sound" else f"素材 {name}: 変換後に {len(blob) / 1048576:.1f}MB あります。{top >> 20}MB以下になるよう、短くしてください")
    return blob, 0


def build(d, folder):
    text = json.dumps(d, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    if len(text) > MAX_JSON: sys.exit("map.json が大きすぎます。64KB以下にしてください")
    kinds = dict(uses(d)); out = [b"KYMAP\x01", struct.pack("<I", len(text)), text, struct.pack("<H", len(kinds))]; pixels = 0
    for name in sorted(kinds):
        blob, size = load_asset(folder, name, kinds[name]); pixels += size
        out += [bytes([len(name)]), name.encode(), struct.pack("<I", len(blob)), blob]
    if pixels > MAX_PIXELS: sys.exit(f"画像の合計が大きすぎます。{MAX_PIXELS // 10000}万画素以下にしてください")
    data = b"".join(out)
    if len(data) > MAX_BYTES: sys.exit(f"ファイルが {len(data) / 1048576:.1f}MB あります。12MB以下にしてください")
    return data


def split(data):
    """.kymap を (map.json の中身, {名前: 中身}) に分ける。"""
    if data[:6] != b"KYMAP\x01" or len(data) > MAX_BYTES: sys.exit("マップファイルではありません")
    try:
        size = struct.unpack_from("<I", data, 6)[0]; at = 10 + size
        d = json.loads(data[10:at]); count = struct.unpack_from("<H", data, at)[0]; at += 2; blobs = {}
        for _ in range(count):
            n = data[at]; name = data[at + 1:at + 1 + n].decode(); at += 1 + n
            size = struct.unpack_from("<I", data, at)[0]; at += 4
            if at + size > len(data) or not is_id(name): raise ValueError
            blobs[name] = data[at:at + size]; at += size
        if at != len(data): raise ValueError
    except (ValueError, IndexError, struct.error): sys.exit("ファイルが壊れています")
    return d, blobs


# ---- 見本の絵 ----

COLORS = {"hurt": (255, 60, 40), "wind": (150, 230, 255), "water": (50, 130, 255), "gravity": (190, 120, 255), "spring": (255, 220, 60), "warp": (240, 90, 230), "heal": (90, 240, 130)}


def paste(canvas, im, box, alpha=100):
    from PIL import Image
    x, y, w, h = (round(v) for v in box)
    if w < 1 or h < 1 or x > canvas.width or y > canvas.height or x + w < 0 or y + h < 0: return
    im = im.resize((w, h), Image.LANCZOS)
    if alpha < 100: im.putalpha(im.getchannel("A").point(lambda a: a * alpha // 100))
    layer = Image.new("RGBA", canvas.size); layer.paste(im, (x, y)); canvas.alpha_composite(layer)


def draw(d, field, clock, arts):
    """1枚の画面。足場の上面は白線、すり抜け床は点線、危険な領域は赤枠 (予告は点滅前の薄い枠)。"""
    from PIL import Image, ImageDraw
    now = field.frame(clock); v = [c / U for c in now["view"]]; s = 640 / v[2]
    canvas = Image.new("RGBA", (640, 360), "#1b2140")
    def art(o, x, y, w, h, alpha=100):
        im = arts.get(o.get("image"))
        if im is None: return False
        if "frames" in o:
            f = o["frames"]; rows = -(-f["count"] // f["cols"]); cell = clock // f["ticks"] % f["count"]
            cw, ch = im.width / f["cols"], im.height / rows
            im = im.crop((int(cell % f["cols"] * cw), int(cell // f["cols"] * ch), int((cell % f["cols"] + 1) * cw), int((cell // f["cols"] + 1) * ch)))
        if "art" in o: x, y, w, h = x + o["art"]["x"], y + o["art"]["y"], o["art"]["w"], o["art"]["h"]
        elif h is None: h = w * im.height / im.width
        paste(canvas, im, ((x - v[0]) * s, (y - v[1]) * s, w * s, h * s), alpha); return True
    base = d.get("view", VIEW)
    def layers(front):
        for o in d.get("layers", []):
            if ("front" in o) != front or field.state(o, clock) != 2: continue
            move = field.offset(o, clock); far = 1 - o.get("depth", 100) / 100
            x, y = o["x"] + move[0] / U + (v[0] - base[0]) * far, o["y"] + move[1] / U + (v[1] - base[1]) * far
            alpha = o.get("alpha", 100)
            if "color" in o: paste(canvas, Image.new("RGBA", (4, 4), o["color"]), ((x - v[0]) * s, (y - v[1]) * s, o["w"] * s, o["h"] * s), alpha)
            elif "tile" in o:
                drift = o.get("drift", [0, 0]); sx = (drift[0] * clock / 100) % o["w"]; k = -1
                while x + sx + k * o["w"] < v[0] + v[2]: art(o, x + sx + k * o["w"], y, o["w"], o["h"], alpha); k += 1
            elif "video" in o: paste(canvas, Image.new("RGBA", (4, 4), "#46507a"), ((x - v[0]) * s, (y - v[1]) * s, o["w"] * s, o["h"] * s), alpha)
            else: art(o, x, y, o["w"], o["h"], alpha)
    layers(False); pen = lambda: ImageDraw.Draw(canvas, "RGBA")
    at = lambda x, y: ((x / U - v[0]) * s, (y / U - v[1]) * s)
    for p in now["floors"]:
        f = field.floors[p[4]]; w = f["w"]; h = f.get("h", 14 if p[3] else 60)
        im = arts.get(f.get("image"))
        if im is not None and p[5] and "art" not in f and "frames" not in f:  # 坂に合わせて斜めにずらす
            tall, rise = round(w * im.height / im.width), p[5] / U
            im = im.resize((w, tall), Image.LANCZOS).transform((w, tall + abs(round(rise))), Image.AFFINE, (1, 0, 0, -rise / w, 1, min(rise, 0)))
            paste(canvas, im, ((p[0] / U - v[0]) * s, (p[2] / U + min(rise, 0) - v[1]) * s, w * s, im.height * s))
        elif not art(f, p[0] / U, p[2] / U, w, f["h"] if "h" in f and "art" not in f else None):
            c = f.get("color", "#6b7390" if not p[3] else "#9aa4c4"); a, b = at(p[0], p[2]), at(p[1], p[2] + p[5])
            pen().polygon([a, b, (b[0], b[1] + h * s), (a[0], a[1] + h * s)], fill=c)
    for z in now["zones"]:
        o = field.zones[z[4]]; x, y = (z[0], z[1]) if "aim" not in o else (z[0] + (v[0] + v[2] / 2) * U, z[1] + (v[1] + v[3] * .7) * U)
        a, b = at(x, y), at(x + z[2], y + z[3]); c = COLORS[o["kind"]]
        if z[5] == 2: art(o, x / U, y / U, z[2] / U, z[3] / U)
        veil = Image.new("RGBA", canvas.size); box = [max(-9, a[0]), max(-9, a[1]), min(649, b[0]), min(369, b[1])]
        if box[0] < box[2] and box[1] < box[3]:
            ImageDraw.Draw(veil).rectangle(box, fill=(*c, 110 if z[5] == 2 and "image" not in o else 25), outline=(*c, 255 if z[5] == 2 else 130), width=2)
            canvas.alpha_composite(veil)
    layers(True); p_ = pen()
    for p in now["floors"]:
        a, b = at(p[0], p[2]), at(p[1], p[2] + p[5]); steps = max(1, int((b[0] - a[0]) / 8))
        for k in range(steps):
            if p[3] and k % 2: continue
            p_.line([a[0] + (b[0] - a[0]) * k / steps, a[1] + (b[1] - a[1]) * k / steps, a[0] + (b[0] - a[0]) * (k + 1) / steps, a[1] + (b[1] - a[1]) * (k + 1) / steps], fill="white", width=2)
        if p[6]: p_.rectangle([a, at(p[1], p[6])], outline=(255, 255, 255, 120))
    shift = now["shift"]
    for i, (x, y) in enumerate(d["start"]):  # 人の大きさ
        a = at(x * U + (shift[0] if clock else 0), y * U)
        if clock == 0: p_.rectangle([a[0] - 18 * s, a[1] - 84 * s, a[0] + 18 * s, a[1]], outline=("#ff5252", "#4d9dff", "#ffc93c", "#4cd97b")[i], width=2)
    a = at(d["respawn"][0] * U + shift[0], d["respawn"][1] * U + shift[1]); p_.line([a[0] - 8, a[1], a[0] + 8, a[1]], fill="#ffff66", width=3)
    phase = field.phase_at(field.slot(clock)) if field.phases else ""
    p_.rectangle([0, 0, 190, 16], fill=(0, 0, 0, 170)); p_.text((4, 2), f"{clock} tick  {clock / 60:.1f}s  {phase}", fill="white")
    return canvas


def moments(field):
    """見る時刻。場面の始まり・途中・終わりぎわと、仕掛けが動いている瞬間を選ぶ。"""
    out = [0]
    if field.phases:
        clock = 0
        for i in range(min(6, len(field.phases) * 2)):
            field.slot(clock); start = field.starts[field.slot(clock)][0]; time = field.phases[field.starts[field.slot(clock)][1]]["time"]
            out += [start + min(60, time // 4), start + time // 2]; clock = start + time
    for o in field.zones + field.floors:
        first = next((t for t in range(0, SPAN, STEP) if field.since(o, t) >= 0), 0)  # 出てくる場面の始まり
        if "beat" in o: out += [first + o["beat"].get("at", 0) + min(o["beat"]["on"] // 2, 60)]
        if "move" in o: out += [first + o["move"]["loop"] * k // 4 for k in (1, 3)]
    if "scroll" in field.data: out += [field.data["scroll"]["loop"] * k // 6 for k in range(1, 6)]
    out = sorted(set(out))
    return out if len(out) <= 12 else [out[i * (len(out) - 1) // 11] for i in range(12)]


def preview(d, folder, path, times):
    from PIL import Image
    field = Field(d); arts = {n: open_image(find(folder, n, k)) for n, k in dict(uses(d)).items() if k == "image" and find(folder, n, k)}
    times = times or moments(field); cols = 2 if len(times) > 1 else 1
    sheet = Image.new("RGB", (cols * 644, -(-len(times) // cols) * 364), "white")
    for i, t in enumerate(times): sheet.paste(draw(d, field, t, arts).convert("RGB"), (i % cols * 644 + 2, i // cols * 364 + 2))
    sheet.save(path); print("見本:", path, "時刻:", ", ".join(map(str, times)))


def art(source, folder, name, kind, key=None):
    from PIL import Image
    if not is_id(name): sys.exit("名前は英小文字・数字・_ の1〜24字にしてください")
    im = open_image(source)
    if key:
        if kind == "bg" or not re.fullmatch(r"#?[0-9a-fA-F]{6}", key):
            sys.exit("--key は足場と物だけに使えます。#rrggbb で指定してください")
        import numpy as np
        rgb = np.array(list(bytes.fromhex(key.lstrip("#"))), dtype=np.float32)
        pixels = np.array(im, dtype=np.float32)
        color = pixels[..., :3]
        opacity = np.clip((np.linalg.norm(color - rgb, axis=2) - 40) / 120, 0, 1)
        a = opacity[..., None]
        color[:] = np.clip((color - rgb * (1 - a)) / np.maximum(a, .01), 0, 255)
        pixels[..., 3] *= opacity
        im = Image.fromarray(pixels.round().astype("uint8"))
    if kind == "bg":
        w, h = im.size
        if w * 9 > h * 16: im = im.crop(((w - h * 16 // 9) // 2, 0, (w + h * 16 // 9) // 2, h))
        else: im = im.crop((0, (h - w * 9 // 16) // 2, w, (h + w * 9 // 16) // 2))
        im = im.resize((1600, 900), Image.LANCZOS).convert("RGB")
    else:
        if im.getextrema()[3][0] == 255: sys.exit("背景が透明ではありません。透明な背景で作り直してください")
        solid = im.getchannel("A").point(lambda a: 255 if a > 100 else 0)
        box = solid.getbbox()
        if not box: sys.exit("絵が透明です")
        if kind == "floor":  # 上面の線が立つ高さになるよう、横いっぱいに続く最初の行で切る
            top = box[1]
            for y in range(box[1], box[1] + (box[3] - box[1]) // 3):
                row = solid.crop((box[0], y, box[2], y + 1))
                if row.tobytes().count(255) >= (box[2] - box[0]) * .9: top = y; break
            box = (box[0], top, box[2], box[3])
        im = im.crop(box); im.thumbnail((1536 if kind == "floor" else 768,) * 2, Image.LANCZOS)
    os.makedirs(os.path.join(folder, "images"), exist_ok=True)
    path = os.path.join(folder, "images", name + ".webp"); im.save(path, "WEBP", quality=92, method=6)
    old = os.path.join(folder, "images", name + ".png")
    print(f"{path}  {im.size[0]}x{im.size[1]}" + (f"\n注意: {old} が残っていると、そちらが先に使われます" if os.path.exists(old) else ""))


# ---- コマンド ----

def read_folder(folder):
    path = os.path.join(folder, "map.json")
    try:
        with open(path, encoding="utf-8-sig") as f: return json.load(f)
    except OSError: sys.exit(f"{path} がありません")
    except ValueError as x: sys.exit(f"map.json が JSON として読めません: {x}")


def verdict(d):
    errors = check(d)
    if errors:
        print("不合格\n" + "\n".join("- " + x for x in errors[:20])); sys.exit(1)
    return d


def main(args):
    opts = {}
    for name in ("-o", "--at", "--key"):
        if name in args[:-1]: i = args.index(name); opts[name] = args[i + 1]; args = args[:i] + args[i + 2:]
    if len(args) < 2: sys.exit(__doc__)
    command, target = args[0], args[1].rstrip("/\\")
    if command == "art" and len(args) in (4, 5):
        kind = args[4] if len(args) == 5 else "object"
        if kind not in ("bg", "floor", "object"): sys.exit(__doc__)
        return art(target, args[2], args[3], kind, opts.get("--key"))
    if command == "unpack" and len(args) == 3:
        with open(target, "rb") as f: d, blobs = split(f.read())
        if os.path.exists(args[2]): sys.exit(f"{args[2]} はすでにあります")
        verdict(d); kinds = dict(uses(d))
        for name, blob in blobs.items():
            kind = kinds.get(name)
            if not kind: sys.exit("ファイルが壊れています")
            sub = os.path.join(args[2], FOLDERS[kind][0]); os.makedirs(sub, exist_ok=True)
            if kind == "sound":
                import wave
                with wave.open(os.path.join(sub, name + ".wav"), "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SOUND_RATE); w.writeframes(blob)
            else:
                with open(os.path.join(sub, name + {"image": ".png" if blob[:4] == b"\x89PNG" else ".webp", "music": ".ogg", "video": ".ogv"}[kind]), "wb") as f: f.write(blob)
        os.makedirs(args[2], exist_ok=True)
        with open(os.path.join(args[2], "map.json"), "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)
        return print("展開しました:", args[2])
    if command not in ("check", "preview", "pack") or len(args) != 2: sys.exit(__doc__)
    if command == "check" and os.path.isfile(target):
        with open(target, "rb") as f: verdict(split(f.read())[0])
        return print("合格")
    d = read_folder(target)
    if command == "preview":
        errors = check(d)
        if errors: print("不合格 (直す手がかりに、見本は作ります)\n" + "\n".join("- " + x for x in errors[:20]))
        form = []; shape(d, ["obj", "root"], "", form)
        if form: sys.exit(1)
        try: times = [int(x) for x in opts["--at"].split(",")] if "--at" in opts else None
        except ValueError: sys.exit("--at は 0,600,1200 のように書いてください")
        return preview(d, target, opts.get("-o", target + "-preview.png"), times)
    verdict(d)
    data = build(d, target)
    if command == "check": return print(f"合格  {len(data) / 1048576:.1f}MB  足場 {len(d['floors'])}  領域 {len(d.get('zones', []))}  絵 {len(d.get('layers', []))}  場面 {len(d.get('phases', [])) or 1}")
    # version を除いた中身が、前にまとめたときと違えば番号を上げる
    stamp_path = os.path.join(target, ".packed"); bare = {k: v for k, v in d.items() if k != "version"}
    stamp = hashlib.sha256(build(bare, target)).hexdigest()
    old = open(stamp_path).read().strip() if os.path.exists(stamp_path) else ""
    if stamp != old or "version" not in d:
        d["version"] = min(d.get("version", 0) + 1, 9999)
        with open(os.path.join(target, "map.json"), "r+", encoding="utf-8-sig") as f:  # 書き方を崩さず、番号だけ直す
            text = f.read()
            new = re.sub(r'("version"\s*:\s*)\d+', rf'\g<1>{d["version"]}', text, count=1) if re.search(r'"version"\s*:\s*\d+', text) else re.sub(r"\{", '{"version": %d, ' % d["version"], text, count=1)
        if json.loads(new) != d: new = json.dumps(d, ensure_ascii=False, indent=1)
        with open(os.path.join(target, "map.json"), "w", encoding="utf-8") as f: f.write(new)
        with open(stamp_path, "w") as f: f.write(stamp)
        data = build(d, target)
    out = opts.get("-o", target + ".kymap")
    with open(out, "wb") as f: f.write(data)
    print(f"まとめました: {out}  {len(data) / 1048576:.1f}MB  v{d['version']}")


if __name__ == "__main__": main(sys.argv[1:])
