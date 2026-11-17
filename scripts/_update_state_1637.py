"""One-shot auto-state update for docs/1636-1637 (assert count==1)."""
from pathlib import Path

P = Path("auto-state-agi.md")
s = P.read_text(encoding="utf-8")

old = "docs_cursor: **1635（"
new = (
    "docs_cursor: **1637（2026-11-17 深夜千问班：owner「那就找方法替换」⇒ **覆盖前沿定向探索替换随机游走成立**。"
    "**1636 预注册（三候选比较：系统扫掠/贴边/frontier，选 frontier）→1637 判 S1_cov_survival**："
    "两新带 U 7000000/V 7050000 各60命，**COV 存活 57/60／55/60、进食 4244／4208**；off 与 SEearly 全死零进食；"
    "三门（存活≥10/60 ∧ meals>0 ∧ ≥SEearly）全过、五锁全过。**机制模式自1616以来首次真实存活**。"
    "机制对照：随机游走在已覆盖区打转（d_true恒5-7）；frontier强制走出已覆盖区，走廊宽8密度0.06期望2-3步见首资源，"
    "见后接近到咬合半径内再咬⇒进食成立。"
    "**r1两真bug披露（r2修）**：①覆盖网格1.0太粗致起点全覆盖frontier恒None退回随机⇒改0.5网格1681格；"
    "②可见资源r外不接近原地咬空⇒coverage开时r外优先MOVE接近，咬合半径本体感受常数1.0（V18约定预声明不调参）。"
    "**呈owner：coverage_explore可作默认关可选件采纳**（硬规则1默认关/五锁/两新带/默认分支逐位K1均具备；切默认须另拍板）。"
    "**汇流确认**：1616/1618/1631/1635探索缺口＋1633 D5机会成本共同指向的覆盖表示被证明是正确且充分的最小前进件；"
    "D5机会成本修复留接口待下一轮。**新带U/V三查过并登记**。"
    "**前班记录保留如下**：1635（"
)
assert s.count(old) == 1, ("anchor", s.count(old))
s = s.replace(old, new, 1)

old_run = "running: （无在跑实验。2026-11-17 17:xx 千问班收口："
new_run = (
    "running: （无在跑实验。2026-11-17 18:xx 千问班收口：覆盖前沿替换成立（1637，COV 57/55 存活）。"
    "**待owner：coverage_explore是否采纳为可选件／切默认**；**下一轮：D5机会成本用覆盖账本做反事实修复**。"
    "**前班收口保留如下**：2026-11-17 17:xx 千问班收口："
)
assert s.count(old_run) == 1, ("running anchor", s.count(old_run))
s = s.replace(old_run, new_run, 1)

P.write_text(s, encoding="utf-8")
print("auto-state updated: docs_cursor -> 1637")