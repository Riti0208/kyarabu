"""ポーズ表の画像から、キャラの画像と character.json を用意する。

  sprites.py view <表.png> [--grid 3x2] [--key #ff00ff]     目盛りつきの確認画像を <表>-view.png に書く
  sprites.py cut  <cells.json> <characters/id> [--base 見本.json]   切り抜き、体格を揃え、足元の位置を書き込む
  sprites.py grid <characters/id> -o <出力フォルダ>        判定を置くための目盛りつき画像を書く

cells.json の書き方は references/cells.md。
"""
import argparse, json, os, re, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from kyara import bodies, cue_images, is_id
for stream in (sys.stdout, sys.stderr): stream.reconfigure(encoding="utf-8")  # Windows の既定では日本語で止まる

BACKDROP = (120, 140, 110, 255)
IDLE_PIXELS = 220   # 書き出す idle の高さ(画像px)。表示の約2.7倍あるので拡大画面でも粗くない
MAX_SIDE = 512
EXTRA_POSES = ["splat", "entrance", "taunt", "portrait"]
POSES = "idle walk run jump fall crouch hurt shield dodge ledge win".split()


def load(path, key=None):
    a = np.array(Image.open(path).convert("RGBA")).astype(float)
    if key:  # 単色背景を透明にし、縁に混ざった背景色も取り除く
        k = np.array([int(key.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)], float)
        alpha = np.clip((np.linalg.norm(a[..., :3] - k, axis=2) - 40) / 120, 0, 1)
        a[..., :3] = np.clip((a[..., :3] - k * (1 - alpha[..., None])) / np.maximum(alpha[..., None], .01), 0, 255)
        a[..., 3] *= alpha
    a = a.round().astype("uint8")
    if (a[..., 3] < 128).mean() < .1:
        sys.exit(f"{path}: 背景が透明ではありません。単色背景なら key (--key) に背景色を指定してください")
    return a


def parse_grid(text):
    cols, rows = map(int, text.lower().split("x"))
    return cols, rows


def cell_of(a, grid, index):
    cols, rows = grid
    h, w = a.shape[0] // rows, a.shape[1] // cols
    y, x = index // cols * h, index % cols * w
    return a[y:y + h, x:x + w].copy()


def clean(a):
    """本体から離れた小さな汚れと、ほぼ透明なもやを消す。"""
    labels, count = ndimage.label(a[..., 3] > 110, np.ones((3, 3)))
    if not count:
        return None
    sizes = ndimage.sum(labels > 0, labels, range(1, count + 1))
    keep = np.isin(labels, [i + 1 for i, s in enumerate(sizes) if s > 150])
    a[~ndimage.binary_dilation(keep, iterations=2)] = 0
    return a if keep.any() else None


def edge_warning(a):
    m = a[..., 3] > 128
    return m[:3].any() or m[-3:].any() or m[:, :3].any() or m[:, -3:].any()


def write_json(path, data):
    text = json.dumps(data, ensure_ascii=False, indent=2)
    squash = lambda m: re.sub(r"\s+", " ", m[0]).replace("[ ", "[").replace(" ]", "]").replace("{ ", "{").replace(" }", "}")
    text = re.sub(r"\[[^\[\]{}]*\]", squash, text)
    text = re.sub(r"\{[^{}]*\}", squash, text)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text + "\n")


def view(args):
    a = load(args.sheet, args.key)
    grid = parse_grid(args.grid)
    im = Image.new("RGBA", (a.shape[1], a.shape[0]), BACKDROP)
    im.alpha_composite(Image.fromarray(a))
    im = im.convert("RGB")  # RGBのまま描かないと、線や箱が半透明にならない
    d = ImageDraw.Draw(im, "RGBA")
    w, h = im.width // grid[0], im.height // grid[1]
    for i in range(grid[0] * grid[1]):
        x, y = i % grid[0] * w, i // grid[0] * h
        for g in range(0, max(w, h), 50):
            strong = 150 if g % 100 == 0 else 60
            if g < w: d.line((x + g, y, x + g, y + h), fill=(255, 255, 255, strong))
            if g < h: d.line((x, y + g, x + w, y + g), fill=(255, 255, 255, strong))
            if g % 100 == 0:
                d.text((x + g + 2, y + 2), str(g), fill="yellow")
                d.text((x + 2, y + g + 2), str(g), fill="yellow")
        d.rectangle((x, y, x + w - 1, y + h - 1), outline=(255, 60, 60, 255), width=2)
        d.text((x + 30, y + 16), f"cell {i}", fill="white")
        if edge_warning(cell_of(a, grid, i)):
            print(f"注意: cell {i} の絵がマスの端に触れています。はみ出しなら作り直し")
    out = os.path.splitext(args.sheet)[0] + "-view.png"
    im.save(out)
    print(out)


def cut(args):
    with open(args.cells, encoding="utf-8") as f:
        conf = json.load(f)
    base_dir = os.path.dirname(os.path.abspath(args.cells))
    grid = parse_grid(conf.get("grid", "3x2"))
    sprites, problems = {}, []
    for sheet, cells in conf["sheets"].items():
        key = conf.get("keys", {}).get(sheet, conf.get("key"))
        a = load(os.path.join(base_dir, sheet), key)
        for name, c in cells.items():
            if name in sprites: problems.append(f"{name}: 2回書かれています")
            if not re.fullmatch(r"[a-z0-9_]{1,32}", name): problems.append(f"{name}: 名前は英小文字・数字・_")
            missing = [k for k in ("cell", "head", "feet") if k not in c]
            if missing:
                problems.append(f"{name}: {', '.join(missing)} がありません"); continue
            sprite = clean(cell_of(a, grid, c["cell"]))
            if sprite is None: problems.append(f"{name}: 絵がありません")
            else: sprites[name] = (sprite, c)
    if "idle" not in sprites: problems.append("idle がありません")
    if problems: sys.exit("\n".join(problems))

    def box(a):
        ys, xs = np.where(a[..., 3] > 0)
        return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1

    idle, idle_c = sprites["idle"]
    x0, y0, x1, y1 = box(idle)
    factor = IDLE_PIXELS / (y1 - y0)
    ratio = {n: idle_c["head"] / c["head"] for n, (_, c) in sprites.items()}
    longest = max(max(b[2] - b[0], b[3] - b[1]) * ratio[n] for n, b in ((n, box(a)) for n, (a, _) in sprites.items()))
    factor = min(factor, (MAX_SIDE - 2) / longest)

    os.makedirs(args.character + "/images", exist_ok=True)
    origins = {}
    for name, (a, c) in sprites.items():
        x0, y0, x1, y1 = box(a)
        f = factor * ratio[name]
        im = Image.fromarray(a[y0:y1, x0:x1])
        size = (max(1, round(im.width * f)), max(1, round(im.height * f)))
        im = im.convert("RGBa").resize(size, Image.LANCZOS).convert("RGBA")  # 乗算済みで縮小すると縁に色が残らない
        im.save(f"{args.character}/images/{name}.png", optimize=True)
        origins[name] = {"origin": [round((c["feet"][0] - x0) * f), round((c["feet"][1] - y0) * f)]}
        note = "  <- 体格の補正が大きい。head の測り間違いか、作り直しを検討" if not .75 <= ratio[name] <= 1.35 else ""
        print(f"{name}: {size[0]}x{size[1]} 体格補正 x{ratio[name]:.2f}{note}")

    path = args.character + "/character.json"
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f: data = json.load(f)
        for name in (*(data["poses"].get(p) for p in EXTRA_POSES), data.get("final", {}).get("art"), data.get("final", {}).get("effect"), *cue_images(data, False),
                     *(m["images"].get(part) for m in data["moves"].values() for part in ("shot", "boom"))):  # art で入れた1枚絵は残す
            if name in data["images"] and name not in origins: origins[name] = data["images"][name]
    elif args.base:
        with open(args.base, encoding="utf-8") as f: data = json.load(f)
        for key in ("uid", "version", "share", "base"): data.pop(key, None)
        data["id"] = os.path.basename(os.path.abspath(args.character))
        for move, m in data["moves"].items():
            m["images"] = {"active": move if move in origins else m["images"]["active"]}
        print("注意: name・author・color・body・技の数値と boxes は見本のままです。全部書き換えてください")
    else:
        sys.exit("character.json がないので、--base に references/hayate.json などを指定してください")
    data["images"] = origins
    data["scale"] = round(conf.get("height", 80) * 100 / (factor * (box(idle)[3] - box(idle)[1])))
    poses = {p: p for p in POSES + EXTRA_POSES if p in origins}
    for p in EXTRA_POSES:
        if p not in poses and data["poses"].get(p) in origins:
            poses[p] = data["poses"][p]
    data["poses"] = poses
    write_json(path, data)
    for f in sorted(os.listdir(args.character + "/images")):
        if f.endswith(".png") and f[:-4] not in origins:
            print(f"注意: images/{f} は cells.json にありません(古い画像なら消す)")
    print("書き出し:", path)


SLOTS = [*EXTRA_POSES, "final_art", "final_effect", *(f"{m}_{p}" for m in ("special", "special_side", "special_up", "special_down") for p in ("shot", "boom"))]


def art(args):
    """1枚絵を入れ、character.json に書く。portrait: 選択絵 / splat: 画面に張り付いた絵 / entrance: 登場ポーズ / taunt: アピール / final_art: 切りふだの拡大絵 /
    final_effect: 切りふだの光や弾 / <必殺技>_shot: 弾や罠 / <必殺技>_boom: その爆発 /
    ほかの名前: 切りふだの演出 final.show の image・rain・face で使う絵"""
    if not is_id(args.name, 32): sys.exit("名前は英小文字・数字・_ の1〜32字にしてください")
    a = load(args.picture, args.key)
    if args.cell is not None: a = cell_of(a, parse_grid("3x2"), args.cell)
    a = clean(a)
    if a is None: sys.exit("絵がありません")
    if edge_warning(a): print("注意: 絵が端で切れています。作り直しを検討")
    ys, xs = np.where(a[..., 3] > 0)
    im = Image.fromarray(a[ys.min():ys.max() + 1, xs.min():xs.max() + 1])
    path = args.character + "/character.json"
    with open(path, encoding="utf-8") as f: data = json.load(f)
    target = args.name
    if args.name == "portrait":
        # A restored file may use a different key, or share the idle image.
        other = dict(data, poses={k: v for k, v in data["poses"].items() if k != "portrait"})
        shared = bodies(other) | set(cue_images(other, False)) | set(other["poses"].values())
        current = data["poses"].get("portrait")
        if current and current not in shared and is_id(current, 32):
            target = current
        elif target in data["images"]:
            sys.exit("portrait は別の画像に使用中です。画像名の重複を解消してください")
    small = args.name in SLOTS and args.name.endswith(("_shot", "_boom", "_effect"))
    f = min(1, (256 if small else MAX_SIDE) / max(im.size))
    if args.name == "portrait":
        # 透過の余白を残し、ポスターの斜辺で画像の端が引き伸ばされるのを防ぐ。
        from kyara import portrait_image
        im = portrait_image(im, data["scale"])
    elif args.name == "taunt":
        # 登場絵と違い、対戦中の体と同じ大きさで表示・検査する。
        with Image.open(f"{args.character}/images/{data['poses']['idle']}.png") as idle:
            bounds = idle.getchannel("A").getbbox()
        if not bounds: sys.exit("待機絵が透明です")
        f = min((bounds[3] - bounds[1]) / im.height, MAX_SIDE / max(im.size))
    if args.name != "portrait":
        im = im.convert("RGBa").resize((max(1, round(im.width * f)), max(1, round(im.height * f))), Image.LANCZOS).convert("RGBA")
    if args.name in SLOTS and args.name.endswith(("_shot", "_boom")):
        move, part = args.name.rsplit("_", 1)
        m = data["moves"][move]
        if "projectile" not in m and "trap" not in m: sys.exit(f"先に {move} に projectile か trap を書いてください")
        m["images"][part] = args.name
    elif args.name == "final_effect":
        if "final" not in data: sys.exit("先に character.json の final (title, kind, image) を書いてください")
        data["final"]["effect"] = "final_effect"
    elif args.name == "final_art":
        if "final" not in data: sys.exit("先に character.json の final (title, kind, image) を書いてください")
        data["final"]["art"] = "final_art"
    elif args.name in SLOTS: data["poses"][args.name] = target
    elif args.name in {*bodies(data), *POSES, *data["moves"]}: sys.exit(f"{args.name} は体の絵の名前なので使えません。別の名前にしてください")
    elif args.name not in cue_images(data, False): print(f'次に、final.show の合図に "image": "{args.name}" と書いてください(どこにも使わない絵は不合格になります)')
    data["images"][target] = {"origin": [im.width // 2, im.height]}
    im.save(f"{args.character}/images/{target}.png", optimize=True)
    write_json(path, data)
    print(f"images/{target}.png {im.width}x{im.height} を入れました")


def grid(args):
    with open(args.character + "/character.json", encoding="utf-8") as f:
        data = json.load(f)
    os.makedirs(args.out, exist_ok=True)
    zoom, names = 3, list(data["images"])
    boxes = {}
    for move in [v for m in data["moves"].values() for v in (m, *m.get("next", []))]:
        boxes.setdefault(move["images"]["active"], []).extend(move.get("boxes", []))
    # 長い武器や下向きの技も切れないよう、絵と箱が全部入る広さにする
    side, up, down = 80, 130, 26
    for name in names:
        width, height = Image.open(f"{args.character}/images/{name}.png").size
        left, top = data["images"][name]["origin"]
        s = data["scale"] / 100
        areas = [(-left * s, -top * s, width * s, height * s)] + boxes.get(name, [])
        for x, y, bw, bh in areas:
            side, up, down = max(side, -x, x + bw), max(up, -y), max(down, y + bh)
    side, up, down = (int(v) + 6 for v in (side, up, down))
    w, h, ox, oy = side * 2 * zoom, (up + down) * zoom, side * zoom, up * zoom
    cols = 4 if w <= 560 else 3
    pages = []
    for start in range(0, len(names), cols * 2):
        page = Image.new("RGBA", (w * cols, h * 2), BACKDROP)
        for i, name in enumerate(names[start:start + cols * 2]):
            tile = Image.new("RGBA", (w, h), BACKDROP)
            im = Image.open(f"{args.character}/images/{name}.png").convert("RGBA")
            s = data["scale"] / 100 * zoom
            im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
            origin = data["images"][name]["origin"]
            tile.paste(im, (round(ox - origin[0] * s), round(oy - origin[1] * s)), im)
            tile = tile.convert("RGB")  # RGBのまま描かないと、線や箱が半透明にならない
            d = ImageDraw.Draw(tile, "RGBA")
            for g in range(-260, 270, 10):
                line = (255, 60, 60, 255) if g == 0 else (255, 255, 255, 130 if g % 50 == 0 else 45)
                if abs(g) < side: d.line((ox + g * zoom, 0, ox + g * zoom, h), fill=line)
                if -up < g < down: d.line((0, oy + g * zoom, w, oy + g * zoom), fill=line)
                if g % 20 == 0 and abs(g) < side: d.text((ox + g * zoom + 2, h - 14), str(g), fill="yellow")
                if g % 20 == 0 and -up < g < down: d.text((2, oy + g * zoom), str(g), fill="yellow")
            for x, y, bw, bh in boxes.get(name, []):
                d.rectangle((ox + x * zoom, oy + y * zoom, ox + (x + bw) * zoom, oy + (y + bh) * zoom), outline=(255, 40, 40, 255), fill=(255, 40, 40, 60), width=3)
            d.text((8, 6), name, fill="white")
            page.paste(tile, (i % cols * w, i // cols * h))
        out = f"{args.out}/grid{start // (cols * 2) + 1}.png"
        page.convert("RGB").save(out)
        pages.append(out)
    print("\n".join(pages))


p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
sub = p.add_subparsers(dest="command", required=True)
s = sub.add_parser("view"); s.add_argument("sheet"); s.add_argument("--grid", default="3x2"); s.add_argument("--key"); s.set_defaults(run=view)
s = sub.add_parser("cut"); s.add_argument("cells"); s.add_argument("character"); s.add_argument("--base"); s.set_defaults(run=cut)
s = sub.add_parser("art"); s.add_argument("picture"); s.add_argument("character"); s.add_argument("name", help=" / ".join(SLOTS) + " か、演出に使う好きな名前"); s.add_argument("--cell", type=int, help="ポーズ表のマスを使うとき、その番号"); s.add_argument("--key"); s.set_defaults(run=art)
s = sub.add_parser("grid"); s.add_argument("character"); s.add_argument("-o", dest="out", required=True); s.set_defaults(run=grid)
args = p.parse_args()
args.run(args)
