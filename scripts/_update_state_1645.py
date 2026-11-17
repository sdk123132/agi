"""One-shot auto-state update for docs/1644-1645 (assert count==1)."""
from pathlib import Path

P = Path("auto-state-agi.md")
s = P.read_text(encoding="utf-8")

old = "docs_cursor: **1643（"
new = (
    "docs_cursor: **1645（2026-11-17 深夜千问班：owner「继续吧」⇒ p_body 瓶颈立项归因＋三最小修复收口。"
    "**1644 预注册→1645 判 S1_fix_fail（三修复全负）**。"
    "归因（108死亡命）：中位51餐/摄入573/发现23/空咬0 ⇒ **96%高吃高发现仍饿死＝能量收支为负**（排除没找到/空咬/room）；"
    "死亡命比存活命少13餐多13移动。"
    "**fix_eat(有room就吃满)净0**（base已吃满无对象）；**fix_route(低能量只走能吃到)害死全部 −21/−31**⇒"
    "**关键证据：p_body低能量移动是救命探索非浪费，保守守卫阻断它＝加速饿死**。"
    "**p_body瓶颈＝深层能量调度（何时探索/吃/休息联合规划），局部守卫不对症；不再局部返工；v0.16不切换**；"
    "若进展须立项全局调度优化（owner另决）。"
    "**方法论对照：同一低能量守卫思想在chain有效(V-A,OUT移动常浪费)在p_body有毒(fix_route,移动是救命探索)⇒归因必须落装置决策结构**(1641教训再验证)。"
    "**新带B2 7400000/C2 7450000三查过并登记**。"
    "**本日最终收口**：V-A＋coverage采纳(chain四带)；D1/D5关闭；探索缺口闭合；适用域界定；p_body瓶颈定性(深层调度,局部不对症)。"
    "**前班记录保留如下**：1643（"
)
assert s.count(old) == 1, ("anchor", s.count(old))
s = s.replace(old, new, 1)

old_run = "running: （无在跑实验。2026-11-17 20:xx 千问班收口："
new_run = (
    "running: （无在跑实验。2026-11-17 21:xx 千问班收口：p_body瓶颈定性完成（1645，深层调度，局部守卫不对症，三修复全负）。"
    "**待owner：coverage切默认／p_body全局调度优化立项**。本日工作收口，无在跑实验。"
    "**前班收口保留如下**：2026-11-17 20:xx 千问班收口："
)
assert s.count(old_run) == 1, ("running anchor", s.count(old_run))
s = s.replace(old_run, new_run, 1)

P.write_text(s, encoding="utf-8")
print("auto-state updated: docs_cursor -> 1645")