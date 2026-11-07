# -*- coding: utf-8 -*-
"""AL43 vein 2 (F07/F08): offline replay of the AL4 bandit reward table.

[ALGO-LAB 探索][非正式][纯离线——零新命]

Two questions the AL40 registry left open on F07/F08 that AL4 did NOT answer:

  Q1 (F07 hook, docs/94 §5.2 "更长一生可能让朴素 ε-greedy 也收敛" + docs/100 §5.2
      预算-收敛曲线): does the naive ε-greedy (V0=0) learner converge when the
      budget is the FULL registered band (T=80 worlds, exactly the docs/94
      protocol) instead of AL4's T=32 truncation?
  Q2 (C-class "未检验的替代形态", docs/100 §5.3 UCB route + AL4 §6.1 arm-space
      repair): after removing the no-op arms (wander_20 == wander_10 and
      coverage_20 == coverage_10, AL4 §1.1 bit-identity), does TS-Beta remain
      the best learner on the repaired 4-arm problem, and does the small-sample
      rematch change the ranking?

Data: algo_lab/results/AL4_reward_table.json (6 arms x 80 seeds deterministic
cache, triple-verified by AL4 against docs/94 grid + docs/92 G0 byte-equality).
No new episodes anywhere: every "pull" is a cached table lookup.
"""
from __future__ import annotations

import json
import random
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "algo_lab"))
sys.path.insert(0, str(ROOT / "algo_lab" / "algorithms"))

from algorithms.bandit import AGENTS  # noqa: E402

TABLE_PATH = ROOT / "algo_lab" / "results" / "AL4_reward_table.json"
OUT = ROOT / "results" / "bandit_replay_mainline_20261107.json"

LEARNER_SEEDS = [20261104] + list(range(20261105, 20261116))  # AL4 冻结带
SIX_ARMS = ["wander_5", "wander_10", "wander_20", "coverage_5",
            "coverage_10", "coverage_20"]
FOUR_ARMS = ["wander_5", "wander_10", "coverage_5", "coverage_10"]
# T-specific-schedule algorithms (T=32 exact stages); excluded from T=80 with note
T32_ONLY = {"sha"}


def load_table() -> dict:
    return json.load(open(TABLE_PATH, encoding="utf-8"))["table"]


class TableEnv:
    """Cached-reward bandit over an arbitrary arm subset (zero episodes)."""

    def __init__(self, table: dict, arms: list[str], band: list[int]):
        self.arms = arms
        self.steps = [[table[k][str(s)]["steps"] for s in band] for k in arms]
        self.surv = [[table[k][str(s)]["survived"] for s in band] for k in arms]

    def pull(self, t: int, arm: int):
        return self.steps[arm][t - 1], self.surv[arm][t - 1]

    def arm_mean_steps(self, arm: int) -> float:
        return statistics.fmean(self.steps[arm])

    def best_arm(self) -> int:
        return max(range(len(self.arms)), key=lambda a: self.arm_mean_steps(a))


def run_agent(name: str, env: TableEnv, T: int, learner_seed: int) -> dict:
    agent = AGENTS[name](K=len(env.arms), T=T)
    rng = random.Random(learner_seed)
    best_curve = []
    pulls = [0] * len(env.arms)
    for t in range(1, T + 1):
        arm = agent.select(t, rng)
        steps, surv = env.pull(t, arm)
        agent.update(arm, steps, surv)
        pulls[arm] += 1
        best_curve.append(agent.current_best())
    final = agent.current_best()
    half = T // 2
    eval_rows = [env.pull(t, 0)[0] for t in range(1, 1)]  # placeholder
    # eval-segment exploited-arm quality: true mean steps of current_best per t
    curve_true = [env.arm_mean_steps(a) for a in best_curve]
    return {
        "final_best": final,
        "final_best_name": env.arms[final],
        "best_curve_true": [round(v, 2) for v in curve_true],
        "final_true_mean": round(env.arm_mean_steps(final), 2),
        "eval_true_mean": round(statistics.fmean(curve_true[half:]), 2),
        "catastrophic": env.arms[final].startswith("wander"),
        "pulls": pulls,
        "waste_share": round(1 - sum(pulls[a] for a in range(len(env.arms))
                                     if env.arms[a].startswith("coverage")) / T, 4),
        "b_star": next((i + 1 for i, v in enumerate(curve_true)
                        if v >= max(env.arm_mean_steps(a) for a in range(len(env.arms))) - 5
                        and all(w >= max(env.arm_mean_steps(a) for a in range(len(env.arms))) - 5
                                for w in curve_true[i:])), None),
    }


def main() -> int:
    table = load_table()
    band80 = list(range(700, 780))
    out = {"what": "AL43 vein2 F07/F08 AL4 reward-table offline replay "
                   "[ALGO-LAB 探索][非正式][零新命]",
           "learner_seeds": LEARNER_SEEDS, "q1_T80": {}, "q2_4arm": {},
           "reference": {}}

    # band reference (true means) for both arm spaces
    env6 = TableEnv(table, SIX_ARMS, band80)
    env4 = TableEnv(table, FOUR_ARMS, band80)
    out["reference"]["band6_means"] = {k: round(env6.arm_mean_steps(i), 2)
                                       for i, k in enumerate(SIX_ARMS)}
    out["reference"]["band4_means"] = {k: round(env4.arm_mean_steps(i), 2)
                                       for i, k in enumerate(FOUR_ARMS)}
    out["reference"]["top2_6arm"] = ["coverage_5", "coverage_10"]

    # sanity: bit-identity of the no-op arms on the full band (AL4 found it on
    # 700-731; verify on all 80 before using the 4-arm space)
    id_w = all(table["wander_10"][str(s)] == table["wander_20"][str(s)]
               for s in band80)
    id_c = all(table["coverage_10"][str(s)] == table["coverage_20"][str(s)]
               for s in band80)
    out["reference"]["noop_bit_identity_full_band"] = {"wander_10_vs_20": id_w,
                                                       "coverage_10_vs_20": id_c}

    # ---- Q1: T=80 budget-convergence (docs/94 original budget) ------------
    names_q1 = [n for n in AGENTS if n not in T32_ONLY]
    for name in names_q1:
        rows = [run_agent(name, env6, 80, s) for s in LEARNER_SEEDS]
        out["q1_T80"][name] = {
            "final_true_mean": round(statistics.fmean(r["final_true_mean"] for r in rows), 2),
            "eval_true_mean": round(statistics.fmean(r["eval_true_mean"] for r in rows), 2),
            "catastrophic_share": round(statistics.fmean(float(r["catastrophic"]) for r in rows), 4),
            "final_in_coverage": round(statistics.fmean(
                float(r["final_best_name"].startswith("coverage")) for r in rows), 4),
            "final_coverage5": round(statistics.fmean(
                float(r["final_best_name"] == "coverage_5") for r in rows), 4),
            "median_b_star": statistics.median([r["b_star"] for r in rows
                                                if r["b_star"] is not None] or [-1]),
            "waste_share": round(statistics.fmean(r["waste_share"] for r in rows), 4),
            "b_curve": {b: round(statistics.fmean(r["best_curve_true"][b - 1] for r in rows), 1)
                        for b in (8, 16, 24, 32, 48, 64, 80)},
        }

    # ---- Q2: 4-arm rematch (no-op arms removed) ---------------------------
    for name in names_q1:
        rows = [run_agent(name, env4, 80, s) for s in LEARNER_SEEDS]
        out["q2_4arm"][name] = {
            "final_true_mean": round(statistics.fmean(r["final_true_mean"] for r in rows), 2),
            "eval_true_mean": round(statistics.fmean(r["eval_true_mean"] for r in rows), 2),
            "catastrophic_share": round(statistics.fmean(float(r["catastrophic"]) for r in rows), 4),
            "final_coverage5": round(statistics.fmean(
                float(r["final_best_name"] == "coverage_5") for r in rows), 4),
            "waste_share": round(statistics.fmean(r["waste_share"] for r in rows), 4),
        }

    # ---- 6-arm vs 4-arm ranking change ------------------------------------
    rank6 = sorted(out["q1_T80"], key=lambda n: -out["q1_T80"][n]["final_true_mean"])
    rank4 = sorted(out["q2_4arm"], key=lambda n: -out["q2_4arm"][n]["final_true_mean"])
    out["q2_4arm"]["_ranking_T80_6arm"] = rank6
    out["q2_4arm"]["_ranking_T80_4arm"] = rank4

    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    print("wrote", OUT.name)
    for name in ("eps_greedy_naive", "eps_greedy_optimistic", "ts_beta", "ucb1"):
        q1 = out["q1_T80"][name]
        print(f"T80 {name:22s} final={q1['final_true_mean']:6.1f} "
              f"cat={q1['catastrophic_share']:.3f} cov5={q1['final_coverage5']:.3f} "
              f"b*={q1['median_b_star']}")
    for name in ("eps_greedy_naive", "eps_greedy_optimistic", "ts_beta", "ucb1"):
        q2 = out["q2_4arm"][name]
        print(f"4arm {name:21s} final={q2['final_true_mean']:6.1f} "
              f"cat={q2['catastrophic_share']:.3f} cov5={q2['final_coverage5']:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


