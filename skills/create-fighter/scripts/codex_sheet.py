"""codex コマンドの画像生成で絵を作る。Windows / Mac / Linux 共通。

  codex_sheet.py ref   <作業フォルダ> "<キャラの外見(英語)>"                      -> ref.png
  codex_sheet.py sheet <作業フォルダ> a "(1) ...; ... (6) ..." [b "(1) ..." ...]  -> a.png b.png ... (同時に作る)

説明文の中で " は使わない (PowerShell では途中で切れる)。
"""
import os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
for stream in (sys.stdout, sys.stderr): stream.reconfigure(encoding="utf-8")

STYLE = "Clean anime cartoon game sprite, bold thick dark outlines, flat cel shading, large simple shapes."
COMMON = "Background completely transparent alpha PNG. No text, no watermark, no ground shadow. Quality high. Do not post-process the image."
REF = "Use the image generation tool. Character reference for a 2D platform fighting game. Subject: one original character: {text}. Style: {style} Composition: single full body, strict side view facing RIGHT, relaxed fighting stance, centered, fully in frame. Size 1024x1024. {common} Original design not resembling any existing game, anime or film character or real person. Save as ./{name}.png"
SHEET = "Use the image generation tool with the attached ref.png as the character reference (image edit input). Create a 2D fighting game sprite sheet: the exact same character (same face, hair, clothes, proportions, line style) in 6 different poses, in a strict grid of 3 columns x 2 rows, one pose per cell, each cell 512x512. Poses, left to right, top row then bottom row: {text}. Rules: strict side view facing RIGHT in every cell; same head size and body scale in every cell (standing height about 300 px of the 512 px cell); every pose including hair, clothes and effects stays inside its own cell with at least 40 px empty margin; nothing crosses between cells; correct number of limbs. Attack effects are opaque solid cel-shaded shapes with an outline, touching the striking limb. Style: {style} No numbers, no grid lines. Size 1536x1024. {common} Save as ./{name}.png"


def draw(codex, folder, name, text, sheet):
    out, log = os.path.join(folder, name + ".png"), os.path.join(folder, name + ".log")
    if os.path.exists(out): os.remove(out)  # 失敗したとき、前回の絵を成功と間違えない
    command = [codex, "exec", "--sandbox", "workspace-write", "--skip-git-repo-check", "-C", folder]
    if sheet: command += ["-i", os.path.join(folder, "ref.png")]
    prompt = (SHEET if sheet else REF).format(text=text, style=STYLE, common=COMMON, name=name)
    with open(log, "wb") as f:
        subprocess.run(command + ["--", "-"], input=prompt.encode(), stdout=f, stderr=subprocess.STDOUT)  # 引数で渡すと Windows で文字が壊れる
    if os.path.exists(out):
        print("できました:", out, flush=True)
        return True
    with open(log, encoding="utf-8", errors="replace") as f: print(f"{name}: 失敗\n" + "".join(f.readlines()[-15:]), flush=True)
    return False


def main(args):
    if len(args) < 3 or args[0] not in ("ref", "sheet") or len(args) % 2 != (1 if args[0] == "ref" else 0) or (args[0] == "ref" and len(args) != 3):
        sys.exit(__doc__)
    codex, folder = shutil.which("codex"), os.path.abspath(args[1])
    if not codex: sys.exit("codex コマンドが見つかりません")
    if not os.path.isdir(folder): sys.exit(f"{folder} がありません")
    if args[0] == "ref": return draw(codex, folder, "ref", args[2], False)
    if not os.path.exists(os.path.join(folder, "ref.png")): sys.exit("先に ref で基準の絵を作ってください")
    with ThreadPoolExecutor(6) as pool:
        return all(list(pool.map(lambda i: draw(codex, folder, args[i], args[i + 1], True), range(2, len(args), 2))))


if __name__ == "__main__": sys.exit(0 if main(sys.argv[1:]) else 1)
