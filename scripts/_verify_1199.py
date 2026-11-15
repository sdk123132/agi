"""Read-only verification for docs/1199 (v8): D1-D5 hits, old-version bytes, artifact paths."""
import io
import re
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
v8 = ROOT / "docs" / "1199_论文手稿v8_参考文献补全_Huang2019身份语境确认.md"
t = v8.read_text(encoding="utf-8")

print("=== D1-D5 关键字符串命中 ===")
checks = {
    "D1 [1]副标题": "A Survey and an Implementation Roadmap for Belief Change" in t,
    "D1 [1]刊名on": "The European Journal on Artificial Intelligence" in t,
    "D1 [1]卷期39(4)": "39(4), November 2026" in t,
    "D1 [1]期页码691-947": "691–947" in t,
    "D1 [1]编号不符标注": "编号月份(2608=8月)与提交日期(5月)不符" in t,
    "D2 [12]标题": "Causal Discovery and Forecasting in Nonstationary Environments with State-Space Models" in t,
    "D2 [12]四作者": "Huang, Zhang, Gong & Glymour (2019)" in t,
    "D2 [12]PMLR页码": "PMLR 97:2901–2910" in t,
    "D2 [12]身份语境确认": "身份经 v1(docs/1119)/v2(docs/1121) 原始引用语境" in t,
    "D3 [7]副标题": "Causality: Models, Reasoning, and Inference" in t,
    "D3 [7]ISBN": "9780521895606" in t,
    "D4 [11]MIT Press": "Building Problem Solvers*. **MIT Press**" in t,
    "D4 [11]ISBN": "9780262061575" in t,
    "D5 §2.3机制对照": "参数化状态空间 + 概率推断，本文是符号主张 + 离散反例" in t,
}
allok = True
for k, v in checks.items():
    print(("OK " if v else "MISS ") + k)
    allok = allok and v
print("D1-D5 ALL HIT:", allok)

print("\n=== 旧版八版字节数 ===")
old = {
    "1116": 14276, "1119": 16955, "1121": 21296, "1161": 21310,
    "1173": 20426, "1181": 24699, "1191": 24025, "1195": 30335,
}
for num, expect in old.items():
    hits = list((ROOT / "docs").glob(num + "_*"))
    if not hits:
        print(f"{num}: NOT FOUND")
        allok = False
        continue
    b = hits[0].stat().st_size
    status = "UNCHANGED" if b == expect else f"CHANGED expect={expect}"
    print(f"{num}: {b} {status}")
    if b != expect:
        allok = False

print("\n=== 附录A产物路径核实 ===")
paths = re.findall(r"`(results/[^`]+\.json)`", t)
missing = [p for p in paths if not (ROOT / p).exists()]
print(f"产物引用 {len(paths)} 条，缺失 {len(missing)}")
for m in missing:
    print("MISSING:", m)
    allok = False

print("\n=== 总判定 ===")
print("v8_written_refs_completed" if allok else "v8_partial")