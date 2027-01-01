---
name: create-map
description: Windows・Mac・Web版の対戦ゲーム KYARABU で使えるオリジナルマップ(ステージ)を、足場の形、動く・変形する仕掛け、危険な物、絵、音楽、動画、検査、.kymap ファイル作成まで通して作る。Use when the user asks to create, fix, or rebalance a map or stage for KYARABU ("KYARABUのマップを作って", "動くステージを作りたい", "途中で形が変わるマップ", "マップに曲や動画を入れて", "kymapファイルを作って"). Do NOT use for making fighters (create-fighter), or for changing game rules, the simulation, or UI.
---

# create-map

(Windows PowerShell: read these files with `Get-Content -Encoding UTF8`.)

**良いマップ = 一目で足場が分かり、主役の仕掛けが1つはっきりしていて、危険は必ず避けられ、検査に合格した `.kymap` 1個。**
ゲーム: https://riti0208.com/kyarabu/ (ロビー上の「マップ: 〇〇」ボタンを押し、「ファイルを追加」で読み込んで選ぶ)

原則:
1. 項目と範囲は `references/format.md` と `scripts/schema.json` だけを正とする。記憶で書かない。
2. 合否は `kymap.py check` が決める(ゲームも読み込むときに同じ検査をする)。道具を書き換えて通さない。
3. **見本の絵を開いて見る。** 座標が正しくても、足場が背景に埋もれる、絵の上端と立つ高さがずれる、ということは絵でしか分からない。
4. **オリジナルだけを作る。** 既存のゲーム・アニメ・映画のステージ、ロゴ、曲を、名前を変えて再現しない。頼まれたら作れないと伝え、「回転する風車小屋」のような特徴だけを残した案を1つ出す。「3つの足場」「強制スクロール」のような仕組みは使ってよい。
5. 曲・音・動画は、ユーザーが用意して使ってよいと言ったもの、自分で作ったもの、生成したものだけを使う。対戦相手にも送られる。ユーザーの手持ちの市販曲などは、相手に配ることになると伝えて確認する。

## デスクトップ版とWeb版の選択

Codex、Claude Code、Antigravity CLI (agy) 共通。準備や画像生成より先に、依頼ごとに次の順で判定する。

1. Web版用・ファイルのみ・検査のみの指定があれば最優先。ゲーム連携のMCPは呼ばない。検査のみなら指定された検査で終了する。
2. それ以外は KYARABU の `desktop_status` を引数なしで一度呼ぶ。クライアントによってツール名に接頭辞が付く。アプリを起動する `list_content` や `check_content` を判定に使わない。
3. `mode=desktop` の場合だけ以下のデスクトップ手順を使う。所持品の参照は編集依頼時に限る。登録を望まない場合は登録しない。
4. ツールなし・応答失敗・`mode=file` ならゲーム連携をすべて省き、通常の制作・ローカル検査・ファイル納品を続ける。既存作品を直す場合は手元のデータを使う。デスクトップ反映を希望された場合は未反映の理由を伝える。後から連携に失敗したときも完成品を渡す。

デスクトップ版で既存作品の編集は、まず `list_content` で名前・作者・版・hashを照合し、依頼された作品だけを対象にする。同名で区別できなければ確認する。手元に対応する制作フォルダがあれば使う。ない場合は、自作かつ editable の作品だけ `export_content` に hash を渡す。戻った path を `$PY "$S/kymap.py" unpack "<path>" "$M"` で新しいフォルダに展開する。id・作者を維持して編集する。

## 準備

必要なもの: Python 3.10以上と、画像生成の手段。ゲームのソースコードも ffmpeg も要らない(変換は自動で入る道具が行う)。作業は今のフォルダの `kyarabu/` の中で行う。

```sh
SKILL=/path/to/create-map          # この SKILL.md があるフォルダの絶対パスに書き換える
ID=your_id                         # 必ず書き換える。英小文字・数字・_
S="$SKILL/scripts"; M="kyarabu/maps/$ID"; W="kyarabu/work/$ID"; mkdir -p "$W" "$M"
[ -d kyarabu/.py ] || python3 -m venv kyarabu/.py
kyarabu/.py/bin/pip install -q -r "$S/requirements.txt"
PY=kyarabu/.py/bin/python
```

Windows の PowerShell では、代わりにこちらを使う:
```powershell
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$SKILL = "C:\path\to\create-map"        # この SKILL.md があるフォルダの絶対パスに書き換える
$ID = "your_id"                         # 必ず書き換える。英小文字・数字・_
$S = "$SKILL/scripts"; $M = "kyarabu/maps/$ID"; $W = "kyarabu/work/$ID"
New-Item -ItemType Directory -Force $W, $M | Out-Null
if (-not (Test-Path kyarabu/.py)) { python -m venv kyarabu/.py }   # python がなければ py -3
$PY = "./kyarabu/.py/Scripts/python.exe"
& $PY -m pip install -q -r "$S/requirements.txt"
```
以降のコマンドは、**PowerShell では先頭に `& ` を付ける**。コマンドを実行するたびに変数が消える環境では、毎回先頭で設定し直す。`$M` がすでにあるなら、別のマップを上書きしないよう中を確認する。

画像生成の手段は、上から順に使えるものを選ぶ。どれもなければ、作り始める前にユーザーに伝え、「絵なし(色と標準の足場)で作る」か選んでもらう。
1. 自分に画像生成ツールがある(Codex など) 2. `codex` コマンドがある → `$S/codex_map.py` 3. ほかの画像生成ツールやMCP

## 手順(順番どおり。省略しない)

### 1. 遊びを決める
`references/recipes.md` で、頼まれた体験に近い型を探す。次を決めてユーザーに短く見せ、返事を待たずに進む(題材が1語もないときだけ質問する):
名前、景色、足場の形、**主役の仕掛け1つ**、脇役の仕掛け0〜2つ、曲の雰囲気。
主役が複数あると、何が起きているか分からないマップになる。「激しく」と頼まれたときも、同時に起きる危険は2つまでにする。

### 2. 形を書く
`references/format.md` を読み、絵なしで `$M/map.json` を書く。形が決まる前に絵を作らない(作り直しになる)。
```sh
$PY "$S/kymap.py" preview "$M" -o "$W/preview.png"          # 時刻は自動で選ばれる
$PY "$S/kymap.py" preview "$M" -o "$W/p2.png" --at 0,900,1800   # 自分で選ぶ(60 = 1秒)
```
開いて見て、直す。白線 = 立てる足場、点線 = すり抜け床、赤 = 危険、黄色の短い線 = 復活位置。見る点:
- 場面が変わる瞬間、危険が作動した瞬間、足場がいちばん離れた瞬間を必ず入れる
- 隣の足場まで、下の「跳べる距離」に収まっているか
- 危険が来たとき、逃げる先があるか

**跳べる距離(同梱キャラの実測):** 1回のジャンプで上へ 135〜180px。空中ジャンプも足すと約2倍。上下に並べる足場の間隔は 110〜140px が目安。横の切れ目は 150〜250px なら誰でも越えられ、500px を超えるなら途中に動く足場を置く。体の幅は約32px、高さは約80px なので、天井の下は 130px 以上空ける。

### agy / Nano Banana で描く場合

Antigravity CLI (agy) 内では利用可能な内蔵画像生成ツール（例 `generate_image`）を使う。Nano Banana が選べる場合はそれを使用する。ユーザーが明示したモデルが使えなければ、その旨を伝え勝手に切り替えない。下記の Codex CLI の呼び出しは不要。画像ツールの返した実ファイルを `$W` にコピーし、毎回開いて確かめる。文章で生成したと返っただけでは完了にしない。
- `scripts/codex_map.py` の FORMS の構図を使う。最初に遠景を横長・不透明で作り、足場や仕掛けにはその画像を画風・色の参考に添える。絵は1素材ずつ生成する。
- 透過できない足場と仕掛けは透明指定を “Solid flat chroma key background #ff00ff edge to edge, no shadow, no checkerboard.” に置き換える。素材にない色を使い、実際の背景色を測って下記の art の末尾に `--key "#ff00ff"` を付ける。遠景と透過済み画像には付けない。preview で縁の色残り・欠け・足場の高さを確認する。

### 3. 絵を作る
遠景1枚、足場1〜3種、仕掛け0〜4種。Codex CLI ならまとめて同時に作る(1枚2分前後。制限時間は10分にする):
```sh
$PY "$S/codex_map.py" "$W" --style "clockwork theater, deep blue and gold" bg:back "..." floor:stage "..." object:gear "..."
```
自分に画像生成ツールがあるなら、`codex_map.py` の `FORMS` の条件文を使って直接作る。説明は英語で、`"` は使わない。
開いて見て、次なら作り直す: 遠景の中央が細かくて人が埋もれる、遠景に足場らしい物がある、足場の上面が平らでない、文字が入っている。
```sh
$PY "$S/kymap.py" art "$W/back.png"  "$M" back bg        # 16:9 にそろえる
$PY "$S/kymap.py" art "$W/stage.png" "$M" stage floor    # 余白を切り、立つ線を絵の上端に合わせる
$PY "$S/kymap.py" art "$W/gear.png"  "$M" gear           # 余白を切る
```
足場の絵は幅に合わせて伸びる。横長の足場と短い足場で同じ絵を使わない。`map.json` に `image` を書き、preview を見直す。

### 4. 曲・音・動画を入れる(任意)
- **曲**: `$M/music/<名前>.mp3|ogg|wav|m4a` を置き、`music.battle` に名前を書く。前奏があるなら `loop` に戻り先(ミリ秒)。残り1ストックの終盤だけ別の曲にするなら `music.final`。曲がなければ標準の曲が鳴る。
  作るなら `$PY "$S/compose.py" 楽譜.json "$M/music/theme.wav"`(楽譜の書き方は `compose.py` の先頭)。16〜32小節、旋律・低音・太鼓の3つ以上を使う。旋律を自分で考え、知っている曲を写さない。**自分では聴けないので、出来は「未確認」とユーザーに伝える。**
- **音**: `$M/sounds/<名前>.wav`(4秒以下)。`zones` や `phases` の `sound` に書くと、作動した瞬間に鳴る。
- **動画の背景**: `$M/video/<名前>.mp4|webm|mov|gif` を置き、`layers` に `{"video": "名前", ...}`。1つまで、音は消え、くり返し再生される。軽くするため 960x540・24fps に変換される。**10〜20秒**の、始まりと終わりがつながる映像が向く。端末の負担が大きいので、動く絵(`frames` `drift` `spin`)で足りるならそちらを使う。動画の時刻は、端末の間でそろわない。仕掛けの合図に使わない。

### 5. 検査と採点
```sh
$PY "$S/kymap.py" check "$M"
$PY "$S/kymap.py" preview "$M" -o "$W/preview.png"
```
不合格なら、表示された理由のとおりに直す。合格したら、preview を開いて `references/rubric.md` を埋める。**Cが消えるまで直す。**

### 6. ファイルにして渡す

**最終検査後、`pack` の前に共有設定を確認する。** 新規作成で指定がなければ、ファイル納品・デスクトップ版ともに次の2択を必ず聞き、返答を待つ。未回答のまま「渡さない」に決めて進めない。

> このマップをほかの人に渡せるようにしますか？ 対戦に必要なデータは自動で送られます。ここで決めるのは、相手が自分用に保存してよいかです。
> 1. 渡さない
> 2. 渡せるようにする

`map.json` で選択肢1は `share` を削除、2は `"share": 1` にする。すでに希望が明確なら再質問せず反映する。既存作品の更新は変更指定がなければ現在の設定を維持する。他の人の作品を編集するときは、作者の許可を超えて共有範囲を広げない。

設定を変更したら `check` を再実行し、合格してから梱包する。

```sh
$PY "$S/kymap.py" pack "$M" -o "kyarabu/$ID.kymap"
```
版は、中身が変わっていれば自動で上がる。デスクトップ版への反映:
1. `check_content` に完成品の絶対パスを path として渡し、ゲーム側の合格を確認する。エラーなら登録しない。
2. `install_content` に同じ path と検査結果の hash を渡す。既存作品の更新依頼なら、最初に一覧で確認した hash と previous_hash が一致する場合だけ previous_hash も渡す。新規制作で旧版が見つかった場合や競合時は自動上書きしない。ログイン中は同期される。対戦や検索を勝手に中断しない。
3. installed と selected の両方を確認して反映を報告する。ゲーム画面の確認を頼まれたときは「つくる」で `preview_lobby` を使う。未対応時は未反映と明記し、手動の読み込み手順を案内する。

ユーザーに次を伝える:
- 最終的な共有設定（渡さない／渡せる）
- ファイルの絶対パス。未反映の場合だけロビー上の「マップ: 〇〇」ボタンを押し、「ファイルを追加」で読み込んで(ロビーにドラッグしてもよい)選ぶこと。部屋では作った人のマップが使われ、持っていない相手には自動で送られること
- どんな仕掛けがいつ起きるかを2〜3文、採点表、弱い点
- 対戦で試していないなら「手触りは未確認」と書く。**試していないことを確認済みと書かない。**

## 遊んだ後の調整
「危険が避けられない」→ `warn` を延ばす。「落ち着かない」→ `every` や `phases.time` を延ばす。「すぐ飛ばされる」→ `kb` を下げるか `blast` を広げる。「見づらい」→ 前景(`front`)を減らし、遠景を淡くする。もらった `.kymap` を直すときは `kymap.py unpack` で展開する(作った人の許可がある場合だけ)。
