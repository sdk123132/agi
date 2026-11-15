"""Read-only verification for docs/1195 (v7): C1-C6 hits, old-version bytes, artifact paths."""
import io
import re
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
v7 = ROOT / "docs" / "1195_论文手稿v7_三上游核实_VisualPredicator部分重叠承认_引用升级.md"
t = v7.read_text(encoding="utf-8")

print("=== C1-C6 关键字符串命中 ===")
checks = {
    "C1 VisualPredicator划界行": "VisualPredicator" in t and "best-so-far" in t,
    "C1 独有增量精确表述": "可作废认证 + 逐条接受/回滚 journal + 可审计硬约束" in t,
    "C2 接受-拒绝非首创(摘要)": "接受-拒绝逻辑亦非首创" in t,
    "C2 划界依据per-proposal": "per-proposal 审计记录" in t,
    "C2 支持撤回触发作废": "支持撤回触发作废" in t,
    "C3 Silver2023更早来源": "更早一手来源 Silver 2023" in t or "更早一手来源" in t,
    "C4 [14]升级一手": "[一手全文 §1–§6" in t,
    "C4 衰减因子0.995": "0.995" in t,
    "C4 alpha=1": "α=1" in t or "α 均为 1" in t,
    "C4 UIST DOI": "10.1145/3586183.3606763" in t,
    "C4 检索加权非证据作废": "检索加权，非证据 TTL/作废" in t or "检索加权，不是证据 TTL" in t,
    "C5 [20]Chitnis IROS页码": "IROS 2022, pp. 4166–4173" in t,
    "C5 [21]Silver AAAI卷期": "37(10), 12120–12129" in t,
    "C5 [21]DOI": "10.1609/aaai.v37i10.26429" in t,
    "C5 [22]VisualPredicator ICLR": "ICLR 2025 (Spotlight)" in t,
    "C6 外生过程缺口维持": "不建模外生自主过程与随机延迟" in t,
}
allok = True
for k, v in checks.items():
    print(("OK " if v else "MISS ") + k)
    allok = allok and v
print("C1-C6 ALL HIT:", allok)

print("\n=== 旧版七版字节数 ===")
old = {
    "1116": 14276, "1119": 16955, "1121": 21296, "1161": 21310,
    "1173": 20426, "1181": 24699, "1191": 24025,
}
for num, expect in old.items():
    hits = list((ROOT / "docs").glob(num + "_*"))
    if not hits:
        print(f"{num}: NOT FOUND")
        allok = False
        continue
    b = hits[0].stat().st_size
    status = "UNCHANGED" if b == expect else f"CHANGED expect={expect}"
    print(f"{num}: {b} {status}  ({hits[0].name})")
    if b != expect:
        allok = False

print("\n=== 附录A产物路径核实 ===")
paths = re.findall(r"`(results/[^`]+\.json)`", t)
missing = []
for p in paths:
    if not (ROOT / p).exists():
        missing.append(p)
print(f"产物引用 {len(paths)} 条，缺失 {len(missing)}")
for m in missing:
    print("MISSING:", m)
    allok = False

print("\n=== 总判定 ===")
print("v7_written_corrections_applied" if allok else "v7_partial")