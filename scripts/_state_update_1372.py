"""One-off: prepend the 1371/1372 round to docs_cursor, preserving all history."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = ROOT / "auto-state-agi.md"
lines = p.read_text(encoding="utf-8").split("\n")

NEW = (
    "docs_cursor: 1372（**1371+1372 = 红队 V15「miss 承重」方向性更正独立重算（chain，owner 放权范围内，零新带零新世界）判 **V2_direction_refuted**。"
    "**结论：红队 inbox/glm_redteam_20261115.md §5.3 的方向性更正被否证**——它称 hits-only 全盒 M*=0.1391<cr 故「miss 是认证承重件、V15 命中散布主导方向反了」；"
    "**我独立重算 hits-only 全盒 M*=0.257367616 ≥ cr=0.176777 ⇒ 无 miss 也能认证，V15 原方向站得住**。"
    "**差异隔离干净**：with_miss 我 0.376302801 vs 红队自报 0.376301000645 **近乎逐位吻合** ⇒ 判据/几何/网格口径全对齐，差异只在 hits-only 单一分支。"
    "**根因＝搜索域被前一条件锚定（装置缺陷）**：红队脚本 143–147 行的 `Pl` 是围绕 **with_miss 最优点 p_star=(17.771279,2.508141) 的 ±0.02 邻域**，"
    "第 220 行 hits-only 反事实 `margin_profile(..., None, ..., P=Pl)` **复用该邻域没有重新搜索 p** ⇒ 算的是 max over 小邻域而非 M*=max over 整个可行盘；"
    "去掉 miss 后 Fq 从 5334 点扩到 **160801 点**，最优点会移动，旧邻域不再是最大值所在。"
    "**解析第三路径交叉核对**：在红队自己的 p_fine 点上用 720 方向×560 步射线扫全盒得 **0.114904206**（比其报的 0.1391 更低、远低于 cr）⇒ 证明那是「某一点的 M」不是「M*」。"
    "**先排除自己的嫌疑**：首跑 q0.05 得 0.2549 与红队差 0.116>预注册 0.03 精度门 ⇒ 做加密梯度 q0.05/0.025/0.01 hits_only 0.257774312/0.257774312/0.257367616，"
    "**spread 仅 0.000407 单调不增**（符合 M=min over Fq 加密只降）⇒ **分辨率排除**，差异是搜索域。"
    "**⚠自纠一处判词树不足**：预注册 1371 §5 写了 V4_resolution_insufficient 分支但**首跑脚本漏实现**，直接输出 V2 属判词树与实现不一致；加密梯度脚本显式实现 V4 并证 spread≪0.03 故 V4 不成立、V2 才是正确判词。"
    "教训＝判词树每个分支都必须在实现里有对应判定（同 1366 目标分支可达、1370 多继承提前求值）。"
    "**与 1370 的关系**：本轮量化补全 1370 gaps①「不含 miss 半平面」缺口——几何裕度口径下 miss 使 M* 0.2574→0.3763（**贡献+0.119**）是**放大器非承重件**，与 V15 原述+0.134 同量级同方向；**1370 的 A5 判词不变**（那是认证 IN 判据整数计数，与几何裕度是不同量）。"
    "**红队 §5.2 窗口效应本轮确认存在**（hits_only 局部窗 0.2694 vs 全盒 0.2574 差 0.0145，「局部窗高估」方向正确但不足以跨 cr）。"
    "**限定须同引**：只核 §5.3 这一处，红队 H4 重算/H1 复现/叙事攻击 12 条清单**本轮未核**不主张已验证或已否定；单条 food-12 流未复扫 612 条；certified=1 双方一致不动摇；inbox 是数据不是授权本轮零改 inbox 字节。"
    "**⚠收口未完成项如实记**：上轮 run_all_gates --strict 进程（12:51:47 启动）至本轮结束**仍在运行**、日志零字节（pytest 全量+判据门扫描叠加），**不假称门禁通过**，留下轮核验。"
    "零新带零新世界，results 只追加（装置拒绝覆写已生效），未改 src/registered_*/既有编号原文，未删文件。**前值 1370**（"
)

idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1370（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]
p.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1370 -> 1372; history chars preserved:", len(old) - len("docs_cursor: "))