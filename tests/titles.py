"""テスト用。見本にない必殺技の名前を入れる。"""
import json, sys
with open(sys.argv[1], encoding="utf-8") as f: d = json.load(f)
for m in ("special", "special_side", "special_up", "special_down"): d["moves"][m].update(title="ためし技", about="ためしの説明。")
with open(sys.argv[1], "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=2)
