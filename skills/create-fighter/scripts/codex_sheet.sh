#!/bin/sh
# Codex の gpt-image で絵を作る。複数枚は & で同時に実行してよい。
#   codex_sheet.sh ref   <作業フォルダ> "<キャラの外見(英語)>"            -> ref.png
#   codex_sheet.sh sheet <作業フォルダ> <名前> "(1) ...; (2) ...; ... (6) ..." -> <名前>.png (512pxのマスが3列x2行)
set -eu
STYLE="Clean anime cartoon game sprite, bold thick dark outlines, flat cel shading, large simple shapes."
COMMON="Background completely transparent alpha PNG. No text, no watermark, no ground shadow. Quality high. Do not post-process the image."
run() {
	rm -f "$DIR/$NAME.png"  # 失敗したとき、前回の絵を成功と間違えない
	codex exec --sandbox workspace-write --skip-git-repo-check -C "$DIR" "$@" </dev/null >"$DIR/$NAME.log" 2>&1 || true
}
[ $# -ge 3 ] || { sed -n '2,4p' "$0"; exit 2; }
DIR=$(cd "$2" && pwd)
case "$1" in
	ref)
		NAME=ref
		run "Use the image generation tool. Character reference for a 2D platform fighting game. Subject: one original character: $3. Style: $STYLE Composition: single full body, strict side view facing RIGHT, relaxed fighting stance, centered, fully in frame. Size 1024x1024. $COMMON Original design not resembling any existing game, anime or film character or real person. Save as ./ref.png"
		;;
	sheet)
		[ $# -eq 4 ] || { sed -n '2,4p' "$0"; exit 2; }
		NAME=$3
		run -i "$DIR/ref.png" -- "Use the image generation tool with the attached ref.png as the character reference (image edit input). Create a 2D fighting game sprite sheet: the exact same character (same face, hair, clothes, proportions, line style) in 6 different poses, in a strict grid of 3 columns x 2 rows, one pose per cell, each cell 512x512. Poses, left to right, top row then bottom row: $4. Rules: strict side view facing RIGHT in every cell; same head size and body scale in every cell (standing height about 300 px of the 512 px cell); every pose including hair, clothes and effects stays inside its own cell with at least 30 px empty margin; nothing crosses between cells; correct number of limbs. Attack effects are opaque solid cel-shaded shapes with an outline, touching the striking limb. Style: $STYLE No numbers, no grid lines. Size 1536x1024. $COMMON Save as ./$NAME.png"
		;;
	*) sed -n '2,4p' "$0"; exit 2 ;;
esac
[ -f "$DIR/$NAME.png" ] && echo "できました: $DIR/$NAME.png" || { tail -15 "$DIR/$NAME.log"; exit 1; }
