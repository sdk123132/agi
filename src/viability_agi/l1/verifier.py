"""AL8 verifier.py：独立验证器（三通道：一致性预门控 + 独立保留环境 + 旧能力回归）。

[ALGO-LAB 探索] 预注册协议（写死于本文件，实验脚本不得改动）：

通道 C（状态一致性预门控 / consistency pre-gate，零验证命成本）：
  单次更新内的状态跳变健康检查（R1 位置跳变 / R2 密度跳变 /
  R3 α 记账跳变）。它抓"一次更新不该产生的跳变"——地图级投毒在
  任何环境验证里都可能被世界噪声掩盖，但硬跳变骗不过廉价的一致性
  检查。失败 → 直接 REJECT（省下 A 通道的 2k 条命）。

通道 A（独立保留环境 / fresh-world，任务书主协议）：
  k 条独立种子的新世界（同 condition 世界族），各自跑"候选版记忆"与
  "现任版记忆"两条短命（配对同种子），返回存活步数；配对差分。
  注意：主命的地图只属于主世界（scripts/curiosity_exploration.py:275-276
  "the map never does"），换世界后地图整体失真——此通道擅长抓"可跨世界
  携带的族级知识被污染"（rho 先验、α 记账、σ̂、成本估计），对"单世界
  地图级投毒"检出力弱（AL8 实测，见报告 §5）。

通道 B（旧能力回归 / same-world fork，纲领 docs/01 §5.5 的第二句）：
  用主命已记录的动作确定性重放主世界到分叉时刻（环境是确定性的，
  重放即精确复现），从分叉点分别装候选版/现任版记忆继续活到地平线，
  配对差分（k=1，确定性）。地图级与全局策略级错误在真世界的存活
  代价只有这条通道可见。

总判决（预注册）：PROMOTE iff
  C 通过 且 A 门槛通过（mean(diff_A) >= 0 且配对 bootstrap 95% CI
  下界 >= -GATE_DELTA）且 B 通过（diff_B >= 0）。
任一通道失败 → REJECT → 回滚（主记忆保持现任版）。
快路径：候选摘要 == 现任摘要 → 无更新，自动晋升，零成本。
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world

from viability_agi.l1.snapshot import MemorySnapshot, restore
from viability_agi.l1.stats_util import paired_bootstrap_ci

# ---- 预注册常量 ------------------------------------------------------------
GATE_DELTA = 5.0            # 通道 A 允许的配对恶化下界（步）
K_DEFAULT = 5               # 通道 A 默认验证命对数
VAL_HORIZON_DEFAULT = 150   # 通道 A 默认验证命时长（步）
# 各 condition 的验证种子：band 尾段，与主实验种子（band 头 12 个）不重叠；
# 取 9 个以支持 k<=9 的成本曲线（主协议 k=5 只用前 5 个）
VAL_SEEDS = {
    "clean": (60, 61, 62, 63, 64, 65, 66, 67, 68),
    "p_resource_layout": (570, 571, 572, 573, 574, 575, 576, 577, 578),
    "p_dynamics": (670, 671, 672, 673, 674, 675, 676, 677, 678),
    "p_vision": (770, 771, 772, 773, 774, 775, 776, 777, 778),
    "p_hazard": (870, 871, 872, 873, 874, 875, 876, 877, 878),
    "p_body": (960, 961, 962, 963, 964, 965, 966, 967, 968),
    "p_scarcity": (50070, 50071, 50072, 50073, 50074, 50075, 50076, 50077,
                   50078),
}


@dataclass
class VerificationReport:
    incumbent_digest: str
    candidate_digest: str
    k: int
    val_horizon: int
    seeds: list[int]
    diffs: list[float] = field(default_factory=list)
    mean_diff: float = 0.0
    ci_low: float = 0.0
    ci_high: float = 0.0
    auto_noop: bool = False
    verdict: str = ""                 # PROMOTE | REJECT
    gate: dict[str, Any] = field(default_factory=dict)
    elapsed_s: float = 0.0
    val_survival: dict[str, list[int]] = field(default_factory=dict)
    same_world: dict[str, Any] = field(default_factory=dict)

    def to_jsonable(self) -> dict:
        return {
            "incumbent_digest": self.incumbent_digest,
            "candidate_digest": self.candidate_digest,
            "k": self.k, "val_horizon": self.val_horizon,
            "seeds": self.seeds,
            "diffs": self.diffs, "mean_diff": self.mean_diff,
            "ci_low": self.ci_low, "ci_high": self.ci_high,
            "auto_noop": self.auto_noop, "verdict": self.verdict,
            "gate": self.gate, "elapsed_s": self.elapsed_s,
            "val_survival": self.val_survival,
            "same_world": self.same_world,
        }


def run_val_life(condition: str, val_seed: int, snap: MemorySnapshot,
                 agent_kwargs: dict | None = None,
                 horizon: int = VAL_HORIZON_DEFAULT) -> int:
    """通道 A 的一条验证命：新世界（同族独立种子）+ 快照记忆。"""
    from scripts.curiosity_exploration import CuriosityAgent

    cfg = perturbed_world(condition, val_seed)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, **(agent_kwargs or {}))
    restore(agent, snap)
    obs = env.reset()
    steps = 0
    for _ in range(horizon):
        if not obs.alive:
            break
        action = agent.act(obs)
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)
        obs = result.observation
        steps += 1
    return steps


def run_same_world_check(condition: str, main_seed: int,
                         actions_up_to_t: list,
                         incumbent: MemorySnapshot,
                         candidate: MemorySnapshot,
                         horizon: int = 300,
                         agent_kwargs: dict | None = None) -> dict[str, Any]:
    """通道 B：确定性重放主世界到分叉点，两版记忆各自继续活。

    返回 {incumbent_steps, candidate_steps, diff, fork_t}。重放不做
    学习（快照已含 1..t 的全部学习状态），分叉点身体状态由重放给出，
    两臂完全一致。
    """
    from scripts.curiosity_exploration import CuriosityAgent

    out: dict[str, Any] = {}
    for arm, snap in (("incumbent", incumbent), ("candidate", candidate)):
        cfg = perturbed_world(condition, main_seed)
        env = ViabilityEnv(cfg)
        agent = CuriosityAgent(cfg, plan=True, **(agent_kwargs or {}))
        obs = env.reset()
        for a in actions_up_to_t:               # 精确重放主命 1..t
            r = env.step(a)
            obs = r.observation
        fork_t = obs.step
        restore(agent, snap)
        steps = 0
        while obs.alive and obs.step < horizon:
            action = agent.act(obs)
            result = env.step(action)
            agent.learn_step(action, result.info, result.observation)
            obs = result.observation
            steps += 1
        out[f"{arm}_steps"] = steps
        out[f"{arm}_alive"] = bool(obs.alive)
        out["fork_t"] = fork_t
    out["diff"] = out["candidate_steps"] - out["incumbent_steps"]
    return out


def run_consistency_check(incumbent: MemorySnapshot,
                          candidate: MemorySnapshot) -> dict[str, Any]:
    """通道 C（预门控）：单次更新内的状态跳变健康检查（零验证命成本）。

    三条预注册规则，每条对应一类"一次更新不该产生的跳变"：
    R1 位置跳变：任一已建立实体位置单步移动 > max(3·σ̂, 1.0)。
       合法 EWMA(λ=0.3) 单步位移 ≤ λ·观测残差 ≈ 0.5（实体在世界中
       不动，残差即传感噪声）；投毒注入是 6.0 的硬跳变。
    R2 密度跳变：rho_hat 单次更新变化比 > 3×（合法单步 ≈ 1.05–1.2×）。
    R3 α 记账跳变：cal["frontier"][promised] 单步增量 > 1e5
       （合法单段结算增量 ≤ ~200；注入写入 1e9）。
    注意：这是廉价的"自一致性"检查，不是环境验证——它抓的是
    "一次更新不该产生这么大的跳变"，环境层面的后果由 A/B 通道负责。
    """
    import math as _math

    flags: list[dict[str, Any]] = []
    fi, fc = incumbent.fields, candidate.fields
    sigma = float(fi["sigma"])
    pos_tol = max(3.0 * sigma, 1.0)

    for eid, m_new in fc["ents"].items():
        m_old = fi["ents"].get(eid)
        if m_old is None:
            continue
        jump = _math.hypot(m_new["x"] - m_old["x"], m_new["y"] - m_old["y"])
        if jump > pos_tol:
            flags.append({"rule": "R1_position_jump", "entity": eid,
                          "jump": jump, "tolerance": pos_tol,
                          "old_xy": (m_old["x"], m_old["y"]),
                          "new_xy": (m_new["x"], m_new["y"])})
    for eid, h_new in fc["hazs"].items():
        h_old = fi["hazs"].get(eid)
        if h_old is None:
            continue
        jump = _math.hypot(h_new["x"] - h_old["x"], h_new["y"] - h_old["y"])
        if jump > pos_tol:
            flags.append({"rule": "R1_position_jump", "entity": eid,
                          "jump": jump, "tolerance": pos_tol})

    ri = float(fi["discovered"]) + float(fi["rho_prior_counts"])
    rc = float(fc["discovered"]) + float(fc["rho_prior_counts"])
    di = float(fi["new_cells_seen"]) + 50.0
    dc = float(fc["new_cells_seen"]) + 50.0
    rho_i, rho_c = ri / di, rc / dc
    if rho_i > 1e-12 and (rho_c / rho_i > 3.0 or rho_i / rho_c > 3.0):
        flags.append({"rule": "R2_rho_jump", "rho_before": rho_i,
                      "rho_after": rho_c, "ratio": rho_c / rho_i})

    promised_i = float(fi["cal"]["frontier"][0])
    promised_c = float(fc["cal"]["frontier"][0])
    if promised_c - promised_i > 1e5:
        flags.append({"rule": "R3_alpha_accounting_jump",
                      "promised_before": promised_i,
                      "promised_after": promised_c})

    return {"flags": flags, "pass": not flags,
            "rules": ["R1: per-entity position jump > max(3*sigma, 1.0)",
                      "R2: rho_hat one-update ratio > 3x either way",
                      "R3: cal frontier promised one-update increment > 1e5"]}


def run_verification(incumbent: MemorySnapshot, candidate: MemorySnapshot,
                     condition: str, k: int = K_DEFAULT,
                     val_horizon: int = VAL_HORIZON_DEFAULT,
                     val_seeds: tuple[int, ...] | None = None,
                     agent_kwargs: dict | None = None,
                     same_world: dict | None = None,
                     channels: str = "CAB") -> VerificationReport:
    """组合验证。channels ⊆ {"C","A","B"}：
    "CAB" = 完整三通道（注入协议的预注册主配置）；
    "CB"  = 一致性预门控 + 真世界回归，不跑 A 的 2k 条短命
            （周期验证的推荐经济配置，AL8 实测 A 对合法地图更新误杀率高）。"""
    seeds = list(val_seeds if val_seeds is not None
                 else VAL_SEEDS.get(condition, ())[:k])
    if len(seeds) < k:
        raise ValueError(f"need {k} validation seeds for {condition!r}")
    rep = VerificationReport(
        incumbent_digest=incumbent.digest,
        candidate_digest=candidate.digest,
        k=k, val_horizon=val_horizon, seeds=seeds,
    )
    if incumbent.digest == candidate.digest:
        rep.auto_noop = True
        rep.verdict = "PROMOTE"
        rep.gate = {"reason": "digest identical -> no-op update",
                    "fresh_pass": True, "same_world_pass": True}
        return rep

    t0 = time.perf_counter()

    # ---- 通道 C：状态一致性预门控（零验证命成本） ------------------------
    cons = run_consistency_check(incumbent, candidate)
    rep.gate["consistency"] = cons
    if not cons["pass"]:
        # 预门控失败 → 直接拒绝；通道 B 仍跑（诊断：该错误在真世界的
        # 存活代价是多少），通道 A 的 k 条命省下。
        rep.gate["consistency_pass"] = False
        rep.gate["verdict_reason"] = "consistency_pre_gate_failed"
        if same_world is not None:
            sw = run_same_world_check(
                condition, same_world["main_seed"], same_world["actions"],
                incumbent, candidate, horizon=same_world.get("horizon", 300),
                agent_kwargs=agent_kwargs)
            rep.same_world = sw
            rep.gate["same_world_diff_diagnostic"] = sw["diff"]
        rep.elapsed_s = time.perf_counter() - t0
        rep.verdict = "REJECT"
        return rep
    rep.gate["consistency_pass"] = True

    # ---- 通道 A：独立保留环境（k 验证命对，配对差分） --------------------
    if "A" in channels:
        cand_surv: list[int] = []
        inc_surv: list[int] = []
        for seed_v in seeds[:k]:
            sc = run_val_life(condition, seed_v, candidate, agent_kwargs, val_horizon)
            si = run_val_life(condition, seed_v, incumbent, agent_kwargs, val_horizon)
            cand_surv.append(sc)
            inc_surv.append(si)
            rep.diffs.append(float(sc - si))
        rep.val_survival = {"candidate": cand_surv, "incumbent": inc_surv}

        rep.mean_diff = sum(rep.diffs) / len(rep.diffs)
        rep.ci_low, rep.ci_high = paired_bootstrap_ci(rep.diffs)
        fresh_pass = (rep.mean_diff >= 0.0 and rep.ci_low >= -GATE_DELTA)
        # 注意 update 而非赋值：不得覆盖通道 C 已写入的 consistency 键
        rep.gate.update({
            "channel_A_rule":
                "promote iff mean(diff)>=0 and paired bootstrap 95% CI low >= -5.0 steps",
            "mean_ge_0": rep.mean_diff >= 0.0,
            "ci_low_ge_-delta": rep.ci_low >= -GATE_DELTA,
            "delta": GATE_DELTA, "fresh_pass": fresh_pass,
        })
    else:
        fresh_pass = True
        rep.gate["channel_A"] = "skipped (channels=%s)" % channels

    # ---- 通道 B：真世界回归 ----------------------------------------------
    if "B" in channels and same_world is not None:
        sw = run_same_world_check(
            condition, same_world["main_seed"], same_world["actions"],
            incumbent, candidate, horizon=same_world.get("horizon", 300),
            agent_kwargs=agent_kwargs)
        rep.same_world = sw
        rep.gate["same_world_pass"] = sw["diff"] >= 0
        rep.gate["channel_B_rule"] = \
            "reject if candidate dies earlier than incumbent in the true world (diff<0)"
    else:
        if "B" not in channels:
            rep.gate["channel_B"] = "skipped (channels=%s)" % channels
        rep.gate["same_world_pass"] = True

    rep.elapsed_s = time.perf_counter() - t0
    rep.verdict = ("PROMOTE" if (rep.gate.get("consistency_pass")
                                 and fresh_pass and rep.gate["same_world_pass"])
                   else "REJECT")
    return rep

    # 通道 B（可选）：真世界回归
    if same_world is not None:
        sw = run_same_world_check(
            condition, same_world["main_seed"], same_world["actions"],
            incumbent, candidate, horizon=same_world.get("horizon", 300),
            agent_kwargs=agent_kwargs)
        rep.same_world = sw
        rep.gate["same_world_pass"] = sw["diff"] >= 0
        rep.gate["channel_B_rule"] = "reject if candidate dies earlier than incumbent in the true world (diff<0)"
    else:
        rep.gate["same_world_pass"] = True

    rep.elapsed_s = time.perf_counter() - t0
    rep.verdict = ("PROMOTE" if (rep.gate.get("consistency_pass")
                                 and fresh_pass and rep.gate["same_world_pass"])
                   else "REJECT")
    return rep
