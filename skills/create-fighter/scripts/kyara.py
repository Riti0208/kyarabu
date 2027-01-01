"""キャラを検査し、1つの .kyara にまとめる。ゲーム側 (game/kyara/rules.gd, kyara.gd) と同じ結果を出す。

  kyara.py check   <キャラのフォルダ または xxx.kyara>
  kyara.py preview <キャラのフォルダ> [--selection] [-o 見本.png]
  kyara.py showcase <キャラのフォルダ> --page <紹介文.json> [--cover <一枚絵>]
  kyara.py pack    <キャラのフォルダ> [-o xxx.kyara]     uid と version を character.json に書き込む
  kyara.py restore <fighter.kyara> -o <新しいフォルダ>    ゲームから取り出した自分の作品を編集用に復元する
  kyara.py remix   <xxx.kyara> -o <新しいフォルダ>        改造用に、別のキャラとして展開する

キャラのフォルダ: character.json, images/<名前>.png, sounds/<名前>.wav (任意)
"""
import argparse, copy, hashlib, io, json, math, os, re, struct, sys, uuid, wave
import numpy as np
from PIL import Image, ImageDraw
for stream in (sys.stdout, sys.stderr): stream.reconfigure(encoding="utf-8")  # Windows の既定では日本語で止まる

MOVES = ("jab dash_attack tilt_side tilt_up tilt_down smash_side smash_up smash_down "
         "air_neutral air_front air_back air_up air_down special special_side special_up special_down "
         "grab throw_front throw_back throw_up throw_down").split()
POSES_REQUIRED = "idle walk jump hurt shield".split()
POSES_OPTIONAL = "run fall crouch ledge dodge win portrait splat entrance taunt".split()
POSES_FREE = ("splat", "entrance")  # 演出だけの絵
ENTRANCES = "drop smoke rise light dash".split()
BUDGET, MOVE_COST_MAX, MOVE_COST_MIN, THROW_POWER_MAX = 4600, 340, 20, 200
SOUND_EVENTS = "join win hurt ko jump taunt final show_1 show_2 show_3".split()
SOUND_RATE = 22050
MAX_SOUND, MAX_SOUND_TOTAL = SOUND_RATE * 2 * 4, SOUND_RATE * 2 * 20
MAX_IMAGES, MAX_IMAGE_SIZE, MAX_PIXELS, MAX_SHOWN, MAX_ART = 80, 512, 12000000, 300, 260
IDLE_HEIGHT = (50, 120)
ALPHA, CELL, NEAR, DIRECT_PERCENT, NEAR_PERCENT, BOX_AREA_MAX = 128, 2, 50, 4, 60, 18000
BODY = {"weight": (70, 130), "walk": (200, 550), "dash": (400, 950), "air": (300, 700), "jump": (1000, 1700),
        "air_jumps": (1, 5), "gravity": (45, 90), "fall": (900, 1900)}
BODY_MORE = {"hover": (20, 150), "wall_jump": (1, 1), "air_power": (50, 85)}
TIMING = {"startup": (2, 60), "active": (1, 30), "recovery": (5, 80)}
POWER = {"damage": (10, 250), "kb": (100, 900), "growth": (0, 250)}
PROJECTILE = {"vx": (100, 1800), "vy": (-800, 800), "size": (12, 60), "y": (-120, 0), "life": (10, 120)}
PROJECTILE_MORE = {"gravity": (10, 100), "bounce": (1, 5), "homing": (5, 60), "back": (1, 1), "pierce": (1, 1), "blast": (40, 160)}
WAVE = {"reach": (60, 180), "height": (12, 60), "sides": (1, 2)}
MOTION = {"vx": (-1000, 2000), "vy": (-2200, 1500)}
STRIKE = {"x": (40, 420), "w": (40, 160), "h": (40, 420), "delay": (18, 90)}
STRIKE_MORE = {"foe": (1, 1), "count": (2, 3), "step": (-160, 160), "every": (6, 30)}
STRIKE_LOOKS = "pillar bolt rock burst".split()
STRIKE_AREA, STRIKE_FOE_DELAY, CARRY_FAR, DART_FAR = 40000, 24, 400, 420
CARRY = {"vx": (-1400, 1400), "vy": (-1800, 1500), "x": (-40, 70), "y": (-110, 0), "turn": (-180, 180), "spin": (-30, 30), "front": (0, 1), "land": (0, 1)}
NEXT_MAX, NEXT_WAYS = 6, "any side up down".split()
NEXT_KEYS = "step way startup active recovery images boxes damage kb growth dir".split()
NEXT_PARTS = "hit effect helpless motion dart wave armor invincible tip rehit catch carry drain inflict".split()
EFFECTS = "none slash rise thrust burst steam".split()
PARTS = {
    "projectile": PROJECTILE, "motion": MOTION, "wave": WAVE,
    "trap": {"size": (16, 60), "life": (60, 900), "arm": (10, 120), "blast": (0, 160), "remote": (0, 1)},
    "charge": {"max": (20, 120), "power": (20, 150), "store": (0, 1)},
    "armor": {"from": (1, 90), "to": (1, 90), "max": (30, 250)},
    "counter": {"from": (2, 60), "to": (2, 60), "scale": (100, 200)},
    "reflect": {"from": (2, 90), "to": (2, 90)},
    "absorb": {"from": (2, 90), "to": (2, 90), "heal": (30, 150)},
    "invincible": {"from": (2, 90), "to": (2, 90)},
    "wind": {"reach": (60, 260), "height": (30, 140), "force": (-300, 300)},
    "tip": {"from": (50, 140), "scale": (110, 160)},
    "strike": STRIKE, "carry": CARRY,
}
SINGLES = {"rehit": (3, 10), "catch": (8, 60), "teleport": (60, 360), "dart": (600, 2200), "tether": (80, 260),
           "drain": (10, 100), "recoil": (10, 100), "heal": (20, 150)}
INFLICT = {"stun": (20, 70), "freeze": (20, 70), "bury": (20, 70), "sleep": (20, 90), "slow": (60, 360), "seal": (60, 120), "poison": (60, 600)}
BUFF = {"power": (120, 600), "speed": (120, 600), "jump": (120, 600), "heavy": (120, 600)}
EFFECT_PERCENT = 30
FINALS = {"rush": 300, "quake": 300, "beam": 300, "storm": 300, "shot": 310, "fly": 320, "doom": 320, "aim": 340, "free": 300}
FINAL_MOVING = "rush shot fly aim".split()
FINAL_TUNE = {"power": (50, 160), "size": (60, 160), "speed": (60, 160), "delay": (0, 40)}
FREE_HITS, FREE_MOVES, FREE_LAST, FREE_WARN, FREE_SPEED, FREE_AREA, FREE_SIZE_MIN = 12, 4, 200, 18, 40, 1600, 60
FREE_HIT = {"at": (10, 200), "time": (1, 40), "x": (-700, 700), "y": (-600, 100), "w": (40, 1400), "h": (40, 500)}
FREE_MOVE = {"at": (1, 200), "time": (4, 60), "dx": (-500, 500), "dy": (-500, 500)}
FREE_PLACES = "self foe stage".split()
FINAL_CUT, SHOW_MAX, SHOW_FLASHES = (40, 150), 40, 4
SHOW_ON = "cut start blow".split()
SHOW_PLACES = "self foe area stage".split()
SHOW_SHAPES = "cross star sword petal orb feather".split()
SHOW_SOUNDS = "bell charge boom launch slash holy thunder show_1 show_2 show_3".split()
SHOW_NUMBERS = {"at": [-60, 220], "time": [1, 220], "x": [-640, 640], "y": [-640, 640], "dx": [-1200, 1200], "dy": [-1200, 1200],
                "size": [10, 1200], "to": [10, 1200], "wide": [40, 1400], "turn": [-1440, 1440], "power": [10, 100], "count": [1, 40]}
SHOW = {
    "title": [[], []],
    "face": [["image"], ["x", "y", "size", "color"]],
    "text": [["text"], ["x", "y", "size", "color"]],
    "dark": [[], ["power", "color"]],
    "flash": [[], ["power", "color"]],
    "lines": [[], ["power", "color"]],
    "shake": [[], ["power"]],
    "zoom": [[], ["power"]],
    "sound": [["name"], []],
    "pose": [["image"], []],
    "image": [["place", "size"], ["image", "shape", "x", "y", "dx", "dy", "to", "turn", "color"]],
    "rain": [["place", "size", "count"], ["image", "shape", "wide", "color"]],
    "circle": [["place", "size"], ["x", "y", "color"]],
    "halo": [["place", "size"], ["x", "y", "color"]],
    "pillar": [["place", "size"], ["x", "y", "color"]],
    "burst": [["place", "size"], ["x", "y", "color"]],
    "ring": [["place", "size"], ["x", "y", "color", "count"]],
    "sparks": [["place", "size", "count"], ["x", "y", "color"]],
    "gather": [["place", "size", "count"], ["x", "y", "color"]],
    "slash": [["place", "size", "count"], ["x", "y", "color"]],
    "bolt": [["place", "size", "count"], ["x", "y", "color"]],
}
NO_HIT = "teleport dart reflect absorb wind buff heal".split()
FORMAT, MAX_BYTES, MAX_JSON = 2, 16 * 1024 * 1024, 64 * 1024


def div(a, b):
    """ゲーム側と同じ、0 に向かって切り捨てる割り算。"""
    return abs(a) // abs(b) * (1 if (a >= 0) == (b >= 0) else -1)


def is_int(v): return type(v) is int
def is_ints(v, n): return type(v) is list and len(v) == n and all(map(is_int, v))
def is_id(v, longest): return type(v) is str and re.fullmatch(r"[a-z0-9_]{1,%d}" % longest, v) is not None
def is_uid(v): return type(v) is str and re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", v) is not None


def to_ints(v):
    """整数で表せる数だけ int にし、それ以外は検査で落ちるよう float のまま残す。"""
    if type(v) in (int, float):
        return int(v) if math.isfinite(v) and abs(v) < 1e9 and v == math.floor(v) else float(v)
    if type(v) is dict: return {k: to_ints(x) for k, x in v.items()}
    if type(v) is list: return [to_ints(x) for x in v]
    return v


# ---- 形と範囲 ----

def keys(d, required, optional, at, e):
    for k in required:
        if k not in d: e.append(f"{at}: {k} がありません")
    for k in d:
        if k not in required and k not in optional:
            e.append(f"{at}: {k[:32]} という項目は使えません")
            if len(e) > 50: return


def number(v, low, high, at, e):
    if not is_int(v): e.append(f"{at} は整数にしてください")
    elif not low <= v <= high: e.append(f"{at} が {v} です。{low}〜{high} にしてください")


def ranges(d, table, at, e):
    for k, (low, high) in table.items(): number(d[k], low, high, f"{at}: {k}", e)


def numbers(d, table, optional, at, e):
    if type(d) is not dict:
        e.append(f"{at}: {{}} で書いてください")
        return False
    before = len(e)
    keys(d, table, optional, at, e)
    if len(e) == before:
        ranges(d, table, at, e)
        for k, (low, high) in optional.items():
            if k in d: number(d[k], low, high, f"{at}: {k}", e)
    return len(e) == before


def label(v, key, low, high, e):
    if type(v) is not str or not low <= len(v) <= high:
        e.append(f"{key} は{low}〜{high}字にしてください")
    elif re.search("[\x00-\x1f\x7f-\x9f\u200b-\u200f\u2028-\u202e\u2060-\u206f\ufeff]", v):
        e.append(f"{key} に使えない文字が入っています")


def image_ref(d, v, at, used, e):
    if type(v) is str and v in d["images"]: used.add(v)
    else: e.append(f"{at}: 画像 {'<null>' if v is None else '{  }' if v == {} else str(v).lower() if v is True or v is False else str(v)[:32]} は images にありません")


def check_showcase(page, e):
    if type(page) is not dict:
        e.append("showcase は {} で書いてください")
        return
    keys(page, [], ["tagline","bio","tags","origin","x_handle","cover"], "showcase", e)
    for key, limit in (("tagline",36),("bio",120),("origin",512),("x_handle",15)):
        if key in page: label(page[key], "showcase."+key, 1, limit, e)
    url = page.get("origin")
    if type(url) is str and (len(url)>512 or not re.fullmatch(r"https://(?:[A-Za-z0-9-]+\.)+[A-Za-z][A-Za-z0-9-]*(?:[/?#][^\s\\\x00-\x1f]*)?", url)):
        e.append("showcase.origin は https:// から始まる公開URLにしてください")
    user = page.get("x_handle")
    if type(user) is str and not re.fullmatch(r"[a-zA-Z0-9_]{1,15}",user):
        e.append("showcase.x_handle は @ なしの英数字と _ で書いてください")
    tags = page.get("tags",[])
    if type(tags) is not list or len(tags)>5:
        e.append("showcase.tags は5個までの配列にしてください")
    else:
        for tag in tags:
            label(tag,"showcase.tags",1,16,e)
            if type(tag) is str and re.search(r"[\s,#、＃，　]",tag):
                e.append("showcase.tags は区切り文字を含めず1個ずつ書いてください")
    if "cover" in page and page["cover"] != "gallery_cover":
        e.append("showcase.cover は gallery_cover にしてください")


def current_forms(d):
    return [f for f in d.get("forms", []) if not {"tokens", "damage"} & f["when"].keys()]


def current_data(d):
    out = d.copy()
    out.pop("token", None)
    out.pop("forms", None)
    forms = current_forms(d)
    if forms: out["forms"] = forms
    return out


def legacy_bonus_limit_extra(t, rule):
    if t.get("earned") and rule.get("require") and type(rule.get("cost")) is int:
        return max(0, min(3, rule["cost"] - 1)) * 10
    return 0


def check_token(d, e):
    t = d["token"]
    if type(t) is not dict:
        e.append("token は {} で書いてください")
        return
    before = len(e)
    keys(t, ["name", "max", "initial", "moves"], ["icon", "interval", "hit", "hurt", "final", "earned"], "token", e)
    if len(e) != before: return
    label(t["name"], "token.name", 1, 8, e)
    limit = t["max"]
    number(limit, 1, 9, "token.max", e)
    if len(e) != before: return
    number(t["initial"], 0, limit, "token.initial", e)
    if "interval" in t: number(t["interval"], 30, 1800, "token.interval", e)
    for key in ("hit", "hurt"):
        if key in t: number(t[key], 1, limit, "token." + key, e)
    f = t.get("final", {})
    if type(f) is not dict or type(t["moves"]) is not dict:
        e.append("token.moves と token.final は {} で書いてください")
        return
    if "final" in t:
        keys(f, [], ["bonus", "distinct", "full"], "token.final", e)
        if "final" not in d or not ("bonus" in f or "full" in f):
            e.append("token.final には通常の final と、bonus または full が必要です")
        if "bonus" in f: number(f["bonus"], 1, 20, "token.final.bonus", e)
        if type(f.get("distinct", False)) is not bool: e.append("token.final.distinct は true か false にしてください")
    keys(t["moves"], [], MOVES, "token.moves", e)
    if len(e) != before: return
    distinct = f.get("distinct", False)
    if "earned" in t and (t["earned"] is not True or t["initial"] != 0 or {"interval","hit","hurt"} & t.keys() or distinct):
        e.append("token.earned は true のみ。initial は0、interval・hit・hurt・distinct は併用できません")
    if distinct and (limit != 4 or t["initial"] != 0 or {"interval", "hit", "hurt"} & t.keys()):
        e.append("distinct は max 4、initial 0 で interval・hit・hurt と併用できません")
    marks = set()
    for name in MOVES:
        if name not in t["moves"]: continue
        at, rule = "token.moves." + name, t["moves"][name]
        if distinct:
            if numbers(rule, {"mark": (1, 4)}, {}, at, e): marks.add(rule["mark"])
            continue
        if type(rule) is not dict or not rule:
            e.append(at + ": 技の条件を書いてください")
            continue
        keys(rule, [], ["cost", "gain", "on_hit", "bonus", "require", "restore_jump"], at, e)
        for key in ("cost", "gain", "on_hit"):
            if key in rule: number(rule[key], 1, limit, at + "." + key, e)
        discount = legacy_bonus_limit_extra(t, rule)
        if "earned" in t and ("gain" in rule or "on_hit" in rule):
            e.append(at + ": earned では gain・on_hit は使えません")
        if "restore_jump" in rule and (rule["restore_jump"] is not True or discount < 20):
            e.append(at + ": restore_jump は earned で require が true、cost が3以上の技に true を指定してください")
        if "bonus" in rule: number(rule["bonus"], 1, 20 + discount, at + ".bonus", e)
        if "require" in rule and (type(rule["require"]) is not bool or name not in ("special", "special_side", "special_down")):
            e.append(at + ": require は通常・横・下必殺技だけに true か false で指定できます")
        if ("require" in rule or "bonus" in rule) and "cost" not in rule:
            e.append(at + ": require・bonus には cost が必要です")
    if distinct and len(marks) != 4: e.append("distinct には mark 1〜4 をすべて割り当ててください")

    if len(e) != before or distinct or {"earned", "interval", "hit", "hurt"} & t.keys(): return
    for rule in t["moves"].values():
        required = rule["cost"] if rule.get("require") else 0
        if required <= t["initial"] and ("on_hit" in rule or rule.get("gain", 0) > required): return
    for name in MOVES:
        rule = t["moves"].get(name, {})
        if rule.get("require") and rule["cost"] > t["initial"]:
            e.append(f"token.moves.{name}: cost を満たす補充手段がありません")


def finals(d):
    if "final" in d: yield d["final"]
    f = d.get("token", {}).get("final", {})
    if "full" in f: yield f["full"]


FORM_STATS = {"speed": (60, 135), "power": (80, 120), "jump": (80, 120)}
FORM_MOVES = ["special", "special_side", "special_up", "special_down"]


def check_forms(d, used, e, packed):
    if type(d["forms"]) is not list or not 1 <= len(d["forms"]) <= 3:
        e.append("forms は1〜3個の配列にしてください")
        return
    conditions = {"stocks": (1, 9), "elapsed": (1, 36000), "hits": (1, 99)}
    if packed: conditions["damage"] = (1, 999)
    if "token" in d: conditions["tokens"] = (1, d["token"]["max"])
    held = any(type(f) is dict and type(f.get("duration")) is int and f["duration"] == 0 for f in d["forms"])
    threshold = 0
    for i, f in enumerate(d["forms"]):
        at = f"forms[{i}]"
        if type(f) is not dict:
            e.append(at + ": {} で書いてください")
            continue
        before = len(e)
        keys(f, ["name", "when", "duration"], [*FORM_STATS, "tint", "skin", "moves", "fatigue", "spend_marks", "repeat_marks", "aura"], at, e)
        if len(e) != before: continue
        label(f["name"], at + ".name", 1, 8, e)
        if held:
            if (type(f["duration"]) is not int or f["duration"] != 0 or type(f["when"]) is not dict
                    or len(f["when"]) != 1 or type(f["when"].get("tokens")) is not int
                    or f["when"]["tokens"] <= threshold or "fatigue" in f or "spend_marks" in f):
                e.append("duration 0 は全形態で when.tokens のみを昇順に指定し、疲労・終了時消費を外してください")
            else:
                threshold = f["when"]["tokens"]
        elif type(f["duration"]) is int and f["duration"] == -1:
            if "fatigue" in f or "spend_marks" in f:
                e.append("撃墜まで続く形態に疲労や終了時の消費は指定できません")
        else:
            number(f["duration"], 30, 1800, at + ".duration", e)
        if f.get("aura", "steam") != "steam":
            e.append(at + ".aura: effect は steam のどれかにしてください")
        if type(f["when"]) is not dict or not f["when"]:
            e.append(at + ".when: 条件を1つ以上指定してください")
        else: numbers(f["when"], {}, conditions, at + ".when", e)
        if "spend_marks" in f and (f["spend_marks"] is not True or not isinstance(f["when"], dict)
                or "tokens" not in f["when"] or not d.get("token", {}).get("final", {}).get("distinct")):
            e.append("spend_marks は when.tokens と distinct がある場合に true を指定してください")
        if "repeat_marks" in f and (f["repeat_marks"] is not True or "spend_marks" not in f):
            e.append("repeat_marks は spend_marks が有効な場合に true を指定してください")
        for stat, r in FORM_STATS.items():
            if stat in f: number(f[stat], *r, at + "." + stat, e)
        if "tint" in f and not (type(f["tint"]) is str and re.fullmatch(r"#[0-9a-fA-F]{6}", f["tint"])):
            e.append(at + ".tint は #3fc1ff のように書いてください")
        if "skin" in f:
            if type(d.get("skins")) is not list or not d["skins"]: e.append(at + ".skin には skins が必要です")
            else: number(f["skin"], 1, len(d["skins"]), at + ".skin", e)
        if "fatigue" in f: numbers(f["fatigue"], {"duration": (30, 600), "speed": (50, 99)}, {}, at + ".fatigue", e)
        if "moves" in f:
            if type(f["moves"]) is not dict or not f["moves"]:
                e.append(at + ".moves: 必殺技を1つ以上指定してください")
                continue
            keys(f["moves"], [], FORM_MOVES, at + ".moves", e)
            for name in FORM_MOVES:
                if name in f["moves"]:
                    issues = []
                    check_move(name, f["moves"][name], d, used, issues)
                    e.extend(at + " " + issue for issue in issues)


def all_moves(d):
    """通常技と形態ごとの差し替え技。画像と当たり判定をすべて検査する。"""
    for name in MOVES:
        if name in d["moves"]: yield name, d["moves"][name]
    for i, f in enumerate(d.get("forms", [])):
        for name in FORM_MOVES:
            if name in f.get("moves", {}): yield f"forms[{i}] {name}", f["moves"][name]


def check_locales(raw, has_final, e):
    if type(raw) is not dict or not 1 <= len(raw) <= 16:
        e.append("locales は1〜16言語の辞書にしてください")
        return
    limits = {"name": 24, "intro": 60}
    for move in ("special", "special_side", "special_up", "special_down", "final"):
        if move != "final" or has_final:
            limits[move + ".title"] = 32
            limits[move + ".about"] = 240
    for code, fields in raw.items():
        if not re.fullmatch("[a-z]{2,3}(_[A-Z][a-z]{3})?(_[A-Z]{2})?", code) or type(fields) is not dict or not fields:
            e.append("locales は言語コードごとに訳を書いてください")
            continue
        keys(fields, [], limits, "locales." + code, e)
        for key, value in fields.items():
            if key in limits:
                label(value, "locales." + code + "." + key, 1, limits[key], e)


def check_shape(d, packed=False, *, selection_draft=False):
    e = []
    keys(d, "format id name author color scale body images poses moves".split(),
         "hurt sounds uid version share license base final entrance skins showcase forms locales".split() + (["token"] if packed else []), "character.json", e)
    if e: return e
    if not (is_int(d["format"]) and d["format"] == 2): e.append("format は 2 にしてください")
    if not is_id(d["id"], 24): e.append("id は英小文字・数字・_ の1〜24字にしてください")
    if "uid" in d and not is_uid(d["uid"]): e.append("uid は手で書かず、行ごと消してください。まとめるときに自動で付きます")
    if "version" in d: number(d["version"], 1, 9999, "version", e)
    if "locales" in d: check_locales(d["locales"], "final" in d, e)
    if "license" in d:
        value = d["license"]
        label(value.replace("\n"," ") if isinstance(value,str) else value,"license",0,500,e)
        if isinstance(value,str) and "\u061c" in value: e.append("license に使えない文字が入っています")
    if "showcase" in d: check_showcase(d["showcase"],e)
    if "share" in d and not (is_int(d["share"]) and d["share"] in (1, 2)):
        e.append("share は 1 (もらってよい) か 2 (改造もしてよい) にし、だめなら項目ごと消してください")
    if "entrance" in d and not (type(d["entrance"]) is str and d["entrance"] in ENTRANCES): e.append(f"entrance は {' / '.join(ENTRANCES)} のどれかにしてください")
    if "base" in d:
        b = d["base"]
        if type(b) is dict and len(b) == 3 and is_uid(b.get("uid")) and "name" in b and "author" in b:
            label(b["name"], "base.name", 1, 12, e)
            label(b["author"], "base.author", 0, 24, e)
        else: e.append("base (改造元) は remix コマンドが書きます。手で書かないでください")
    label(d["name"], "name", 1, 12, e)
    label(d["author"], "author", 0, 24, e)
    if type(d["color"]) is not str or not re.fullmatch(r"#[0-9a-fA-F]{6}", d["color"]): e.append("color は #3fc1ff のように書いてください")
    number(d["scale"], 10, 100, "scale", e)
    for k in ("body", "images", "poses", "moves"):
        if type(d[k]) is not dict: e.append(f"{k} は {{}} で書いてください")
    if e: return e

    b = d["body"]
    numbers(b, BODY, BODY_MORE, "body", e)
    if not e:
        if b["dash"] < b["walk"]: e.append(f"body: dash {b['dash']} は walk {b['walk']} 以上にしてください")
        if b["air_jumps"] > 2 and "air_power" not in b: e.append("body: air_jumps が3以上なら air_power も書いてください")
        rise = b["jump"] ** 2 // (b["gravity"] * 200)
        if not 110 <= rise <= 240: e.append(f"body: ジャンプの高さが {rise}px です。110〜240px になるよう jump か gravity を直してください")
    limit = 320 if "skins" in d else MAX_IMAGES
    if not 1 <= len(d["images"]) <= limit:
        e.append(f"画像が {len(d['images'])}枚です。1〜{limit}枚にしてください")
        return e
    for name, entry in d["images"].items():
        if not is_id(name, 32):
            e.append("画像名は英小文字・数字・_ の1〜32字にしてください")
            return e
        if type(entry) is not dict or list(entry) != ["origin"] or not is_ints(entry["origin"], 2):
            e.append(f'画像 {name}: {{"origin": [x, y]}} の形で書いてください')
        elif min(entry["origin"]) < 0 or max(entry["origin"]) > MAX_IMAGE_SIZE:
            e.append(f"画像 {name}: origin {entry['origin']} は 0〜{MAX_IMAGE_SIZE} にしてください")
    used = set()
    keys(d["poses"], POSES_REQUIRED, POSES_OPTIONAL, "poses", e)
    for pose, v in d["poses"].items():
        if pose not in POSES_FREE: image_ref(d, v, f"poses.{pose[:32]}", used, e)
    keys(d["moves"], MOVES, [], "moves", e)
    for name in MOVES:
        if name in d["moves"]: check_move(name, d["moves"][name], d, used, e)
    if "token" in d:
        check_token(d, e)
        if e: return e
    if "forms" in d:
        check_forms(d, used, e, packed)
        if e: return e
    token, arts = d.get("token", {}), []
    bonus = token.get("final", {}).get("bonus", 0)
    for f in finals(d):
        before = len(e)
        if type(f) is dict: keys(f, ["title", "kind", "image"], ["about", "art", "effect", "cut", "color", "show", "hits", "moves", *FINAL_TUNE], "final", e)
        else: e.append('final は {"title", "kind", "image"} の形で書いてください')
        if len(e) == before:
            label(f["title"], "final title", 1, 12, e)
            if "about" in f: label(f["about"], "final about", 1, ABOUT_MAX, e)
            if type(f["kind"]) is not str or f["kind"] not in FINALS: e.append(f"final: kind は {' / '.join(FINALS)} のどれかにしてください")
            elif f["kind"] != "free" and ("hits" in f or "moves" in f): e.append("final: hits と moves を書けるのは、kind が free のときだけです")
            elif f["kind"] != "free" or check_free(f, e): check_final_tune(f, e, bonus, packed)
            image_ref(d, f["image"], "final", used, e)
            if "color" in f and not (type(f["color"]) is str and re.fullmatch(r"#[0-9a-fA-F]{6}", f["color"])): e.append("final: color は #3fc1ff のように書いてください")
            if "cut" in f: number(f["cut"], *FINAL_CUT, "final: cut", e)
            if "show" in f: check_show(f["show"], e)
            if "art" in f and f["art"] not in arts: arts.append(f["art"])
    for name in cue_images(d, True): image_ref(d, name, "final show", used, e)
    for art in arts:
        if type(art) is str and art in used: e.append(f"final: art の画像 {art[:32]} は、ほかの場面で使えません")
        image_ref(d, art, "final art", used, e)
    for pose in POSES_FREE:
        if pose not in d["poses"]: continue
        v = d["poses"][pose]
        if type(v) is str and v in used: e.append(f"poses.{pose} の画像 {v[:32]} は、ほかの場面で使えません")
        image_ref(d, v, f"poses.{pose}", used, e)
    drawn = set()
    for at, v, _ in effects(d):
        if type(v) is str and v in used: e.append(f"{at} の画像 {v[:32]} は、ほかの場面で使えません")
        image_ref(d, v, at, drawn, e)
    for name in cue_images(d, False): image_ref(d, name, "final show", drawn, e)  # 体の絵や art と同じでもよい
    if "icon" in token: image_ref(d, token["icon"], "token.icon", drawn, e)
    used |= drawn
    if "skins" in d and not e:
        if len(used) > MAX_IMAGES: e.append("通常画像は80枚以下にしてください")
        elif not valid_skins(d, used): return ["skins の配色・画像指定が正しくありません"]
    if "cover" in d.get("showcase",{}):
        if "gallery_cover" in used: e.append("gallery_cover は紹介ページ専用です")
        image_ref(d,"gallery_cover","showcase.cover",used,e)
    if not selection_draft:
        for name in d["images"]:
            if name not in used: e.append(f"画像 {name} はどこからも使われていません。使うか、消してください")
    if "sounds" in d: check_sounds(d["sounds"], e)
    if "hurt" in d:
        h = d["hurt"]
        if type(h) is not dict or set(h) != set(d["images"]) or not all(type(r) is list and len(r) <= 3 and all(is_ints(x, 4) for x in r) for r in h.values()):
            e.append("hurt の形が正しくありません")
    return e


def effects(d):
    """弾・罠・爆発・切りふだの光に使う絵。(場所, 画像名, 縦横の比を保って描くか) の列。"""
    out = []
    for name, m in all_moves(d):
        if type(m) is dict and type(m.get("images")) is dict:
            out += [(f"技 {name} images.{part}", m["images"][part], True) for part in ("shot", "boom") if part in m["images"]]
    for f in finals(d):
        if type(f) is dict and "effect" in f: out.append(("final effect", f["effect"], f.get("kind") in ("storm", "shot", "fly", "aim")))
    return out


def check_show(show, e):
    """切りふだの演出。見た目だけで、判定には影響しない。"""
    if type(show) is not list or not 1 <= len(show) <= SHOW_MAX:
        e.append(f"final show は [] の中に、合図を1〜{SHOW_MAX}個書いてください")
        return
    count = {"title": 0, "flash": 0}
    for i, c in enumerate(show, 1):
        at = f"final show の{i}個目"
        if type(c) is not dict or type(c.get("do")) is not str or c["do"] not in SHOW:
            e.append(f"{at}: do は {' / '.join(SHOW)} のどれかにしてください")
            continue
        before, do = len(e), c["do"]
        keys(c, ["do", "at", "time", *SHOW[do][0]], ["on", *SHOW[do][1]], at, e)
        if len(e) > before: continue
        for k, (low, high) in SHOW_NUMBERS.items():
            if k in c: number(c[k], low, high, f"{at}: {k}", e)
        for k, words in (("on", SHOW_ON), ("place", SHOW_PLACES), ("shape", SHOW_SHAPES), ("name", SHOW_SOUNDS)):
            if k in c and not (type(c[k]) is str and c[k] in words): e.append(f"{at}: {k} は {' / '.join(words)} のどれかにしてください")
        if "color" in c and not (type(c["color"]) is str and re.fullmatch(r"#[0-9a-fA-F]{6}", c["color"])): e.append(f"{at}: color は #3fc1ff のように書いてください")
        if "text" in c: label(c["text"], at + " text", 1, 12, e)
        if "image" in c and type(c["image"]) is not str: e.append(f"{at}: image は画像名にしてください")
        if do in ("image", "rain") and ("image" in c) == ("shape" in c): e.append(f"{at}: image か shape のどちらか1つを書いてください")
        if len(e) > before: continue
        on = c.get("on", "start")
        if c["at"] < 0 and on != "blow": e.append(f"{at}: at を0より小さくできるのは、on が blow のときだけです")
        if do in ("face", "title") and on != "cut": e.append(f"{at}: {do} は on を cut にしてください")
        if do in count: count[do] += 1
    if count["title"] > 1: e.append("final show: title は1個までにしてください")
    if count["flash"] > SHOW_FLASHES: e.append(f"final show: flash は{SHOW_FLASHES}個までにしてください")


def cue_images(d, posed):
    """演出の合図が使う画像名のうち、体の姿 (pose) か、それ以外か。"""
    return [c["image"] for f in finals(d) if type(f) is dict and type(f.get("show")) is list for c in f["show"]
            if type(c) is dict and type(c.get("image")) is str and type(c.get("do")) is str and (c["do"] == "pose") == posed]


def bodies(d):
    """体の姿として使う画像名。演出にも使っていても、大きさの検査を免除しない。"""
    return {*cue_images(d, True), *(v for p, v in d["poses"].items() if p not in POSES_FREE), *(f["image"] for f in finals(d)),
            *(v for _, m in all_moves(d) for part, v in m["images"].items() if part not in ("shot", "boom")),
            *(v for _, m in all_moves(d) for c in m.get("next", []) for v in c["images"].values())}


def check_steps(steps, most, table, more, at, e):
    """決まった順に並んだ、重ならない区間か。"""
    if type(steps) is not list or not 1 <= len(steps) <= most:
        e.append(f"{at} は [] の中に、1〜{most}個書いてください")
        return False
    before, free = len(e), 0
    for i, s in enumerate(steps, 1):
        here, bad = f"{at} の{i}個目", len(e)
        if type(s) is not dict:
            e.append(f"{here}: {{}} で書いてください")
            continue
        keys(s, [*table, *more], [], here, e)
        if len(e) > bad: continue
        ranges(s, table, here, e)
        if len(e) > bad: continue
        if s["at"] < free: e.append(f"{here}: 前のものが終わる前に始まっています。at を {free} 以上にしてください")
        free = s["at"] + s["time"]
    return len(e) == before


def check_free(f, e):
    before = len(e)
    if "size" in f: e.append("final: free に size は使えません。広さは hits から計算します")
    if "hits" not in f: e.append("final: free には hits が必要です")
    elif check_steps(f["hits"], FREE_HITS, FREE_HIT, ["place"], "final hits", e):
        ready = 0
        for i, h in enumerate(f["hits"], 1):
            if type(h["place"]) is not str or h["place"] not in FREE_PLACES: e.append(f"final hits の{i}個目: place は {' / '.join(FREE_PLACES)} のどれかにしてください")
            elif h["place"] == "foe":
                if h["at"] - FREE_WARN < max(1, ready): e.append(f"final hits の{i}個目: 相手を狙う攻撃は、狙いを決める時間のため at を {max(1, ready) + FREE_WARN} 以上にしてください")
                ready = h["at"] + h["time"]
        if f["hits"][-1]["at"] + f["hits"][-1]["time"] > FREE_LAST: e.append(f"final hits: 最後の攻撃は {FREE_LAST} tick までに終わらせてください")
    if "moves" in f and check_steps(f["moves"], FREE_MOVES, FREE_MOVE, [], "final moves", e):
        for i, m in enumerate(f["moves"], 1):
            if max(abs(m["dx"]), abs(m["dy"])) > m["time"] * FREE_SPEED: e.append(f"final moves の{i}個目: 速すぎます。1tick に {FREE_SPEED}px までにしてください")
    return len(e) == before


def free_size(f):
    """free の攻撃の広さ。100 が storm や beam と同じくらい。"""
    total = 0
    for place in FREE_PLACES:
        hits = [h for h in f["hits"] if h["place"] == place]
        if not hits: continue
        if place == "foe":  # 相手を追うので、同じ広さでも当たりやすい
            total += max(h["w"] * h["h"] for h in hits) * 3 // 2
            continue
        moves, xs, ys = f.get("moves", []) if place == "self" else [], [], []
        for h in hits:  # 移動しながらの攻撃は、通り道も広さに入れる
            start, stop = h["at"], h["at"] + h["time"]
            for t in [start, stop, *(min(max(v, start), stop) for m in moves for v in (m["at"], m["at"] + m["time"]))]:
                dx, dy = (sum(div(m[k] * min(max(t - m["at"], 0), m["time"]), m["time"]) for m in moves) for k in ("dx", "dy"))
                xs += [dx + h["x"] - h["w"] // 2, dx + h["x"] - h["w"] // 2 + h["w"]]
                ys += [dy + h["y"] - h["h"], dy + h["y"]]
        total += (max(xs) - min(xs)) * (max(ys) - min(ys))
    return max(FREE_SIZE_MIN, total // FREE_AREA)


def has_beam(f):
    if f["kind"] != "free":
        return f["kind"] == "beam"
    stop, length = -1, 0
    for h in f["hits"]:
        ray = h["place"] == "self" and h["w"] >= 600 and h["w"] > h["h"] * 3 and abs(h["x"] - h["w"] // 2 - 20) < 30
        if not ray or stop != h["at"]:
            length = 0
        if ray:
            stop = h["at"] + h["time"]
            length += h["time"]
            if length >= 30:
                return True
    return False


def beam_power_limit(f):
    """対戦時の光線の威力上限。game/kyara/rules.gd と同じ整数計算。"""
    area = free_size(f) if f["kind"] == "free" else f.get("size", 100)
    speed = f.get("speed", 0)
    limit = 128 - (area - 60 + 4) // 5 if speed == 0 else 108 - (area - 60 + 9) // 10 - (speed + 24) // 25
    return min(limit, 260 - area) + f.get("delay", 0) // 5


def check_final_tune(f, e, bonus, packed=False):
    before = len(e)
    beam = has_beam(f)
    for k, (low, high) in FINAL_TUNE.items():
        if beam and k == "speed": low = 0
        if k in f: number(f[k], low, high, "final: " + k, e)
    if "speed" in f and not beam and f["kind"] not in FINAL_MOVING: e.append(f"final: {f['kind']} に speed は使えません")
    if len(e) > before: return
    power = f.get("power", 100) + bonus
    if bonus: number(power, 50, FINAL_TUNE["power"][1], "final: power + token.final.bonus", e)
    total, limit = bonus + sum(f.get(k, 100) for k in ("power", "size", "speed")), FINALS[f["kind"]] + f.get("delay", 0)
    if beam:
        cap = beam_power_limit(f)
        if packed:
            area = free_size(f) if f["kind"] == "free" else f.get("size", 100)
            cap = max(cap, 220 + f.get("delay", 0) - area - (f.get("speed", 0) + 4) // 5)
        if power > cap:
            e.append("final: 光線の威力はボーナス込みで %d です。%d 以下にしてください" % (power, cap))
        return
    if f["kind"] == "free":
        size = free_size(f)
        if power + size > limit - 100: e.append(f"final: power {power} と攻撃の広さ {size} の合計が {power + size} です。{limit - 100} 以下にしてください(攻撃を小さくするか、delay を増やしてください)")
        return
    if total > limit: e.append(f"final: power + size + speed が {total} です。{limit} 以下にしてください(書かない項目は100。delay を増やすと上限が上がります)")


def check_sounds(sounds, e):
    if type(sounds) is not dict or not sounds:
        e.append('sounds は {"join": "音の名前"} の形で書くか、項目ごと消してください')
        return
    keys(sounds, [], MOVES + SOUND_EVENTS, "sounds", e)
    for event, name in sounds.items():
        if not is_id(name, 32): e.append(f"sounds.{event[:32]}: 音の名前は英小文字・数字・_ の1〜32字にしてください")


def sound_error(pcm):
    if not pcm or len(pcm) % 2: return "音のデータがありません"
    if len(pcm) > MAX_SOUND: return "%.1f秒あります。4秒以下にしてください" % (len(pcm) / 2 / SOUND_RATE)
    return ""


ABOUT_MAX = 60


def missing_titles(d):
    e = []
    for m, move in all_moves(d):
        if not m.startswith(("special", "forms[")): continue
        if "title" not in move: e.append(f"技 {m}: 技名がありません。title に1〜12字で付けてください")
        if "about" not in move: e.append(f"技 {m}: 説明がありません。about に1〜{ABOUT_MAX}字で書いてください")
    for f in finals(d):
        if "about" not in f: e.append(f"final: 説明がありません。about に1〜{ABOUT_MAX}字で書いてください")
    return e


def check_move(name, m, d, used, e):
    at = "技 " + name
    if type(m) is not dict:
        e.append(f"{at}: {{}} で書いてください")
        return
    is_throw, is_special = name.startswith("throw_"), name.startswith("special")
    shoots = is_special and ("projectile" in m or "trap" in m or "strike" in m)
    no_hit = is_special and not shoots and "boxes" not in m and any(k in m for k in NO_HIT)
    needed = ["startup", "active", "recovery", "images"]
    if name != "grab" and not no_hit: needed += ["damage", "kb", "growth", "dir"]
    if not is_throw and not shoots and not no_hit: needed.append("boxes")
    optional = []
    if is_special: optional = ["title", "about", "helpless", "boxes", "inflict", "buff", "next", *PARTS, *SINGLES]
    elif name != "grab" and not is_throw: optional.append("tip")
    if not is_throw and name != "grab": optional.append("effect")
    if name.startswith("smash_"): optional += ["wave", "armor"]
    if name == "air_down": optional.append("wave")
    before = len(e)
    keys(m, needed, optional, at, e)
    if len(e) > before: return
    check_body(name, m, d, shoots, at, used, e)
    if "next" in m: check_next(name, m["next"], d, at, used, e)


def check_next(name, steps, d, at, used, e):
    """追加入力で出す段の並び。"""
    if type(steps) is not list or not 1 <= len(steps) <= NEXT_MAX:
        e.append(f"{at}: next は [] の中に、1〜{NEXT_MAX}個書いてください")
        return
    start = len(e)
    for i, c in enumerate(steps, 1):
        here, before = f"{at} next の{i}個目", len(e)
        if type(c) is not dict:
            e.append(f"{here}: {{}} で書いてください")
            continue
        keys(c, NEXT_KEYS, NEXT_PARTS, here, e)
        if len(e) > before: continue
        number(c["step"], 2, 4, here + ": step", e)
        if type(c["way"]) is not str or c["way"] not in NEXT_WAYS: e.append(f"{here}: way は {' / '.join(NEXT_WAYS)} のどれかにしてください")
        if "hit" in c: number(c["hit"], 1, 1, here + ": hit", e)
        check_body(name, c, d, False, here, used, e)
    if len(e) > start: return
    seen, found = set(), {c["step"] for c in steps}
    for c in steps:
        if (c["step"], c["way"]) in seen: e.append(f"{at}: next に、step {c['step']} で way {c['way']} のものが2つあります")
        seen.add((c["step"], c["way"]))
    for c in steps:
        if c["step"] > 2 and c["step"] - 1 not in found: e.append(f"{at}: next に step {c['step'] - 1} がないので、step {c['step']} は出せません")


def check_body(name, m, d, shoots, at, used, e):
    """時間・絵・威力・判定・部品の検査。もとの技と、next の段で共通。"""
    before, is_throw = len(e), name.startswith("throw_")
    ranges(m, TIMING, at, e)
    if "title" in m: label(m["title"], at + " title", 1, 12, e)
    if "about" in m: label(m["about"], at + " about", 1, ABOUT_MAX, e)
    if type(m["images"]) is dict:
        keys(m["images"], ["active"], ["startup", "recovery"] + (["shot", "boom"] if shoots else []), at + " images", e)
        if "boom" in m["images"] and shoots and "strike" not in m:
            thrown = m.get("trap", m.get("projectile"))
            if type(thrown) is not dict or not is_int(thrown.get("blast")) or thrown["blast"] <= 0:
                e.append(f"{at}: images.boom は、blast のある技だけに付けられます")
        for part, v in m["images"].items():
            if part not in ("shot", "boom"): image_ref(d, v, f"{at} images.{part[:32]}", used, e)
    else: e.append(f'{at}: images は {{"active": "画像名"}} の形で書いてください')
    if "damage" in m:
        ranges(m, POWER, at, e)
        v = m["dir"]
        if not is_ints(v, 2) or max(map(abs, v)) > 100: e.append(f"{at}: dir は -100〜100 の整数2つにしてください")
        elif not 8100 <= v[0] ** 2 + v[1] ** 2 <= 12100: e.append(f"{at}: dir {v} の長さは 90〜110 にしてください")
    if "projectile" in m and numbers(m["projectile"], PROJECTILE, PROJECTILE_MORE, at + " projectile", e):
        far = m["projectile"]["vx"] * m["projectile"]["life"] // 100
        if far > 900: e.append(f"{at}: 飛び道具が {far}px 飛びます。900px以下になるよう vx か life を減らしてください")
    if "strike" in m: check_strike(m["strike"], at, e)
    if "effect" in m and m["effect"] not in EFFECTS: e.append(f"{at}: effect は {' / '.join(EFFECTS)} のどれかにしてください")
    if "wave" in m and numbers(m["wave"], WAVE, {}, at + " wave", e) and is_int(m["active"]) and m["active"] < 5 and name != "air_down":
        e.append(f"{at}: 衝撃波は一瞬で広がると避けられません。active を5以上にしてください")
    if "motion" in m: numbers(m["motion"], MOTION, {}, at + " motion", e)
    check_parts(m, at, e)
    if "helpless" in m and not (is_int(m["helpless"]) and m["helpless"] == 1): e.append(f"{at}: helpless は 1 にするか、項目ごと消してください")
    if "boxes" in m: check_boxes(name, m["boxes"], at, e)
    if len(e) > before: return
    p = power(m)
    if is_throw:
        if p > THROW_POWER_MAX: e.append(f"{at}: 威力が {p} です。投げの上限は{THROW_POWER_MAX}なので、damage・kb・growth を下げてください")
        return
    startup = 6 if name == "grab" else max(2, div(p - 60, 20))
    recovery = 20 if name == "grab" else max(5, div(p - 40, 12))
    if m["startup"] < startup: e.append(f"{at}: 威力{p}に対して startup {m['startup']} は短すぎます。{startup}以上にしてください")
    if m["recovery"] < recovery: e.append(f"{at}: 威力{p}に対して recovery {m['recovery']} は短すぎます。{recovery}以上にしてください")


def check_strike(v, at, e):
    t = {k: x for k, x in v.items() if k != "look"} if type(v) is dict else v
    if not numbers(t, STRIKE, STRIKE_MORE, at + " strike", e): return
    if "look" in v and (type(v["look"]) is not str or v["look"] not in STRIKE_LOOKS): e.append(f"{at} strike: look は {' / '.join(STRIKE_LOOKS)} のどれかにしてください")
    if t["w"] * t["h"] > STRIKE_AREA: e.append(f"{at} strike: 広さ w×h が {t['w'] * t['h']} です。{STRIKE_AREA}以下にしてください")
    if "foe" in t and t["delay"] < STRIKE_FOE_DELAY: e.append(f"{at} strike: 相手を狙うときは、避けられるよう delay を {STRIKE_FOE_DELAY} 以上にしてください")
    if ("step" in t or "every" in t) and "count" not in t: e.append(f"{at} strike: step と every は、count を書いたときだけ使えます")


def check_parts(m, at, e):
    before = len(e)
    for k in PARTS:
        if k in m and k not in ("projectile", "motion", "wave", "strike"): numbers(m[k], PARTS[k], {}, f"{at} {k}", e)
    for k, (low, high) in SINGLES.items():
        if k in m: number(m[k], low, high, f"{at}: {k}", e)
    for k, table in (("inflict", INFLICT), ("buff", BUFF)):
        if k not in m: continue
        v = m[k]
        if type(v) is not dict or len(v) != 2 or type(v.get("kind")) is not str or v["kind"] not in table or "time" not in v:
            e.append(f'{at}: {k} は {{"kind": "{" / ".join(table)}", "time": tick}} の形にしてください')
        else: number(v["time"], *table[v["kind"]], f"{at}: {k}.time", e)
    if len(e) > before or not is_int(m["startup"]) or not is_int(m["active"]): return
    end = m["startup"] + m["active"]
    for k in ("armor", "reflect", "absorb", "invincible", "counter"):
        if k in m:
            last = m["startup"] if k == "counter" else end
            if m[k]["from"] > m[k]["to"] or m[k]["to"] > last:
                e.append(f"{at}: {k} は from ≦ to ≦ {last} ({'startup' if k == 'counter' else 'startup + active'}) にしてください")
    for k in ("counter", "catch", "rehit", "tip", "wave"):
        if k in m and "boxes" not in m: e.append(f"{at}: {k} には boxes が必要です")
    for a, b in (("projectile", "trap"), ("teleport", "motion"), ("catch", "rehit"), ("catch", "counter"), ("counter", "charge"), ("counter", "armor"), ("buff", "heal"),
                 ("dart", "motion"), ("dart", "teleport"), ("strike", "projectile"), ("strike", "trap"), ("next", "trap"), ("next", "counter")):
        if a in m and b in m: e.append(f"{at}: {a} と {b} は一緒に使えません")
    for k in ("inflict", "drain"):
        if k in m and "damage" not in m: e.append(f"{at}: {k} には、当てる判定 (boxes・projectile・trap・strike) が必要です")
    if "rehit" in m and m["active"] <= m["rehit"]: e.append(f"{at}: 連続で当てるには active を rehit ({m['rehit']}) より長くしてください")
    if "teleport" in m and m["startup"] < 6: e.append(f"{at}: 瞬間移動の startup は6以上にしてください")
    if "dart" in m:
        if m["startup"] < 6: e.append(f"{at}: dart の startup は6以上にしてください")
        far = m["dart"] * m["active"] // 100
        if far > DART_FAR: e.append(f"{at}: dart で {far}px 進みます。{DART_FAR}px以下になるよう dart か active を減らしてください")
    if "carry" in m:
        if "catch" not in m: e.append(f"{at}: carry には catch (持つ時間) が必要です")
        elif abs(m["carry"]["vx"]) * m["catch"] // 100 > CARRY_FAR:
            e.append(f"{at}: 相手を横に {abs(m['carry']['vx']) * m['catch'] // 100}px 運びます。{CARRY_FAR}px以下になるよう carry の vx か catch を減らしてください")
    if "wind" in m and abs(m["wind"]["force"]) < 60: e.append(f"{at}: wind の force は 60以上か -60以下にしてください")
    if "trap" in m and 0 < m["trap"]["blast"] < 40: e.append(f"{at}: trap の blast は 0 (爆発しない) か 40以上にしてください")


def check_boxes(name, boxes, at, e):
    if type(boxes) is not list or not 1 <= len(boxes) <= 4:
        e.append(f"{at}: boxes は1〜4個の配列にしてください")
        return
    area = 0
    for i, r in enumerate(boxes, 1):
        if not is_ints(r, 4):
            e.append(f"{at}: {i}個目の箱は [x, y, 幅, 高さ] の整数4つにしてください")
            return
        x, y, w, h = r
        if not (8 <= w <= 140 and 8 <= h <= 140):
            e.append(f"{at}: {i}個目の箱の大きさが {w}x{h} です。各辺 8〜140 にしてください")
            return
        if x < -160 or x + w > 160 or y < -190 or y + h > 40:
            e.append(f"{at}: {i}個目の箱 {r} がはみ出しています。x は -160〜160、y は -190〜40 に収めてください")
            return
        if name == "grab" and x + w > 70: e.append(f"{at}: {i}個目の箱が前方 {x + w}px まで届きます。つかみは70px以下にしてください")
        area += w * h
    if area > BOX_AREA_MAX: e.append(f"{at}: 箱の面積の合計が {area} です。{BOX_AREA_MAX}以下にしてください")


# ---- 強さ ----

def power(m): return m["damage"] + (m["kb"] + m["growth"] * 10) // 20 if "damage" in m else 0


def full_cost(name, m):
    """派生も含めた点数。段ごとにいちばん高い枝の半分と、枝が増えるごとに15点を足す。"""
    c = cost(name, m)
    for step in (2, 3, 4):
        costs = [cost(name, v) for v in m.get("next", []) if v["step"] == step]
        if costs: c += max(costs) // 2 + 15 * (len(costs) - 1)
    return c


def cost(name, m):
    c = power(m)
    if name.startswith("throw_"): return c
    if "boxes" in m:
        reach = max(max(abs(x), abs(x + w)) for x, y, w, h in m["boxes"])
        high = max(0, max(-y for x, y, w, h in m["boxes"]))
        area = sum(w * h for x, y, w, h in m["boxes"])
        if "wave" in m:
            v = m["wave"]
            reach, area = max(reach, v["reach"]), area + v["reach"] * v["height"] * v["sides"]
        c += max(0, reach - 70) + max(0, high - 90) // 2 + area // 200 + m["active"] * 2
    if "projectile" in m:
        p = m["projectile"]
        c += 80 + p["vx"] * p["life"] // 1000 + p["size"] * 2
        c += p.get("bounce", 0) * 8 + p.get("homing", 0) + p.get("back", 0) * 35 + p.get("pierce", 0) * 25 + p.get("blast", 0) // 3
    if "motion" in m:
        c += abs(m["motion"]["vx"]) * m["active"] // 500 + max(0, -m["motion"]["vy"]) // (20 if "helpless" in m else 10)
    return max(MOVE_COST_MIN, c + part_cost(m) - m["startup"] * 8 - m["recovery"] * 3)


def part_cost(m):
    c, ticks = 0, lambda k: m[k]["to"] - m[k]["from"] + 1
    if "trap" in m:
        t = m["trap"]
        c += 60 + t["size"] + t["life"] // 15 + t["blast"] // 2 + t["remote"] * 25 - t["arm"] // 2
    if "charge" in m: c += power(m) * m["charge"]["power"] // 300 + m["charge"]["store"] * 30
    if "armor" in m: c += ticks("armor") * 2 + m["armor"]["max"] // 5
    if "counter" in m: c += 40 + ticks("counter") * 4 + m["counter"]["scale"] // 2
    if "reflect" in m: c += 40 + ticks("reflect") * 2
    if "absorb" in m: c += 40 + ticks("absorb") * 2 + m["absorb"]["heal"] // 2
    if "invincible" in m: c += ticks("invincible") * 5
    if "wind" in m: c += abs(m["wind"]["force"]) * m["active"] // 25 + m["wind"]["reach"] // 5
    if "tip" in m: c += power(m) * (m["tip"]["scale"] - 100) // 250
    if "rehit" in m: c += (m["active"] - 1) // m["rehit"] * (10 + m["damage"] // 5)
    if "catch" in m: c += 60
    if "carry" in m: c += 20 + abs(m["carry"]["vx"]) * m["catch"] // 500 + max(0, -m["carry"]["vy"]) // 40 + m["carry"]["land"] * 10
    if "dart" in m: c += m["dart"] * m["active"] // 200 + (0 if "helpless" in m else 60)
    if "strike" in m:
        t = m["strike"]; area = t["w"] * t["h"]
        c += 70 + t["x"] // 5 + t.get("foe", 0) * 40 + area // 300 + (t.get("count", 1) - 1) * (30 + area // 600) - t["delay"] // 2
    if "teleport" in m: c += m["teleport"] // 2 + (0 if "helpless" in m else 80)
    if "tether" in m: c += m["tether"] // 4
    if "drain" in m and "damage" in m: c += m["drain"] * m["damage"] // 100 + 20
    if "recoil" in m: c -= m["recoil"] // 3
    if "heal" in m: c += m["heal"] * 2 + 60
    if "inflict" in m:
        t = m["inflict"]["time"]
        c += {"slow": t // 4, "poison": t // 5, "bury": t}.get(m["inflict"]["kind"], t * 5 // 4)
    if "buff" in m: c += m["buff"]["time"] // 3 + 40
    return c


# ---- 絵 ----

def samples(size, origin, scale):
    """[最初の格子番号, 各格子の中心にあたる画像px]"""
    cells = np.arange(-origin * scale // (100 * CELL) - 1, (size - origin) * scale // (100 * CELL) + 2)
    p = origin + (cells * CELL + CELL // 2) * 100 // scale
    inside = (p >= 0) & (p < size)
    return (int(cells[inside][0]) if inside.any() else 0), p[inside]


class Trace:
    """絵を画面px換算の格子に写したもの。端の座標は画面px。"""
    def __init__(self, alpha, origin, scale):
        self.x0, xs = samples(alpha.shape[1], origin[0], scale)
        self.y0, ys = samples(alpha.shape[0], origin[1], scale)
        self.grid = alpha[np.ix_(ys, xs)] >= ALPHA
        self.area = int(self.grid.sum())
        self.left = self.right = self.top = self.bottom = 0
        rows = np.flatnonzero(self.grid.sum(1) >= 2)
        if not len(rows):
            self.area = 0
            return
        columns = np.flatnonzero(self.grid.any(0))
        self.left, self.right = (self.x0 + int(columns[0])) * CELL, (self.x0 + int(columns[-1]) + 1) * CELL
        self.top, self.bottom = (self.y0 + int(rows[0])) * CELL, (self.y0 + int(rows[-1]) + 1) * CELL

    def hurt(self):
        out = []
        if not self.area: return out
        x_from, x_to = self.left // CELL - self.x0, self.right // CELL - self.x0
        top = self.top // CELL - self.y0
        height = self.bottom // CELL - self.y0 - top
        for band in range(3):
            y_from, y_to = top + height * band // 3, top + height * (band + 1) // 3
            columns = self.grid[y_from:y_to, x_from:x_to].sum(0)
            total = int(columns.sum())
            if not total: continue
            trim = total * 8 // 100
            l = int(np.argmax(np.cumsum(columns) > trim))
            r = len(columns) - 1 - int(np.argmax(np.cumsum(columns[::-1]) > trim))
            if r >= l: out.append([(self.x0 + x_from + l) * CELL, (self.y0 + y_from) * CELL, (r - l + 1) * CELL, (y_to - y_from) * CELL])
        return out

    def cover(self, box):
        """箱の格子数と、絵に直接重なる数、絵の近くにある数"""
        if not hasattr(self, "sums"): self.sums = np.pad(self.grid.astype(int).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
        h, w = self.grid.shape
        x = np.arange(box[0] // CELL, (box[0] + box[2] - 1) // CELL + 1) - self.x0
        y = np.arange(box[1] // CELL, (box[1] + box[3] - 1) // CELL + 1) - self.y0
        reach = NEAR // CELL
        x1, x2 = np.clip(x - reach, 0, w), np.clip(x + reach + 1, 0, w)
        y1, y2 = np.clip(y - reach, 0, h), np.clip(y + reach + 1, 0, h)
        near = self.sums[np.ix_(y2, x2)] - self.sums[np.ix_(y1, x2)] - self.sums[np.ix_(y2, x1)] + self.sums[np.ix_(y1, x1)] > 0
        xs, ys = x[(x >= 0) & (x < w)], y[(y >= 0) & (y < h)]
        return near.size, int(self.grid[np.ix_(ys, xs)].sum()), int(near.sum())


def portrait_image(image, scale):
    """選択絵は対戦中の縮尺を維持したまま、共通の画像制限内で大きく格納する。"""
    image = image.convert("RGBA")
    bounds = image.getchannel("A").getbbox()
    if not bounds:
        raise ValueError("選択絵が透明です")
    image = image.crop(bounds)
    side = min(MAX_IMAGE_SIZE, (MAX_ART - 4) * 100 // scale)
    image = image.convert("RGBa")
    image.thumbnail((side - 8, side - 8), Image.Resampling.LANCZOS)
    result = Image.new("RGBA", (image.width + 8, image.height + 8))
    result.paste(image.convert("RGBA"), (4, 4))
    return result


def check_art(name, alpha, a, idle_area, scale, e):
    at, shown = "画像 " + name, max(alpha.shape) * scale // 100
    if shown > MAX_SHOWN: e.append(f"{at}: 画面上で {shown}px になります。{MAX_SHOWN}px以下になるよう画像か scale を小さくしてください")
    if not a.area:
        e.append(f"{at}: 不透明な部分がありません")
        return
    w, h = a.right - a.left, a.bottom - a.top
    if w > MAX_ART or h > MAX_ART: e.append(f"{at}: 絵の大きさが {w}x{h}px です。縦横とも{MAX_ART}px以下にしてください")
    if a.area * 100 < idle_area * 40: e.append(f"{at}: 絵の面積が idle の{a.area * 100 // max(1, idle_area)}%しかありません。40%以上にしてください")
    if a.left > 20 or a.right < -20: e.append(f"{at}: 絵が足元の中心から左右に離れすぎています(x={a.left}〜{a.right})。origin を直してください")
    if abs(a.bottom) > 60: e.append(f"{at}: 絵の下端が y={a.bottom} です。-60〜60 になるよう origin を直してください")


def evaluate(d, alphas, packed=False):
    """alphas は 名前 -> 画像の不透明度 (縦x横)。形が正しくなければ errors だけが埋まる。"""
    e = check_shape(d, packed)
    out = {"errors": e, "hurt": {}, "costs": {}, "body_cost": 0, "total": 0}
    if e: return out
    e += [f"画像 {n} がありません" for n in d["images"] if n not in alphas]
    e += [f"画像 {n} が images に書かれていません" for n in alphas if n not in d["images"]]
    if e: return out
    extra = skin_images(d, alphas, e)
    if "cover" in d.get("showcase",{}):
        if alphas["gallery_cover"].shape != (288,512): e.append("gallery_cover は512×288pxにしてください")
        extra.add("gallery_cover")
    if e: return out
    out["hurt"].update({n: [] for n in extra})
    art = {n: Trace(alphas[n], v["origin"], d["scale"]) for n, v in d["images"].items() if n not in extra}
    idle = art[d["poses"]["idle"]]
    token = d.get("token", {})
    free = {*(f.get("art") for f in finals(d)), *(d["poses"].get(p) for p in POSES_FREE), *(v for _, v, _ in effects(d)), *((set(cue_images(d, False)) | {token.get("icon")}) - bodies(d))}  # 体の絵ではないもの
    for name, a in art.items():
        if name in free:
            if not a.area: e.append(f"画像 {name}: 不透明な部分がありません")
        else: check_art(name, alphas[name], a, idle.area, d["scale"], e)
        out["hurt"][name] = a.hurt()
    for at, name, square in effects(d):
        a = art[name]
        if not a.area: continue
        wide, tall = (a.right - a.left) // CELL, (a.bottom - a.top) // CELL
        filled = a.area * 100 // (max(wide, tall) ** 2 if square else wide * tall)
        if filled < EFFECT_PERCENT:
            e.append(f"{at}: 画像 {name} は判定の {filled}% しか埋まりません。細長さやすき間を減らし、{EFFECT_PERCENT}%以上にしてください")
    height = idle.bottom - idle.top
    if not IDLE_HEIGHT[0] <= height <= IDLE_HEIGHT[1]:
        e.append(f"idle の絵の高さが画面上で {height}px です。{IDLE_HEIGHT[0]}〜{IDLE_HEIGHT[1]}px にしてください(scale で調整できます)")
    if abs(idle.bottom) > 8: e.append(f"idle の絵の下端が足元から {idle.bottom}px ずれています。8px以内になるよう origin を直してください")
    if "hurt" in d and d["hurt"] != out["hurt"]: e.append("hurt が画像から計算した値と一致しません。まとめツールで作り直してください")
    for name, m in all_moves(d):
        for at, v in [(name, m)] * ("boxes" in m) + [(f"{name} next の{i}個目", c) for i, c in enumerate(m.get("next", []), 1)]:
            total = direct = 0
            for i, box in enumerate(v["boxes"], 1):
                cells, on, near = art[v["images"]["active"]].cover(box)
                total, direct = total + cells, direct + on
                if near * 100 < cells * NEAR_PERCENT:
                    e.append(f"技 {at}: {i}個目の箱 {box} は、絵から{NEAR}px以内の部分が {near * 100 // cells}% しかありません。{NEAR_PERCENT}%以上になるよう、箱を絵に近づけるか縮めてください")
            if direct * 100 < total * DIRECT_PERCENT:
                e.append(f"技 {at}: 箱が絵と {direct * 100 // total}% しか重なっていません。{DIRECT_PERCENT}%以上になるよう、武器や拳の位置から始めてください")
    forms = current_forms(d)
    normal = 0
    for name in MOVES:
        base = full_cost(name, d["moves"][name])
        normal += base
        peak = base * 100
        for f in forms:
            alt = f.get("moves", {}).get(name)
            peak = max(peak, (full_cost(name, alt) if alt else base) * max(100, f.get("power", 100)))
        c = out["costs"][name] = (peak + 99) // 100
        if c > MOVE_COST_MAX: e.append(f"技 {name}: 強さが {c}点です。1技の上限は{MOVE_COST_MAX}点なので、威力・範囲を下げるか隙を増やしてください")
    b, moves = d["body"], sum(out["costs"].values())
    body = b["weight"] * 2 + b["dash"] // 2 + b["walk"] // 3 + b["air"] // 2 + b["jump"] // 10 + (b["air_jumps"] - 1) * 150 * b.get("air_power", 100) ** 2 // 10000 + max(0, IDLE_HEIGHT[1] - height) * 5
    body += b.get("hover", 0) + 50 * b.get("wall_jump", 0)
    if forms: out["normal_cost"] = normal + body
    speed = max([100] + [f.get("speed", 100) for f in forms])
    jump = max([100] + [f.get("jump", 100) for f in forms])
    body += ((b["dash"] // 2 + b["walk"] // 3 + b["air"] // 2) * (speed - 100) + 99) // 100
    body += (b["jump"] // 10 * (jump - 100) + 99) // 100
    total = out["total"] = body + moves
    out["body_cost"] = body
    if total > BUDGET: e.append(f"強さの合計が {total}点です(体 {body}点 + 技 {moves}点)。上限は{BUDGET}点なので、{total - BUDGET}点減らしてください")
    return out


# ---- ファイル ----

PNG_HEAD = b"\x89PNG\r\n\x1a\n"


def strip_png(png):
    """表示に不要な付加情報を落とす。"""
    out, at = png[:8], 8
    while at + 12 <= len(png):
        size = struct.unpack(">I", png[at:at + 4])[0]
        if png[at + 4:at + 8] in (b"IHDR", b"IDAT", b"IEND"): out += png[at:at + 12 + size]
        at += 12 + size
    return out


def png_error(png):
    if len(png) < 45 or png[:8] != PNG_HEAD or png[12:16] != b"IHDR": return "PNGではありません"
    w, h, depth, color = struct.unpack(">IIBB", png[16:26])
    if not (1 <= w <= MAX_IMAGE_SIZE and 1 <= h <= MAX_IMAGE_SIZE): return f"大きさが {w}x{h} です。各辺{MAX_IMAGE_SIZE}px以下にしてください"
    if (depth, color) != (8, 6): return "RGBA 8bit のPNG(透明な背景)にしてください"
    return ""


def valid_skins(d, used):
    if type(d["skins"]) is not list or not 1 <= len(d["skins"]) <= 7: return False
    extra = {}
    for skin in d["skins"]:
        if type(skin) is not dict or skin.keys() - {"replace", "masks", "colors"}: return False
        colors = skin.get("colors", [])
        if type(colors) is not list or len(colors) > 3 or ("masks" in skin) != bool(colors): return False
        if any(type(c) is not str or not re.fullmatch(r"#[0-9a-fA-F]{6}", c) for c in colors): return False
        if not ("masks" in skin or "replace" in skin): return False
        for key in ("replace", "masks"):
            if key not in skin: continue
            if type(skin[key]) is not dict or not skin[key]: return False
            for src, dst in skin[key].items():
                if src not in used or type(dst) is not str or dst not in d["images"] or dst in used: return False
                if d["images"][src] != d["images"][dst] or extra.setdefault(dst, src) != src: return False
    used.update(extra)
    return True


def skin_images(d, alphas, e):
    extra, checked = set(), set()
    for skin in d.get("skins", []):
        for key in ("replace", "masks"):
            for src, dst in skin.get(key, {}).items():
                extra.add(dst)
                if alphas[src].shape != alphas[dst].shape:
                    e.append(f"画像 {dst} は {src} と同じサイズにしてください")
                elif key == "replace" and dst not in checked:
                    checked.add(dst)
                    a, b = alphas[src] >= ALPHA, alphas[dst] >= ALPHA
                    total = np.count_nonzero(a | b)
                    if not total or np.count_nonzero(a & b) * 5 < total * 4:
                        e.append(f"画像 {dst} は {src} と輪郭を80%以上重ねてください")
    return extra


def alpha_of(png):
    im = Image.open(io.BytesIO(png))
    im.load()
    return np.array(im)[..., 3]


class Bad(Exception):
    """不合格の理由の一覧"""


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f: d = json.load(f)
    except FileNotFoundError: raise Bad([f"{path} がありません"])
    except ValueError as x: raise Bad([f"character.json: {x}"])
    if type(d) is not dict: raise Bad(["character.json は {} で始めてください"])
    return to_ints(d)


def read_wav(path):
    """モノラル16bit・決まった周波数に変換する。大きすぎる音は下げる。"""
    try:
        with wave.open(path) as w: rate, channels, width, raw = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.readframes(w.getnframes())
    except (wave.Error, EOFError): return b""
    if width == 1: a = (np.frombuffer(raw, "u1").astype(float) - 128) * 256
    elif width == 2: a = np.frombuffer(raw, "<i2").astype(float)
    elif width == 3:
        b = np.frombuffer(raw, "u1").reshape(-1, 3)
        a = (b[:, 1].astype(int) | b[:, 2].astype("i1").astype(int) << 8).astype(float)
    else: a = np.frombuffer(raw, "<i4") / 65536
    a = a.reshape(-1, channels).mean(1)
    if not len(a): return b""
    step = rate / SOUND_RATE
    start = (np.arange(int(len(a) / step)) * step).astype(int)
    stop = np.minimum(np.maximum(start + 1, ((np.arange(len(start)) + 1) * step).astype(int)), len(a))
    sums = np.concatenate([[0], np.cumsum(a)])
    a = (sums[stop] - sums[start]) / (stop - start)  # 間を平均して折り返し雑音を抑える
    return (a * min(1, 26000 / max(1, np.abs(a).max(initial=0)))).astype("<i2").tobytes()


def load_folder(folder, *, selection_draft=False):
    d = read_json(folder + "/character.json")
    d.pop("hurt", None)
    e, pngs, sounds = check_shape(d, selection_draft=selection_draft), {}, {}
    for name in d["images"] if type(d.get("images")) is dict else ():
        if not is_id(name, 32): continue
        path = f"{folder}/images/{name}.png"
        if not os.path.exists(path):
            e.append(f"画像 images/{name}.png がありません")
            continue
        with open(path, "rb") as f: png = strip_png(f.read())
        problem = png_error(png)
        if not problem:
            try: alpha_of(png)
            except Exception: problem = "画像データが壊れています"
        if problem: e.append(f"画像 {name}: {problem}")
        else: pngs[name] = png
    for name in d["sounds"].values() if type(d.get("sounds")) is dict else ():
        if not is_id(name, 32) or name in sounds: continue
        path = f"{folder}/sounds/{name}.wav"
        if not os.path.exists(path):
            e.append(f"音 sounds/{name}.wav がありません")
            continue
        sounds[name] = read_wav(path)
        if sound_error(sounds[name]): e.append(f"音 {name}: {sound_error(sounds[name])}")
    if e: raise Bad(e)
    return d, pngs, sounds


def build(d, pngs, sounds, packed=False):
    """検査して、(ファイルの中身, evaluate の結果) を返す。不合格なら Bad。"""
    result = evaluate(d, {n: alpha_of(p) for n, p in pngs.items()}, packed)
    e = list(result["errors"])
    pixels = sum(struct.unpack(">I", p[16:20])[0] * struct.unpack(">I", p[20:24])[0] for p in pngs.values())
    if pixels > MAX_PIXELS: e.append(f"画像の合計が {pixels // 10000}万画素あります。{MAX_PIXELS // 10000}万画素以下にしてください")
    if sum(map(len, sounds.values())) > MAX_SOUND_TOTAL: e.append("音の合計が %.1f秒あります。20秒以下にしてください" % (sum(map(len, sounds.values())) / 2 / SOUND_RATE))
    if not check_shape(d, packed): e += missing_titles(d)
    text = json.dumps({**d, "hurt": result["hurt"]}, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    if len(text) > MAX_JSON: e.append("character.json が大きすぎます")
    out = b"KYARA" + struct.pack("<BI", FORMAT, len(text)) + text
    for files in [pngs] + ([sounds] if "sounds" in d else []):
        out += struct.pack("<H", len(files))
        for name in sorted(files): out += bytes([len(name)]) + name.encode() + struct.pack("<I", len(files[name])) + files[name]
    if len(out) > MAX_BYTES: e.append("ファイルが %.1fMB あります。16MB以下にしてください" % (len(out) / 1048576))
    if e: raise Bad(e)
    return out, result


def unpack(data):
    """(character.json, 名前->PNG, 名前->PCM)"""
    try:
        if data[:5] != b"KYARA": raise Bad(["キャラファイルではありません"])
        if data[5] != FORMAT: raise Bad(["対応していない版のキャラファイルです"])
        at = 10 + struct.unpack("<I", data[6:10])[0]
        d, parts = to_ints(json.loads(data[10:at])), []
        for _ in range(2 if "sounds" in d else 1):
            files = {}
            count, at = struct.unpack("<H", data[at:at + 2])[0], at + 2
            for _ in range(count):
                name = data[at + 1:at + 1 + data[at]].decode("ascii")
                at += 1 + data[at]
                size = struct.unpack("<I", data[at:at + 4])[0]
                files[name], at = data[at + 4:at + 4 + size], at + 4 + size
            parts.append(files)
        if at != len(data) or not all(is_id(n, 32) for files in parts for n in files): raise ValueError
    except (ValueError, IndexError, struct.error, UnicodeDecodeError): raise Bad(["ファイルが壊れています"])
    return d, parts[0], parts[1] if len(parts) > 1 else {}


def verify(d, pngs, sounds):
    e = [f"画像 {n}: {png_error(p)}" for n, p in pngs.items() if png_error(p)]
    if e: raise Bad(e)
    return build(d, pngs, sounds, packed=True)


def battle_stats(d):
    """対戦用の値だけを複製して補正する。game/sim/balance.gd と同じ順序。"""
    out = {"body": d["body"].copy(), "moves": copy.deepcopy(d["moves"])}
    b = out["body"]
    burden = max(0, b["weight"] - 90) * max(0, b["dash"] - 600)
    if burden:
        b["weight"] = max(90, b["weight"] - burden // 200)
        b["dash"] -= burden // 100
    if "forms" in d: out["forms"] = copy.deepcopy(d["forms"])
    for _, base in all_moves(out):
        for m in [base, *base.get("next", [])]:
            strike = m.get("strike", {})
            if "foe" in strike and strike["w"] > 96:
                strike.update(w=96, delay=max(strike["delay"], 36))
                m.update(damage=min(m["damage"], 110), kb=min(m["kb"], 490),
                         growth=min(m["growth"], 110), recovery=max(m["recovery"], 48 - m["active"]))
            p = m.get("projectile", {})
            if "homing" in p:
                p["homing"] = min(p["homing"], max(18, 60 - max(0, p["vx"] - 800) // 20))
                if "blast" in p:
                    p.update(vx=min(p["vx"], 950), size=min(p["size"], 28), homing=min(p["homing"], 30), blast=min(p["blast"], 80))
                    m.update(damage=min(m["damage"], 70), kb=min(m["kb"], 310), growth=min(m["growth"], 55))
            if "invincible" in m and max(abs(m.get("motion", {}).get("vx", 0)), m.get("dart", 0)) >= 1000:
                v = m["invincible"]
                v["to"] = min(v["to"], v["from"] + 6)
            if "armor" in m and m.get("damage", 0) > 120:
                a = m["armor"]
                penalty = m["damage"] * 2 // 3 + max(0, m["kb"] - 600) // 4
                a["max"] = min(a["max"], max(30, 200 - penalty))
            if "kb" in m:
                limit = min(580, 310 + 18 * m["startup"])
                if "armor" in m or "invincible" in m:
                    limit -= 60
                limit = max(500, limit)
                if m["kb"] > limit:
                    m["kb"] = limit + (m["kb"] - limit) // 5
    return out


def battle_changes(d):
    def changes(old, new, path):
        if old == new:
            return
        if isinstance(new, dict):
            for k, v in new.items():
                yield from changes(old[k], v, f"{path}.{k}" if path else k)
        elif isinstance(new, list):
            for i, v in enumerate(new):
                yield from changes(old[i], v, f"{path}[{i}]")
        else:
            yield f"{path} {old} → {new}"
    for key, value in battle_stats(d).items():
        yield from changes(d[key], value, key)


def move_review(moves):
    """制作時の助言。ファイルの合否や対戦の点数には影響しない。"""
    if "wave" in moves["smash_down"] and "wave" in moves["air_down"]:
        yield "下スマと空中下の着地が両方とも衝撃波です。片方を直接攻撃にした場合と使い分けを比べてください。"
    side = moves["special_side"].get("motion", {})
    up = moves["special_up"].get("motion", {})
    if ("projectile" in moves["special"] and abs(side.get("vx", 0)) >= 600
            and abs(side.get("vy", 0)) < 600 and up.get("vy", 0) < 0):
        yield "通常弾・横突進・上昇の組み合わせです。このキャラ固有の間合いの作り方や追撃を確認してください。"


def play_review(d):
    """設計から分かる確認点だけを返す。実戦結果や合否には使わない。"""
    for key, m in all_moves(d):
        if "carry" in m and m["carry"]["vx"]:
            distance = abs(m["carry"]["vx"]) * m["catch"] / 100
            yield f'{key} は投げまでに約{distance:g}px移動します。崖際の着地と投げた後の滑りを確認してください。'
        if key.endswith("special_up") and not (m.get("motion", {}).get("vy", 0) < 0
                                               or "teleport" in m or "dart" in m or "tether" in m):
            yield f'{key} で上昇・崖つかまりができるか、空中ジャンプを使い切った場合を確認してください。'


def report(d, pngs, sounds, data, result):
    print(f"{d['name']} ({d['id']})  {len(data) / 1048576:.2f}MB  画像{len(pngs)}枚")
    print(f"版 v{d.get('version', 1)}  作者 {d['author'] or '(なし)'}  配布 {('しない', 'OK', 'OK(改造も)')[d.get('share', 0)]}  uid {d.get('uid', '(まとめるときに付く)')}")
    if d.get("license"): print("ライセンス・利用条件", d["license"])
    if "showcase" in d: print("紹介ページの下書き:", json.dumps(d["showcase"], ensure_ascii=False))
    if "base" in d: print(f"改造元 {d['base']['name']} (作者 {d['base']['author']})")
    for event, name in d.get("sounds", {}).items(): print(f"音 {event}: {name} ({len(sounds[name]) / 2 / SOUND_RATE:.1f}秒)")
    print("必殺技 " + " / ".join(d["moves"][m]["title"] for m in MOVES if m.startswith("special")))
    if "normal_cost" in result:
        print(f"通常 {result['normal_cost']}点 + 形態強化 {result['total'] - result['normal_cost']}点")
    print(f"強さ {result['total']} / {BUDGET}点  (体 {result['body_cost']}点)")
    if not result["errors"]:
        for f in finals(d):
            if has_beam(f):
                speed = f.get("speed", 0)
                power = f.get("power", 100)
                cap = beam_power_limit(f)
                mode = f"旋回速度 {speed}%" if speed else "水平固定"
                print(f"光線 {f['title']} ({mode}) 設定威力 {power} → 対戦時の最大威力 {min(power,cap)} / 上限 {cap}")
            elif f["kind"] == "free":
                print(f"切りふだ power {f.get('power', 100)} + 攻撃の広さ {free_size(f)} / {200 + f.get('delay', 0)}")
    print("  " + "  ".join(f"{m} {c}" for m, c in result["costs"].items()))
    for change in battle_changes(d): print("対戦時の補正 (v31)", change)
    for note in move_review(d["moves"]): print("技の見直し（任意）", note)
    for note in play_review(d): print("実戦前の確認", note)
    print("合格")


def cmd_check(args):
    if os.path.isdir(args.target): d, pngs, sounds = load_folder(args.target)
    elif os.path.exists(args.target):
        with open(args.target, "rb") as f: d, pngs, sounds = unpack(f.read())
    else: raise Bad([f"{args.target} がありません"])
    report(current_data(d), pngs, sounds, *verify(d, pngs, sounds))


def cmd_showcase(args):
    """自作キャラの公開用下書きを組み込む。指定のない既存項目は保持する。"""
    from PIL import ImageOps
    path = os.path.join(args.target, "character.json")
    d, pngs, sounds = load_folder(args.target)
    page = d.setdefault("showcase", {})
    if not args.page and not args.cover:
        raise Bad(["--page または --cover が必要です"])
    if args.page:
        fields = read_json(args.page)
        if "cover" in fields:
            raise Bad(["画像は --cover で指定してください"])
        for key, value in fields.items():
            if value is None: page.pop(key, None)
            else: page[key] = value
    target = os.path.join(args.target, "images", "gallery_cover.png")
    if args.cover:
        if "cover" not in page and ("gallery_cover" in d["images"] or os.path.exists(target)):
            raise Bad(["gallery_cover はすでに使われています。別の名前に移してください"])
        try:
            with Image.open(args.cover) as src:
                image = ImageOps.fit(ImageOps.exif_transpose(src).convert("RGBA"), (512, 288), Image.Resampling.LANCZOS)
        except (ValueError, OSError) as ex:
            raise Bad([f"画像を読み込めません: {ex}"])
        if image.getchannel("A").getextrema() != (255,255):
            raise Bad(["宣伝画像は背景込みの不透明な一枚絵にしてください"])
        image.info.clear()
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        pngs["gallery_cover"] = strip_png(buf.getvalue())
        d["images"]["gallery_cover"] = {"origin":[0,0]}
        page["cover"] = "gallery_cover"
    build(d, pngs, sounds)
    if args.cover:
        with open(target, "wb") as f: f.write(pngs["gallery_cover"])
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("紹介ページの下書き:", json.dumps(page, ensure_ascii=False))


def cmd_pack(args):
    out = args.out or args.target + ".kyara"
    path = args.target + "/character.json"
    d, pngs, sounds = load_folder(args.target)
    data, _ = build(d, pngs, sounds)
    with open(path, encoding="utf-8") as f: text = before = f.read()
    insert = lambda text, line: text.replace("{", "{\n  " + line + ",", 1)
    if "uid" in d:
        # コピーして作ったキャラが、もとのキャラと同じものとして扱われるのを防ぐ
        home = os.path.dirname(os.path.abspath(args.target))
        for other in sorted(os.listdir(home)):
            file = f"{home}/{other}/character.json"
            if os.path.exists(file) and not os.path.samefile(file, path):
                try: o = read_json(file)
                except Bad: continue
                if o.get("uid") == d["uid"] and o.get("id") != d["id"]: raise Bad([f"uid が {other} と同じです。コピーして作ったキャラなら、uid と version の行を消してください"])
    else: text = insert(text, f'"uid": "{uuid.uuid4()}"')
    if "version" not in d: text = insert(text, '"version": 1')
    elif "uid" in d and os.path.exists(out):
        with open(out, "rb") as f: old_data = f.read()
        try: old = unpack(old_data)[0]
        except Bad: old = {}
        if old.get("uid") == d["uid"] and old.get("version") == d["version"] and old_data != data:
            text = re.sub(r'"version"\s*:\s*\d+', f'"version": {d["version"] + 1}', text, count=1)
            print(f"中身が変わったので v{d['version'] + 1} にしました")
    if text != before:
        json.loads(text)
        with open(path, "w", encoding="utf-8") as f: f.write(text)
        d, pngs, sounds = load_folder(args.target)
    data, result = build(d, pngs, sounds)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "wb") as f: f.write(data)
    report(d, pngs, sounds, data, result)
    print("書き出し:", os.path.abspath(out))


def cmd_remix(args):
    _extract(args, True)


def cmd_restore(args):
    # Only restore an editable copy produced by the game's export_content.
    if not args.target.endswith("fighter.kyara") or not os.path.basename(os.path.dirname(args.target)).startswith("kyarabu-edit-"):
        raise Bad(["自作キャラは export_content が返したファイルから復元してください"])
    from pathlib import Path
    appdata = Path.home() / "Library/Application Support" if sys.platform == "darwin" else Path(os.environ.get("APPDATA", ""))
    player = appdata / "Godot/app_userdata/KYARABU"
    if os.environ.get("KYARABU_BRIDGE_DIR"):
        player = Path(os.environ["KYARABU_BRIDGE_DIR"]).parent
    digest = hashlib.sha256(Path(args.target).read_bytes()).hexdigest()
    taken = player / "taken.json"
    if not (player / "kyara" / (digest + ".kyara")).is_file() or (taken.exists() and digest in json.loads(taken.read_text(encoding="utf-8"))):
        raise Bad(["所持している自作キャラだけを復元できます。ほかの人のキャラには remix を使ってください"])
    _extract(args, False)


def _extract(args, remix):
    if not args.out: raise Bad(["-o で新しいフォルダを指定してください"])
    if not os.path.exists(args.target): raise Bad([f"{args.target} がありません"])
    with open(args.target, "rb") as f: d, pngs, sounds = unpack(f.read())
    verify(d, pngs, sounds)
    d = current_data(d)
    name = os.path.basename(os.path.abspath(args.out))
    if remix and d.get("share") != 2: raise Bad([f"{d['name']} の作者は改造を許可していません (share が 2 ではない)"])
    if "uid" not in d: raise Bad(["uid のない古いファイルです。作者にまとめ直してもらってください"])
    if os.path.exists(args.out): raise Bad([f"{args.out} はすでにあります。別の名前にしてください"])
    if not is_id(name, 24): raise Bad(["フォルダ名がそのまま id になります。英小文字・数字・_ の1〜24字にしてください"])
    if remix and "cover" in d.pop("showcase",{}):
        d["images"].pop("gallery_cover")
        pngs.pop("gallery_cover")
    os.makedirs(args.out + "/images")
    for n, png in pngs.items():
        with open(f"{args.out}/images/{n}.png", "wb") as f: f.write(png)
    if sounds: os.makedirs(args.out + "/sounds")
    for n, pcm in sounds.items():
        with wave.open(f"{args.out}/sounds/{n}.wav", "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SOUND_RATE); w.writeframes(pcm)
    if not remix:
        d.pop("hurt", None)
        with open(args.out + "/character.json", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
        print("編集用に復元しました:", args.out)
        return
    base = {k: d[k] for k in ("uid", "name", "author")}
    for k in ("uid", "version", "share", "hurt"): d.pop(k, None)
    d.update(base=base, id=name, author="")
    with open(args.out + "/character.json", "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=2)
    print(f"{base['name']} をもとに {args.out} を作りました。character.json の name と author を自分のものに変えてください")


def skin_preview(pngs, name, skin):
    im = Image.open(io.BytesIO(pngs[skin.get("replace", {}).get(name, name)])).convert("RGBA")
    if name not in skin.get("masks", {}): return im
    mask = np.array(Image.open(io.BytesIO(pngs[skin["masks"][name]])), dtype=float) / 255
    pixels = np.array(im)
    rgb = pixels[..., :3]
    channel = mask[..., :3].argmax(axis=2)
    strength = mask[..., :3].max(axis=2) * mask[..., 3] * (pixels[..., 3] > 0)
    for j, code in enumerate(skin["colors"]):
        w = (strength * (channel == j))[..., None]
        color = np.array(list(bytes.fromhex(code[1:]))) / 255
        target = rgb.max(axis=2, keepdims=True) * color
        rgb[:] = np.floor(rgb * (1 - w) + target * w + 0.5)
    return Image.fromarray(pixels)


def cmd_preview(args):
    """1段目はポーズ、以降は技。赤=攻撃判定、橙=衝撃波が届く範囲、青=やられ判定、白=足元と地面。不合格でも描く。"""
    # 手順4bでは、切り出した切りふだ・形態用の絵がまだ技に割り当てられていない。
    d, pngs, sounds = load_folder(args.target, selection_draft=getattr(args, "selection", False) and not args.skin)
    if args.skin:
        if args.skin > len(d.get("skins", [])): raise Bad(["指定したスキンがありません"])
        build(d, pngs, sounds)
    skin = d["skins"][args.skin - 1] if args.skin else {}
    if getattr(args, "selection", False):
        poses = d["poses"]
        items = [("portrait", poses.get("portrait", poses["idle"])),
                 ("idle", poses["idle"]), ("attack", d["moves"]["jab"]["images"]["active"])]
        board = Image.new("RGB", (960, 290), "#172448")
        draw = ImageDraw.Draw(board)
        for i, (label, name) in enumerate(items):
            im = skin_preview(pngs, name, skin)
            bounds = im.getchannel("A").getbbox()
            if not bounds:
                raise Bad([f"{name} は透明です"])
            im = im.crop(bounds)
            zoom = min(300 / im.width, 232 / im.height)
            im = im.resize((max(1, round(im.width * zoom)), max(1, round(im.height * zoom))), Image.LANCZOS)
            x = i * 320 + 160
            board.paste(im, (x - im.width // 2, 248 - im.height), im)
            draw.text((x, 267), label, fill="white", anchor="mm")
        out = args.out or args.target + "-selection.png"
        board.save(out)
        print("書き出し:", os.path.abspath(out))
        return
    hurt = evaluate(d, {n: alpha_of(p) for n, p in pngs.items()})["hurt"]
    W, H, COLUMNS = 330, 300, 6
    def waves(m):
        w = m.get("wave")
        return [[0, -w["height"], w["reach"], w["height"]], [-w["reach"], -w["height"], w["reach"], w["height"]]][:w["sides"]] if w else []
    tiles = [(p, n, [], []) for p, n in d["poses"].items()]
    tiles += [None] * (-len(tiles) % COLUMNS)
    tiles += [(m, v["images"]["active"], v.get("boxes", []), waves(v)) for m, v in all_moves(d)]
    tiles += [(f"{m} {c['step']} {c['way']}", c["images"]["active"], c["boxes"], waves(c)) for m, v in all_moves(d) for c in v.get("next", [])]
    if "final" in d: tiles.append(("final", d["final"]["image"], [], []))
    sheet = Image.new("RGBA", (W * COLUMNS, H * -(-len(tiles) // COLUMNS)), "#2a2e52")
    for i, tile in enumerate(tiles):
        if not tile: continue
        title, name, boxes, wave = tile
        cell, fx, fy, s = Image.new("RGBA", (W, H), "#2a2e52"), W // 2, 220, d["scale"] / 100
        im = skin_preview(pngs, name, skin)
        im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
        if title == "portrait":
            im = skin_preview(pngs, name, skin)
            im.thumbnail((W - 16, H - 36), Image.LANCZOS)
            cell.paste(im, ((W - im.width) // 2, H - 8 - im.height), im)
            ImageDraw.Draw(cell).text((8, 6), title, "white")
            sheet.paste(cell, (i % COLUMNS * W, i // COLUMNS * H))
            continue
        draw = ImageDraw.Draw(cell)
        draw.line((0, fy, W, fy), "white")
        ox, oy = d["images"][name]["origin"]
        cell.paste(im, (round(fx - ox * s), round(fy - oy * s)), im)
        for rects, color in ((hurt.get(name, []), "#4db8ff"), (wave, "#ffa53b"), (boxes, "#ff3b4e")):
            for x, y, w, h in rects: draw.rectangle((fx + x, fy + y, fx + x + w - 1, fy + y + h - 1), outline=color, width=2)
        draw.rectangle((fx - 2, fy - 2, fx + 2, fy + 2), "white")
        draw.rectangle((0, 0, W - 1, H - 1), outline="#555b8f", width=2)
        draw.text((8, 6), title, "white")
        sheet.paste(cell, (i % COLUMNS * W, i // COLUMNS * H))
    out = args.out or args.target + "-preview.png"
    sheet.convert("RGB").save(out)
    print("書き出し:", os.path.abspath(out))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["check", "preview", "pack", "remix", "restore", "showcase"])
    p.add_argument("target")
    p.add_argument("-o", dest="out")
    p.add_argument("--selection", action="store_true", help="選択絵と待機・弱攻撃を並べて確認")
    p.add_argument("--skin", type=int, choices=range(8), default=0, help="preview用。0は通常、1〜7は追加スキン")
    p.add_argument("--page", help="showcase用のJSON")
    p.add_argument("--cover", help="showcase用の横長の一枚絵")
    args = p.parse_args()
    if (args.page or args.cover) and args.command != "showcase": p.error("--page と --cover は showcase 専用です")
    if args.selection and args.command != "preview": p.error("--selection は preview 専用です")
    if args.skin and args.command != "preview": p.error("--skin は preview 専用です")
    args.target = args.target.rstrip("/\\")
    try: globals()["cmd_" + args.command](args)
    except Bad as x:
        errors = x.args[0]
        print(f"不合格 ({len(errors)}件)\n" + "\n".join("  - " + e for e in errors))
        sys.exit(1)
