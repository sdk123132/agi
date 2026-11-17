"""One-shot append of the D7 round log to .workbuddy-ai/memory/2026-11-15.md.

Append-only; existing log content is preserved verbatim.  Internal script.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / ".workbuddy-ai" / "memory" / "2026-11-15.md"

ENTRY = """

---

## D7 专攻轮（docs/1440-1444）：括号重新张开首次实现 + 发现三臂主端点分母为零

**授权**：owner 本会话直接指示，台账 D-2026-11-15-05（停主线、专攻 D7、权限最大化、
目标必须达成、一切可让步；让审批不让诚实）。开工前核验本机无其他 Python 实验进程。

### 做了什么（零新带零新世界零新生命，未改 src／判据／世界装置／默认 flag）

1. **1440 预注册**：括号重新张开机制（攻坚路线①），判词树 X1-X6 冻结、六变异。
2. **1441 更正预注册（自纠）**：原计划反推更新公式 `lo=d-δ / hi=d+δ`。
   实测否证——δ=sqrt(2*sigma_sq)=0.9166068 重放 **316/316 事件端点不符**，
   最大差 3.4184，终态仅 **32/160** 相符；H 的实际裕度在 0.2419-0.4976 间逐事件变化
   （与 g_hit 相关 0.9035），依赖未落盘的守卫状态 ⇒ **放弃反推，改用「归档端点即
   原装置真实计算结果」**，对账升至 **160/160**。这不是放宽标准，是换更忠实的状态来源。
3. **1442 结果，判 X5_lemma_fail**（scripts/d7_reopen_probe.py）：
   - 三门全过：G0 对账 160/160 精确、G-floor（Δ=0 三机制等同 S0）、零漂移逐位一致；
     六变异全可达（V4 验证健全性优先于恢复）。
   - **正漂移 Δ=+1.0：张开把真值包含 52→72，下界越真值恒 0**，宽度 1.3473→1.4923。
   - **负漂移 Δ=-0.5：包含 33→59，但下界越真值仍 69/128**（S0 为 95）。
   - Δ=+0.5 **零触发**；Δ=-0.25 **无净收益**（125/3 完全不变）。
   - **判 X5 而非 X2/X3**：全归档 IN 认证为 0 ⇒ 健全性引理 L1 空验证（零反例也零正例），
     按预注册不得判健全性。**没有把空集当证据**。
   - **负漂移残留诊断**：69 命中 **45 命最后一次张开后再无事件可修正**、
     24 命被未介入轨迹的归档端点重新抬高下界（重放失真，事前声明）
     ⇒ **负漂移瓶颈是观测信息不足，不是「张不开」**。
4. **1443 预注册 + 1444 结果，判 Y1_criterion_never_fires**（比张开更靠前的障碍）：
   - 四臂 **47739 次觅食中 47444 次真值确在 r 内，IN 认证却恒 0**
     （base/ra1/ra2/chaos 全 0；out 55、amb 47684）。
   - IN 判据源码直引 `scripts/certified_curiosity_agent.py` 行 176-186：
     `ri is not None and not ri.empty and ri.max_dist(p) <= self.r`；
     IN 区域只由 `_flip`(103-110) 与 `_clip_disk_in`(112-128) 构造。
   - **关键语义：IN 是对累积信念区域的断言，不是对真实距离的断言** ⇒
     真值在 r 内不蕴含 IN，故 47444 次全 amb **不构成装置 bug**。
   - **诚实局限**：归档 forage 只有 16 个字段、**无 c_regions_in 多边形** ⇒
     **精确 IN 条件本轮未重算**；n_truth_within_r 只是必要前提，不是 IN 条件本身。

### 对 D7 路线的最重要后果

**E-H7-2 主端点（误认证率）分母为零** ⇒ R3（不健全）永不可命中、R1 无从比较
⇒ **现在耗带拿不到真答案**（命中制度补丁②分母非零、⑤oracle 天花板先核）。
**1387「IN 侧误认证 0」须重述为「IN 侧无认证」**——0 是空集平凡真，不是健全性证据。

**下一步三候选（须新预注册，本轮不代签）**：①改主端点为「真值包含＋下界健全性风险」
②使 IN 可达（先离线证可达再耗带）③并行（代理倾向③）。
之后才是 W1 世界升级（per-resource r_i，触及冻结制品按门禁显式重冻，授权已给），
最后 E-H7-2 三臂两独立带、R3 优先报。

### 产物与状态

- docs/1440、1441、1442、1443、1444（预注册先于执行，撤回不改原文）
- results/d7_reopen_1441.json、d7_reopen_1441_rerun.json、d7_in_cert_barrier_1443.json
- scripts/d7_reopen_probe.py、d7_in_cert_barrier.py（+ 两个一次性内部脚本）
- auto-state-agi.md：docs_cursor 1440→1444、running 行已刷新
- **门禁 --strict 本轮发起、仍在后台运行（proc_20），结果待补记**；
  已知 4 红待 owner，不因门禁红停实验。

### 硬边界

未删除任何用户文件、未外发、未做不可逆破坏、未超出本仓库；未调用 AC922；
未装依赖；未结束或修改其他应用进程。
"""


def main():
    if not LOG.exists():
        print("LOG_MISSING", LOG)
        return 1
    before = LOG.stat().st_size
    with LOG.open("a", encoding="utf-8") as f:
        f.write(ENTRY)
    after = LOG.stat().st_size
    print("APPENDED bytes", before, "->", after, "(+%d)" % (after - before))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())