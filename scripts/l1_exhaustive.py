"""L1 toy: exhaust the WHOLE closed-loop rule space instead of hand-writing one.

Idea under test (user, 2026-11-05): "for L1, brute-force it; maybe go
3-radix / 1-radix". Reading used here (docs/106):
  - 1-radix (tally): internal energy is a COUNT, not an encoded vector, so the
    state space stays enumerable (13 levels, 3 bands).
  - 3-radix: the candidate policy is a 3-valued lookup table over
    (energy band, observation), 9 cells -> exactly 3^9 = 19683 candidates.
    That is small enough to try EVERY ONE, so a negative result is a proof
    about the language, not a sampling miss.

This is NOT a benchmark and NOT an AGI claim. It asks one L1 question:
in a closed rule language with a counterfactual verifier + rollback, does
there exist a policy that (1) survives, (2) learns from consequences,
(3) has at least one rejected update, (4) has at least one accepted update?

Deliberately fixed (NOT searched): the learning rule, the verifier, the world.
Only the policy table is exhaustively searched. That boundary is the point.

Run: .venv\\Scripts\\python.exe scripts\\l1_exhaustive.py
"""
from __future__ import annotations

import json
import sys
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

H = 80
E_MAX = 12
E0 = 6
SWITCH = 40
PROPOSE_EVERY = 20
SHADOW = 8

# action 0 = rest, 1 = forage, 2 = explore. Rows = true regime.
EFFECT = ((-1, 3, -2), (-1, -2, 3))
# theta starts DELIBERATELY WRONG (docs/102 §3.3: a prior already written
# correctly teaches nothing). It must be corrected from consequences.
THETA0 = 1


def sgn(x: int) -> int:
    return (x > 0) - (x < 0)


def simulate(rule: tuple[int, ...], t0: int, e: float, theta: int,
             obs: int, mismatch: int, steps: int) -> float:
    """Counterfactual shadow replay: deterministic, costs no real life."""
    for t in range(t0, min(t0 + steps, H)):
        regime = 0 if t < SWITCH else 1
        band = 0 if e <= 3 else (1 if e <= 8 else 2)
        a = rule[band * 3 + obs + 1]
        eff = EFFECT[regime][a]
        pred = EFFECT[theta][a]
        agree = sgn(eff) == sgn(pred)
        obs = 1 if agree else -1
        if not agree:
            mismatch += 1
            if mismatch >= 2:
                theta = 1 - theta
                mismatch = 0
        e = min(E_MAX, e + eff)
        if e <= 0:
            return 0.0
    return e


def run_life(rule: tuple[int, ...]) -> dict:
    e, theta, obs, mismatch = E0, THETA0, 0, 0
    cur = rule
    err_early = err_late = 0
    rejected = accepted = 0
    late_actions = [0, 0, 0]
    for t in range(H):
        regime = 0 if t < SWITCH else 1
        band = 0 if e <= 3 else (1 if e <= 8 else 2)
        a = cur[band * 3 + obs + 1]
        if t >= SWITCH:
            late_actions[a] += 1
        eff = EFFECT[regime][a]
        agree = sgn(eff) == sgn(EFFECT[theta][a])
        obs = 1 if agree else -1
        if not agree:
            if t < 20:
                err_early += 1
            if t >= H - 20:
                err_late += 1
            mismatch += 1
            if mismatch >= 2:
                theta = 1 - theta
                mismatch = 0
        e = min(E_MAX, e + eff)
        if e <= 0:
            return {"alive": False, "err_early": err_early,
                    "err_late": err_late, "rejected": rejected,
                    "accepted": accepted, "late_actions": late_actions}
        if (t + 1) % PROPOSE_EVERY == 0 and t + 1 < H:
            best_a = max(range(3), key=lambda x: EFFECT[theta][x])
            idx = band * 3 + obs + 1
            cand = cur[:idx] + (best_a,) + cur[idx + 1:]
            base_e = simulate(cur, t + 1, e, theta, obs, mismatch, SHADOW)
            cand_e = simulate(cand, t + 1, e, theta, obs, mismatch, SHADOW)
            if cand_e < base_e:
                rejected += 1          # verifier detected a harmful update
            else:
                cur = cand
                accepted += 1
    return {"alive": True, "err_early": err_early, "err_late": err_late,
            "rejected": rejected, "accepted": accepted,
            "late_actions": late_actions}


def passes(r: dict) -> bool:
    return (r["alive"]
            and r["err_late"] < r["err_early"]
            and r["rejected"] >= 1
            and r["accepted"] >= 1)


def main() -> None:
    n = 0
    surv = 0
    learned = 0
    gate = {k: 0 for k in ("no_update", "only_reject", "only_accept",
                           "both_fired", "all_four")}
    passing = []
    for rule in product((0, 1, 2), repeat=9):
        n += 1
        r = run_life(rule)
        if r["alive"]:
            surv += 1
        if r["err_late"] < r["err_early"]:
            learned += 1
        if r["rejected"] == 0 and r["accepted"] == 0:
            gate["no_update"] += 1
        elif r["rejected"] > 0 and r["accepted"] == 0:
            gate["only_reject"] += 1
        elif r["accepted"] > 0 and r["rejected"] == 0:
            gate["only_accept"] += 1
        else:
            gate["both_fired"] += 1
        if passes(r):
            gate["all_four"] += 1
            passing.append({"rule": list(rule), **r})
    print(f"exhausted {n} rules (3^9)")
    print(f"survived            : {surv}")
    print(f"learned (err late<early): {learned}")
    print(f"all four criteria   : {gate['all_four']}")
    print(f"update-gate histogram: {gate}")
    if passing:
        ex = passing[0]
        print("example passing rule:", ex["rule"],
              "late actions", ex["late_actions"],
              "rej/acc", ex["rejected"], ex["accepted"])
        frac = sum(1 for p in passing
                   if p["late_actions"][2] > p["late_actions"][1])
        print(f"passing rules that switched to explore after t=40: "
              f"{frac}/{len(passing)}")
    out = ROOT / "results" / "l1_exhaustive.json"
    out.write_text(json.dumps({
        "version": "L1-exhaustive-toy",
        "space": {"radix": 3, "cells": 9, "candidates": n,
                  "energy_levels": E_MAX + 1, "horizon": H,
                  "switch_at": SWITCH, "theta0_wrong": THETA0},
        "criteria": ["alive", "err_late<err_early", "rejected>=1",
                     "accepted>=1"],
        "counts": {"survived": surv, "learned": learned,
                   "all_four": gate["all_four"]},
        "gate_histogram": gate,
        "examples": passing[:5],
    }, indent=2))
    print(f"saved -> {out}")


if __name__ == "__main__":
    main()
