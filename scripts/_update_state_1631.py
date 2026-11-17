"""One-shot auto-state update for docs/1626-1631 (assert count==1)."""
from pathlib import Path

P = Path("auto-state-agi.md")
s = P.read_text(encoding="utf-8")

old = "docs_cursor: **1625（"
new = (
    "docs_cursor: **1631（2026-11-17 夜千问班：D-2026-11-17-03 全授权三项全部执行完毕，两成一负。"
    "**①D5 R1only：1626 预注册→1629 判 S1_repro_fail，采纳撤回**——两新带 L 6600000/M 6650000 各80命，"
    "L +1.00、**M −2.00**；1623 的 +17 系**原六带过拟合**（余量0.2/80小于分辨率1.25/80，预声明高风险兑现）；"
    "**D5 路线关闭，正确理由是「新带复现失败」而非1620的单配置口径失配**；1623 原文保留、headline 撤回。"
    "**②D1 替代 V-A：1627 预注册→1630 判 S1_adopted_optional，采纳成立**——确认带 N 6700000/O 6750000 各200命，"
    "**N +7／O +18、两带零回归、CI 均排 0**（与发现带 J/K 同量级无衰减⇒普适非过拟合）；"
    "src 纯函数 mechanism.out_walk_energy_ok 落地**五锁全过、默认关零接线**；"
    "**AGENTS.md 硬规则1已增 V-A 可选件行**（out_energy_guard=True, out_guard_margin=10.0，装置限定 InvariantChainAgent+make_world，不切默认不外推）；"
    "V-B 不采纳（15回归CI含0）。**③探索先验：1628 预注册→1631 判 S1_moves_but_starves**——"
    "SE 臂**60/60命全部移动**（论证成功打破1616静止、绕开1618 P0冷启动死锁，不估密度不读真值）"
    "但**零进食全死**：触发条件 E≤passive×(horizon+1)=4 **太晚**，4点能量只够走1步到不了资源；"
    "P2ctl 对照25/31存活（开局就动有预算）⇒**缺口=启动时机需预算推理**（距离先验可用arena几何保守上界，不读真值），下一轮最小前进件。"
    "**带号三查抓到坑**：原候选6200000/6300000被docs/1238/1239实占（JSON字段扫描漏报、靠auto-state交叉核对发现）⇒换66/67/68段，双重核验0命中。"
    "**本轮自伤四处全披露**：1628 r1 用horizon末能量致override拿不到值（修为首步捕获）；K2扫全函数匹配novelty变量名假红（修只扫SE块）；"
    "1627 src插入误吞1617注释首行（补回）；1626 runner复用1621已验装置未另跑零漂移（如实注明）。"
    "**方法论**：同一天同一纪律两候选两命运——V-A新带确认成功、R1only新带失败⇒**新带门真实区分普适增益与带过拟合**；"
    "**全授权下纪律护栏第一次拦下采纳（D5）**，放权对价兑现。"
    "**待下一轮**：探索启动时机的预算推理预注册（1631 §三）。"
    "**前班记录保留如下**：1625（"
)
assert s.count(old) == 1, ("anchor", s.count(old))
s = s.replace(old, new, 1)

old_run = "running: （无在跑实验。2026-11-17 15:xx 千问班收口："
new_run = (
    "running: （无在跑实验。2026-11-17 16:xx 千问班收口：全授权三项执行完毕——"
    "D5 R1only 复现失败撤回（1629）；V-A 采纳成立可选件（1630，AGENTS.md 已增行）；"
    "探索 SE 打破静止但触发太晚（1631）。**下一轮最小前进件：探索启动时机预算推理**（1631§三，须新预注册）。"
    "**前班收口保留如下**：2026-11-17 15:xx 千问班收口："
)
assert s.count(old_run) == 1, ("running anchor", s.count(old_run))
s = s.replace(old_run, new_run, 1)

P.write_text(s, encoding="utf-8")
print("auto-state updated: docs_cursor -> 1631")