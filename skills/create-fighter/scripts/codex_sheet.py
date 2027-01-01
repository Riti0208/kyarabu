"""codex コマンドの画像生成で絵を作る。Windows / Mac / Linux 共通。

  codex_sheet.py ref   <作業フォルダ> "<キャラの外見(英語)>"                      -> ref.png
  codex_sheet.py sheet <作業フォルダ> a "(1) ...; ... (6) ..." [b "(1) ..." ...]  -> a.png b.png ... (同時に作る)
  codex_sheet.py cover <作業フォルダ> "<舞台・見せ場(英語)>" -> cover.png (紹介ページ用の一枚絵)
  codex_sheet.py splat <作業フォルダ> "<表情・ぶつかり方・持ち物(英語)>"            -> splat.png (画面に張り付いた絵)
  codex_sheet.py portrait <作業フォルダ> <待機画像.png> "<構図・表情(英語)>" -> portrait.png
  codex_sheet.py pose  <作業フォルダ> <名前> "<姿勢と表情(英語)>"                  -> <名前>.png (1枚だけの大きなポーズ)
  codex_sheet.py effect <作業フォルダ> <名前> "<弾・罠・爆発・光の見た目(英語)>"  -> <名前>.png (体の写らない絵)

ref は作業フォルダに source.png があれば原画として参照する。
説明文の中で " は使わない (PowerShell では途中で切れる)。
"""
import os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
for stream in (sys.stdout, sys.stderr): stream.reconfigure(encoding="utf-8")

STYLE = "Clean anime game art, crisp outlines, flat cel shading, clear silhouettes."
PROPORTIONS = "Preserve the reference’s apparent age, head-to-body ratio, torso and limb lengths in every pose. Fit the frame by scaling the entire figure uniformly. Do not enlarge the head, shorten limbs or add chibi stylization."
COMMON = "Background completely transparent alpha PNG. No text, no watermark, no ground shadow. Quality high. Do not post-process the image."
REF = "Use the image generation tool. Character reference for a 2D platform fighting game. Subject: one original character: {text}. Style: {style} Composition: single full body, strict side view facing RIGHT, relaxed fighting stance, centered, fully in frame. Size 1024x1024. {common} Original design not resembling any existing game, anime or film character or real person. Save as ./{name}.png"
SHEET = "Use the image generation tool with the attached ref.png as the character reference (image edit input). Create a 2D fighting game sprite sheet: the exact same character (same face, hair, clothes, proportions, line style) in 6 different poses, in a strict grid of 3 columns x 2 rows, one pose per cell, each cell 512x512. Poses, left to right, top row then bottom row: {text}. Rules: strict side view facing RIGHT in every cell; same head size and body scale in every cell (standing height about 300 px of the 512 px cell); every pose including hair, clothes and effects stays inside its own cell with at least 40 px empty margin; nothing crosses between cells; correct number of limbs. Attack effects are opaque solid cel-shaded shapes with an outline, touching the striking limb. Style: {style} No numbers, no grid lines. Size 1536x1024. {common} Save as ./{name}.png"

COVER = "Use the image generation tool with the attached ref.png as the character reference. Paint a single 16:9 promotional key visual for this original fighter. Match their face, costume, proportions and colors exactly. Scene: {text}. Expressive face and signature action in the central safe area, vivid contrasting background that shows their world. Readable at thumbnail size. Opaque full-bleed illustration, no grid, text, logos or watermark. Save as ./{name}.png"

SPLAT = "Use the image generation tool with the attached ref.png as the character reference (image edit input). The exact same character (same face, hair, clothes, colors, proportions, line style) at the moment of being slammed flat against an invisible pane of glass right in front of the camera, limbs spread and pressed onto the glass. Expression, which side of the body hits the glass, and belongings: {text}. Follow that expression exactly and keep the character's dignity and personality as described; do not add dazed eyes or a silly face unless it is asked for. Not painful: no blood, no injuries. Draw only the character: no glass, no cracks, no frame, no impact lines. The whole body fits in the frame with a 40 px empty margin and fills it well. Style: {style} Size 1024x1024. {common} Save as ./{name}.png"

EFFECT = "Use the image generation tool. The attached ref.png shows the owner of this attack: match its art style and colors, but do NOT draw the character or any body part. Draw one single object for a 2D fighting game: {text}. If it has a front, it faces RIGHT. A compact chunky solid shape that fills most of a square frame, opaque cel-shaded with a bold outline, no thin wisps, no glow haze, no scattered particles, centered with a 40 px empty margin. Style: {style} Size 1024x1024. {common} Original design not copied from any existing work. Save as ./{name}.png"

POSE = "Use the image generation tool with the attached ref.png as the character reference (image edit input). The exact same character (same face, hair, clothes, colors, proportions, line style), one single full-body pose: {text}. Body turned to the RIGHT, side or slight three-quarter view. Draw only the character and what they hold: no scenery, no ground, no effects behind. The whole body fits in the frame with a 40 px empty margin and fills it well. Correct number of limbs. Style: {style} Size 1024x1024. {common} Save as ./{name}.png"


PORTRAIT = "Use the image generation tool. The attached in-game idle sprite defines the character. Draw one polished high-resolution roster illustration. Preserve head size relative to body, limb lengths, face, outfit, gear and palette. Change the pose and expression only: {text}. Dynamic three-quarter view facing right, bold readable silhouette, crisp cel shading. Entire body and all props inside the frame with 6% margin. {common} Save as ./portrait.png"


def draw(codex, folder, name, text, form, reference=None):
    out, log = os.path.join(folder, name + ".png"), os.path.join(folder, name + ".log")
    if name == "source" or (form != REF and name == "ref"):
        sys.exit("原画と基準絵の名前は出力に使えません")
    if reference and (not os.path.isfile(reference) or os.path.realpath(reference) == os.path.realpath(out)):
        sys.exit("選択絵の入力には、対戦中の待機画像を指定してください")
    if os.path.exists(out): os.remove(out)  # 失敗したとき、前回の絵を成功と間違えない
    command = [codex, "exec", "--sandbox", "workspace-write", "--skip-git-repo-check", "-C", folder]
    reference = reference or os.path.join(folder, "source.png" if form == REF else "ref.png")
    prompt = form.format(text=text, style=STYLE, common=COMMON, name=name)
    if form != REF or os.path.isfile(reference):
        command += ["-i", reference]
        if form != EFFECT:
            prompt = "Use the attached character as the visual reference. " + PROPORTIONS + " " + prompt
    with open(log, "wb") as f:
        subprocess.run(command + ["--", "-"], input=prompt.encode(), stdout=f, stderr=subprocess.STDOUT)  # 引数で渡すと Windows で文字が壊れる
    if os.path.exists(out):
        print("できました:", out, flush=True)
        return True
    with open(log, encoding="utf-8", errors="replace") as f: print(f"{name}: 失敗\n" + "".join(f.readlines()[-15:]), flush=True)
    return False


def main(args):
    if len(args) < 3 or args[0] not in ("ref", "sheet", "cover", "splat", "effect", "pose", "portrait") or (len(args) % 2 if args[0] == "sheet" else len(args) != (4 if args[0] in ("effect", "pose", "portrait") else 3)):
        sys.exit(__doc__)
    codex, folder = shutil.which("codex"), os.path.abspath(args[1])
    if not codex: sys.exit("codex コマンドが見つかりません")
    if not os.path.isdir(folder): sys.exit(f"{folder} がありません")
    if args[0] == "portrait": return draw(codex, folder, "portrait", args[3], PORTRAIT, os.path.abspath(args[2]))
    if args[0] == "ref": return draw(codex, folder, "ref", args[2], REF)
    if not os.path.exists(os.path.join(folder, "ref.png")): sys.exit("先に ref で基準の絵を作ってください")
    if args[0] == "cover": return draw(codex, folder, "cover", args[2], COVER)
    if args[0] == "splat": return draw(codex, folder, "splat", args[2], SPLAT)
    if args[0] == "pose": return draw(codex, folder, args[2], args[3], POSE)
    if args[0] == "effect": return draw(codex, folder, args[2], args[3], EFFECT)
    with ThreadPoolExecutor(6) as pool:
        return all(list(pool.map(lambda i: draw(codex, folder, args[i], args[i + 1], SHEET), range(2, len(args), 2))))


if __name__ == "__main__": sys.exit(0 if main(sys.argv[1:]) else 1)
