# キャラデータ `character.json` (format 2)

数値はすべて整数。座標はキャラの足元中央が原点、右向き、y は上がマイナス、単位は画面px (画面は1280x720)。

```jsonc
{
  "format": 2, "id": "hayate", "name": "ハヤテ", "author": "sample", "color": "#3fc1ff",
  "scale": 30,                       // 画像1pxを何%で表示するか
  "body": {"weight": 88, "walk": 380, "dash": 700, "air": 520, "jump": 1420, "air_jumps": 1, "gravity": 62, "fall": 1350},
  "images": {"idle": {"origin": [256, 480]}},   // 名前 -> 画像内の足元中央(画像px)。実体は images/<名前>.png
  "poses": {"idle": "idle", "walk": "walk", "jump": "jump", "hurt": "hurt", "shield": "shield"},
  "moves": {
    "jab": {"startup": 3, "active": 3, "recovery": 8, "images": {"active": "jab"},
            "boxes": [[10, -48, 48, 26]], "damage": 30, "kb": 280, "growth": 45, "dir": [90, -43]}
  }
}
```

- `license` は任意のライセンス・利用条件。改行を含め500字まで。例 `"license":"動画配信可。再配布時は作者名を記載してください。"`。空欄なら表示しない。`share` とは独立しており、対戦相手にも渡る。公開ページで編集すると以後の配布ファイルに反映される。手元の原本と保存済みのコピーは変わらない。
- `showcase` は「みんなのキャラ」初回公開用の任意の下書き。各項目も任意。例 `"showcase":{"tagline":"夜明けを運ぶ、一番列車。","bio":"空の鉄道を守る車掌。切符を飛ばして相手の足を止める。","tags":["空","遠距離"],"cover":"gallery_cover"}`。
  - `tagline` は1〜36字、`bio` は1〜120字。`tags` は最大5個の配列。各1〜16字で空白・カンマ・読点・#を含めない。`origin` は公開用HTTPS URL（512字以内、認証情報・ポートなし）、`x_handle` は英数字とアンダースコアで1〜15字、@なし。
  - `cover` は固定名 `gallery_cover`。`images.gallery_cover` に `{"origin":[0,0]}` を登録し、背景込みの512×288 RGBA PNGを同梱する。ほかのポーズ・技・配色と共有不可。画像枚数・画素・容量の上限に含む。`hurt` は空配列。
  - 全項目がファイル内に残り、対戦相手や受取人にも渡る。公開許可は従来どおり `share` で決める。公開済みの同一ファイルはサーバー上の編集内容を優先する。`restore` は下書きを維持し、`remix` は元作者の下書きと専用絵を外す。
- 速度は 1tick(1/60秒) あたり 1/100px。`damage` は 0.1%。`dir` は長さがほぼ100の向き。
- `poses` 必須: idle walk jump hurt shield。任意: run fall crouch ledge dodge win portrait splat entrance taunt。
  代わり: run→walk, fall→jump, crouch→shield, ledge→jump, dodge→shield, win→idle, portrait→idle, splat→hurt, entrance→win か idle。
  `taunt` は地上で静止中に出せる1秒間のアピール。1キャラにつき専用絵1枚。指定がなければボタンを押してもポーズ変更や演出は発生しない。通常の立ち姿と足元・体格を揃える。移動・技・被弾で解除され、当たり判定は待機時のまま。
  ledge は、絵の上端(伸ばした手)が崖の角の高さに来るよう自動で下げて表示する。横は origin の x が崖の角のすぐ外に来るので、手が origin の真上か少し前になる値にする。
  `portrait` はキャラ選択と紹介用の絵。対戦時の待機と同じ頭身・衣装にし、登場ポーズと別に指定できる。
  `splat` は画面に張り付いた絵。演出だけに使い、大きさの検査をしない代わりに、ほかの場面には使えない。`entrance` は登場ポーズで、同じ扱い。
- `moves` 必須 (22): jab dash_attack / tilt_side tilt_up tilt_down / smash_side smash_up smash_down /
  air_neutral air_front air_back air_up air_down / special special_side special_up special_down /
  grab / throw_front throw_back throw_up throw_down。この順番を番号として使う。
- 技の `images.active` は必須。`startup` と `recovery` は任意 (無ければ active を使い、描画側で変形する)。投げは他の技の画像を使い回してよい。
  `projectile` か `trap` の技は `images.shot` (弾・罠の絵) と `images.boom` (爆発の絵) も書ける。決まりは `rules.md` の1b章。
- `boxes` は1〜4個の [x, y, w, h]。飛び道具だけの技は省略可。throw_* は boxes なし。grab は damage/kb/growth/dir なし。
- 任意項目 (`wave` `effect` `armor` `tip` 以外は special* だけ):
  - `wave`: {"reach", "height", "sides"} 地面を走る衝撃波。スマッシュ、必殺技、`air_down`(着地時に出る)だけ。`active` の間に reach まで広がり、`boxes` に加えて当たる。地上でだけ出て、足場の端で止まる。`sides: 2` は両側に出て、相手を外側へ飛ばす
  - `effect`: `none` `slash` `rise` `thrust` `burst` `steam`（突進と命中時の蒸気）。省くと技の種類から自動で決まる。`game/view/fx.gd` が `boxes` の大きさに合わせて描くので、判定には影響しない(投げとつかみには書けない)
  - `title`: 技名、1〜12字。**新しく作るキャラでは4つとも必須** (`check`・`pack` が求める)。名前のない古いファイルも読み込める
  - `about`: 遊ぶ人向けの説明、1〜60字。`title` と同じく4つとも必須で、`final` にも必須。ない古いファイルも読み込める
  - `projectile`: {"vx","vy","size","y","life"} (startup直後に発射。技の damage/kb/growth/dir を使う)
  - `motion`: {"vx","vy"} (active中の移動)
  - `helpless`: 1 (空中で終わると着地まで行動不能)
- **必殺技の部品** (任意。範囲と組み合わせは `rules.md` の3b章)。from〜to は技の開始からの tick:
  - `projectile` の追加項目: `gravity` 落ちる / `bounce` 床ではねる回数 / `homing` 上下に追う / `back`:1 往復する。帰りは威力が半分で、行きで当たった相手には当たらない / `pierce`:1 貫通 / `blast` 当たると爆発(直径)
  - `trap`: {"size","life","arm","blast","remote"} 足元に置く。`arm` tick 後から作動。敵の打撃で壊れる。`remote`:1 は同じ技をもう一度出すと爆発(1個まで)、0 は触れると発動(2個まで)
  - `charge`: {"max","power","store"} 必殺技ボタンの長押しで、威力が最大 +power%。`store`:1 はガードで溜めを保存できる
  - `armor`: {"from","to","max"} その間、威力 max 以下の攻撃ではひるまない(スマッシュにも付けられる)。つかみは通る
  - `counter`: {"from","to","scale"} その間に攻撃を受けると無傷で `active` に入り、受けた威力の scale% で返す。受けなければ攻撃は出ない
  - `reflect` `invincible`: {"from","to"} / `absorb`: {"from","to","heal"}
  - `wind`: {"reach","height","force"} ダメージなしで押す。マイナスなら引き寄せる
  - `rehit`: 間隔 tick。最後以外は小さく当てて自分と一緒に運ぶ / `catch`: つかんで持つ tick。ガードを崩し、終わると技の威力で飛ばす
  - `teleport`: 距離px。消える瞬間に倒している方向(なければ上必殺技は上、ほかは前)へ / `tether`: 空中で、崖までこの距離ならつかまる
  - `inflict`: {"kind","time"} stun freeze bury sleep は動けない(連打で早く抜け、直後は再びかからない。bury は地上の相手だけ)、slow poison、seal（60〜120 tick 減速し、最初の60 tickは必殺技と再起爆を封じる。切り札は使用可）
  - `buff`: {"kind","time"} power speed jump heavy / `heal` / `drain` 与えた分の回復% / `recoil` 自分へのダメージ。buff と heal は続けて使えない
  - `dart`: 速さ。倒している方向(8方向。なければ上必殺技は上、ほかは前)へ、`active` の間まっすぐ突進する。進む距離は `dart × active / 100` px。`boxes` は向きに合わせて回らないので、体を囲むように置く。空中では、着地するまで2回目から4割の速さになる
  - `strike`: {"x","w","h","delay"} 離れた場所の地面から上へ、幅 w・高さ h の範囲に落ちる攻撃。`x` px 前に、`delay` tick の予告のあと当たる(技の damage/kb/growth/dir を使う)。任意で `foe`:1 前後 x px 以内の相手の足元を狙う(場所は撃った瞬間に決まり、追わない)、`count` 落とす数、`step` 2個目からずらす px、`every` その間隔 tick、`look` 見た目 `pillar` 光の柱(標準) `bolt` 雷 `rock` 岩 `burst` 爆発。`images.shot` は落ちてくる物、`images.boom` は落ちた瞬間の絵
  - `carry`: {"vx","vy","x","y","turn","spin","front","land"} `catch` でつかんだ相手を抱えて動く。`vx` `vy` つかんだ瞬間の速度、`x` `y` 相手の足元を持つ位置、`turn` 相手の絵を回す角度(180 で逆さ、90 で前へ寝かせる)、`spin` 1tick ごとに回す角度、`front`:1 相手を手前に描く、`land`:1 着地した瞬間に叩きつける(0 なら `catch` の時間が来たら放す)。相手の絵は `hurt` を使うので、追加の絵は要らない。場外に近づくか、足場のない所で足場より100px下に落ちたら、自動で離す(道連れはできない)
  - `next`: 追加入力の段の一覧。攻撃が出終わってから隙が終わるまでに必殺技ボタンを押すと、隙を打ち切って次の段が出る。1段は {"step": 2〜4, "way", "startup","active","recovery","images","boxes","damage","kb","growth","dir"}。`way` は押すときの方向 `any` `side` `up` `down` で、同じ step に並べると枝分かれする(合う方向がなければ `any`)。`hit`:1 は、前の段が当たったときだけ出る。ほかに `effect` `helpless` `motion` `dart` `wave` `armor` `invincible` `tip` `rehit` `catch` `carry` `drain` `inflict` を付けられる。もとの技か段のどちらかに `helpless` があれば、空中で終わると行動不能
  - `motion.vy` がプラスなら急降下。着地で隙ができ、`wave` があれば衝撃波を出す
- `tip`: {"from","scale"} 相手が横に from px 以上離れていれば威力が scale%。つかみと投げ以外のすべての技
- `body` の任意項目: `hover` ジャンプ長押しで浮ける tick、`wall_jump`:1 足場の側面で外へ弾くと跳べる、`air_power` 空中ジャンプの速さ(`jump` に対する%)。2回目からは4ずつ下がる。`air_jumps` が3以上なら必須
- `final` (任意): 切りふだ。{"title": 1〜12字, "about": 1〜60字, "kind", "image": 画像名}。kind は `free` 攻撃 `hits`・移動 `moves` を自分で並べる(標準)、`rush` 突進して乱舞、`quake` 足場の上すべてが噴火、`beam` 前方を貫く、`storm` 周りを巻き込む、`shot` 曲げられる大きな弾、`fly` 飛び回って体当たり、`aim` 狙って3発撃つ、`doom` ダメージがたまった相手を即撃墜。
  任意で、演出 `show` (合図の一覧)、全員が止まる長さ `cut` (tick)、光の色 `color` を付けられる。`power` `size` `speed` (%) と `delay` (tick) を付けて調整できる。範囲と合計の上限は `rules.md` の3c章。元の強さは `Sim.FINALS` と `*_BLOW` で全キャラ共通。技の点数には数えない。`image` は撃っている間の姿。`art` (任意) は演出だけに使う大きな絵で、なければ `image` を拡大する。`effect` (任意) はビームや弾、爆発の絵。`final` ごと省くと、横スマッシュの絵の `beam` になる。
- `sounds` (任意): 場面 -> 音の名前。実体は `sounds/<名前>.wav`。同じ音を複数の場面に使ってよい。例 `{"join": "bell", "smash_side": "shout"}`。
  場面は技の名前22種と `join` (参戦) `win` (勝利) `hurt` (9%以上の攻撃を受けた) `ko` (撃墜された) `jump` `taunt` (アピール) `final` (切りふだ)。
  `sounds.taunt` は `poses.taunt` のアピールが始まったときに1回だけ鳴る。専用絵がないと発動せず、音声を省略すると無音。
  標準の効果音に重ねて鳴る。1人につき同時に1音で、次の音が来たら前の音は止まる。
- `uid` (任意): キャラのUUID。`version` (任意): 1〜9999、なければ1。どちらも `kyara.py pack` が書く。中身が変わると version が上がる。
- 「みんなのキャラ」はコード限定も含め、初回公開に成功したアカウントを `uid` ごとに登録する。作者の本人確認は行わない。取り下げ・版更新・端末変更では登録を維持し、アカウントのサーバーデータ消去時に解除。旧ファイルで `uid` がなければファイルの SHA-256 単位。受け取り履歴もファイル単位で同期する。移行前の公開は残っている掲載の古い順（同時刻ならコード順）に登録し、重複した既存ページは自動削除しない。
- `share` (任意): 1 = 対戦相手がもらってよい、2 = 改造もしてよい。なければどちらも不可。改造したファイルを止める力はなく、作者の意思表示。
- `base` (任意): 改造元の {"uid","name","author"}。`kyara.py remix` が書く。
- 同じキャラかどうか: `hash` が同じなら同じもの。違っていても、`uid` と `author` が同じで `version` が違えば、同じキャラの別の版。
  それ以外 (他の人の改造など) は別のキャラ。対戦では常に `hash` で照合する。
- `hurt`: 画像名 -> 1〜3個の [x, y, w, h]。**まとめツールが画像から自動計算して書き込む**。作者は書かない。

### 条件付きの形態変化（任意）

対戦計算 v31 以降で使える。`character.json` 直下の `forms` に最大3個の形態を並べる。例は残り1ストックかつ6回以上命中で1度だけ覚醒し、10秒間は移動速度120%、その後3秒間は75%になる。60 tick が1秒。疲労の間は通常技に戻る。

```json
"forms": [
  {
    "name": "雷光覚醒", "when": {"hits": 6, "stocks": 1},
    "duration": 600, "speed": 120, "tint": "#b3e8ff",
    "fatigue": {"duration": 180, "speed": 75}
  }
]
```

専用の配色は `skin`（既存の `skins` の1始まりの番号）を指定する。例えば髪の部分をマスクして白にした配色を使える。帯の色と全身の明るさを調整する `tint` は任意で併用できる。各RGB成分を0〜1に正規化して0.5を加え、描画色に掛ける。

対戦計算 v37 以降で `duration: -1` を指定すると、発動後は回復などで条件から外れてもストックを失うまで持続する。復帰後は再び条件を満たすと発動する。この場合は `fatigue` を使えない。

通常必殺・横必殺・上必殺・下必殺は、形態内の `moves` に変更する技だけを完全な技定義で書く。弾を雷に変える例は3g章を参照。元の技からの項目の引き継ぎはない。発動条件、効果と点数の詳細は `rules.md` の3g章に従う。

### スキン（任意）

通常絵に最大7種類を追加できる。色1は通常絵、色2〜8は順に `skins[0]`〜`skins[6]`。キャラを選ぶと空き色を割り当て、空きがなければ通常色を使う。手動では同じ色も選べる。同じ絵を使う選手には対戦中に席色の縁が付く。例では idle のみを変更する。

```json
"skins": [
  {"masks":{"idle":"idle_mask"}, "colors":["#2060ff","#ffee50"]},
  {"replace":{"idle":"idle_coat"}},
  {"replace":{"idle":"idle_coat"}, "masks":{"idle":"coat_mask"}, "colors":["#35dd83"]}
]
```

- 追加は1〜7種類。キーはポーズ名ではなく通常の画像名。指定のない絵は通常のまま。全身の衣装なら全ポーズ、技、登場、勝利、顔絵も対応させる。
- 素材も `images` に登録し、元絵と同じ縦横・origin にする。素材名は通常絵と分け、同じ元絵のスキン間で再利用できる。全体で通常80枚、素材込み320枚、1200万画素、16MB以内。JSONは64KiB以内。1枚の上限は512×512pxで、必要な余白だけ残す。
- `replace` で衣装の絵を差し替える。アルファ128以上の領域の共通部分が和集合の80%以上になるよう体格とポーズを揃える。判定はすべて通常絵から計算する。
- `masks` は差し替え後に適用。RGBAの赤・緑・青で最大3部位を塗り分け、`colors` に同じ順で1〜3色を #RRGGBB で指定。最も強いチャンネルを使い、指定色に元絵の明度（RGBの最大値）を掛ける。強度はチャンネル値と不透明度の積。黒・透明・色未指定の部位は変更しない。肌や目など変えたくない場所は透明にし、境界も確認する。元絵の透明度は維持する。

