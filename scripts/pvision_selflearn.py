"""docs/93: self-learned search structure on p_vision.

Can the search structure that recovered 85% of the perception tax (docs/92)
be LEARNED from embodied experience instead of hand-picked by the researcher?

Innate skeleton (frozen, docs/91): spatial memory denoising, flee-when-
critical, estimate-distance forage, net-gain targeting, energy-ledger guards.
Learned axes (this experiment): search fallback mode {wander, coverage} and
return radius theta {5, 10, 20} — a 6-arm epsilon-greedy bandit whose only
feedback signal is the agent's own survival (steps per lifetime).

Lifetime = the 80 registered p_vision worlds (700-779) in ascending order;
each world is new (map resets), only the value table V persists — the agent
learns a strategy, not a map.

Gates (docs/93 §5, mechanical):
  G0 equivalence: reference arm (coverage,10) per-seed steps == docs/92
     mem_scan exactly; (wander,10) == mem_greedy exactly.
  G1 primary: learner episodes 41-80 vs fixed mem_scan on seeds 740-779,
     paired steps diff, registered bootstrap CI, three-state.
  G2 convergence: most-selected arm in the final 20 episodes is in the
     reference grid's top-2 by survival.
  G3 learning curve (descriptive): per-20-episode block survival/steps.
  G4 exploration cost (descriptive): share + mean steps of eps-greedy
     explorations in the final 40 episodes.

Usage:
  python scripts/pvision_selflearn.py --mode dev      # mechanism only
  python scripts/pvision_selflearn.py --mode formal   # registered band, once
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.episodic_action_probe import paired_bootstrap_ci  # noqa: E402
from scripts.pvision_structure import (  # noqa: E402
    DEV_BAND, FORMAL_BAND, HORIZON, RESULTS_DIR, run_structural, three_state,
)

# docs/93 §3 learner spec (registered, frozen)
ARMS = [("wander", 5.0), ("wander", 10.0), ("wander", 20.0),
        ("coverage", 5.0), ("coverage", 10.0), ("coverage", 20.0)]
EPS = 0.2
ALPHA = 0.3
LEARNER_SEED = 20261104
EVAL_SPLIT = 40  # episodes 41-80 are the evaluation half


def run_reference_grid(band: list[int]) -> dict:
    grid = {}
    for mode, theta in ARMS:
        key = f"{mode}_{theta:g}"
        per_seed = [run_structural(mode, theta, s) for s in band]
        grid[key] = {
            "survival": sum(r["survived"] for r in per_seed) / len(per_seed),
            "mean_steps": statistics.fmean(r["steps"] for r in per_seed),
            "per_seed": per_seed,
        }
        print(f"  ref {key:14s} surv={grid[key]['survival']:.3f} "
              f"steps={grid[key]['mean_steps']:.1f}", flush=True)
    return grid


def run_learner(band: list[int], v_init: float = 0.0):
    # docs/95: v_init is the ONLY knob vs docs/93 (default 0 = naive/pessimistic
    # init reproducing docs/93; 300 = optimism in the face of uncertainty).
    rng = random.Random(LEARNER_SEED)
    V = [v_init] * len(ARMS)
    episodes = []
    for i, seed in enumerate(band):
        if rng.random() < EPS:
            a, greedy = rng.randrange(len(ARMS)), False
        else:
            a, greedy = max(range(len(ARMS)), key=lambda j: (V[j], -j)), True
        mode, theta = ARMS[a]
        r = run_structural(mode, theta, seed)
        V[a] = (1 - ALPHA) * V[a] + ALPHA * r["steps"]
        episodes.append({"episode": i + 1, "seed": seed,
                         "arm": f"{mode}_{theta:g}", "steps": r["steps"],
                         "survived": r["survived"], "greedy": greedy,
                         "V_after": [round(v, 1) for v in V]})
        if (i + 1) % 10 == 0 or i + 1 == len(band):
            print(f"  ep {i + 1:3d} seed {seed} arm {ARMS[a][0]}_{ARMS[a][1]:g} "
                  f"steps={r['steps']:3d} V={[round(v) for v in V]}", flush=True)
    return episodes


def g0_equivalence(grid: dict, baseline_file: str, band: list[int]) -> dict:
    """Reference arms (coverage,10)/(wander,10) must reproduce docs/92 exactly."""
    base = json.loads((RESULTS_DIR / baseline_file).read_text(encoding="utf-8"))
    out = {}
    for key, arm in (("coverage_10", "mem_scan"), ("wander_10", "mem_greedy")):
        got = [r["steps"] for r in grid[key]["per_seed"]]
        want = [r["steps"] for r in base["per_seed"][arm]]
        out[key] = {"matches": got == want, "n": len(got)}
        print(f"  G0 {key} vs {arm}: {'EXACT MATCH' if got == want else 'DRIFT!'}",
              flush=True)
    return out


def judge(grid: dict, episodes: list[dict], band: list[int]) -> dict:
    # G1: learner eps 41-80 vs fixed mem_scan on the same seeds, paired steps.
    learn_eval = episodes[EVAL_SPLIT:]
    scan_steps = {r["seed"]: r["steps"] for r in grid["coverage_10"]["per_seed"]}
    scan_alive = {r["seed"]: r["survived"] for r in grid["coverage_10"]["per_seed"]}
    diffs = [e["steps"] - scan_steps[e["seed"]] for e in learn_eval]
    ci = paired_bootstrap_ci(diffs)
    g1 = {"mean_diff": statistics.fmean(diffs),
          "ci95": [ci[0], ci[1]], "three_state": three_state(ci),
          "surv_learner": sum(e["survived"] for e in learn_eval) / len(learn_eval),
          "surv_memscan": sum(bool(scan_alive[e["seed"]]) for e in learn_eval)
                          / len(learn_eval)}
    # G2: most-selected arm in final 20 episodes in reference top-2 by survival.
    # Tie-break (deterministic): count desc, reference survival desc, name asc.
    final20 = Counter(e["arm"] for e in episodes[-20:])
    top_arm = sorted(final20.items(),
                     key=lambda kv: (-kv[1], -grid[kv[0]]["survival"], kv[0]))[0][0]
    ranked = sorted(grid, key=lambda k: -grid[k]["survival"])
    g2 = {"final20_mode": top_arm, "final20_counts": dict(final20),
          "reference_top2": ranked[:2],
          "in_top2": top_arm in ranked[:2]}
    # G3: learning curve per 20-episode block.
    blocks = []
    for b in range(0, len(episodes), 20):
        chunk = episodes[b:b + 20]
        blocks.append({"episodes": f"{b + 1}-{b + len(chunk)}",
                       "survival": sum(e["survived"] for e in chunk) / len(chunk),
                       "mean_steps": statistics.fmean(e["steps"] for e in chunk),
                       "arms": dict(Counter(e["arm"] for e in chunk))})
    # G4: exploration cost in the evaluation half.
    expl = [e for e in learn_eval if not e["greedy"]]
    g4 = {"exploration_share": len(expl) / len(learn_eval),
          "exploration_mean_steps": (statistics.fmean(e["steps"] for e in expl)
                                     if expl else None),
          "greedy_mean_steps": statistics.fmean(
              e["steps"] for e in learn_eval if e["greedy"])}
    return {"G1_selflearn_vs_design": g1, "G2_convergence": g2,
            "G3_learning_curve": blocks, "G4_exploration_cost": g4}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("dev", "formal"), required=True)
    ap.add_argument("--v-init", type=float, default=0.0,
                    help="bandit value init: 0=docs/93 naive, 300=docs/95 optimistic")
    ap.add_argument("--tag", default="", help="output filename suffix")
    args = ap.parse_args()
    band = list(DEV_BAND if args.mode == "dev" else FORMAL_BAND)

    print(f"=== reference grid ({args.mode}, {len(band)} seeds) ===", flush=True)
    grid = run_reference_grid(band)
    baseline = ("pvision_structure_dev.json" if args.mode == "dev"
                else "pvision_structure_formal.json")
    g0 = g0_equivalence(grid, baseline, band)
    if args.mode == "formal":
        assert all(v["matches"] for v in g0.values()), \
            f"G0 equivalence failed: {g0} — refactor drifted, do not interpret"

    print(f"=== learner (eps-greedy, eps={EPS}, alpha={ALPHA}, "
          f"v_init={args.v_init}, rng={LEARNER_SEED}) ===", flush=True)
    episodes = run_learner(band, v_init=args.v_init)

    report = {"what": f"docs/93/95 self-learned search structure ({args.mode})",
              "mode": args.mode, "horizon": HORIZON,
              "seed_band": [band[0], band[-1]],
              "learner_spec": {"arms": [[m, t] for m, t in ARMS], "eps": EPS,
                               "alpha": ALPHA, "rng": LEARNER_SEED,
                               "v_init": args.v_init, "eval_split": EVAL_SPLIT},
              "G0_equivalence": g0,
              "reference_grid": {k: {kk: vv for kk, vv in v.items() if kk != "per_seed"}
                                 for k, v in grid.items()},
              "verdicts": judge(grid, episodes, band) if args.mode == "formal" else None,
              "episodes": episodes}
    out = RESULTS_DIR / f"pvision_selflearn_{args.mode}{args.tag}.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    print(f"wrote {out.name}", flush=True)
    if args.mode == "formal":
        print(json.dumps(report["verdicts"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
