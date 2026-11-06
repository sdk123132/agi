import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
d = json.load(open(ROOT / "results/band_registry_20261107_v2.json", encoding="utf-8"))
bands = d["bands"]
decl = {int(k) for k in d["declared_bands"]}

rows = sorted((int(k), v) for k, v in bands.items() if int(k) in decl and int(k) >= 943000)
out = ["| 带 | 文档命中 | 文件名命中 | JSON 内容命中 | 首个样例 |", "|---|---|---|---|---|"]
for k, v in rows:
    s = v["sample"][0] if v["sample"] else ""
    out.append("| %d | %d | %d | %d | %s |" % (k, v["doc_hits"], v["filename_hits"], v["json_hits"], s))
out.append("")
out.append("ROWS=%d" % len(rows))
(ROOT / "docs/_scratch_181_table.md").write_text("\n".join(out), encoding="utf-8")
print("rows=%d" % len(rows))
