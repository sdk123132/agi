"""One-shot bounded state patch for docs/1115 round (auto-state-agi.md).

Integration-draft round: zero new band -> band_chain NOT touched.  Updates
last_run / docs_cursor / next_chain (3 anchors).  Refuses if any anchor is not
unique.  Internal _-prefix script.
"""
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

EDITS = []

EDITS.append((
    "last_run: 2026-11-13 下午班续28（chain，docs/1114：决策层增量可行性论证",
    "last_run: 2026-11-13 下午班续29（chain，docs/1115：符号判据正式集成草案——把已两带确立的符号判据（当前 scripts 层离线 eval_forage）形式化为 src 层 Effect 符号主张设计，只写草案不执行 src 改动留 owner blocking⑭。源码核实 Effect 纯区间（types.py:57–114 无符号语义）；设计选项 A Effect 增 mode 字段（interval 默认/sign，推荐最小改动）/B SignEffect 子类（改动大不推荐）；分阶段归纳集成（阶段 1 仅评估集成低风险/阶段 2 forage 符号归纳须新 flag 默认关闭另预注册）；契约测试（默认 interval 逐位不变硬规则1/符号判定/序列化向后兼容/复现 1099/1101 读数/零漂移）；属推断层工程完善不涉及决策层增量；纯文档不跑实验不占新带不动 src。本机时钟 20:4x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1114：决策层增量可行性论证",
))

EDITS.append((
    "docs_cursor: 1114（**1114 = chain 决策层增量可行性论证（纯论证不跑实验不占新带不动 src，源码核实+机制分析）",
    "docs_cursor: 1115（**1115 = chain 符号判据正式集成草案（只写草案不执行 src 改动留 owner blocking⑭，纯文档不跑实验不占新带不动 src）：把已两带确立的符号判据（1099/1101 forage errors 降 >97%，当前 scripts 层离线 eval_forage）形式化为 src 层集成设计。源码核实 Effect 纯区间（types.py:57–114 energy_lo/hi+integrity_lo/hi，holds 区间判定，无符号语义）。设计选项 A Effect 增 mode 字段（interval 默认/sign，sign 模式 energy_lo>0 吃到主张 iff d_energy>0、energy_hi<=0 没吃到 iff d_energy<=0、跨 0 回退区间，推荐最小改动）/B SignEffect 子类（改动大不推荐）。分阶段：阶段 1 仅评估集成（Effect 支持 sign+holds，链归纳仍 interval，低风险）/阶段 2 归纳集成（observe_fit forage 符号归纳，新 flag 默认关闭硬规则1，另预注册）。契约测试：默认 interval 逐位不变（pytest737）/符号判定正确/序列化往返向后兼容（旧无 mode 键读回 interval）/复现 1099/1101 读数/零漂移。属推断层工程完善（链原生表达符号因果）不涉及决策层增量（1114 开放难题）。实施留 owner 拍板后指定单一 owner。下一步：研究到 owner 决策边界（决策层方向 D/E/F+主线采纳 K_B=1/v0.15+符号集成 1115+replay 1107 均待 owner）；无 owner 意向不盲目铺量；论文撰写 owner 取用 1106+1113+1114 素材**）。**前班摘要保留如下**：1114 = chain 决策层增量可行性论证（纯论证不跑实验不占新带不动 src，源码核实+机制分析）",
))

EDITS.append((
    "next_chain: **决策层增量可行性论证已写（docs/1114）",
    "next_chain: **符号判据正式集成草案已写（docs/1115，只草案不执行 src 留 owner blocking⑭）：Effect 增 mode 字段（interval 默认/sign）选项 A 推荐，分阶段评估集成→归纳集成，契约测试默认逐位不变+复现 1099/1101。属推断层工程完善。**研究全面到达 owner 决策边界**：chain 推断层收口（方向 b+符号判据+整合跨带确立）+论文素材（1106/1113）+决策层可行性论证（1114）+符号集成草案（1115）+replay 建议（1107）均备齐。待 owner 拍板项：①决策层方向（1114 选项 1 接受推断层定位推荐/2 探索 D/3 探索 E）；②符号判据正式集成（1115，src 须 owner）；③replay 漂移实施（1107，src 须 owner）；④主线采纳（K_B=1/v0.15，D-2026-11-12-04）；⑤论文撰写（取用 1106+1113+1114 素材）。**无 owner 意向时不盲目铺量**（镜像闭环必惰性，D/E 须先论证，src 改动须 owner）；无阻塞收尾已基本完成。主线仍待 owner 采纳意向。**前情：**决策层增量可行性论证已写（docs/1114）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (last_run / docs_cursor / next_chain); running already 无; band_chain untouched (zero new band)")