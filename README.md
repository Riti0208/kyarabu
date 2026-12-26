# KYARABU キャラ・マップ作成スキル

ブラウザ対戦ゲーム [KYARABU](https://kyarabu.riti0208daichizaki.workers.dev) のオリジナルキャラとマップを、AIに作らせるスキルです。
絵の生成、判定、検査まで行い、ゲームに読み込めるファイル (`.kyara` / `.kymap`) を作ります。
マップは、動く足場、途中の変形、画面のスクロール、危険な仕掛けのほか、曲・音・画像・動画も入れられます。

## 入れ方

前に入れた人の更新も、同じコマンドです。終わったら AI を起動し直してください。

Codex:

```sh
codex plugin marketplace add Riti0208/kyarabu
codex plugin marketplace upgrade kyarabu
codex plugin add kyarabu@kyarabu
```

Claude Code:

```sh
claude plugin marketplace add Riti0208/kyarabu
claude plugin marketplace update kyarabu
claude plugin install kyarabu@kyarabu
claude plugin update kyarabu@kyarabu
```

Antigravity CLI:

```sh
agy plugin install https://github.com/Riti0208/kyarabu
```

ほかの AI: `skills/` の `create-fighter` と `create-map` フォルダを、その AI のスキル置き場に入れてください (動作は未確認)。

必要なもの: Python 3.10 以上と、画像を生成する手段。Codex と Antigravity は自分で描けます (Antigravity は、導入と絵の生成、切り抜きまで確認済み。1体を通しで作るのは未確認)。Claude Code は `codex` コマンドを呼んで描かせます。

Windows では PowerShell でも同じコマンドで入ります。切り抜きから検査、ファイル作成までは、Windows PowerShell 5.1 で自動テストしています (絵の生成は未確認)。

## 使い方

1. 好きなフォルダで AI を開き、「KYARABU のキャラで、大きなハンマーを振り回す、のんびり屋のパンダを作って」のように頼む。マップなら「KYARABU のマップで、40秒ごとに形が変わる月夜のガラス工場を作って」
2. できたファイルを、ゲームのロビーの「+ 追加」で読み込む。マップは、ロビー上の「マップ: 〇〇」ボタンで選ぶ

作れるのは、オリジナルのキャラとマップか、権利者が許可しているキャラだけです。
