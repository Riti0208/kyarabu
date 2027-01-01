# KYARABU 制作プラグイン

対戦ゲーム [KYARABU](https://riti0208.com/kyarabu/) のオリジナルキャラとマップを、AIに作らせるスキルです。
絵の生成、判定、検査まで行い、ゲームに読み込めるファイル (`.kyara` / `.kymap`) を作ります。
マップは、動く足場、途中の変形、画面のスクロール、危険な仕掛けのほか、曲・音・画像・動画も入れられます。

## 入れ方

Codex・Claude Code・Antigravity CLI では、キャラとステージの制作スキル2つとゲーム連携用MCPが同じプラグインに入っています。前に入れた人の更新も、同じコマンドです。終わったら AI を起動し直してください。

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

制作には Python 3.10 以上と画像生成の手段が必要です。agy では内蔵の画像生成ツールで Nano Banana を使えます（利用できるモデルは環境によります）。キャラのポーズ表とステージの足場・仕掛けは単色背景からの切り抜きにも対応しています。Claude Code では画像生成ツールや `codex` コマンドを利用できます。

Windows では PowerShell でも同じコマンドで入ります。切り抜きから検査、ファイル作成までは、Windows PowerShell 5.1 で自動テストしています (絵の生成は未確認)。

## デスクトップ版で使う

キャラとマップの制作開始時に対応アプリを自動判定します。判定だけでゲームは起動しません。アプリが見つからない場合、旧版の場合、MCP が使えない場合はファイルで受け取れます。「Web版用」「ファイルだけ」と指定すれば判定もゲーム連携も省きます。

「氷の剣士を作ってゲームに入れて」「自作の時計塔ステージの足場を広くして」と頼めます。ゲームが閉じていると、一覧取得・検査・登録・書き出し時に起動します。対戦中や検索中の入れ替えはできません。ログイン中の変更は通常のゲーム内追加と同じように同期されます。

| MCPツール | 動作 |
|---|---|
| `desktop_status` | ゲームを起動せずに連携とCPU戦の可否を確認 |
| `list_content` | 所持作品と編集可否を表示 |
| `export_content` | 編集できる作品を一時フォルダに複製 |
| `check_content` | ゲームのルールで検査し、同じ作品の旧版を確認 |
| `install_content` | 検査した作品を追加・選択。更新には旧版のハッシュも必要 |
| `preview_lobby` | 「つくる」画面の画像をAIに返す。ほかの所持作品も写ります |
| `test_fighter` | 描画せずCPU対戦を計測 |

### CPU対戦を試す

対応版では、全落下のうち相手に撃墜点が付かなかった回数、各形態の発動・攻撃・差し替え技を使った試合数も確認できます。旧版で項目がない場合は未計測です。

「このキャラを100試合テストして」と頼むと、MCP の `test_fighter` が標準ステージで強いCPU同士を戦わせます。通常は4体と25試合ずつ、短縮版は5試合ずつです。乱数の種は固定で、同じ版で繰り返しても独立した追加試合にはなりません。相手別の勝率は人間同士の対戦結果を保証しません。キャラの調整やゲームへの登録は行いません。

Node.js 20以上と、CPUテスト対応のKYARABUが必要です。Macではアプリケーションフォルダ、Windowsでは `%USERPROFILE%\Games\KYARABU\Windows\KYARABU.exe` を探します。別の場所なら環境変数 `KYARABU_EXE` に実行ファイルの絶対パスを指定してAIを再起動してください。Macアプリ内の実行ファイルは `KYARABU.app/Contents/MacOS/KYARABU` です。Web版用のキャラ・マップ作成はMCPなしでも使えます。

## 使い方

1. 好きなフォルダで AI を開き、「KYARABU のキャラで、大きなハンマーを振り回す、のんびり屋のパンダを作って」のように頼む。マップなら「KYARABU のマップで、40秒ごとに形が変わる月夜のガラス工場を作って」
2. できたファイルを、キャラはゲームのロビーの「+ 追加」で、マップはロビー上の「マップ: 〇〇」ボタンの「ファイルを追加」で読み込む

作れるのは、オリジナルのキャラとマップか、権利者が許可しているキャラだけです。
