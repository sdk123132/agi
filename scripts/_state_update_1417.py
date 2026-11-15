"""docs/1415-1417 wrap-up: prepend docs_cursor (history preserved)."""
from pathlib import Path

R = Path(__file__).resolve().parents[1]
p = R / "auto-state-agi.md"
lines = p.read_text(encoding="utf-8").split("\n")

NEW = (
    "docs_cursor: 1417（**1415/1416/1417 = D1 返工途中挖出并修掉一个回归缺陷，然后回答了十三轮没问过的前提：IN 判据有没有决策出口**。"
    "**① docs/1415 判 R1_regression_confirmed + R2_no_contamination**：`scripts/certified_curiosity_agent.py` 的 `__init__` 尾部 6 行初始化"
    "（`self.r`/`self.R`/`_cert_reset()`/三个 trig 列表）被 commit 75eba68（13:08:34，docs/1369/1370 那轮）插入的 `@property cert_delta` "
    "**吞进属性体成为 return 之后的死代码**，永不执行 ⇒ **任何 certify_constraint=True 的代理首次 act() 即 AttributeError**，"
    "**含主线推荐的 R5c 六旗基线**（HazardFlagAgent 默认 certify_constraint=True）。"
    "**波及面已逐份核查：缺陷后 39 份产物（13:12–17:55）全为离线判据/核验/门禁/文献类，无一构造认证代理 ⇒ 既有结论无一作废**；"
    "缺陷前产物（R5c 两带采纳、v0.15/v0.16）代码当时正确 ⇒ **属可复现性中断非数据污染**。"
    "**② docs/1416 判 X1_fix_verified**：6 行**逐字未改只改位置**移回 `__init__`，`cert_delta` 保持 lazy（1369 修的真问题不复发）；"
    "**默认值一字未动**；**新增 tests/test_cert_enabled_smoke_contract.py 六测**（认证状态字段/lazy 可读/CertTTL 开启跑循环/"
    "HazardFlag 默认跑循环/**R5c 六旗跑循环**/**分母非零 300 步 cert_claims>0**）；**先验红 6 failed 后验绿 15 passed（新 6+原 9）**。"
    "**制度层根因**：原 9 测全绿而每个开启代理都是坏的——它们只读 flag/直调内部方法/用 certify_constraint=False 跑轨迹，"
    "而 `_perceive` 关闭认证时提前 return 恰好绕开坏路径 ⇒ **「默认分支逐位一致」结构上保证不了开启分支可用**；"
    "今后新增默认关 flag **必须配「开启后跑完动作循环且分母非零」的契约测试**。"
    "**③ docs/1417 判 E1_no_decision_exit（n=8）/ E3_no_dose（n=32）**——预注册 1414 事前冻结判词树。"
    "**24 命 ×2 配置 ×4 档：n=8 认证分支进入 475 次、真实 IN 249 次，把全部 IN 降级为 amb 后 24 命动作序列逐位全同（diff 0/24）**；"
    "**反向臂 force_out 15/24 命有差异 ⇒ 判别力成立**（不是装置没跑起来）；n=32 base 真实 IN=0（**与 1370 的 0/486 独立吻合**）⇒ 无剂量不判出口。"
    "**机制**：`act` 里 `c=='in'` 与 `c=='amb'` **同归 return action**，只有 `out` 否决改向 ⇒ **IN 在本装置是纯观测量不是决策量**。"
    "**⚠ 一处口径自纠（第六次同类）**：首版 12 命判 E2_exit_exists **已作废**——`force_in` 把 amb 也提升成 in，"
    "**凭空制造 base 从未做出的认证**（n=32 base IN=0 而 force_in 造出 5 次），用它判出口测的是我自己注入的信号；"
    "**改用 base vs force_amb（只降级不制造）**才是干净单侧扰动，force_in 差异降级为 artefact 参考列不参与判词。"
    "**对 1393 三选项的影响**：**选项 B（显式容差减 2016 漏认证）前置已有确定答案——本装置价值恒为 0（无出口⇒行为恒等⇒存活不可能变），本装置不可行**；"
    "**选项 A（关闭原方案）证据再加一条**；选项 C 更不建议（穷举判据层而判据层到动作层没通路）；"
    "**W6「仍有效」须收窄**——它改的也是 IN 判定，本装置同样无行为出口，有效性目前只在判据层计数上成立。"
    "**装置限定不外推**：`InvariantChainAgent.act:363-372` 是 `if cert_in: return Action(FORAGE)`，**该族 IN 是主决策出口，结构相反**；"
    "D1 价值若要成立须换到 IN 有出口的装置重新论证（新预注册）。"
    "**零漂移**：192 行重跑逐位一致、判词一致（v2 vs rerun）。"
    "**附带发现未改呈报**：HazardFlagAgent 固定传 cert_ttl=TTL(=3)，外部再传会 TypeError；"
    "**AGENTS.md 硬规则 1 的 R5c 配置字面含 cert_ttl=3 按字面构造会报错**，值一致属文档写法问题，**未改 AGENTS.md（owner 维护）**。"
    "零新带零新世界零存活测量，results 只追加，未改 src/（缺陷在 scripts 层）、未改默认 flag、未触 registered_*/冻结哈希、既有编号原文未动。"
    "**开工前已核**：python procs=0 无遗留、可用内存 5.43GB<8GB ⇒ 按资源规则降级轻量单进程。"
    "**授权**：owner 本会话直接指示「那直接暴力破解反工啊」（D-2026-11-15-02）+ 放权 D-2026-11-14-01。"
    "**负载三处过期已核**：D1 穷举早已完成（1382）、H7/V16 早已核验（1311/1323）、docs_cursor 负载写 1378+ 实为 1413。**前值 1413**（"
)

idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1413（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]

# running line: keep clear
for i, l in enumerate(lines):
    if l.startswith("running:"):
        lines[i] = "running: 无（1415/1416/1417 已收口；全量 pytest 收口时仍在跑，见当日日志）"
        break

p.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1413 -> 1417; history chars preserved:", len(old) - len("docs_cursor: "))