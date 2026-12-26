"""codex コマンドの画像生成で、マップの絵を作る。Windows / Mac / Linux 共通。

  codex_map.py <作業フォルダ> --style "<画風と色(英語)>" bg:<名前> "<景色(英語)>" floor:<名前> "<足場(英語)>" object:<名前> "<物(英語)>" ...

bg は遠景(横長、不透明)、floor は上面が平らな足場、object はそれ以外の物(背景は透明)。何組でも並べられ、同時に作る。
説明文の中で " は使わない (PowerShell では途中で切れる)。
"""
import os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
for stream in (sys.stdout, sys.stderr): stream.reconfigure(encoding="utf-8")

STYLE = "Clean anime cartoon game art, crisp shapes, cel shading."
END = "No text, no letters, no logo, no watermark, no characters, no people, no user interface. Original design not copied from any existing game, film or anime. Quality high. Do not post-process the image. Save as ./{name}.png"
FORMS = {
    "bg": "Use the image generation tool. Background painting for a 2D platform fighting game stage: {text}. Art style and palette: {style} Composition: wide landscape 1536x1024, side view with a straight horizon, opaque edge to edge. The middle of the picture stays calm, low contrast and slightly hazy so that fighters and platforms drawn on top stay readable; put the detailed landmarks at the left and right sides and far away. Do not draw any platform, floor or ledge in the foreground. ",
    "floor": "Use the image generation tool. One single platform for a 2D platform fighting game: {text}. Art style and palette: {style} Strict orthographic side view: the walkable top is one perfectly flat, perfectly horizontal straight line across the full width, with a bright highlighted edge so players can see where to stand, and nothing sticks up above that line. The left and right ends are vertical. The platform fills the full width of the image. Size 1536x1024. Background completely transparent alpha PNG, no shadow below. ",
    "object": "Use the image generation tool. One single object for a 2D platform fighting game stage: {text}. Art style and palette: {style} Side view, centered, whole object in frame with a 30 px empty margin, bold readable silhouette. Size 1024x1024. Background completely transparent alpha PNG, no ground shadow. ",
}


def draw(codex, folder, kind, name, text, style):
    out, log = os.path.join(folder, name + ".png"), os.path.join(folder, name + ".log")
    if os.path.exists(out): os.remove(out)  # 失敗したとき、前回の絵を成功と間違えない
    prompt = (FORMS[kind] + END).format(text=text, style=style, name=name)
    with open(log, "wb") as f:
        subprocess.run([codex, "exec", "--sandbox", "workspace-write", "--skip-git-repo-check", "-C", folder, "--", "-"],
                       input=prompt.encode(), stdout=f, stderr=subprocess.STDOUT)
    if os.path.exists(out):
        print("できました:", out, flush=True)
        return True
    with open(log, encoding="utf-8", errors="replace") as f: print(f"{name}: 失敗\n" + "".join(f.readlines()[-15:]), flush=True)
    return False


def main(args):
    style = STYLE
    if "--style" in args[:-1]:
        i = args.index("--style")
        style, args = args[i + 1], args[:i] + args[i + 2:]
    jobs = [(*args[i].partition(":")[::2], args[i + 1]) for i in range(1, len(args) - 1, 2)]
    if not jobs or len(args) % 2 == 0 or any(k not in FORMS or not n.isidentifier() for k, n, _ in jobs): sys.exit(__doc__)
    codex, folder = shutil.which("codex"), os.path.abspath(args[0])
    if not codex: sys.exit("codex コマンドが見つかりません")
    if not os.path.isdir(folder): sys.exit(f"{folder} がありません")
    with ThreadPoolExecutor(6) as pool:
        return all(list(pool.map(lambda j: draw(codex, folder, *j, style), jobs)))


if __name__ == "__main__": sys.exit(0 if main(sys.argv[1:]) else 1)
