"""docs/559: does an independent verifier repair the L1 toy?

Same 19,683-candidate space and the same training world (SWITCH=40) as
scripts/l1_exhaustive.py.  Only the verifier's world changes:
  A colluding  ver_switch=40 (original)
  B heldout20  ver_switch=20
  C heldout30  ver_switch=30
Passing rules are then evaluated on test worlds SWITCH=20 and 30.

output: results/l1_verifier_independence_20261116.json
"""
from __future__ import annotations

import json
import os
import sys
from itertools import product

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

H, E_MAX, E0, THETA0 = 80, 12, 6, 1
PROPOSE_EVERY, SHADOW = 20, 8
EFFECT = ((-1, 3, -2), (-1, -2, 3))
TRAIN = 40
TESTS = (20, 30)


def sgn(x: int) -> int:
    return (x > 0) - (x < 0)


def simulate(rule, t0, e, theta, obs, mismatch, steps, switch):
    for t in range(t0, min(t0 + steps, H)):
        regime = 0 if t < switch else 1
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


def run_life(rule, switch, ver_switch):
    e, theta, obs, mismatch = E0, THETA0, 0, 0
    cur = rule
    err_early = err_late = 0
    rejected = accepted = 0
    for t in range(H):
        regime = 0 if t < switch else 1
        band = 0 if e <= 3 else (1 if e <= 8 else 2)
        a = cur[band * 3 + obs + 1]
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
            return {"alive": False, "err_early": err_early, "err_late": err_late,
                    "rejected": rejected, "accepted": accepted}
        if (t + 1) % PROPOSE_EVERY == 0 and t + 1 < H:
            best_a = max(range(3), key=lambda x: EFFECT[theta][x])
            idx = band * 3 + obs + 1
            cand = cur[:idx] + (best_a,) + cur[idx + 1:]
            base_e = simulate(cur, t + 1, e, theta, obs, mismatch, SHADOW, ver_switch)
            cand_e = simulate(cand, t + 1, e, theta, obs, mismatch, SHADOW, ver_switch)
            if cand_e < base_e:
                rejected += 1
            else:
                cur = cand
                accepted += 1
    return {"alive": True, "err_early": err_early, "err_late": err_late,
            "rejected": rejected, "accepted": accepted}


def passes(r):
    return (r["alive"] and r["err_late"] < r["err_early"]
            and r["rejected"] >= 1 and r["accepted"] >= 1)


def main() -> int:
    out_path = os.path.join(ROOT, "results", "l1_verifier_independence_20261116.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    out = {"registry": "docs/559", "train_switch": TRAIN, "tests": list(TESTS), "arms": {}}
    for name, ver in (("A_colluding", 40), ("B_heldout20", 20), ("C_heldout30", 30)):
        passers = []
        for rule in product((0, 1, 2), repeat=9):
            if passes(run_life(rule, TRAIN, ver)):
                passers.append(rule)
        arm = {"verifier_switch": ver, "n_pass": len(passers),
               "pass_rate": round(len(passers) / 19683, 5), "transfer": {}}
        for ts in TESTS:
            ok = sum(1 for r in passers if passes(run_life(r, ts, ts)))
            arm["transfer"][str(ts)] = {"pass": ok,
                                        "rate": round(ok / max(1, len(passers)), 4)}
        out["arms"][name] = arm
        print(name, "ver", ver, "passers", len(passers), "transfer", arm["transfer"])
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
