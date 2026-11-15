"""Phase B of docs/111: the registered G0-G4 battery on the candidate-style
coupling (COUPLE_BONUS = 0.5), 240 paired lives on fresh registered seeds.

Everything here follows docs/111: criteria, thresholds (0.05), the seed bands
and the sample size are the registered ones. The only additions are the
implementation details docs/111 left open, and they are reported in the
results document, not changed here.

G0  feedback vs no-feedback, paired, 240 pairs
G1  self-prediction iteration: fixed point or short cycle? (3 starting values)
G2  endogeneity: change history vs change the external stream
G3  replay: focus trail reproduced, and P recomputed == recorded prediction
G4  no shortcut: a short predictor must be clearly worse than full replay

Run: .venv\\Scripts\\python.exe scripts\\l1_phase_b.py
"""
from __future__ import annotations

import copy
import json
import math
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN  # noqa: E402
from scripts.l1_phase_a_probe import make_predictor  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import SEED_BANDS, perturbed_world  # noqa: E402

_PLAN[0] = True

# --- registered (docs/111 §1-§5) -------------------------------------------
BONUS = 0.5
THRESHOLD = 0.05
BOOTSTRAP_ITERS = 20000
BOOTSTRAP_SEED = 20261105
G1_ITERATIONS = 64
G1_FIXED_RUN = 4          # consecutive equal predictions
G1_MAX_CYCLE = 8
G2_HISTORY = 30           # K: preloaded focus history length
G3_CHECK_LIVES = 6
G4_WINDOW = 8
G4_NGRAM = 3
G4_MAX_ACCURACY = 0.80
# execution scale for G1/G2 (docs/111 fixes the G0 scale at 240 pairs)
SUB_PAIRS = 12

COND_BANDS = {
    "clean": (2_200_000, 80),
    "p_body": (2_202_000, 80),
    "p_vision": (2_204_000, 80),
}
# registered starting values for the G1 iteration (one per focus branch family)
G1_STARTS = ("rest", "target_chain", "target_frontier")


def run_life(cond: str, seed: int, bonus: float = 0.0, hook=None,
             inject=None, horizon: int = HORIZON):
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, self_predict_hook=hook,
                            couple_bonus=bonus)
    agent.reset()
    if inject:
        agent.focus_hist = [dict(f) for f in inject]
    observation = env.reset()
    trail = []
    for _ in range(horizon):
        if not observation.alive:
            break
        action = agent.act(observation)
        focus = agent.last_focus or {}
        trail.append((focus.get("branch"), focus.get("target_id")))
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)
        observation = result.observation
    return trail, agent


def disagreement(left, right) -> float:
    n = min(len(left), len(right))
    differing = sum(1 for i in range(n) if left[i] != right[i])
    tail = abs(len(left) - len(right))
    return (differing + tail) / max(len(left), len(right), 1)


def bootstrap_ci(values, iters=BOOTSTRAP_ITERS, seed=BOOTSTRAP_SEED):
    if not values:
        return (float("nan"), float("nan"))
    rng = random.Random(seed)
    n = len(values)
    means = []
    for _ in range(iters):
        total = 0.0
        for _ in range(n):
            total += values[rng.randrange(n)]
        means.append(total / n)
    means.sort()
    lo = means[int(0.025 * iters)]
    hi = means[min(iters - 1, int(0.975 * iters))]
    return lo, hi


def g1_iteration(agent, predictor, start_branch):
    """docs/111 §4: iterate the internal prediction with the world frozen.

    Only focus_hist grows; the environment does not advance and no perception
    happens, so the only observable is the prediction sequence.
    """
    probe = copy.deepcopy(agent)
    probe.focus_hist = [{"branch": start_branch, "target_id": None}]
    seq = []
    for _ in range(G1_ITERATIONS):
        prediction = predictor(probe)
        probe.focus_hist.append(dict(prediction))
        seq.append((prediction.get("branch"), prediction.get("target_id")))
    fixed = any(len(set(seq[i:i + G1_FIXED_RUN])) == 1
                for i in range(len(seq) - G1_FIXED_RUN + 1))
    cycle = False
    for period in range(1, G1_MAX_CYCLE + 1):
        if len(seq) > 2 * period and seq[-period:] == seq[-2 * period:-period]:
            cycle = True
            break
    return {"fixed_point": fixed, "short_cycle": cycle,
            "distinct": len(set(seq)), "tail": seq[-3:]}


def g3_replay(cond, seed, predictor):
    """docs/111 §6: replay with P RECOMPUTED, and compare against the run."""
    trail, agent = run_life(cond, seed, bonus=BONUS, hook=predictor)
    recorded = [dict(p) for p in agent.self_pred_events]
    # rebuild the same world and drive a fresh agent, recomputing P
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    replay_agent = CuriosityAgent(cfg, plan=True, self_predict_hook=predictor,
                                   couple_bonus=BONUS)
    replay_agent.reset()
    observation = env.reset()
    focus_ok = 0
    pred_ok = 0
    checked = 0
    for step in range(HORIZON):
        if not observation.alive:
            break
        action = replay_agent.act(observation)
        produced = replay_agent.last_focus or {}
        if step < len(trail):
            checked += 1
            focus_ok += int((produced.get("branch"), produced.get("target_id"))
                            == trail[step])
        if step < len(recorded):
            got = replay_agent.self_pred or {}
            pred_ok += int((got.get("branch"), got.get("target_id"))
                           == (recorded[step].get("branch"),
                               recorded[step].get("target_id")))
        result = env.step(action)
        replay_agent.learn_step(action, result.info, result.observation)
        observation = result.observation
    return {"steps": checked,
            "focus_identical": focus_ok,
            "focus_identical_rate": round(focus_ok / max(1, checked), 6),
            "prediction_identical": pred_ok,
            "prediction_identical_rate": round(pred_ok / max(1, checked), 6)}


def g4_shortcut(trails):
    """docs/111 §6: a 3-gram over the last 8 focus entries must be clearly
    worse than full replay (which is the generating process itself).

    The table is learned ONLY from strictly earlier entries — a predictor that
    may look at the future would be cheating, not a shortcut test.
    """
    hits = 0
    total = 0
    for trail in trails:
        table = {}
        for i in range(G4_NGRAM, len(trail)):
            if i - 2 * G4_NGRAM >= 0:
                key = tuple(trail[i - 2 * G4_NGRAM:i - G4_NGRAM])
                table.setdefault(key, []).append(trail[i - G4_NGRAM])
            context = tuple(trail[i - G4_NGRAM:i])
            guesses = table.get(context)
            if not guesses:
                continue
            total += 1
            hits += int(max(set(guesses), key=guesses.count) == trail[i])
    return {"short_predictor_accuracy": round(hits / max(1, total), 6),
            "n": total, "baseline_full_replay": 1.0,
            "gap": round(1.0 - hits / max(1, total), 6)}


def main() -> None:
    predictor = make_predictor()
    d_values = []
    rows = []
    for cond, (base_seed, n) in COND_BANDS.items():
        for k in range(n):
            seed = base_seed + k
            base, _ = run_life(cond, seed, bonus=0.0, hook=None)
            fed, _ = run_life(cond, seed, bonus=BONUS, hook=predictor)
            d = disagreement(fed, base)
            d_values.append(d)
            if len(rows) < 6:
                rows.append({"cond": cond, "seed": seed, "D": round(d, 6),
                             "steps_base": len(base), "steps_fed": len(fed)})
        print(f"  {cond}: {n} pairs done, mean D so far "
              f"{statistics.fmean(d_values):.4f}", flush=True)
    lo, hi = bootstrap_ci(d_values)
    mean_d = statistics.fmean(d_values)
    print(f"\nG0  pairs={len(d_values)}  mean D={mean_d:.5f}  "
          f"95% CI [{lo:.5f}, {hi:.5f}]  threshold {THRESHOLD}")
    g0_pass = lo > THRESHOLD
    mild = 0.02 <= mean_d <= 0.50
    print(f"    G0 pass (CI lower > {THRESHOLD}) : {g0_pass}")
    print(f"    positive re-check in [0.02,0.50]  : {mild}")

    # ---- G1 / G2 on a registered subset ---------------------------------
    subset = []
    for cond, (base_seed, n) in COND_BANDS.items():
        for k in range(4):
            subset.append((cond, base_seed + k))
    g1_rows = []
    for cond, seed in subset:
        _, agent = run_life(cond, seed, bonus=BONUS, hook=predictor, horizon=60)
        for start in G1_STARTS:
            res = g1_iteration(agent, predictor, start)
            res.update({"cond": cond, "seed": seed, "start": start})
            g1_rows.append(res)
    g1_clean = [r for r in g1_rows if not r["fixed_point"] and not r["short_cycle"]]
    print(f"\nG1  iterations={G1_ITERATIONS}  starts={len(G1_STARTS)}  "
          f"cases={len(g1_rows)}  without fixed point / short cycle: "
          f"{len(g1_clean)}")
    for r in g1_rows[:6]:
        print(f"    {r['cond']}/{r['seed']} start={r['start']:16s} "
              f"fixed={r['fixed_point']} cycle={r['short_cycle']} "
              f"distinct={r['distinct']} tail={r['tail']}")

    d_hist, d_ext = [], []
    for cond, seed in subset:
        ref, _ = run_life(cond, seed, bonus=BONUS, hook=predictor)
        history = [{"branch": b, "target_id": t} for b, t in ref[:G2_HISTORY]]
        hist_trail, _ = run_life(cond, seed, bonus=BONUS, hook=predictor,
                                 inject=history)
        ext_trail, _ = run_life(cond, seed + 1, bonus=BONUS, hook=predictor,
                                inject=history)
        d_hist.append(disagreement(hist_trail, ref))
        d_ext.append(disagreement(ext_trail, ref))
    hlo, hhi = bootstrap_ci(d_hist)
    elo, ehi = bootstrap_ci(d_ext)
    diffs = [a - b for a, b in zip(d_hist, d_ext)]
    dlo, dhi = bootstrap_ci(diffs)
    print(f"\nG2  D_hist mean={statistics.fmean(d_hist):.4f} "
          f"[{hlo:.4f},{hhi:.4f}]   D_ext mean={statistics.fmean(d_ext):.4f} "
          f"[{elo:.4f},{ehi:.4f}]")
    print(f"    mean(D_hist - D_ext)={statistics.fmean(diffs):+.5f} "
          f"95% CI [{dlo:+.5f},{dhi:+.5f}]  pass={dlo > THRESHOLD}")

    # ---- G2 discriminating-power self-check (analyst check, not a criterion)
    # D_hist = 0 for every pair may mean the criterion has no power against
    # this P (which reads only the LAST focus entry, so a preloaded history
    # is flushed out after one step). Preload a history that is NOT taken
    # from the reference run: if D stays 0, the criterion cannot discriminate;
    # if D rises, the construction itself was the problem.
    d_hist_alt = []
    for cond, seed in subset:
        ref, _ = run_life(cond, seed, bonus=BONUS, hook=predictor)
        alt = [{"branch": "rest", "target_id": None}
               for _ in range(G2_HISTORY)]
        alt_trail, _ = run_life(cond, seed, bonus=BONUS, hook=predictor,
                                inject=alt)
        d_hist_alt.append(disagreement(alt_trail, ref))
    print(f"    power check: D_hist with a FOREIGN history = "
          f"{statistics.fmean(d_hist_alt):.4f} "
          f"(max {max(d_hist_alt):.4f}) -> criterion "
          f"{'has power' if max(d_hist_alt) > 0 else 'has NO power here'}")

    # ---- G3 / G4 ----------------------------------------------------------
    g3_rows = []
    for cond, seed in subset[:G3_CHECK_LIVES]:
        g3_rows.append({"cond": cond, "seed": seed,
                        **g3_replay(cond, seed, predictor)})
    g3_focus = min(r["focus_identical_rate"] for r in g3_rows)
    g3_pred = min(r["prediction_identical_rate"] for r in g3_rows)
    print(f"\nG3  lives={len(g3_rows)}  min focus identical rate={g3_focus:.6f}  "
          f"min prediction identical rate={g3_pred:.6f}")

    fed_trails = []
    for cond, seed in subset:
        trail, _ = run_life(cond, seed, bonus=BONUS, hook=predictor)
        fed_trails.append(trail)
    g4 = g4_shortcut(fed_trails)
    print(f"G4  short predictor accuracy={g4['short_predictor_accuracy']:.4f} "
          f"(baseline full replay=1.0, gap={g4['gap']:.4f}, n={g4['n']})  "
          f"pass={g4['short_predictor_accuracy'] <= G4_MAX_ACCURACY}")

    out = ROOT / "results" / "l1_phase_b.json"
    out.write_text(json.dumps({
        "version": "phase-B-registered-battery",
        "registered": {"bonus": BONUS, "threshold": THRESHOLD,
                       "bootstrap_iters": BOOTSTRAP_ITERS,
                       "bootstrap_seed": BOOTSTRAP_SEED,
                       "bands": {k: [v[0], v[0] + v[1] - 1]
                                 for k, v in COND_BANDS.items()},
                       "g1_iterations": G1_ITERATIONS,
                       "g1_max_cycle": G1_MAX_CYCLE,
                       "g2_history": G2_HISTORY},
        "G0": {"pairs": len(d_values), "mean_D": round(mean_d, 6),
               "ci95": [round(lo, 6), round(hi, 6)], "pass": g0_pass,
               "mild_recheck": mild, "examples": rows},
        "G1": {"cases": len(g1_rows), "clean": len(g1_clean),
               "rows": g1_rows},
        "G2": {"pairs": len(d_hist),
               "D_hist_mean": round(statistics.fmean(d_hist), 6),
               "D_ext_mean": round(statistics.fmean(d_ext), 6),
               "diff_ci95": [round(dlo, 6), round(dhi, 6)],
               "pass": dlo > THRESHOLD,
               "power_check_foreign_history_mean":
                   round(statistics.fmean(d_hist_alt), 6),
               "power_check_foreign_history_max": round(max(d_hist_alt), 6)},
        "G3": {"rows": g3_rows, "min_focus_identical": g3_focus,
               "min_prediction_identical": g3_pred},
        "G4": g4,
    }, indent=2))
    print(f"\nsaved -> {out}")


if __name__ == "__main__":
    main()
