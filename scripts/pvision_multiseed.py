"""docs/97: multi-learner-seed external validity of the docs/94->96 flip.

Is the optimistic-init flip (docs/94 confirmed_failure -> docs/96
indeterminate + convergence to the reference top arm) structural, or an
artifact of the single registered learner RNG 20261104?

20 registered learner seeds (20261105-20261124) x 2 configs (v_init 0/300),
everything else byte-identical to docs/93/95: same 6 arms, eps 0.2, alpha
0.3, greedy tie-break (V, -index), eval split 41-80, registered band 700-780,
horizon 300.

Memoization (declared in docs/97 §2): an episode is a deterministic function
of (mode, theta, world seed) — independent of the learner seed — so episodes
are cached by that key across configs and learner runs (space <= 6 x 80).
Pure memoization, changes no statistic; the grid is still asserted per-seed
EXACT against the docs/92 formal JSON before any verdict.

Per (config, learner seed) — mechanical, docs/97 §3:
  G1: paired steps diff of eval-half episodes vs mem_scan on the same seeds,
      registered bootstrap CI, three-state.
  G2: most-selected arm of the final 20 episodes in reference top-2.
  headline := G1 in {pass, indeterminate} and G2.

Aggregate verdict (mechanical):
  R_opt >= 0.8 and R_naive <= 0.2  -> flip_structural
  R_opt >= 0.8                     -> optimistic_robust_naive_mixed
  R_opt >= 0.5                     -> optimistic_partial
  else                             -> optimistic_not_robust

Usage:
  python scripts/pvision_multiseed.py --mode dev            # 3 seeds, dev band
  python scripts/pvision_multiseed.py --mode formal         # 20 seeds, once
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
from scripts.pvision_selflearn import (  # noqa: E402
    ALPHA, ARMS, DEV_BAND, EPS, EVAL_SPLIT, FORMAL_BAND, HORIZON, RESULTS_DIR,
    run_structural, three_state,
)

LEARNER_SEEDS = list(range(20261105, 20261125))  # docs/97 §2, registered
CONFIGS = {"naive": 0.0, "optimistic": 300.0}    # docs/93 vs docs/95

_CACHE: dict[tuple[str, float, int], dict] = {}


def cached_episode(mode: str, theta: float, seed: int) -> dict:
    key = (mode, theta, seed)
    if key not in _CACHE:
        _CACHE[key] = run_structural(mode, theta, seed)
    return _CACHE[key]


def run_learner(band: list[int], v_init: float, learner_seed: int) -> list[dict]:
    """Byte-identical selection logic to docs/93 run_learner, per-seed RNG."""
    rng = random.Random(learner_seed)
    V = [v_init] * len(ARMS)
    episodes = []
    for i, seed in enumerate(band):
        if rng.random() < EPS:
            a, greedy = rng.randrange(len(ARMS)), False
        else:
            a, greedy = max(range(len(ARMS)), key=lambda j: (V[j], -j)), True
        mode, theta = ARMS[a]
        r = cached_episode(mode, theta, seed)
        V[a] = (1 - ALPHA) * V[a] + ALPHA * r["steps"]
        episodes.append({"episode": i + 1, "seed": seed,
                         "arm": f"{mode}_{theta:g}", "steps": r["steps"],
                         "survived": r["survived"], "greedy": greedy})
    return episodes


def build_grid(band: list[int], baseline_file: str) -> tuple[dict, dict, list[str]]:
    grid = {}
    for mode, theta in ARMS:
        key = f"{mode}_{theta:g}"
        per = [cached_episode(mode, theta, s) for s in band]
        grid[key] = {"survival": sum(r["survived"] for r in per) / len(per),
                     "mean_steps": statistics.fmean(r["steps"] for r in per),
                     "per_seed": per}
        print(f"  ref {key:14s} surv={grid[key]['survival']:.3f} "
              f"steps={grid[key]['mean_steps']:.1f}", flush=True)
    base = json.loads((RESULTS_DIR / baseline_file).read_text(encoding="utf-8"))
    g0 = {}
    for key, arm in (("coverage_10", "mem_scan"), ("wander_10", "mem_greedy")):
        got = [r["steps"] for r in grid[key]["per_seed"]]
        want = [r["steps"] for r in base["per_seed"][arm]]
        g0[key] = got == want
        print(f"  G0 {key} vs {arm}: {'EXACT MATCH' if got == want else 'DRIFT!'}",
              flush=True)
    ranked = sorted(grid, key=lambda k: (-grid[k]["survival"], k))
    return grid, g0, ranked[:2]


def per_seed_verdict(grid: dict, episodes: list[dict], top2: list[str]) -> dict:
    scan_steps = {r["seed"]: r["steps"] for r in grid["coverage_10"]["per_seed"]}
    # formal band: registered eval split 41-80 (docs/93). dev band has only 10
    # episodes, so the split scales to the second half — mechanism smoke only.
    split = EVAL_SPLIT if len(episodes) >= 2 * EVAL_SPLIT else len(episodes) // 2
    ev = episodes[split:]
    diffs = [e["steps"] - scan_steps[e["seed"]] for e in ev]
    ci = paired_bootstrap_ci(diffs)
    g1_state = three_state(ci)
    final20 = Counter(e["arm"] for e in episodes[-20:])
    top_arm = sorted(final20.items(),
                     key=lambda kv: (-kv[1], -grid[kv[0]]["survival"], kv[0]))[0][0]
    g2 = top_arm in top2
    return {"g1_state": g1_state,
            "g1_mean_diff": statistics.fmean(diffs),
            "g2": g2, "final_mode": top_arm,
            "eval_surv": sum(e["survived"] for e in ev) / len(ev),
            "headline": g1_state in ("pass", "indeterminate") and g2}


def aggregate(config_results: dict[str, list[dict]]) -> dict:
    out = {}
    for name, results in config_results.items():
        states = Counter(r["g1_state"] for r in results)
        diffs = [r["g1_mean_diff"] for r in results]
        ci = paired_bootstrap_ci(diffs) if len(set(diffs)) > 1 else (diffs[0], diffs[0])
        out[name] = {
            "headline_rate": sum(r["headline"] for r in results) / len(results),
            "g1_states": dict(states),
            "g2_true": sum(r["g2"] for r in results),
            "g1_mean_diff_across_seeds": statistics.fmean(diffs),
            "g1_diff_ci_across_seeds": [ci[0], ci[1]],
            "final_mode_histogram": dict(Counter(r["final_mode"] for r in results)),
            "eval_surv_mean": statistics.fmean(r["eval_surv"] for r in results),
        }
    r_opt = out["optimistic"]["headline_rate"]
    r_naive = out["naive"]["headline_rate"]
    if r_opt >= 0.8 and r_naive <= 0.2:
        verdict = "flip_structural"
    elif r_opt >= 0.8:
        verdict = "optimistic_robust_naive_mixed"
    elif r_opt >= 0.5:
        verdict = "optimistic_partial"
    else:
        verdict = "optimistic_not_robust"
    return {"per_config": out, "R_optimistic": r_opt, "R_naive": r_naive,
            "verdict": verdict}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("dev", "formal"), required=True)
    args = ap.parse_args()
    band = list(DEV_BAND if args.mode == "dev" else FORMAL_BAND)
    seeds = LEARNER_SEEDS if args.mode == "formal" else LEARNER_SEEDS[:3]
    baseline = ("pvision_structure_dev.json" if args.mode == "dev"
                else "pvision_structure_formal.json")

    print(f"=== reference grid ({args.mode}, {len(band)} seeds, "
          f"{len(seeds)} learner seeds/config) ===", flush=True)
    grid, g0, top2 = build_grid(band, baseline)
    print(f"  reference top-2: {top2}", flush=True)
    if args.mode == "formal":
        assert all(g0.values()), f"G0 equivalence failed: {g0} — stop, do not interpret"

    config_results: dict[str, list[dict]] = {}
    for name, v_init in CONFIGS.items():
        config_results[name] = []
        for ls in seeds:
            episodes = run_learner(band, v_init, ls)
            v = per_seed_verdict(grid, episodes, top2)
            v["learner_seed"] = ls
            config_results[name].append(v)
            print(f"  [{name:10s} ls={ls}] G1={v['g1_state']:18s} "
                  f"G2={v['g2']} mode={v['final_mode']} "
                  f"eval_surv={v['eval_surv']:.2f} "
                  f"headline={v['headline']}", flush=True)

    agg = aggregate(config_results)
    print(json.dumps(agg, ensure_ascii=False, indent=2), flush=True)

    report = {"what": f"docs/97 multi-learner-seed external validity ({args.mode})",
              "mode": args.mode, "horizon": HORIZON,
              "seed_band": [band[0], band[-1]],
              "learner_seeds": seeds,
              "configs": CONFIGS,
              "reference_top2": top2,
              "G0_equivalence": g0,
              "reference_grid": {k: {kk: vv for kk, vv in v.items()
                                     if kk != "per_seed"}
                                 for k, v in grid.items()},
              "aggregate": agg,
              "per_seed_results": config_results}
    out = RESULTS_DIR / f"pvision_multiseed_{args.mode}.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    print(f"wrote {out.name}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
