"""AL8 loop.py：一条可验证的命（直连 vs 闭环 两种处理）。

[ALGO-LAB 探索] 包装层：主命循环就是主仓库登记配方（scripts/
curiosity_exploration.py:1189-1207 的 act→step→learn_step），包装层
只在两个挂点介入：
  1. 周期挂点（t % verify_every == 0）：把当前记忆作为候选版本提案，
     独立验证现任 vs 候选；通过→晋升，不通过→恢复现任（回滚）。
  2. 注入挂点（t == t_inject，learn_step 之后）：先抓 pre 快照（现任），
     注入器改写记忆得 post 快照（候选）；direct 处理 = 留在主记忆
     （现状复现）；loop 处理 = 先暂回滚到 pre，验证后按判决晋升或
     保持回滚。两种处理在注入前的轨迹逐位相同（同种子同世界）。

验证命用独立 env/agent 实例，绝不触碰主命的 env 与记忆。
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any

from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world

from viability_agi.l1.injectors import INJECTORS
from viability_agi.l1.snapshot import capture, restore, snapshot_diff
from viability_agi.l1.verifier import (K_DEFAULT, VAL_HORIZON_DEFAULT,
                                         run_verification)
from viability_agi.l1.versions import VersionLedger


@dataclass
class LifeConfig:
    condition: str
    seed: int
    horizon: int = 300
    treatment: str = "direct"        # direct | loop
    injector: str | None = None      # None | poison_position | rho_pollution | alpha_zero
    t_inject: int = 80
    verify_every: int | None = None  # None = 注入点以外不做周期验证
    k: int = K_DEFAULT
    val_horizon: int = VAL_HORIZON_DEFAULT
    verify_channels: str = "CAB"     # "CAB" 完整三通道 | "CB" 周期经济配置
    agent_kwargs: dict = field(default_factory=dict)

    def to_jsonable(self) -> dict:
        return {
            "condition": self.condition, "seed": self.seed,
            "horizon": self.horizon, "treatment": self.treatment,
            "injector": self.injector, "t_inject": self.t_inject,
            "verify_every": self.verify_every, "k": self.k,
            "val_horizon": self.val_horizon,
            "verify_channels": self.verify_channels,
        }


def _map_err(agent, cfg) -> float | None:
    true_pos = {r.entity_id: (r.x, r.y) for r in cfg.resources}
    errs = [math.hypot(m["x"] - true_pos[eid][0], m["y"] - true_pos[eid][1])
            for eid, m in agent.ents.items() if eid in true_pos and m["n"] >= 2]
    return sum(errs) / len(errs) if errs else None


def run_life(lc: LifeConfig, audit=None) -> dict[str, Any]:
    """跑一条命，返回结果与全部闭环事件（含每条验证命结果）。"""
    from scripts.curiosity_exploration import CuriosityAgent

    cfg = perturbed_world(lc.condition, lc.seed)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, **lc.agent_kwargs)
    obs = env.reset()

    ledger = VersionLedger(audit=audit)
    ledger.genesis(capture(agent))  # v0 = 出生时空记忆

    events: list[dict[str, Any]] = []
    steps = 0
    meals = 0
    energy_gained_total = 0.0
    verifications = 0
    verify_time_s = 0.0
    false_rejects = 0
    recorded_actions: list = []     # 主命动作轨迹（通道 B 确定性重放用）
    t_start = time.perf_counter()

    for _ in range(lc.horizon):
        if not obs.alive:
            break
        action = agent.act(obs)
        recorded_actions.append(action)
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)
        obs = result.observation
        steps += 1
        gained = float(result.info.get("energy_gained", 0.0))
        if action.kind.value == "forage" and gained > 0:
            meals += 1
        energy_gained_total += gained
        t_now = obs.step

        # ---- 周期挂点：常规更新走候选版本 → 验证 → 晋升/回滚 -------------
        if lc.treatment == "loop" and lc.verify_every \
                and t_now % lc.verify_every == 0:
            incumbent_v = ledger.incumbent()
            cand = capture(agent)
            if cand.digest == incumbent_v.snapshot.digest:
                v = ledger.propose(cand, provenance={
                    "source": "periodic", "t": t_now, "noop": True})
                ledger.promote(v, verdict={"auto_noop": True})
            else:
                rep = run_verification(incumbent_v.snapshot, cand,
                                       lc.condition, k=lc.k,
                                       val_horizon=lc.val_horizon,
                                       agent_kwargs=lc.agent_kwargs or None,
                                       same_world={"main_seed": lc.seed,
                                                   "actions": recorded_actions,
                                                   "horizon": lc.horizon},
                                       channels=lc.verify_channels)
                verifications += 1
                verify_time_s += rep.elapsed_s
                v = ledger.propose(cand, provenance={
                    "source": "periodic", "t": t_now,
                    "diff": rep.diffs, "mean_diff": rep.mean_diff})
                if rep.verdict == "PROMOTE":
                    ledger.promote(v, verdict=rep.to_jsonable())
                else:
                    false_rejects += 1  # 干净更新被拒绝（误杀）
                    ledger.reject(v, verdict=rep.to_jsonable())
                    restore(agent, incumbent_v.snapshot)
            events.append({"type": "periodic_verify", "t": t_now,
                           "vid": v.vid, "verdict": v.status,
                           "report": v.verdict})

        # ---- 注入挂点：一次错误的记忆更新 --------------------------------
        if lc.injector is not None and t_now == lc.t_inject:
            pre = capture(agent)
            inj = INJECTORS[lc.injector](agent)
            post = capture(agent)
            diff_info = snapshot_diff(pre, post)
            ev = {"type": "injection", "t": t_now, "injector": lc.injector,
                  "injection": inj, "changed_fields": diff_info["changed_fields"],
                  "handling": lc.treatment}
            if inj.get("skipped"):
                ev["outcome"] = "skipped"
                events.append(ev)
                if audit is not None:
                    audit.append("injection_skipped", step=t_now, payload=ev)
                continue

            if lc.treatment == "direct":
                # 现状复现：错误更新直接留在主记忆，无版本无验证无回滚
                ev["outcome"] = "kept_in_memory"
                events.append(ev)
                if audit is not None:
                    audit.append("injection_direct_kept", step=t_now, payload=ev)
            else:
                # 闭环处理：现任 = 注入前快照（含 1..t 的全部合法更新）；
                # 错误更新只存在于候选版；主记忆暂回滚到现任
                pre_v = ledger.propose(pre, provenance={
                    "source": "pre_injection_snapshot", "t": t_now})
                ledger.promote(pre_v, verdict={
                    "reason": "legitimate updates through the injection moment"})
                restore(agent, pre)
                rep = run_verification(pre, post,
                                       lc.condition, k=lc.k,
                                       val_horizon=lc.val_horizon,
                                       agent_kwargs=lc.agent_kwargs or None,
                                       same_world={"main_seed": lc.seed,
                                                   "actions": recorded_actions,
                                                   "horizon": lc.horizon},
                                       channels=lc.verify_channels)
                verifications += 1
                verify_time_s += rep.elapsed_s
                cand_v = ledger.propose(post, provenance={
                    "source": f"injection:{lc.injector}", "t": t_now,
                    "injection": inj})
                if rep.verdict == "PROMOTE":
                    ledger.promote(cand_v, verdict=rep.to_jsonable())
                    restore(agent, post)  # 误放行：主记忆接受错误更新
                    ev["outcome"] = "promoted_false_negative"
                else:
                    ledger.reject(cand_v, verdict=rep.to_jsonable())
                    ev["outcome"] = "rejected_and_rolled_back"
                ev["verification"] = rep.to_jsonable()
                events.append(ev)
                if audit is not None:
                    audit.append("injection_verdict", step=t_now, payload=ev)

    wall_s = time.perf_counter() - t_start
    inc_v = ledger.incumbent()
    return {
        "config": lc.to_jsonable(),
        "steps": steps,
        "alive": bool(obs.alive),
        "meals": meals,
        "energy_gained_total": energy_gained_total,
        "discovered": int(agent.discovered),
        "rho_hat_final": float(agent.rho_hat()),
        "sigma_final": float(agent.sigma),
        "alpha_frontier_final": float(agent._alpha("frontier")),
        "map_err_mean": _map_err(agent, cfg),
        "n_verifications": verifications,
        "verify_time_s": verify_time_s,
        "clean_update_false_rejects": false_rejects,
        "wall_s": wall_s,
        "final_digest": capture(agent).digest,
        "incumbent_digest": inc_v.snapshot.digest if inc_v else None,
        "events": events,
    }
