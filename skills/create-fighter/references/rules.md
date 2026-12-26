# キャラの合格ルール

`kyara.py check` が合否を決める。相手のゲームも受信時に同じ検査をする。
完成形の数値例は `hayate.json`(速い・軽い)と `iwao.json`(遅い・重い)。
ここから数値を少し動かすのが早い。`hurt` は書かない(まとめツールが計算する)。
座標は画面px、足元中央が原点、右向き、y は上がマイナス。割り算はすべて切り捨て。

## 1. 画像

- PNG、RGBA 8bit、一辺512px以下。透明な背景に**右向き**で描く。最大80枚、合計1200万画素以下、ファイル全体4MB以下。
- `scale` は 10〜100。画面での画像の大きさ(px × scale / 100)は縦横とも300px以下。
- 不透明(alpha 128以上)な部分を「絵」とみなす。次はすべて画面pxでの条件。
  - `idle` の絵の高さは **50〜120px**、絵の下端は足元(origin)から上下8px以内
  - どの画像も、絵の縦横は260px以下、絵の面積は `idle` の40%以上
  - どの画像も、絵の左端は x=20 以下・右端は x=-20 以上、下端は y=-60〜60(足元から離しすぎない)
- 使っていない画像を入れない。画像名と id は英小文字・数字・`_`(画像名32字、id24字まで)。name は12字、author は24字まで。
- 512pxの画像は scale 30 だと画面で153px幅しかない。長く伸びる技は、origin を後ろ寄りに置くか、scale を40〜55にして余白を確保する。
- `poses` の画像も技の画像も同じ `scale` で表示される。全画像でキャラの体格を揃える。

### 音 (任意)

- `sounds/<名前>.wav` に置き、`character.json` の `sounds` で場面に割り当てる(場面の一覧は `format.md`)。
- 1つ **4秒以下**、合計 **20秒以下**。WAVならどの周波数でもよい(まとめるときに変換する)。強さの点数には影響しない。
- 音1秒は約43KB。画像と合わせて4MB以下にする。

### 技名

- 必殺技4つ (`special` `special_side` `special_up` `special_down`) には `title` に1〜12字の技名を付ける。ないと不合格。

## 2. 当たり判定 `boxes`

- 1技に1〜4個。各辺 8〜140px。左右は -160〜160、上下は -190〜40 の範囲内。面積の合計は 18000 以下。
- **絵より大きくてよい。** はみ出した範囲は、ゲームが光(`effect`)で描く。ただし `images.active` の絵から始まっていること。
  - 技の箱全体の面積の **4%以上**が、不透明な部分に直接重なる
  - 箱ごとに、面積の **60%以上**が、不透明な部分から縦横50px以内にある
- 斬撃などの効果を不透明に描けば、それも絵に含まれる。ただし、やられ判定も広がる。
- 地面を走って広がる攻撃は `wave`(衝撃波)で作る。スマッシュ、必殺技、`air_down` に付けられる。`air_down` では、技が出たあと着地した瞬間に出る(威力は元の約半分、着地の隙は16に増える)。`reach` 60〜180、`height` 12〜60、`sides` 1(前だけ)か2(両側)、`active` は5以上(`air_down` は不問)。
- `projectile` か `trap` の技と、当てない技(3b章)は `boxes` を省略できる。それ以外は必須。`throw_*` には書けない。

## 3. やられ判定 `hurt`(自動)

絵を上中下の3段に分け、各段で左右の端の8%ずつを削った四角形。大きく描けば当たりやすくなる。

## 3b. 必殺技の部品

各部品の動きは `format.md`。書いた項目はすべて必須で、組み合わせてよい。from〜to は `startup + active` まで(`counter` だけは `startup` まで)。

| 部品 | 範囲 | 点数 |
|---|---|---|
| `projectile` の追加 | gravity 10〜100、bounce 1〜5、homing 5〜60、back 1、pierce 1、blast 40〜160 | bounce×8 + homing + back 35 + pierce 25 + blast/3 |
| `trap` | size 16〜60、life 60〜900、arm 10〜120、blast 0か40〜160、remote 0/1 | 60 + size + life/15 + blast/2 + remote×25 − arm/2 |
| `charge` | max 20〜120、power 20〜150、store 0/1 | 威力×power/300 + store×30 |
| `armor` (スマッシュも可) | max 30〜250 | tick数×2 + max/5 |
| `counter` | scale 100〜200 | 40 + tick数×4 + scale/2 |
| `reflect` / `absorb` / `invincible` | absorb の heal 30〜150 | 40 + tick数×2 / 左 + heal/2 / tick数×5 |
| `wind` | reach 60〜260、height 30〜140、force ±60〜300 | force×active/25 + reach/5 |
| `tip` (投げとつかみ以外) | from 50〜140、scale 110〜160 | 威力×(scale−100)/250 |
| `rehit` | 3〜10 (activeより短く) | 途中のヒット数×(10 + damage/5) |
| `catch` | 8〜60 | 60 |
| `teleport` | 60〜360 (startup 6以上) | 距離/2 + (helpless がなければ 80) |
| `tether` | 80〜260 | 距離/4 |
| `inflict` | stun・freeze・bury 20〜70、sleep 20〜90、slow 60〜360、poison 60〜600 | time×5/4 (bury は time、slow は /4、poison は /5) |
| `buff` | power・speed・jump・heavy、time 120〜600 | time/3 + 40 |
| `heal` / `drain` / `recoil` | 20〜150 / 10〜100 / 10〜100 | heal×2+60 / drain×damage/100+20 / −recoil/3 |
| `body.hover` / `body.wall_jump` | 20〜150 / 1 | hover / 50 (体の点) |

- 一緒に使えない組: projectile と trap、teleport と motion、catch と rehit・counter、counter と charge・armor、buff と heal。
- `counter` `catch` `rehit` `tip` `wave` には `boxes` が必要。
- `teleport` `reflect` `absorb` `wind` `buff` `heal` のどれかがあれば、`boxes` のない「当てない技」にできる。そのときは damage・kb・growth・dir も書かない。

## 3c. 切りふだ `final` (任意)

`{"title": "技名", "kind": "rush / quake / beam / storm", "image": "画像名"}` だけを書く。威力と範囲は全キャラ同じで、点数に影響しない。書かなければ、横スマッシュの絵で `beam` を撃つ。`image` の決まりは1章と同じ。`art` (任意) は演出専用の絵の画像名で、512px以下なら画面での大きさや位置は問わない。ほかの場面には使えない。

## 3d. 画面に張り付く絵 `poses.splat` (任意)

上の場外へ飛ばされたとき、ときどき画面に張り付く演出に使う、1枚絵(正面でも背中向きでもよい)。512px以下なら大きさや位置は問わない。ほかの場面には使えない。なければ `hurt` を使う。

## 4. 数値の範囲

| 項目 | 範囲 | 項目 | 範囲 |
|---|---|---|---|
| weight | 70〜130 | startup | 2〜60 |
| walk | 200〜550 | active | 1〜30 |
| dash | 400〜950 (walk以上) | recovery | 5〜80 |
| air | 300〜700 | damage | 10〜250 |
| jump | 1000〜1700 | kb | 100〜900 |
| air_jumps | 1〜2 | growth | 0〜250 |
| gravity | 45〜90 | dir | 各 -100〜100、長さ90〜110 |
| fall | 900〜1900 | | |

- ジャンプの高さ `jump² / (gravity × 200)` は 110〜240px。
- `projectile`: vx 100〜1800、vy -800〜800、size 12〜60、y -120〜0、life 10〜120、飛距離 `vx × life / 100` は900px以下。
- `motion`: vx -1000〜2000、vy -2200〜1500。
- `grab`: 前方への届く距離は70px以下、startup 6以上、recovery 20以上。

## 5. 強い技には隙が必要

`威力 = damage + (kb + growth × 10) / 20`

| 条件 | 計算 |
|---|---|
| startup の最低 | `(威力 - 60) / 20` |
| recovery の最低 | `(威力 - 40) / 12` |

例: 威力250なら startup 9以上、recovery 17以上。投げは対象外だが、投げの威力は200以下。

## 6. 強さの予算

**体の点 + 全技の点 ≦ 4600**。技1つは **340点以下**、下限は20点(弱い技を作っても点は戻らない)。

- 体の点 = `weight×2 + dash/2 + walk/3 + air/2 + jump/10 + (air_jumps-1)×150 + (120 - idleの絵の高さ)×5`
- 投げの点 = 威力
- それ以外の技の点 = 次の合計
  - 威力
  - 箱があれば: `max(0, 左右の最大到達 - 70)` + `max(0, 上への最大到達 - 90) / 2` + `面積合計 / 200` + `active × 2`
  - wave があれば、上の「最大到達」に `reach` を、「面積合計」に `reach × height × sides` を含める
  - projectile があれば: `80 + vx × life / 1000 + size × 2`
  - motion があれば: `|vx| × active / 500` + 上昇分 `(-vy) / 10`(helpless なら `/ 20`)
  - 部品があれば 3b章の点
  - 隙による値引き: `- startup × 8 - recovery × 3`

`check` は合計点と技ごとの点を表示する。同梱の4体は約3600〜4100点。
