"""One-shot auto-state update for docs/1611 + 1612 (assert count==1)."""
from pathlib import Path

P = Path("auto-state-agi.md")
s = P.read_text(encoding="utf-8")

old = "docs_cursor: **1610（"
new = (
    "docs_cursor: **1612（2026-11-17 上午千问班续：owner「开始推进主线吧」⇒ "
    "**1611 预注册 + 1612 结果：A6 事实优先接线主线判 S1_no_gap，按硬规则 10 关闭该路线**。"
    "**五项结构性事实实测确证**：F1 use_time.py 未接线（docstring 自述＋全 src grep）；"
    "**F2 src 主运行路径根本没有 TTL/epoch 判定**（phase_seal/cert_ttl/epoch_strict/deny_ttl/deny_stale "
    "全 src 仅出现在 use_time.py 自身 3 处）；F3 主线失效语义是**否证驱动**"
    "（mechlearn.revise 空交集否证 FORM→候选搜索→params.reset）；"
    "F4 真实声明使用点=mech_agent._choose_by_mechanism 每步调 learner.predict；"
    "F5 该点**确实不做任何有效性检查**（predict 只判 mech is None）。"
    "**本体论差异（本轮最有价值产出）**：主线否证驱动 vs use_time 有效期驱动是**两套不同知识失效本体论**，"
    "非同一机制两种实现 ⇒ A6 不能直接「打开」，主路径无 epoch 账本、fact_first 的输入无对应物。"
    "**Step1 只读诊断承重读数（r2）**：40 命 smoke 装置（world 200000+i，冻结 learner band 2193000 v040）"
    "n_predict 25360 / n_use 25360 / **n_use_refuted 0** / ⊥域 0 / 本生命新否证 0 / "
    "device_online_learning **False** ⇒ 缺口不存在，零 src 改动、零新带、不进 Step2。"
    "**首版 43.8%（11120/25360）是假读数，本轮自查撤回**：错在①拿训练期跨 60 旧生命的局部步号"
    "与当前生命步号比大小②该装置 run_episode 与 mech_agent **都不调 observe_fit**"
    "（否证唯一追加点 mechlearn:414）⇒ 运行期零新否证、learner 冻结。"
    "首版产物 a6_use_point_diag_1611.json **原样保留**（硬规则 4），修正版 _r2.json 内嵌 r1_retracted。"
    "**关键区分**：F5「不检查」成立，但「检查了会有收益」不成立——两件事本轮被分开。"
    "**真正前置件已定位**：主线评估路径是否应在线学习（run_episode 接 observe_fit）——"
    "属**改装置**非接线，影响面远大于 A6，须单独预注册＋owner 拍板；"
    "若不做，1343 清单第 6/7 项在主线**永久无作用对象**，应标「语义已在 src、主线无适用装置」"
    "而非长期挂「待接线」制造进展幻觉。**D1–D9 真实总账（本轮核实，回答 owner 提问）**："
    "D4/D9 已完成；D1 已关闭（owner 选项 A）/D5 已止损（离线门 12.62<15）；"
    "D7/D8 部分（D7 世界装置本体升级未做、D8 的 A6/A2 语义在 src 但未接线且本轮证明主线无适用装置）；"
    "D2/D3 卡 owner 界定（「回归=0」在 AGENTS.md 根本不存在，仅见 funnel 预注册语境）；"
    "D6 提案 1335 在盘待拍板。**另澄清编号歧义**：V14 报告的「D1–D6 全 PASS」是它自己的六条验收项，"
    "与 owner 批的九项**完全无关**，且属玩具镜像层非 src 本体。"
    "**前班记录保留如下**：1610（"
)
assert s.count(old) == 1, ("anchor", s.count(old))
s = s.replace(old, new, 1)

old_run = "running: （无在跑实验。2026-11-17 10:xx 千问班收口："
new_run = (
    "running: （无在跑实验。2026-11-17 11:xx 千问班主线收口：A6 接线判 S1_no_gap（docs/1612，"
    "零 src 改动零新带，首版 43.8% 已自查撤回）。**主线阻塞点已精确定位并呈 owner**："
    "主线评估路径 run_episode 不调 observe_fit ⇒ learner 评估期冻结 ⇒ "
    "V14/V16 有效期机制在主线无作用对象。是否让主线在线学习属改装置，须 owner 拍板。"
    "**前班收口保留如下**：2026-11-17 10:xx 千问班收口："
)
assert s.count(old_run) == 1, ("running anchor", s.count(old_run))
s = s.replace(old_run, new_run, 1)

P.write_text(s, encoding="utf-8")
print("auto-state updated: docs_cursor -> 1612, running registered")