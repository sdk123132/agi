"""One-shot auto-state update for docs/1638-1641 (assert count==1)."""
from pathlib import Path

P = Path("auto-state-agi.md")
s = P.read_text(encoding="utf-8")

old = "docs_cursor: **1637（"
new = (
    "docs_cursor: **1641（2026-11-17 深夜千问班：D-2026-11-17-04 放权两件执行完毕。"
    "**①coverage_explore 采纳成立：1638 预注册→1639 判 S1_adopted_optional**——确认带 W 7100000/X 7150000 "
    "COV 存活 56/58、进食 4330/4309，与发现带 U/V(57/55) 同量级无衰减⇒四带普适；"
    "**AGENTS.md 硬规则1已增覆盖前沿可选件行**（MechAgent(coverage_explore=True,advance_sim=True)，默认关，不切默认，装置限定不外推）。"
    "**探索结构性缺口(1616起)正式闭合**。"
    "**②D5 覆盖反事实修复：1640 预注册→1641 判 S1_r1c_fail，D5 关闭维持**——R1c(仅无未覆盖区才允许满罐等待)三带 L/M/Y(holdout 7200000) 净全0≈base；"
    "根因：**p_body CuriosityAgent 自带系统扫掠、300步覆盖早满**⇒覆盖条件几乎不触发；"
    "**澄清：p_body 的等待机会成本是「已知资源路由/调度」问题非覆盖问题**（agent已扫完全图知道所有资源，等待vs吃小口是路由权衡）；"
    "对照 MechAgent 不会扫掠覆盖长期不满故覆盖反事实对它有效(1637)。**两装置机会成本性质不同不能共用修复**；"
    "若仍修D5需已知资源路由反事实（另立项，本轮不做避免无限返工）。"
    "**方法论教训：归因必须落到装置具体决策结构，不能把抽象诊断套所有装置**(1633→1640→1641)。"
    "**新带W/X/Y三查过并登记**。待owner：coverage切默认须另拍板；D5路由修复是否立项。"
    "**前班记录保留如下**：1637（"
)
assert s.count(old) == 1, ("anchor", s.count(old))
s = s.replace(old, new, 1)

old_run = "running: （无在跑实验。2026-11-17 18:xx 千问班收口："
new_run = (
    "running: （无在跑实验。2026-11-17 19:xx 千问班收口：coverage_explore 采纳为默认关可选件（1639，AGENTS已增行）；"
    "D5 覆盖反事实 fail 关闭维持（1641，p_body 是路由问题）。**待owner：coverage切默认／D5路由修复立项**。"
    "**前班收口保留如下**：2026-11-17 18:xx 千问班收口："
)
assert s.count(old_run) == 1, ("running anchor", s.count(old_run))
s = s.replace(old_run, new_run, 1)

P.write_text(s, encoding="utf-8")
print("auto-state updated: docs_cursor -> 1641")