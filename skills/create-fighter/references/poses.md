# 絵の条件と頼み方

条件: 横向き・**右向き**、1マス512px・3列x2行 (1536x1024)、マスからはみ出さない(足・武器・効果の先まで、マスの端から40px以上あける。横スマッシュのような大きな動きで特に起きやすい)、**透明背景のPNG**。
透明背景を出せないツールなら、キャラに使っていない単色(例 `#ff00ff`)で背景を塗らせ、`key` に指定する。白や黒は輪郭まで消えるので使わない。
ポーズ表は、**基準の絵を毎回参照画像に渡して**作る。同時に生成してよい。

原画から基準絵を作るときは原画を、各ポーズ・登場・アピール・切りふだ・張り付き絵・宣伝イラストには確認済みの `ref.png` を添付し、次の文を加える。小さいマスに収めるときも頭身を変えない。対戦用の頭身を別途決めた場合は、その待機絵を切りふだとカットインの体格の基準にする。
> Use the attached character as the visual reference. Preserve the reference’s apparent age, head-to-body ratio, torso and limb lengths in every pose. Fit the frame by scaling the entire figure uniformly. Do not enlarge the head, shorten limbs or add chibi stylization.

基準の絵の頼み方:
> Use the image generation tool. Character reference for a 2D platform fighting game. Subject: one original character: <外見を英語で>. Style: Clean anime game art, crisp outlines, flat cel shading, clear silhouettes. Composition: single full body, strict side view facing RIGHT, relaxed fighting stance, centered, fully in frame. Size 1024x1024. Background completely transparent alpha PNG. No text, no watermark, no ground shadow. Quality high. Do not post-process the image. Original design not resembling any existing game, anime or film character or real person.

ポーズ表の頼み方:
> Use the image generation tool with the attached ref.png as the character reference (image edit input). Create a 2D fighting game sprite sheet: the exact same character (same face, hair, clothes, proportions, line style) in 6 different poses, in a strict grid of 3 columns x 2 rows, one pose per cell, each cell 512x512. Poses, left to right, top row then bottom row: <表の「頼み方」>. Rules: strict side view facing RIGHT in every cell; same head size and body scale in every cell (standing height about 300 px of the 512 px cell); every pose including hair, clothes and effects stays inside its own cell with at least 40 px empty margin; nothing crosses between cells; correct number of limbs. Attack effects are opaque solid cel-shaded shapes with an outline, touching the striking limb. Style: Clean anime game art, crisp outlines, flat cel shading, clear silhouettes. No numbers, no grid lines. Size 1536x1024. Background completely transparent alpha PNG. No text, no watermark, no ground shadow. Quality high. Do not post-process the image.

## 必要な絵と、頼み方の例

**新規キャラは基本34枚**: 30枚を6枚ずつ5枚の表に分け、切りふだの絵、画面に張り付いた絵、登場ポーズ、専用アピールを1枚ずつ、別に作る(SKILL.md の `final` `splat` `entrance` `taunt` の項)。名前は必須ポーズと技の名前(`format.md`)に合わせる。
表の名前は画像の割り当て用。特に d・e の動作は手順1で決めた技ごとに英文に置き換える。**武器・効果・動きをキャラのコンセプトに合わせて書き換える。**

| 表 | 名前 | 頼み方の例 |
|---|---|---|
| a | idle walk run jump fall crouch | (1) idle fighting stance; (2) walking, mid stride; (3) sprinting, leaning forward; (4) jumping up, knees tucked; (5) falling, legs dangling, arms spread; (6) crouching low on the ground |
| b | hurt shield dodge ledge win grab | (1) hurt, knocked backward, pained face; (2) guarding, forearms crossed in front of the face; (3) dodging, body leaning far back; (4) hanging with both arms stretched straight up, no ledge drawn; (5) victory pose; (6) reaching forward to the right with one open hand |
| c | jab dash_attack tilt_side tilt_up tilt_down smash_side | (1) quick straight punch to the right; (2) low flying kick to the right; (3) roundhouse kick to the right at waist height with an arc effect; (4) uppercut straight up with a small arc above the fist; (5) crouching low sweep kick to the right; (6) powerful strike to the right with a large burst |
| d | smash_up smash_down air_neutral air_front air_back air_up | (1) powerful high kick straight overhead with a large vertical arc; (2) <smash_down: describe the chosen low attack and its reach>; (3) airborne spinning, ring effect around the body; (4) airborne kick to the right, leg fully stretched; (5) airborne back kick: the face still looks RIGHT but one leg kicks straight backward to the LEFT; (6) airborne overhead kick striking above the head |
| e | air_down special special_side special_up special_down charge | (1) <air_down: airborne pose and attack direction>; (2) <special>; (3) <special_side>; (4) <special_up>; (5) <special_down>; (6) charging pose, fist pulled back, gathering power |

- `special` を飛び道具にするなら、弾は描かない(弾はゲームが描く)。
- `charge` はスマッシュ3種の `images.startup` に使う。1枚を使い回してよい。
- 投げは他の技の絵を使い回す。例: 前=special、後=air_back、上=tilt_up、下=special_down。
- 攻撃が画面で小さいと届かない。武器や効果で**前へ伸ばした絵**を頼む(ハヤテは素手中心で、弱攻撃の届く距離が38〜51pxと短くなった)。
- 効果は形・色・描き込みまで具体的に書く。"burst" は星に、"spike" は平らな三角になりやすい。
  例: `brass-gold drill-shaped spiral, no stars` / `water spike with light and dark bands, highlights and droplets`
- air_down と special_down は、武器が股に挟まりやすい。`knees together, weapon in front of the body` と添える。
- **長い武器のキャラ**: 通常姿勢では武器を斜めに体へ寄せ、頭より上に出さない(idle の高さとやられ判定に含まれるため)。前への突きは体をマスの左寄せ、後ろへの突きは右寄せで頼む。`charge` は武器を後ろに引かせる。tilt_up は真上へ突かせる。
- **杖や魔法のキャラ**: 蹴りや拳を「杖を振り、その先から効果が出る」に置き換え、効果は杖の先に付ける(離れた飛沫だけだと判定を置けない)。つかみも素手でなく杖や効果で伸ばすと届く。

## 画面に張り付いた絵の頼み方

基準の絵を参照画像に渡す。表情の選び方は SKILL.md の `splat` の項。
> Use the image generation tool with the attached ref.png as the character reference (image edit input). The exact same character (same face, hair, clothes, colors, proportions, line style) at the moment of being slammed flat against an invisible pane of glass right in front of the camera, limbs spread and pressed onto the glass. Expression, which side of the body hits the glass, and belongings: <表情・ぶつかり方・持ち物を英語で>. Follow that expression exactly and keep the character's dignity and personality as described; do not add dazed eyes or a silly face unless it is asked for. Not painful: no blood, no injuries. Draw only the character: no glass, no cracks, no frame, no impact lines. The whole body fits in the frame with a 40 px empty margin and fills it well. Style: Clean anime game art, crisp outlines, flat cel shading, clear silhouettes. Size 1024x1024. Background completely transparent alpha PNG. No text, no watermark, no ground shadow. Quality high. Do not post-process the image.
