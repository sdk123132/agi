"""One-off: prepend the 1375/1376 round to docs_cursor, preserving all history."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = ROOT / "auto-state-agi.md"
lines = p.read_text(encoding="utf-8").split("\n")

NEW = (
    "docs_cursor: 1376（**1375+1376 = 修本循环自己的 gaps 格式错误与 xref 历史快照硬编码（chain，工具自伤第二批）判 **A1_both_fixed**（附一项设计局限披露）。"
    "**⚠先更正我上两轮的错误归因**：1372/1374 称「本轮零新增违例、增量来自循环外写入者」**是错的**——当时只统计 missing_line 一类**漏了 violation 类**。"
    "真相：`gaps_considered:` 合法取值是 **claims registry 短 ID 或 none**（检查器第40–42行按 [,\\s]+ 切分），我把**整段散文**写进该字段 ⇒ 被切成几十 token 每个都是 unknown id ⇒ **每份制造几十条违例**。"
    "计数轨迹 1368=242/90 → 1372=243/114 → 1374后=245/157 → **本轮修后 246/90 回到基线**；missing_line 51 份全部≤1060（确非本循环，该部分原判断成立），但 violation 类 4 份中 **3 份是我的 1369/1371/1373**，**+67 主要是我造成的**。"
    "**修法A**：三份文档头散文→`gaps_considered: none`，**散文原样保留为正文引用块**并注明「none 不等于没有 gap」；**修法B**：拆掉 test_x1 的 `violations == 90` 历史快照硬编码（那是把 1367 §4 一次性前后对照测量误当常驻不变量，任何人补缺行文档都会误红），改锁行为（计数行仍打印／[xref]仍出现／退出码仍由 gaps 单独驱动）＋新增配对锁 x5。"
    "**读数**：violations **157→90**、我的三份+1375 **全部 ok**、**missing_line 仍 51（他人文档零改动）**、**xref 5 测全过**、变异 **M1_mutation_caught**、检查器 SHA 四次均前后一致（**零字节改动**）。"
    "**⚠配对锁 x5 设计局限（四次变异前三次逃过，产物全保留不删）**：v1 调用前 violations+=1 逃过（计数行在调用**之前**打印，且 90 已非零 +=1 后退出码仍 1 ⇒ **恒保守扰动**，制度补丁③禁止那类）；v2 锁加退出码比较仍逃过（两侧都 1 无可观测差异）；"
    "v3 调用前 violations=0 仍逃过（该行**两臂都执行**，stub 只替换函数不移除调用点前语句 ⇒ 两侧同时清零配对当然相等）；**v4 改调用后 +=1 并跑全部五锁才抓住，触发 x1/x2/x4，x5 未触发**。"
    "**结论不粉饰**：x5 靠替换函数关闭 xref，而**函数无法重绑 main() 局部变量** ⇒ 计数污染只能发生在调用点，**配对法结构上抓不到**；真正有牙的是 **x2 源码断言**（xref 调用后不得再绑定 violations）。x5 仍锁「xref 不改变打印计数与退出码」这条可观测行为，但**不声称覆盖计数污染**。"
    "**四次失败本身是收获**：若只跑一次逃过就换变异直到抓红，会掩盖「锁覆盖面不足」这个真问题。"
    "**门禁本轮实测 5 绿 5 红**（上轮 6 绿 4 红；新增红是 tests 即本条已修的 test_x1）：replay 400/400、doc numbers ALL CONSISTENT、block vectors、symbols、**prereg criteria PASS（GREEN3/RED0，三病理仍全 RED）**绿；"
    "红＝tests（本轮已修待复跑）／registered artifacts（perturbations.py CRLF 老项）／axis-A identity（anchor 词表老项）／avoidable gaps（历史 51 份）／strict digests（级联）。"
    "**限定**：只改本循环自己写的三份文档头+一个测试文件，检查器与他人文档零改动；历史 51 份 missing_line 未动（owner 待决项）；不主张门禁全绿；本轮是工具自伤修复非研究结论推进。零新带零新世界，results 只追加。**前值 1374**（"
)

idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1374（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]
p.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1374 -> 1376; history chars preserved:", len(old) - len("docs_cursor: "))