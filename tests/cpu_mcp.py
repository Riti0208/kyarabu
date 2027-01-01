"""KYARABU_EXE must point to a CPU-test capable desktop build."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
fighter = Path(sys.argv[1]).resolve()
digest = hashlib.sha256(fighter.read_bytes()).hexdigest()
config = json.loads((root / ".mcp.json").read_text())["mcpServers"]["kyarabu"]
assert config["args"][-1] == json.loads((root / ".codex-plugin/plugin.json").read_text())["version"]
args = [a.replace("${CLAUDE_PLUGIN_ROOT}", str(root)) for a in config["args"]]
proc = subprocess.Popen([config["command"], *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        encoding="utf-8", text=True)

def call(method, params):
    msg = dict(jsonrpc="2.0", id=1, method=method, params=params)
    proc.stdin.write(json.dumps(msg) + "\n")
    proc.stdin.flush()
    return json.loads(proc.stdout.readline())["result"]

def test(**kwargs):
    return call("tools/call", dict(name="test_fighter", arguments=dict(path=str(fighter), **kwargs)))

try:
    assert "tools" in call("initialize", dict(protocolVersion="2025-06-18"))["capabilities"]
    proc.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
    assert call("tools/list", {})["tools"][0]["name"] == "test_fighter"
    assert test(games=0)["isError"]
    report = test(games=20)["structuredContent"]
    assert report["hash"] == digest == hashlib.sha256(fighter.read_bytes()).hexdigest()
    assert report["games"] == 20 == report["wins"] + report["losses"] + report["draws"]
    assert len(report["matchups"]) == 4
    assert all(row["games"] == 5 for row in report["matchups"])
    for key in ("wins", "losses", "draws", "timeouts", "falls", "uncredited_falls"):
        assert report[key] == sum(row[key] for row in report["matchups"])
    for row in [report, *report["matchups"]]:
        assert 0 <= row["uncredited_falls"] <= row["falls"] <= 3 * row["games"]
        for form in row["forms"]:
            assert 0 <= form["games_variant"] <= form["games_attacked"] <= form["games_active"] <= row["games"]
        for count in row.get("token_usage", {}).values():
            assert 0 <= count <= row["games"]
    for i, form in enumerate(report["forms"]):
        for key in ("games_active", "games_attacked", "games_variant"):
            assert form[key] == sum(row["forms"][i][key] for row in report["matchups"])
    for key, count in report.get("token_usage", {}).items():
        assert count == sum(row["token_usage"][key] for row in report["matchups"])
    print("MCP CPU OK", report["elapsed_ms"], "ms")
finally:
    proc.stdin.close()
    proc.wait(timeout=10)
