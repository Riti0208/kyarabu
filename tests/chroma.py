"""Offline fixtures for generators that return opaque backgrounds."""
import json, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image, ImageDraw

skills = Path(__file__).resolve().parents[1] / "skills"
fighter = skills / "create-fighter"
stage = skills / "create-map/scripts/kymap.py"
with tempfile.TemporaryDirectory() as folder:
    w = Path(folder)
    config = {"grid":"1x1", "height":80, "keys":{}, "sheets":{}}
    for name, color in [("idle","#fd00fe"), ("walk","#00fe01")]:
        image = Image.new("RGB", (160,160), color)
        ImageDraw.Draw(image).ellipse((40,20,120,140), fill="#2060fc")
        file = name + ".png"
        image.save(w/file)
        config["keys"][file]=color
        config["sheets"][file]={name:dict(cell=0,head=50,feet=[80,140])}
    (w/"cells.json").write_text(json.dumps(config))
    subprocess.run([sys.executable,fighter/"scripts/sprites.py","cut",w/"cells.json",w/"player",
                    "--base",fighter/"references/hayate.json"],check=True)
    for name in ["idle","walk"]:
        with Image.open(w/f"player/images/{name}.png") as im:
            assert im.getpixel((0,0))[3]==0 and im.getpixel((im.width//2,im.height//2))[3]==255
    # 単体のアピールは待機絵と同じ高さにし、表を切り直しても残す。
    sprites = [sys.executable, fighter/"scripts/sprites.py"]
    subprocess.run([*sprites, "art", w/"walk.png", w/"player", "taunt", "--key", "#00fe01"], check=True)
    subprocess.run([*sprites, "cut", w/"cells.json", w/"player"], check=True)
    data = json.loads((w/"player/character.json").read_text(encoding="utf-8"))
    assert data["poses"]["taunt"] == "taunt"
    with Image.open(w/"player/images/taunt.png") as pose, Image.open(w/"player/images/idle.png") as idle:
        assert pose.height == idle.height
        assert data["images"]["taunt"]["origin"] == [pose.width // 2, pose.height]
    for kind in ["floor","object"]:
        subprocess.run([sys.executable,stage,"art",w/"idle.png",w/"map",kind,kind,"--key","#fd00fe"],check=True)
        with Image.open(w/f"map/images/{kind}.webp") as im:
            assert im.width<160 and im.getchannel("A").getextrema()==(0,255)
    print("Opaque sprite sheets and stage assets OK")
