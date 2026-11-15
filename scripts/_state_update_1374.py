"""One-off: prepend the 1373/1374 round to docs_cursor, preserving all history."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = ROOT / "auto-state-agi.md"
lines = p.read_text(encoding="utf-8").split("\n")

NEW = (
    "docs_cursor: 1374（**1373+1374 = 判据门区分「设计恒等式」与「病理恒真」＋缓存解超时（chain，工具自伤修复；owner 直接指示「放宽到45分钟一轮，去补跑」）判 **A1_both_fixed**。"
    "**两个问题都是本循环自伤**：①1370 我把 D1 判据如实标 expected=tautology_always_true，而 sweep 的 blocked=(red or amber) **不看 expected** ⇒ **1369 预注册被自家强制门判 blocked**；"
    "制度意义＝诚实标注反被惩罚会诱导后来者把安全恒等式伪装成经验判据骗过门，正是门本该防的行为。②1369 schema 单次 **85.9s**×3 次重扫（sweep 跑两遍＋回归自检）⇒ 上轮门禁**硬超时被终止日志零字节结果未知**。"
    "**修法**：①新增 case 级意图标记 `identity_by_design`（**默认 false，不给任何既有 case 自动豁免**），仅当带标记∧expected 恒真∧实测恒真三者同时成立才重着色 GREEN(declared_identity)；"
    "②按 schema 内容 SHA-256 缓存，第二遍命中；提供 `--no-cache` 退回两次独立执行原语义。"
    "**关键读数**：1369 **blocked(RED1) → clean(GREEN3/AMBER0/RED0)**；**回归三病理 3/3 RED 不变**；耗时缓存版 **85.8s**（原≈258s）、no-cache **235.5s**；**零漂移两种模式均 no**；**契约 12 测全过**（本轮6锁+既有6锁）；"
    "**变异验证 M1_all_mutations_caught 3/3 全抓、正式脚本 SHA 跑前跑后一致**。"
    "**⚠自纠一：预注册前提被实测否证并当场更正（硬规则2）**——1373 初稿称「三病理均未声明 expected 故不受影响」**为假**，实测 case_994_d5v2_tautology 的 expected **正是 tautology_always_true**，"
    "按初稿「声明恒真即豁免」会把它洗白转绿致回归自检 FAIL(A4)；**动代码前查出，先改预注册 §1bis 再实现**。真正区别不是「是否声明」而是**「声明的意图」**：病理＝本不该恒真却恒真（判据写废），安全恒等式＝本就应当恒真（构造性质），两者 expected 相同无法靠该字段区分 ⇒ 必须显式意图标记。"
    "变异体 B2_exempt_by_expected_only 正是还原初稿方案并被 L2 抓红，**证明这个坑真实存在且已锁住**。"
    "**⚠自纠二：我的命名改动制造假漂移**——加缓存后 no-cache 报 drift YES，查明是我给产物名加内容哈希后缀致两遍用**同一文件名**，检测器「拒绝覆写」正确触发使第二遍判 errors:1 ⇒ counts 不等 ⇒ **假漂移**；"
    "修法是加进程序号使产物名唯一，修后 no-cache **drift no**；变异体 B3_reuse_product_name 还原并被 L6 抓红。**值得记：装置的拒绝覆写保护把静默错误变成可见 error，否则会直接读到假漂移结论。**"
    "**六锁**：L1 带标记恒真→GREEN／L2 **不带标记恒真仍 RED**／L3 带标记但实测非恒真仍 RED／L4 **回归三病理实跑非 mock**（地板必须实测否则自证）／L5 缓存命中不起子进程且计数一致／L6 两遍产物名互不相同。"
    "**残余风险如实记（不声称已闭合）**：加标记即可豁免**非结构性防御**，若有人给病理判据加标记本机制拦不住，靠 identity_rationale 说明＋回归自检兜底；缓存键只含 schema 哈希**不感知检测器自身变更**（影响限单次运行两遍之间）；耗时下降主要来自缓存非算法优化。"
    "冻结哈希：两脚本均不在 registered_artifacts.json；检测器本体 inbox/glm_h8_criterion_detector.py **零字节改动**。"
    "**另按 owner 直接指示把定时循环频率从 2 分钟放宽到 45 分钟**（任务内容与范围不变，仅降频率；此前累计 46 次触发因已有待执行子任务被丢弃，不并行补跑以免破坏「两线唯一写入者」纪律，改以一次实质推进补）。"
    "**限定**：本轮是工具自伤修复非研究结论推进；**不主张门禁全绿**，四红仍待 owner。零新带零新世界，results 只追加。**前值 1372**（"
)

idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1372（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]
p.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1372 -> 1374; history chars preserved:", len(old) - len("docs_cursor: "))