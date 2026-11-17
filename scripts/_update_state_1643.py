"""One-shot auto-state update for docs/1642-1643 (assert count==1)."""
from pathlib import Path

P = Path("auto-state-agi.md")
s = P.read_text(encoding="utf-8")

old = "docs_cursor: **1641（"
new = (
    "docs_cursor: **1643（2026-11-17 深夜千问班：owner「继续」⇒ 两可选件向 p_body 迁移验证收口。"
    "**1642 预注册→1643 判 S1_mig_fail（近no_dose）**：V-A 低能量移动守卫迁 p_body，两新带 Z 7300000/A2 7350000 "
    "守卫仅触发1/2次、净0（g0/l0）⇒ **p_body 低能量移动本非死因（死因是探索/觅食调度），V-A 不对症**。"
    "**两可选件最终适用域收口**：V-A能量守卫＝chain/InvariantChainAgent（四带证实）；coverage前沿＝chain/MechAgent（四带证实）；"
    "**两者对 p_body 均不生效**（coverage 1641 覆盖早满／V-A 1643 近no_dose）⇒ **p_body 主线基线 v0.16 不受影响不切换**。"
    "**方法论：在A装置有效≠在B装置有效；两次迁移失败干净界定适用域，避免chain件错误推广造成假进展**；"
    "p_body 主线进展需对症其调度/路由死因（另立项）。**新带Z/A2三查过并登记**。"
    "**本日总收口**：V-A＋coverage 两可选件采纳（chain装置，AGENTS已增行）；D1/D5旧路线完整证据链关闭；探索缺口闭合；适用域界定完成。"
    "**前班记录保留如下**：1641（"
)
assert s.count(old) == 1, ("anchor", s.count(old))
s = s.replace(old, new, 1)

old_run = "running: （无在跑实验。2026-11-17 19:xx 千问班收口："
new_run = (
    "running: （无在跑实验。2026-11-17 20:xx 千问班收口：迁移验证完成，两可选件适用域限定chain（1643）。"
    "**待owner：coverage切默认／p_body调度路由死因立项**。本日无在跑实验。"
    "**前班收口保留如下**：2026-11-17 19:xx 千问班收口："
)
assert s.count(old_run) == 1, ("running anchor", s.count(old_run))
s = s.replace(old_run, new_run, 1)

P.write_text(s, encoding="utf-8")
print("auto-state updated: docs_cursor -> 1643")