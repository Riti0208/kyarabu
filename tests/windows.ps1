# SKILL.md の PowerShell の準備をそのまま実行し、仮の絵で最後まで通す。日本語と空白を含むフォルダで行う。
$ErrorActionPreference = "Stop"
function Check($what) { if ($LASTEXITCODE -ne 0) { throw "失敗: $what ($LASTEXITCODE)" }; Write-Host "ok  $what" }
Write-Host "PowerShell $($PSVersionTable.PSVersion)"
$repo = (Resolve-Path "$PSScriptRoot/..").Path
$env:SKILL_DIR = "$repo\skills\create-fighter"
$work = "$env:TEMP\キャラ 作り"
New-Item -ItemType Directory -Force $work, "$work\bin" | Out-Null
Set-Location $work
$text = Get-Content -Raw -Encoding UTF8 "$env:SKILL_DIR\SKILL.md"
$setup = [regex]::Match($text, '(?s)```powershell\r?\n(.*?)```').Groups[1].Value
$setup = $setup.Replace('C:\path\to\create-fighter', $env:SKILL_DIR).Replace('your_id', 'panda')
. ([scriptblock]::Create($setup))
Check "準備"
$env:FAKE_PY = "$work\kyarabu\.py\Scripts\python.exe"
Set-Content -Encoding ASCII "$work\bin\codex.cmd" "@`"%FAKE_PY%`" `"$repo\tests\fake_codex.py`" %*"
$env:PATH = "$work\bin;$env:PATH"
& $PY "$S/codex_sheet.py" ref "$W" "a sleepy panda パンダ"; Check "基準の絵"
& $PY "$S/codex_sheet.py" sheet "$W" a "(1) パンダ; (2) b" b "(1) パンダ" c "(1) パンダ" d "(1) パンダ"; Check "ポーズ表4枚"
& $PY "$S/sprites.py" view "$W/a.png"; Check "目盛り"
& $PY "$S/sprites.py" cut "$W/cells.json" "$C" --base "$R/hayate.json"; Check "切り抜き"
& $PY "$repo/tests/titles.py" "$C/character.json"; Check "技名"
& $PY "$S/sprites.py" grid "$C" -o "$W"; Check "確認用の絵"
& $PY "$S/kyara.py" check "$C"; Check "検査"
& $PY "$S/kyara.py" preview "$C" -o "$W/preview.png"; Check "見本"
& $PY "$S/kyara.py" pack "$C" -o "kyarabu/$ID.kyara"; Check "まとめ"
& $PY "$S/kyara.py" check "kyarabu/$ID.kyara"; Check "できたファイルの検査"
$json = Get-Content -Raw -Encoding UTF8 "$C/character.json" | ConvertFrom-Json
if (-not $json.uid -or $json.version -ne 1) { throw "uid か version がない" }
Write-Host "すべて成功"
