"""docs/1398 wrap-up: prepend docs_cursor (history preserved)."""
from pathlib import Path

R = Path(__file__).resolve().parents[1]
p = R / "auto-state-agi.md"
lines = p.read_text(encoding="utf-8").split("\n")

NEW = (
    "docs_cursor: 1398（**1397+1398 = 门禁假漂移归因与快照修法（chain，工具纪律，零新带零新世界）判 **A1_snapshot_fixes**。"
    "**门禁终于落盘（16:07 启动约 29 分钟）：6 红**，新红＝**prereg criteria 判 drift YES**，另 tests 两项失败（test_x4_zero_drift／test_l6_strict_exit_zero_when_clean），其余四红为已知待 owner 项。"
    "**归因：是我自己造成的不是缓存缺陷**——sweep 为零漂移调两次、每次重新 discover 扫 docs/，而**门禁跑的 29 分钟里我在持续写新预注册**（1390→1392→1394→1395→1397），文档集 **15→16→18** ⇒ 两次 discover 不同 ⇒ counts 不等 ⇒ 判漂移。"
    "**这是「测量期间改动被测对象」**；1374 缓存按内容哈希本身正确**已排除**（本轮单独复跑 drift no、连调 discover 两次 18/18 相等）。"
    "**修法**：main 先 discover 一次得快照，两遍 sweep 复用同一 rows（deepcopy 隔离）；新增 `--rescan` 退回原行为；**零漂移语义回归本意＝同一输入两次计算是否一致，而非两次扫描之间世界是否变了**；不改判据不放宽门禁不跳过 schema。"
    "**验证三条全达标**：快照版在中途新增文档下 **drift False**；**`--rescan` 成功复现原漂移 drift True（counts 18→19）**——这条是关键，不能复现则归因不成立；**回归三病理 3/3 RED 不变**。"
    "**契约锁 3 条全过**（tests/test_prereg_sweep_snapshot_contract.py）：L1 快照免疫／L2 rescan 必须复现漂移／L3 回归地板不变。"
    "**另两项 tests 失败同源现已消失**：修后单独复跑 test_x4_zero_drift 与 test_l6 均通过 ⇒ **不是三个独立缺陷，是一个流程问题的三处表现**。"
    "**⚠真正教训：门禁必须在静止工作区上跑。这是本循环第三次同类自伤**——1374 给两遍产物起同名触发拒绝覆写造成假漂移；本轮扫描期间写文档造成假漂移；**共同结构＝我自己污染了测量**。"
    "**流程改进（须后续遵守）**：①**跑门禁期间不写 docs/**，只做只读工作或等它结束；②必须并行时用快照模式（现已默认）但仍应避免，因其他门禁项未必有快照保护；③**门禁读数须在静止工作区上取**否则红可能全是自造噪声。"
    "**门禁现状如实**：本轮只解假漂移一项，**其余四红仍待 owner**（perturbations CRLF／axisA anchor 词表／avoidable gaps 历史缺口／strict digest 级联）；**完整门禁须在静止工作区重跑才有可信读数**，本轮未重跑（避免再次自污染）留下轮。"
    "零新带零新世界，results 只追加，验证用合成中途文档注入第二次 discover，**真实 docs/ 与正式脚本零改动**，未改 src／registered_*／既有编号原文。"
    "**授权**：owner 本会话直接放权「去做吧」。**前值 1396**（"
)

idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1396（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]
p.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1396 -> 1398; history chars preserved:", len(old) - len("docs_cursor: "))