# KYARABU キャラ作成スキル

ブラウザ対戦ゲーム [KYARABU](https://kyarabu.riti0208daichizaki.workers.dev) のオリジナルキャラを、AIに作らせるスキルです。
絵の生成、当たり判定、強さの検査まで行い、ゲームに読み込める `.kyara` ファイルを1つ作ります。

## 入れ方

Codex:

```sh
codex plugin marketplace add Riti0208/kyarabu
codex plugin add kyarabu@kyarabu
```

Claude Code:

```sh
claude plugin marketplace add Riti0208/kyarabu
claude plugin install kyarabu@kyarabu
```

ほかの AI: `skills/create-fighter` フォルダを、その AI のスキル置き場に入れてください (動作は未確認)。

必要なもの: Python 3.10 以上と、画像を生成する手段。Codex は自分で描けます。Claude Code は `codex` コマンドを呼んで描かせます。

Windows では PowerShell でも同じコマンドで入ります。切り抜きから検査、ファイル作成までは、Windows PowerShell 5.1 で自動テストしています (絵の生成は未確認)。

## 使い方

1. 好きなフォルダで AI を開き、「KYARABU のキャラで、大きなハンマーを振り回す、のんびり屋のパンダを作って」のように頼む
2. できた `.kyara` を、ゲームのロビーの「+ 追加」で読み込む

作れるのは、オリジナルキャラか、権利者が許可しているキャラだけです。
