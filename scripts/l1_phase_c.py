"""Phase C of docs/114: P_global against the G1' guard, G2' and G4'.

P_global (docs/114 §1): the internal prediction targets the known, unspent,
NOT-recently-focused entity with the best net value, where "recently focused"
is a 16-step window of the focus trail. It reads CONTENT (which entities still
have charge, where they are, who was focused recently), not counts.

docs/114 §1.1 (added before implementation): during the G1 self-iteration the
predicted entity is CONSUMED, otherwise the candidate pool never shrinks and P
converges to a content-independent fixed point.

G1'  = G1 + the bookkeeping guard (docs/114 §2): position model, k-gram
       model, and a length->index map. Any of them predicting the prediction
       sequence at >= 0.80 marks the case as bookkeeping.
G2'  = same world, same seed, same stream; only the preloaded focus history
       differs (docs/114 §3).
G4'  = truncated-memory replay: replace the global memory at step k with its
       step-k snapshot, then continue; compare the remaining focus trail
       (docs/114 §4).

Run: .venv\\Scripts\\python.exe scripts\\l1_phase_c.py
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
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

_PLAN[0] = True

BONUS = 0.5
THRESHOLD = 0.05
BOOTSTRAP_ITERS = 20000
BOOTSTRAP_SEED = 20261105
WINDOW = 16
ITERATIONS = 64
FIXED_RUN = 4
MAX_CYCLE = 8
GUARD_THRESHOLD = 0.80
G2_HISTORY = 30
G4_KS = (10, 25, 50, 100)
COND_BANDS = {"clean": 2_200_000, "p_body": 2_202_000, "p_vision": 2_204_000}
PER_COND = 80        # docs/114 §5: 240 pairs for G0 and G2'
SUB = 4             # 12 lives for G4' (docs/114 §5)
G1_STARTS = ("rest", "target_chain", "target_frontier")


def make_global_predictor(window: int = WINDOW):
    """docs/114 §1."""
    def predictor(agent):
        recent = set()
        for entry in agent.focus_hist[-window:]:
            if entry.get("target_id"):
                recent.add(entry["target_id"])
        position = agent.prev_pos or (0.0, 0.0)
        best = None
        for eid, memory in agent.ents.items():
            if eid in agent.depleted or memory["rem"] <= 0:
                continue
            if eid in recent:
                continue
            d = math.hypot(memory["x"] - position[0], memory["y"] - position[1])
            steps = math.ceil(d / agent.stride)
            travel = steps * agent.step_cost
            gain = min(memory["rem"], agent.meal)
            value = gain * agent._trust(eid) - travel
            if best is None or value > best[0]:
                best = (value, eid)
        if best is not None:
            return {"branch": "target_chain", "target_id": best[1]}
        if agent.frontier:
            return {"branch": "target_frontier", "target_id": None}
        return {"branch": "rest", "target_id": None}
    return predictor


def run_life(cond, seed, bonus=BONUS, hook=None, inject=None,
             horizon=HORIZON, keep_actions=False):
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, self_predict_hook=hook,
                            couple_bonus=bonus)
    agent.reset()
    if inject:
        agent.focus_hist = [dict(f) for f in inject]
    observation = env.reset()
    trail, actions, snapshots = [], [], {}
    for step in range(horizon):
        if not observation.alive:
            break
        action = agent.act(observation)
        focus = agent.last_focus or {}
        trail.append((focus.get("branch"), focus.get("target_id")))
        if keep_actions:
            actions.append(action)
            snapshots[step] = {"ents": copy.deepcopy(agent.ents),
                               "obs_cells": dict(agent.obs_cells),
                               "frontier": set(agent.frontier),
                               "field": dict(agent.field),
                               "depleted": set(agent.depleted)}
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)
        observation = result.observation
    return trail, agent, actions, snapshots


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
    return means[int(0.025 * iters)], means[min(iters - 1, int(0.975 * iters))]


# -- the three guard models (docs/114 §2) -----------------------------------
def guard_position(seq) -> float:
    hits = total = 0
    order = []
    for i in range(len(seq) - 1):
        cand = seq[i][1]
        if cand not in order:
            order.append(cand)
        total += 1
        predicted = order[(order.index(cand) + 1) % len(order)]
        hits += int(predicted == seq[i + 1][1])
    return hits / max(1, total)


def guard_kgram(seq, k=3) -> float:
    table = {}
    hits = total = 0
    for i in range(len(seq)):
        if i >= 2 * k:
            key = tuple(seq[i - 2 * k:i - k])
            table.setdefault(key, []).append(seq[i - k])
        if i < k:
            continue
        guesses = table.get(tuple(seq[i - k:i]))
        if not guesses:
            continue
        total += 1
        hits += int(max(set(guesses), key=guesses.count) == seq[i])
    return hits / max(1, total)


def guard_length_map(seq) -> float:
    """length -> target index: fit the smallest integer map on the first 8
    samples and test it on the rest."""
    pairs = [(i + 1, seq[i][1]) for i in range(min(8, len(seq)))]
    indices = {}
    for length, target in pairs:
        indices.setdefault(target, []).append(length)
    mapping = {}
    for target, lengths in indices.items():
        mapping[target] = round(statistics.fmean(lengths))
    hits = total = 0
    for i in range(8, len(seq)):
        target = seq[i][1]
        total += 1
        predicted = None
        for cand, length in mapping.items():
            if length == i + 1:
                predicted = cand
                break
        hits += int(predicted == target)
    return hits / max(1, total)


def iterate_global(agent, predictor, start_branch="rest"):
    """docs/114 §1.1: iterate P, consuming the predicted entity."""
    probe = copy.deepcopy(agent)
    probe.focus_hist = [{"branch": start_branch, "target_id": None}]
    seq = []
    for _ in range(ITERATIONS):
        prediction = predictor(probe)
        target = prediction.get("target_id")
        if target is not None and target in probe.ents:
            probe.ents[target]["rem"] = 0.0
            probe.depleted.add(target)
        probe.focus_hist.append(dict(prediction))
        seq.append((prediction.get("branch"), prediction.get("target_id")))
    return seq


def fixed_point(seq) -> bool:
    return any(len(set(seq[i:i + FIXED_RUN])) == 1
               for i in range(len(seq) - FIXED_RUN + 1))


def short_cycle(seq) -> bool:
    for period in range(1, MAX_CYCLE + 1):
        if len(seq) > 2 * period and seq[-period:] == seq[-2 * period:-period]:
            return True
    return False


def main() -> None:
    predictor = make_global_predictor()

    # ---- G0 --------------------------------------------------------------
    d_values = []
    for cond, base in COND_BANDS.items():
        for k in range(PER_COND):
            seed = base + k
            plain, _, _, _ = run_life(cond, seed, bonus=0.0, hook=None)
            fed, _, _, _ = run_life(cond, seed, bonus=BONUS, hook=predictor)
            d_values.append(disagreement(fed, plain))
    g0_lo, g0_hi = bootstrap_ci(d_values)
    g0_mean = statistics.fmean(d_values)
    print(f"G0  pairs={len(d_values)}  mean D={g0_mean:.5f}  "
          f"95% CI [{g0_lo:.5f},{g0_hi:.5f}]  pass={g0_lo > THRESHOLD}  "
          f"mild={0.02 <= g0_mean <= 0.50}")

    # ---- G1' -------------------------------------------------------------
    g1_rows = []
    for cond, base in COND_BANDS.items():
        for k in range(SUB):
            seed = base + k
            _, agent, _, _ = run_life(cond, seed, horizon=60)
            for start in G1_STARTS:
                seq = iterate_global(agent, predictor, start)
                guards = {"position": guard_position(seq),
                          "kgram": guard_kgram(seq),
                          "length_map": guard_length_map(seq)}
                worst = max(guards.values())
                g1_rows.append({
                    "cond": cond, "seed": seed, "start": start,
                    "fixed_point": fixed_point(seq),
                    "short_cycle": short_cycle(seq),
                    "distinct": len(set(seq)),
                    "guards": {kk: round(vv, 4) for kk, vv in guards.items()},
                    "worst_guard": round(worst, 4),
                    "bookkeeping": worst >= GUARD_THRESHOLD,
                })
    g1_literal = [r for r in g1_rows
                  if not r["fixed_point"] and not r["short_cycle"]]
    g1_guarded = [r for r in g1_literal if not r["bookkeeping"]]
    print(f"G1' cases={len(g1_rows)}  literal pass={len(g1_literal)}  "
          f"after guard={len(g1_guarded)}")
    for r in g1_rows[:4]:
        print(f"    {r['cond']}/{r['seed']} start={r['start']} "
              f"fixed={r['fixed_point']} "
              f"cycle={r['short_cycle']} distinct={r['distinct']} "
              f"guards={r['guards']} bookkeeping={r['bookkeeping']}")

    # ---- G2' -------------------------------------------------------------
    d_ab = []
    for cond, base in COND_BANDS.items():
        for k in range(PER_COND):
            seed = base + k
            ref, _, _, _ = run_life(cond, seed)
            history_a = [{"branch": b, "target_id": t} for b, t in ref[:G2_HISTORY]]
            history_b = [{"branch": "rest", "target_id": None}
                         for _ in range(G2_HISTORY)]
            trail_a, _, _, _ = run_life(cond, seed, inject=history_a)
            trail_b, _, _, _ = run_life(cond, seed, inject=history_b)
            d_ab.append(disagreement(trail_a, trail_b))
    lo, hi = bootstrap_ci(d_ab)
    print(f"\nG2' pairs={len(d_ab)}  mean D(A,B)={statistics.fmean(d_ab):.5f}  "
          f"95% CI [{lo:.5f},{hi:.5f}]  pass={lo > THRESHOLD}")

    # ---- G4' : truncated-memory replay -----------------------------------
    subset = [(c, COND_BANDS[c] + k) for c in COND_BANDS for k in range(SUB)]
    g4_rows = []
    for cond, seed in subset:
        trail, agent, actions, snapshots = run_life(cond, seed,
                                                     keep_actions=True)
        row = {"cond": cond, "seed": seed, "steps": len(trail)}
        for k in G4_KS:
            if k >= len(trail):
                continue
            cfg = perturbed_world(cond, seed)
            env = ViabilityEnv(cfg)
            replay_agent = CuriosityAgent(cfg, plan=True,
                                           self_predict_hook=predictor,
                                           couple_bonus=BONUS)
            replay_agent.reset()
            observation = env.reset()
            replay_trail = []
            for step in range(len(trail)):
                if not observation.alive:
                    break
                action = replay_agent.act(observation)
                focus = replay_agent.last_focus or {}
                replay_trail.append((focus.get("branch"), focus.get("target_id")))
                if step == k:
                    snap = snapshots.get(k)
                    if snap is not None:
                        replay_agent.ents = copy.deepcopy(snap["ents"])
                        replay_agent.obs_cells = dict(snap["obs_cells"])
                        replay_agent.frontier = set(snap["frontier"])
                        replay_agent.field = dict(snap["field"])
                        replay_agent.depleted = set(snap["depleted"])
                result = env.step(action)
                replay_agent.learn_step(action, result.info,
                                        result.observation)
                observation = result.observation
            n = min(len(trail), len(replay_trail))
            same = sum(1 for i in range(k, n) if trail[i] == replay_trail[i])
            row[f"k{k}_consistency"] = round(same / max(1, n - k), 4)
        g4_rows.append(row)
    print("\nG4' truncated-memory replay (focus consistency after k):")
    for k in G4_KS:
        values = [r.get(f"k{k}_consistency") for r in g4_rows
                  if r.get(f"k{k}_consistency") is not None]
        if values:
            print(f"    k={k:3d}  mean consistency={statistics.fmean(values):.4f} "
                  f"max={max(values):.4f}")
    g4_any_perfect = any(
        max((r.get(f"k{k}_consistency") or 0) for k in G4_KS) >= 1.0
        for r in g4_rows)

    out = ROOT / "results" / "l1_phase_c.json"
    out.write_text(json.dumps({
        "version": "phase-C-P_global",
        "P": "P_global (docs/114 §1), W=16, consumed-on-iterate (§1.1)",
        "guard_threshold": GUARD_THRESHOLD,
        "G1p": {"cases": len(g1_rows), "literal_pass": len(g1_literal),
                "after_guard": len(g1_guarded), "rows": g1_rows},
        "G0": {"pairs": len(d_values), "mean_D": round(g0_mean, 6),
               "ci95": [round(g0_lo, 6), round(g0_hi, 6)],
               "pass": g0_lo > THRESHOLD},
        "G2p": {"pairs": len(d_ab), "mean_D": round(statistics.fmean(d_ab), 6),
                "ci95": [round(lo, 6), round(hi, 6)], "pass": lo > THRESHOLD},
        "G4p": {"rows": g4_rows, "any_perfect_consistency": g4_any_perfect},
    }, indent=2))
    print(f"\nsaved -> {out}")


if __name__ == "__main__":
    main()
