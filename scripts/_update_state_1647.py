"""One-shot auto-state update for docs/1646-1647 (assert count==1)."""
from pathlib import Path

P = Path("auto-state-agi.md")
s = P.read_text(encoding="utf-8")

old = "docs_cursor: **1645（"
new = (
    "docs_cursor: **1647（2026-11-17 深夜千问班：owner「那就找其他的办法或者算法去替代啊」⇒ p_body 调度算法替代收口。"
    "**1646 预注册→1647 判 S1_both_fail**：两新带 D2 7500000/E2 7550000，"
    "**exploit-first(榨干已知再探索) −6/+7 带依赖不稳定；go-eat(低能量直奔最近已知) −19/−15 灾难**。"
    "**结论：base 的 frontier+marginal_pricing+harvest_first 已是 v0.11→v0.16 多代迭代的较优探索-利用平衡**；"
    "两简单贪心替代都破坏该平衡（exploit困局部depleted区/goeat放弃必要探索）。"
    "**p_body「收支为负」是该平衡在不利资源分布种子上的固有失败模式，非算法缺陷**；简单替代无法超越，须研究级随机/鲁棒优化（另立项）。"
    "**v0.16不切换**。**方法论：直觉合理≠更优；替代算法必须与已优化基线比而非直觉strawman**。"
    "**新带D2/E2三查过并登记**。"
    "**本日最终收口**：V-A＋coverage采纳(chain四带,AGENTS增行)；D1/D5关闭；探索缺口闭合；适用域界定；"
    "p_body瓶颈定性＋调度替代验证（base已较优,简单替代均负）。"
    "**前班记录保留如下**：1645（"
)
assert s.count(old) == 1, ("anchor", s.count(old))
s = s.replace(old, new, 1)

old_run = "running: （无在跑实验。2026-11-17 21:xx 千问班收口："
new_run = (
    "running: （无在跑实验。2026-11-17 22:xx 千问班收口：p_body调度替代验证完成（1647，base已较优，两替代均负）。"
    "**待owner：coverage切默认／p_body研究级鲁棒调度立项**。本日工作收口。"
    "**前班收口保留如下**：2026-11-17 21:xx 千问班收口："
)
assert s.count(old_run) == 1, ("running anchor", s.count(old_run))
s = s.replace(old_run, new_run, 1)

P.write_text(s, encoding="utf-8")
print("auto-state updated: docs_cursor -> 1647")