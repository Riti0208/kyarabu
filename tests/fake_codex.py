"""テスト用。codex の代わりに、頼まれた名前の仮の絵 (図形だけ) を置く。"""
import json, os, re, sys
from PIL import Image, ImageDraw
prompt = sys.stdin.buffer.read().decode("utf-8")
folder = sys.argv[sys.argv.index("-C") + 1]
name = re.search(r"Save as \./(\w+)\.png", prompt)[1]
assert "パンダ" in prompt, prompt[:200]
if name != "ref": assert os.path.exists(sys.argv[sys.argv.index("-i") + 1])
base = json.load(open(os.path.join(os.environ["SKILL_DIR"], "references", "hayate.json"), encoding="utf-8"))
names, zoom = list(base["images"]), 3.75
start = 0 if name == "ref" else "abcd".index(name) * 6
im = Image.new("RGBA", (1536, 1024))
for i, pose in enumerate(names[start:start + 6]):
    cell = Image.new("RGBA", (512, 512)); d = ImageDraw.Draw(cell)
    d.ellipse((176, 140, 336, 440), fill="#446688", outline="black", width=6)
    for x, y, w, h in base["moves"].get(pose, {}).get("boxes", []):
        r = [max(8, 256 + x * zoom), max(8, 440 + y * zoom), min(504, 256 + (x + w) * zoom), min(504, 440 + (y + h) * zoom)]
        if r[2] > r[0] and r[3] > r[1]: d.rectangle(r, fill="#ee8844")
    im.paste(cell, (i % 3 * 512, i // 3 * 512))
im.save(os.path.join(folder, name + ".png"))
cells = os.path.join(folder, "cells.json")
if name == "ref":
    sheets = {"abcd"[n // 6] + ".png": {p: {"cell": k, "head": 160, "feet": [256, 440]} for k, p in enumerate(names[n:n + 6])} for n in range(0, len(names), 6)}
    json.dump({"grid": "3x2", "height": 80, "key": None, "sheets": sheets}, open(cells, "w", encoding="utf-8"))
