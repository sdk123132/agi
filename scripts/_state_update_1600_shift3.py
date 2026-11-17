"""One-off state updater for GLM continuation shift 3 close-out (docs 1600-1606).

Exact, uniqueness-asserted replacements on auto-state-agi.md ONLY:
  1) docs_cursor head: 1589 -> 1606 with this shift's summary prepended
  2) band_chain tail: register W5E/W5P2 new bands consumed this shift
No other file is touched. Run once.
"""
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
P = "auto-state-agi.md"
s = open(P, encoding="utf-8").read()

old_head = "docs_cursor: **1589（撞号协议已执行"
new_head = (
    "docs_cursor: **1606（GLM 续班三收口：1600/1601 W5E σ=0.10 strict 级两带判 "
    "**W5E_flagship_j2**（旗舰率 4.9e-5 达 J1 率级但精确零未达；远界噪声新通道解剖：4 wrong 全为 "
    "d_true 0.63–0.73 / r_i≈0.60–0.63 / −2.6σ~−3.1σ 单观测 claim 通道早步；n≥3 格精确零 strict 两带 24 格，"
    "全局账 0 格；T4 全量 96584 opps 零违例）→ 1602/1603 W7G 扩展网格（n∪{12}、k∪{1.75,2.5}，168 格）判 "
    "**W7G_strict_set_growth**（三带共同 strict 21→**48**，新增 27 格：n12 占 18、k2.5 占 12；"
    "family45 hold 构造性不变 21；五变异全过、T2 对 1587 逐位、零新带；n12 每命购买 56.51 能量代价真实，未证优于旗舰）"
    "→ 1604/1605 W5P2 passive=0.75 中点判 **W5P2_surv_pass_two**（两带 base 存活 0.917037/0.905926，pooled 0.911481，"
    "均过 0.90 冻结门；G 带 Wilson 下界 0.8943<0.90 属边缘过门，严格 CI 口径下会落 mixed）"
    "→ **1606 更正：1577「passive 减半是存活门必要条件」headline 过强，据中点实测收窄为「阈值 ∈ (0.75,1.0]，减至 0.75 已足」；"
    "1577 的 W5P_surv_floor 判词、率轴/存活轴分离、单旋钮不可行、购买拖累独立四项均不变；1577/1583 原文一字未动（硬规则 4）**。"
    "**A5 自查两批共 70 项全过 0 mismatch**（scripts/_a5_check_1600_shift3.py + W7G 内联复核；"
    "过程中两次检查器取数口径错已修检查器不改文档：W5P 用 band_A/alive_base 非 per_band、W7G strict_* 是列表取 len）。"
    "**新带消耗：W5E 2440000–2445999（5400 命）+ W5P2 2446000–2451999（5400 命），均已登记 band_chain**。"
    "1600–1619 块为本班声明占用。**前班摘要保留如下**：1589（撞号协议已执行"
)
assert s.count(old_head) == 1, f"head anchor count {s.count(old_head)}"
s = s.replace(old_head, new_head)

old_tail = ("**2270100–2270159 + 2270200–2270259（docs/1344/1345 联合no_seal增强评估，"
            "每带60命/族×2族三臂S/T，band_chain轴）**")
new_tail = old_tail + (
    " + **2440000–2445999（docs/1600/1601 W5E per-resource变体 σ=0.10 strict级两带，"
    "各2700命=900种子×3相位，双臂global/variant同种子，band_chain轴；本夜新带消耗5400命）**"
    " + **2446000–2451999（docs/1604/1605 W5P2 passive=0.75 剂量响应中点，"
    "各2700命=900种子×3相位，σ=0.05，band_chain轴；本夜新带消耗5400命）**"
    "；**W7G（1602/1603）零新带**（A/B/C 三带 8100 命同 seeds 重跑）"
)
assert s.count(old_tail) == 1, f"band tail anchor count {s.count(old_tail)}"
s = s.replace(old_tail, new_tail)

open(P, "w", encoding="utf-8").write(s)
print("OK: docs_cursor -> 1606; band_chain += 2440000-2445999 (W5E), 2446000-2451999 (W5P2)")