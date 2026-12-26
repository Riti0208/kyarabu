---
name: create-fighter
description: ブラウザ対戦ゲーム KYARABU で使えるオリジナルキャラを、絵の生成から当たり判定、検査、.kyara ファイル作成まで通して作る。Use when the user asks to create, fix, or rebalance a fighter for KYARABU ("KYARABUのキャラを作って", "こういうファイターを参戦させたい", "キャラの当たり判定を直して", "kyaraファイルを作って"). Do NOT use for changing game rules, the simulation, or UI, or for images unrelated to a fighter.
---

# create-fighter

(Windows PowerShell: read these files with `Get-Content -Encoding UTF8`.)

**良いキャラ = 全部の絵が同じ人物・同じ体格に見え、赤い判定が見た目の攻撃部分から十分な距離まで伸び、検査に合格した `.kyara` 1個。**
ゲーム: https://kyarabu.riti0208daichizaki.workers.dev (できたファイルを「+ 追加」で読み込むと参戦できる)

原則:
1. 数値の決まりは `references/rules.md` と `references/format.md` だけを正とする。このスキルや記憶の数値で判断しない。
2. 当たり判定は**画像を見て**置く。見本の座標を流用しない(絵が違えば必ずずれる)。
3. 合否は `kyara.py check` が決める(ゲームも読み込むときに同じ検査をする)。ルールやツールを書き換えて通さない。
4. **オリジナルキャラか、権利者が創作に使う許可や公式素材を出しているキャラだけを作る。** 後者は、先に公式ページの利用条件を読み、`author` に原作者を書き、`share` を付けない。ゲームでの使用や配布の許可が書かれていなければ、そのことをユーザーに伝える。それ以外の既存のゲーム・アニメ・映画などのキャラや実在の人物は、名前を変えても作らない。頼まれたら、作れないと伝え、「素早い電気使い」のような特徴だけを残した別の案を1つ出す。

## 準備

必要なもの: Python 3.10以上と、画像生成の手段。ゲームのソースコードは要らない。作業は今のフォルダの `kyarabu/` の中で行う。

```sh
SKILL=/path/to/create-fighter      # この SKILL.md があるフォルダの絶対パスに書き換える
ID=your_id                         # 必ず書き換える。英小文字・数字・_
S="$SKILL/scripts"; R="$SKILL/references"; C="kyarabu/$ID"; W="kyarabu/work/$ID"; mkdir -p "$W"
[ -d kyarabu/.py ] || python3 -m venv kyarabu/.py
kyarabu/.py/bin/pip install -q -r "$S/requirements.txt"
PY=kyarabu/.py/bin/python
```

Windows の PowerShell では、代わりにこちらを使う:
```powershell
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$SKILL = "C:\path\to\create-fighter"   # この SKILL.md があるフォルダの絶対パスに書き換える
$ID = "your_id"                         # 必ず書き換える。英小文字・数字・_
$S = "$SKILL/scripts"; $R = "$SKILL/references"; $C = "kyarabu/$ID"; $W = "kyarabu/work/$ID"
New-Item -ItemType Directory -Force $W | Out-Null
if (-not (Test-Path kyarabu/.py)) { python -m venv kyarabu/.py }   # python がなければ py -3
$PY = "./kyarabu/.py/Scripts/python.exe"
& $PY -m pip install -q -r "$S/requirements.txt"
```
以降のコマンドは、**PowerShell では先頭に `& ` を付ける**(例: `& $PY "$S/kyara.py" check "$C"`)。変数名は同じ。

`$C` がキャラの元データ(`character.json` と `images/`)、`$W` が作業用。**コマンドを実行するたびに変数が消える環境では、毎回先頭で設定し直す**(空のまま実行すると別の場所に書き込む)。
`$C` がすでにあるなら、別のキャラを上書きしないよう中を確認する。

画像生成の手段は、上から順に使えるものを選ぶ。どれもなければ、**絵を作り始める前に**ユーザーに伝えて止まる。
1. 自分に画像生成ツールがある(Codex など): それを使う
2. `codex` コマンドがある: `$S/codex_sheet.py` を使う
3. ほかの画像生成ツールやMCPがある: `references/poses.md` の条件を守って使う

## 手順(順番どおり。省略しない)

### 1. コンセプトを決める
`references/rules.md` と `references/format.md`を読む。次を決めてユーザーに短く見せ、返事を待たずに進む: 名前、見た目、色、体格、速さと重さ、必殺技4つ(技名も)、弱点1つ。コンセプトが1語もないときだけ質問する。

### 2. 絵を作る
頼む文、必要な絵の一覧、条件は `references/poses.md` を読む。先に基準の絵 `$W/ref.png` を1枚作り、見て、よければポーズ表を5枚作る。

自分に画像生成ツールがあるなら、`references/poses.md` の文で直接作り、`$W` に保存する。`codex` コマンドを使うなら:
```sh
$PY "$S/codex_sheet.py" ref "$W" "a small light wind ninja boy, ..."
$PY "$S/codex_sheet.py" sheet "$W" a "(1) idle ...; (2) ..." b "(1) ...; (2) ..."
```
`sheet` は「名前 説明」を何組でも並べられ、同時に作る。1枚2分前後かかるので、制限時間は10分にする。説明の中で `"` は使わない。

### 3. 絵を選び、位置を測る
`$PY "$S/sprites.py" view "$W/a.png"` を全部の表で実行し、`-view.png` を**開いて見る**。
左向き、手足の過不足、端の切れ、別人に見えるマス、武器や効果が体や股に重なって不自然なマスは作り直す。作り直しは新しい表名で、同じポーズの案を6つ(2ポーズなら3案ずつ)頼み、良いマスだけを cells.json に書く。
目盛りから頭の横幅と足元を読み、`references/cells.md` に従って `$W/cells.json` を書く。

**表が違うと体格も変わる。** 「同じ大きさで」と頼んでも、ハヤテでは表によって2割以上違った。`head` を全部の絵で測って補正する。大きな帽子や頭身の違いがあるときは、`references/cells.md` の注意も読む。

### 4. 切り抜く
```sh
$PY "$S/sprites.py" cut "$W/cells.json" "$C" --base "$R/hayate.json"   # 重い型なら iwao.json
$PY "$S/sprites.py" grid "$C" -o "$W"
```
`grid*.png` を開き、足が赤い横線に乗り、体格が揃っているか見る。ずれていたら cells.json を直して再実行する(2回目以降は character.json の技や体の数値を残し、画像・scale・poses だけ更新する)。

### 5. character.json を仕上げる
- `author` は作った人の名前。ユーザーから聞いていなければ空文字にし、AIの名前は書かない(引き渡しのときに、名前を入れられると伝える)。
- 名前、色、体の数値、技の数値を手順1のコンセプトに合わせる。
- `uid` と `version` は書かない。手順7の `pack` が付け、中身が変わるたびに番号を上げる。**他のキャラの character.json をコピーしたら、この2行を消す。**
- `share` はユーザーに確認して決める。`1` = 対戦相手が「このキャラをもらう」で受け取れる、`2` = 改造もしてよい、項目なし = どちらも不可。確認できなければ付けない。権利者が別にいるキャラには付けない。
- `boxes` を grid の目盛りから読んで**全部書き直す**(最初に入っているのは見本の座標)。**見本の座標のままでも `check` に合格することがある。合格を「合っている」証拠にしない。**拳・足・武器・効果から始めて、下の表の距離まで**絵より先へ伸ばす**(伸ばした分はゲームが光で描く)。胴体は含めない。体全体で攻撃する技は例外。

  | 技 | 届く距離の目安(`idle` の身長に対する倍率) |
  |---|---|
  | `jab` | 前 1.0 |
  | `tilt_side` / `tilt_down` | 前 1.15 / 1.05 |
  | `smash_side` | 前 1.33 |
  | `smash_up` / `tilt_up` / `air_up` | 上 1.75 / 1.5 / 1.6 |
  | `air_front` / `air_back` | 1.1 |
  | `air_neutral` / `air_down` | 左右に 0.75 / 0.5 |
  | `grab` | 前 0.8(最大70px) |

  素手や小柄なら0.95倍、槍などの長い武器なら1.15倍ほどにする。高さは、横技で身長の0.3〜0.6倍。スマブラ系ゲームの相場の約8割で、これより短いと「見た目より当たらない」と感じる。
  - 細い武器でも、箱の厚さは25px以上にする。斜めの武器や弧は2〜4個に分ける。
  - 体を囲む輪の効果は、輪の帯だけを薄い箱で囲む。胴体に重なってよい。
- **見た目の強さと、届く範囲をそろえる。** 地面を叩く、踏みつける、力をためて放つような技は、絵の周りにしか当たらないと弱く見える。下スマッシュ、下必殺技、空中下攻撃(着地時に出る)には `wave`(衝撃波)を付け、`{"reach": 100, "height": 24, "sides": 2}` を起点に、重い技ほど広くする(今のキャラは 90〜150)。`active` は5以上。点数が上がるので、`check` で合計を見る。
- 斬撃や衝撃の光は、ゲームが判定の大きさに合わせて自動で描く。技の動きと合わないときだけ `effect` で選び直す(`slash` 薙ぎ払い、`rise` 上向き、`thrust` 突き、`burst` 全方位、`none` なし。絵に大きな効果を描き込んだ技は `none` も候補)。
- 飛び道具は足元の原点から前へ30pxの位置に出る。`projectile.y` を、絵の手や武器の先の高さに合わせる。
- **必殺技4つには必ず技名を付ける**(`title`、12字以内。ないと不合格)。「横必殺技」「ビーム」のような説明ではなく、そのキャラらしい固有の名前にする(例: ハンマー使いのパンダの下必殺技なら「笹山くずし」)。既存作品の技名は使わない。ロビー、対戦画面、トレーニングに表示される。
- **必殺技4つのうち2つ以上に、そのキャラらしい部品を使う。** 「まっすぐ飛ぶ弾・突進・上昇・衝撃波」だけだと、どのキャラも同じに感じる。`references/rules.md` の3b章から、コンセプトに合うものを選ぶ。

  | こんなキャラ | 部品と、今のキャラの例 |
  |---|---|
  | 重い・頑丈 | `armor` + `charge` (イワオ「不動岩拳」)、`catch`、`inflict: bury`、`buff: heavy` |
  | 素早い・惑わす | `teleport` (ハヤテ「風隠れ」)、`counter` (「空蝉」)、`projectile.back`、`body.wall_jump` |
  | 罠・陣取り | `trap` 踏むと発動 (ミナモ「わなの水たまり」)、`remote` 遠隔 (ゼンマ「時限歯車」)、`wind` |
  | 魔法・遠距離 | `homing` + `charge.store` (ミナモ「ふくらむ水玉」)、`gravity` + `bounce`、`blast`、`absorb`、`body.hover` |
  | 武器・機械 | `tip` (ゼンマの槍)、`rehit`、`reflect` (「はね返し歯車」)、`tether` |
  | 毒・吸血・氷 | `inflict` の poison / slow / freeze / sleep / stun、`drain`、`recoil`、`heal` |

- 残りの技で迷ったら、次の**傾向**から始める(ルールではなく、検査もしない)。

  | 技 | よくある役割 | 作り方と、今のキャラの値 |
  |---|---|---|
  | `special` | 離れた相手に届く | `projectile`。vx 560〜1000 |
  | `special_side` | 突進して間合いを詰める | `motion` vx 1150〜1500、vy -100〜-250 |
  | `special_up` | 上に飛んで場外から戻る | `motion` vy -1750〜-1840 と `helpless: 1` |
  | `special_down` | その場で周りを攻撃する | `motion` なし。左右に広い `boxes`。地面を伝わる技なら `wave` |

  - コンセプトに合うなら崩してよい。崩したほうが個性は出る(例: 下必殺技で急降下、横必殺技で斜め上に撃つ)。
  - `special_up` を上昇技にしないなら、場外から戻る別の手段を考える(`air_jumps: 2`、高いジャンプ、上向きの `motion` を持つ別の技など)。**戻れないことを弱点にするのも作者の自由**。その場合は、意図した弱点だとユーザーに確認する。
  - CPU は、空中ジャンプのあと `special_up` (`motion` か `teleport`) で戻ろうとする。瞬間移動で戻るなら距離は280以上が目安。別の手段で戻るキャラは、CPU に使わせると落ちやすい。
- **切りふだ `final` を付ける**(`references/rules.md` の3c章)。`kind` をコンセプトで選び、固有の技名を付ける。絵は画面いっぱいに拡大されるので、専用のポーズを1枚描く(`rush` は低い突進、`quake` は地面を叩く、`beam` は前へ突き出す、`storm` は武器や腕を掲げる)。`sprites.py cut` で `images` に入れて `final.image` に書き、同じ絵を縮めずに長辺512pxで `images/final_art.png` に保存して `final.art` に書く(拡大してもぼやけない)。`images` 項目にも `"final_art": {"origin": [0, 0]}` を足す。
- 合計点は今のキャラと同じくらい(3600〜4100点)を目安にする。低くても合格するが、弱いキャラになる。上限の4600は目標ではない。
- スマッシュの `images.startup`、投げの `images.active` を割り当てる。使わない画像は `images/` と `images` 項目の両方から消す(残すと不合格)。
- `sprites.py grid` を再実行し、赤い箱を見て直す(箱の位置は grid で、全体の並びは手順6の preview で見る)。

### 5b. 音を付ける(任意)
効果音や声があると個性が出る。`$C/sounds/` にWAVを置き、`sounds` で場面に割り当てる(長さの上限は `references/rules.md`)。
- 効くのは `join` `win` `ko`、スマッシュ、必殺技。弱攻撃や `jump` は何度も鳴るので、付けるなら短く控えめにする。
- 音はユーザーが用意したもの、自分で作ったもの、生成したものだけを使う。**実在の人の声や、既存作品の音・曲をまねない。**
- 音を作る手段がなければ飛ばす。音がなくても標準の効果音が鳴る。

### 5c. 他の人のキャラを改造するとき
`$PY "$S/kyara.py" remix もとの.kyara -o kyarabu/<新しいid>` で展開してから、手順5以降を行う。別のキャラになり、改造元の名前と作者が残る。作者が改造を許可していないファイル(`share` が2でない)は展開できない。回避しない。

### 6. 検査と採点
```sh
$PY "$S/kyara.py" check "$C"
$PY "$S/kyara.py" preview "$C" -o "$W/preview.png"
```
不合格なら、表示された理由を `references/rules.md` で引いて直す。判定が絵から外れたときは、箱の始まりを拳や武器の位置へ戻す。
合格したら `references/rubric.md` を埋める。**Cが消えるまで直す。**

### 7. ファイルにして渡す
```sh
$PY "$S/kyara.py" pack "$C" -o "kyarabu/$ID.kyara"
```
2回目からは、中身が変わっていれば版が自動で上がる。

ユーザーに次を伝える:
- ファイルの絶対パスと、ゲームのロビーの「+ 追加」でこのファイルを選ぶこと(ロビーに `.kyara` をドラッグしてもよい)。「工房」で動きを、「トレーニング」で手触りを試せること
- 使い方を1文、強さの点数、採点表、弱い絵や気になる点
- 対戦で試していないなら「手触りとバランスは未確認」と書く。**試していないことを確認済みと書かない。**

## 遊んだ後の調整
「強すぎる」「届かない」と言われたら、手順5の数値か `boxes` だけを直して6〜7をやり直す。絵を作り直すのは、判定を絵に合わせても直らないときだけ。直すとファイルの識別値(hash)が変わるので、もう一度「+ 追加」してもらう(古い版と入れ替わる)。
