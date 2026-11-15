"""docs/1382 wrap-up: zero-drift check + prepend docs_cursor (history preserved)."""
import json
import subprocess
from pathlib import Path

R = Path(__file__).resolve().parents[1]

src = (R / "scripts" / "d1_space_sweep.py").read_text(encoding="utf-8")
src = src.replace("d1_space_sweep_1381.json", "d1_space_sweep_1381_rerun.json")
tmp = R / "scripts" / "_d1_sweep_rerun_tmp.py"
tmp.write_text(src, encoding="utf-8")
p = subprocess.run([str(R / ".venv" / "Scripts" / "python.exe"), str(tmp)],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
a = json.loads((R / "results" / "d1_space_sweep_1381.json").read_text(encoding="utf-8"))
b = json.loads((R / "results" / "d1_space_sweep_1381_rerun.json").read_text(encoding="utf-8"))
drift_ok = (a == b)
print("rerun exit", p.returncode, "ZERO_DRIFT", drift_ok)

NEW = (
    "docs_cursor: 1382（**1381+1382 = D1 装置空间穷举 96 配置（chain，D1/W6 返工＝docs/1370 建议3 执行版；零新带零新世界）判 **A1_space_found_and_fixed 但须降级理解**。"
    "**headline：空间确实存在，70/96 配置 base 同位 IN>0 ⇒ docs/1370 的 A5_no_headroom 收窄为「内接32边形专属」而非普遍几何**（不改1370原文，硬规则4，1382 即更正记录）。"
    "分布 by ρ：1.0→**4**／0.99→20／0.95→22／0.5→24；by kind：inscribed 40／circumscribed 30。"
    "**⚠负载几何预期被否证**：负载称「外接顶点 r/cos(π/n)>r ⇒ max_dist>r 不成立 ⇒ 会误判 IN」**自相矛盾**（判据是 max_dist<=r，>r 恰使判据为假）；实测＋解析双确认 **ρ=1 时全部 12 个 circumscribed 配置 base 同位 IN=0**，外接顶点 1.0824(n8)→1.0000753(n256) 全部>r **比内接更远** ⇒ 换外接不创造空间。"
    "**本轮最重要发现：ρ=1 竟有 4 配置有空间，真机制是浮点落点**——inscribed n=8 half/int base 同位 **89/131**、n=16 half/int **1/2**、**n≥32 全 0**。"
    "逐流诊断 486 条同位流 max_dist vs r：**n=8 有 88 条恰好 ==r（<=r 成立故判 IN）＋1 条<r，397 条>r；n=16 有 1 条==r；n=32/64 全部 486 条>r** ⇒ **1370「无空间」是 n=32 的舍入巧合**，但反过来 n=8「有空间」也不是稳定通道而是**同一枚浮点边界彩票的另一面**。"
    "**⚠自纠：A1 判据「多点不增」条被平凡满足故判词须降级**——A1 首例 base same486/**multi261**、both same0/**multi261**，base 多点本就是 261 故「不增」自动成立**没起区分作用**；"
    "而 ρ=1 同 n 的 base 多点是 **128/125/32/38 远低于 261** ⇒ **ρ 从 1 降到 0.99 使多点 IN 128→261 本身就是判据放宽** ⇒ **A1 不足以支持「D1+W6 修复有效」**，正确表述只是「ρ<1 配置上 W6 能把同位清零而多点不变」。"
    "**A2（有空间但放宽）4 个**＝ρ=1 的 n8/16 四配置（多点 128/125/32/38→261 明确放宽）；**A3（W6 未达锚）24 个**＝全部 ρ=0.5，**food-12 三点锚 both 下 cert=0**（区域缩到 r/2 把真分离通道也杀掉，1369 A2_over_shrink 实证重现）。"
    "**物理意义论证（预注册§4 要求）**：ρ=1 n8/16 空间＝浮点巧合非设计；ρ=0.99/0.95＝保守裕度可论证但**现行代码未采用且伴随放宽**；ρ=0.5 来源 `_chain_invariant_pilot.py:73` **自标 (FALSE) 是故意错误探针规则**非真实需求且杀真分离 ⇒ **没有任何配置同时满足「空间来自真实需求」＋「修复非放宽」＋「保留真分离」**。"
    "**结论建议不代签**：1370 A5 收窄；**D1 内缩仍不单独启用**；**W6 有效性获加强**（70 有空间配置中 A1+A2 共 46 个 W6 能清零同位，独立支持 1370「W6 才是有效件」）；ρ=0.5 过度内缩杀真分离；**不建议采纳任何本轮配置**。"
    "**另本轮门禁复跑落盘：tests 已转绿（1376 修复生效），5 绿 4 红**——绿＝tests/replay 400-400/doc numbers/block vectors/symbols/prereg criteria（GREEN3 RED0 三病理仍全RED）；4 红全是待 owner 老项（perturbations CRLF／axisA anchor 词表／avoidable gaps 历史缺口／strict digest 级联）。"
    "**授权说明**：台账 D-2026-11-15-02 mtime 15:20:19 **非本循环所写**，本会话未收到「那直接暴力破解反工啊」直接消息；本轮依据是 owner 本会话直接放权「去做吧」＋docs/1370 建议3 延续，动作全在研究决策范围内（纯离线零新带只读数据＋新增脚本），**不把台账那条当新授权**。"
    f"零漂移 {drift_ok}；零新带零新世界，results 只追加，未改 src／默认 flag／registered_*／既有编号原文。**前值 1380**（"
)

p2 = R / "auto-state-agi.md"
lines = p2.read_text(encoding="utf-8").split("\n")
idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1380（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]
p2.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1380 -> 1382; history chars preserved:", len(old) - len("docs_cursor: "))