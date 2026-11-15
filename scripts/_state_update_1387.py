"""docs/1387 wrap-up: zero-drift check + prepend docs_cursor."""
import json
import subprocess
from pathlib import Path

R = Path(__file__).resolve().parents[1]
src = (R / "scripts" / "cert_failure_direction_probe.py").read_text(encoding="utf-8")
src = src.replace("cert_failure_direction_1386.json", "cert_failure_direction_1386_rerun.json")
tmp = R / "scripts" / "_certfaildir_rerun_tmp.py"
tmp.write_text(src, encoding="utf-8")
p = subprocess.run([str(R / ".venv" / "Scripts" / "python.exe"), str(tmp)],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
a = json.loads((R / "results" / "cert_failure_direction_1386.json").read_text(encoding="utf-8"))
b = json.loads((R / "results" / "cert_failure_direction_1386_rerun.json").read_text(encoding="utf-8"))
drift_ok = (a == b)
print("rerun exit", p.returncode, "ZERO_DRIFT", drift_ok)

NEW = (
    "docs_cursor: 1387（**1386+1387 = 认证 IN 失效方向诊断／D1 前提检验（chain，零新带零新世界）判 **F1_conservative_only**（独立真值复核后维持）。"
    "**headline：IN 侧失效全是「漏认证」（保守）不是「误认证」（不健全）⇒ D1 立论「1-ULP 翻转造成错误认证需要修」在本装置不成立**，D1 价值须重述为「减少不必要的保守」而非「修复不健全」。"
    "**读数**：容差真值全 612 流 n=8/32/256 **FP=0／FN=2016**（FN 超出量 ≤7.1e-15 全 ULP 级）；独立有理真值子样本 n=8/32 **FP=0／FN=85**。"
    "**机制不对称**：内接 n 边形顶点恰落单位圆上（1385 实测）故 max_dist 名义恒=r——舍入**向上**⇒判否⇒漏认证；舍入**向下**⇒判是但真值也「包含」⇒**正确不是误认证**；顶点在圆上时真值本就恰在边界，向下舍入不会把真值推到「不包含」那侧 ⇒ **失效只能发生在保守方向**。"
    "**⚠自纠一：容差真值是恒保守对照，FP≡0 是逻辑必然不是实测**——首探针把真值定义为 `md<=r+TOL` 而判据 `md<=r`，**crit⟹truth 恒成立**故 FP 不可能非零；"
    "预注册虽标注 tol=0 档平凡**却没想到 tol=1e-12 档同样平凡**（放宽同一个量的界永远抓不到误认证）⇒ **这是 1376 恒保守扰动／1382 判据被平凡满足／1385 对照语义错位的同一模式第四次发作**。改用独立真值：有理数 Fraction 精确半平面交求顶点，与浮点 ConvexRegion 完全分离。"
    "**⚠自纠二：独立真值报的 3 例 FP 是我的量化误差**——n=32 报 FP=3（判据 md=0.9999999999999982 判是、有理顶点距 1.0000000000001523 应为否、超出 1.52e-13），"
    "**但我设的有理网格 1e-12 与超出量同量级**；提高精度重验同一见证：**1e-15／1e-18／1e-21 三档超出量全部归零、真值变 True** ⇒ **那 3 例是有理化误差不是真误认证，真实 FP=0**。"
    "教训＝**独立真值工具自身的精度必须先收敛验证**，否则会制造看起来像重大发现的假信号（「找到 3 例不健全」当时很诱人，精度一提高就消失）。"
    "**影响**：D1 前提「消除误认证」不成立；**D1 内缩单独启用会把保守失效换成不健全风险**（1370 已证制造 486 条平凡自认证）方向反而更糟；W6 仍有效；1370/1382/1385 均不受影响本轮是补充非推翻；"
    "**V16「4.29% ULP 翻转率」原始装置本轮未核，不宣称推翻该百分比**。"
    "**建议不代签**：①**D1 优先级建议下调**（修的是保守失效非健全性失效，且单独启用引入平凡自认证）；②若要减少漏认证正确方向是**给判据加显式容差 md<=r+ε（ε 取 ULP 量级）而非内缩几何**——内缩改区域本身、容差改比较口径，后者不制造平凡自认证；但仍是改判据即改基线须另轮预注册＋默认关 flag＋默认分支逐位＋两带复现；③本轮不改任何代码。"
    "**限定须同引**：只判 IN 侧 OUT 未核故不主张框架整体健全；独立真值是**确定性子样本**（60 同位＋30 多点）非全 612 流；有理化的「精确」是相对有理化输入非真实超越几何；**漏认证不等于无害**（丢弃可用信息，代价未测）。"
    f"**零漂移 {drift_ok}**；内存 7.06GB（5–8GB 按纪律降 2，本轮纯离线单进程）；零新带零新世界，results 只追加，未改 src／默认 flag／registered_*／既有编号原文。"
    "**门禁**：1384 轮启动的进程仍在跑日志未落盘 ⇒ 结果未知不预断。**授权**：依据 owner 本会话直接放权「去做吧」。**前值 1385**（"
)

p2 = R / "auto-state-agi.md"
lines = p2.read_text(encoding="utf-8").split("\n")
idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1385（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]
p2.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1385 -> 1387; history chars preserved:", len(old) - len("docs_cursor: "))