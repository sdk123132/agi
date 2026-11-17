"""One-shot state bookkeeping for docs/1440-1444 (D7 round).

Updates only the docs_cursor and running lines of auto-state-agi.md; all other
content is preserved verbatim.  Internal script, not a deliverable.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "auto-state-agi.md"

DOCS = (
    "docs_cursor: 1444（**D7 专攻轮：1440/1441 预注册 + 1442 括号重新张开结果 + "
    "1443 预注册 + 1444 三臂主端点障碍结果**。**本轮两个判词均为不利/受限读数，如实记**。"
    "**① 1442 判 X5_lemma_fail**——括号重新张开机制首次实现并离线测"
    "（scripts/d7_reopen_probe.py，归档端点权威转移；**G0 对账 160/160 精确、"
    "G-floor、零漂移全过、六变异全可达**）：**正漂移 Δ=+1.0 张开把真值包含 52→72 "
    "且下界越真值恒 0**；**负漂移 Δ=-0.5 包含 33→59 但下界越真值仍 69/128**；"
    "Δ=+0.5 零触发、Δ=-0.25 无净收益。**判 X5 而非 X2/X3 的原因：全归档 IN 认证为 0 "
    "⇒ 健全性引理空验证（零反例也零正例），按预注册不得判健全性**。"
    "**负漂移残留失效诊断**：69 命中 45 命最后一次张开后再无事件可修正、"
    "24 命被未介入轨迹的归档端点重新抬高下界（重放失真，事前已声明）⇒ "
    "**负漂移瓶颈是观测信息不足，不是张不开**。**⚠ 自纠（1441）**：1440 原计划反推更新公式，"
    "实测 δ=sqrt(2*sigma_sq) 重放 316/316 事件不符、终态仅 32/160 ⇒ 放弃反推，"
    "改用归档端点权威转移，对账升至 160/160。**② 1444 判 Y1_criterion_never_fires"
    "（比张开更靠前的障碍）**：四臂 47739 次觅食中 **47444 次真值确在 r 内，"
    "IN 认证却恒 0**（base/ra1/ra2/chaos 全 0）；IN 判据源码直引 "
    "certified_curiosity_agent.py 行 176-186：ri 非空 且 ri.max_dist(p) <= r，"
    "**IN 是对累积信念区域的断言，不是对真实距离的断言** ⇒ 真值在 r 内不蕴含 IN。"
    "**⚠ 归档未记录 c_regions_in 多边形，精确 IN 条件本轮未重算**；"
    "n_truth_within_r 只是必要前提，不是 IN 条件本身。**后果：E-H7-2 主端点"
    "（误认证率）分母为零 ⇒ R3 永不可命中、R1 无从比较 ⇒ 现在耗带拿不到真答案**"
    "（命中制度补丁②⑤）。**1387「IN 侧误认证 0」须重述为「IN 侧无认证」**，"
    "0 是空集平凡真不是健全性证据。**下一步三候选须新预注册**：①改主端点为真值包含＋"
    "下界健全性风险 ②使 IN 可达（先离线证可达再耗带）③并行（代理倾向③，不代签）。"
    "**资源**：零新带零新世界零新生命；未改 src／判据／世界装置／默认 flag；"
    "未碰其他应用进程。产物 results/d7_reopen_1441.json + _rerun.json + "
    "d7_in_cert_barrier_1443.json。**门禁 --strict 本轮已发起、仍在后台跑（proc_20），"
    "结果待收口补记**。前班游标 1440 摘要保留如下："
)

RUNNING = (
    "running: 1440-1444 D7 专攻研究动作已收口（括号重新张开 X5 + 三臂主端点障碍 Y1，"
    "零新带零新生命，未改 src／世界／默认 flag）。**门禁 --strict 于本轮发起、"
    "仍在后台运行（proc_20，全量重算耗时长），结果待下次核验补记**；"
    "开工前已核验本机无其他 Python 实验进程，前班记载的两个并发门禁均已结束。"
    "下一步＝先解 IN 认证分母为零（新预注册），再 W1 世界升级，"
    "最后 E-H7-2 三臂两独立带。"
)


def main():
    text = STATE.read_text(encoding="utf-8")
    lines = text.split("\n")
    i_docs = i_run = None
    for i, ln in enumerate(lines):
        if ln.startswith("docs_cursor:") and i_docs is None:
            i_docs = i
        if ln.startswith("running:") and i_run is None:
            i_run = i
    if i_docs is None or i_run is None:
        print("STATE_LINES_NOT_FOUND", i_docs, i_run)
        return 1
    old = lines[i_docs]
    prefix = "docs_cursor: "
    lines[i_docs] = DOCS + old[len(prefix):]
    lines[i_run] = RUNNING
    STATE.write_text("\n".join(lines), encoding="utf-8")
    print("UPDATED docs_cursor -> 1444 at line", i_docs + 1)
    print("UPDATED running at line", i_run + 1)
    print("preserved old cursor tail chars:", len(old) - len(prefix))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())