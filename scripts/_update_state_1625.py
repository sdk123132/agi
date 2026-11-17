"""One-shot auto-state update for docs/1624-1625 (assert count==1)."""
from pathlib import Path

P = Path("auto-state-agi.md")
s = P.read_text(encoding="utf-8")

old = "docs_cursor: **1623（"
new = (
    "docs_cursor: **1625（2026-11-17 夜千问班：D-2026-11-17-02 三项授权推进。"
    "**②D1 替代 OUT 侧已出真实收益：1622 预注册→1624 结果判 S1_gain_two_bands**。"
    "**赢家 V-A（OUT 导航能量守卫，out_guard_margin=10.0）**："
    "两新独立带 J 6100000-6100199 / K 6150000-6150199 各 200 命，"
    "**J net +10 CI[+0.025,+0.080]、K net +12 CI[+0.030,+0.100] 均排 0**，"
    "**且 gained 10/12、lost 0 零回归**（帕累托改进）。"
    "**关键区分（只看 net 会误判）**：**V-B 咬合位择优净同为 +12 但 gained 27/lost 15**"
    "⇒ 高方差、CI 含 0、**不可与 V-A 等同**；**ALL 与 V-B 逐位相同**（V-B 开后 V-A 几乎不触发）"
    "⇒ 不可叠加；V-C 零剂量无对象。"
    "**四契约锁全过**：**K1 默认分支在 docs/1420 自己的试点种子 2200100-2200119(n_poly=32) 上"
    "**20/20 逐位命中历史 act_sha**（如 c3b88cbe… 逐字符一致）；K2 V-B 无 oracle（只用 self.obs）；"
    "K3 守卫单调（margin 0/10/30/60 拦截 35/84/101/1778）；K4 变异检出（关 0 开 13）。"
    "**1625 缺口闭合（不重犯 D5 单配置错）**：V-A 阈值八档扫描 3200 命，"
    "**margin 5-60 共 7/8 档两带 CI 排 0 ⇒ 宽平台非孤立尖峰**；"
    "**零回归仅 5.0 与 10.0**，**≥15 开始害死人**（60 档 K 带救 20 害 9）"
    "⇒ 守卫过严会拦掉救命路，net 在 30 见顶后回落；"
    "**margin=10.0 是「零回归∩邻域稳定∩近峰值」唯一交点**（5.0 左邻 0.0 不赢故非邻域稳定）。"
    "**⚠ 本轮三处自伤全部披露，前两处使首轮读数作废**："
    "①**用错 agent 族**——首轮用 CertifiedCuriosityAgent 得 cert_out 全 0，"
    "查明 1423 的 OUT 绿实来自 d1_exit_family_probe_1419.json 即 **InvariantChainAgent 族**"
    "（实读 dual_arm_precheck.load_units 确认），**1417/1420 明写两族互不外推而我犯了**；"
    "②**漏喂 bite**——该族无 learn_step，act 内部自调 observe 但**咬合须显式 ag.bite 回填**"
    "（1420 runner verbatim），漏喂致区域永不收缩、全 0/200 早死；"
    "③**对账指纹口径写错**——历史 act_fp 用字段 x/y、round 6、json.dumps(separators) 序列化，"
    "我写成 dx/dy、round 9、字符串拼接且截 16 位 ⇒ K1 两版假红，verbatim 修正后 20/20 全中。"
    "**r1/r2 与两版假红产物均保留不删，但都不作收益结论**。"
    "**呈 owner 采纳候选：V-A out_energy_guard=True out_guard_margin=10.0**"
    "（默认关 flag＋四锁＋默认分支逐位＋参数敏感性均已具备；"
    "**剩余项：scripts 层→src 落地，切换默认值须另一次 owner 决策**）。"
    "**③探索先验项①（survival-probability 论证）仍未落预注册**——本轮算力优先给了 D5 穷举与 D1 替代。"
    "**前班记录保留如下**：1623（"
)
assert s.count(old) == 1, ("anchor", s.count(old))
s = s.replace(old, new, 1)

old_run = "running: （无在跑实验。2026-11-17 14:xx 千问班收口："
new_run = (
    "running: （无在跑实验。2026-11-17 15:xx 千问班收口：D5 穷举判 stable_pass（1623，推翻 1620）；"
    "D1 替代判 gain_two_bands（1624）＋阈值敏感性闭合（1625）。"
    "**待 owner 三件**：①**R1only 是否采纳**（D5，须两新独立带）"
    "②**V-A margin=10 是否采纳**（D1 替代，硬规则 1 差 src 落地）"
    "③探索先验 survival-probability（授权已给，预注册未落，下一轮优先）。"
    "**前班收口保留如下**：2026-11-17 14:xx 千问班收口："
)
assert s.count(old_run) == 1, ("running anchor", s.count(old_run))
s = s.replace(old_run, new_run, 1)

P.write_text(s, encoding="utf-8")
print("auto-state updated: docs_cursor -> 1625")