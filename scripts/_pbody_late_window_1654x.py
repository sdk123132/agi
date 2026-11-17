"""docs/1654 EXPLORATORY side-run (non-frozen, clearly labelled): late-window
agent-available signals for p_body death. The prereg froze E2 at t in {50,100};
this script adds t in {150,200,250} snapshots as EXPLORATORY readouts only --
they cannot change the 1654 verdict and are reported for the owner's future
design decisions. Zero-drift check against recorded rows still applies.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON  # noqa: E402
from viability_agi.environment import ViabilityEnv, ActionType  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

OUT = ROOT / "results" / "pbody_death_predict_1654x_latewindow.json"
SNAP_AT = (49, 99, 149, 199, 249)  # 1-based windows 50/100/150/200/250


def base_kwargs():
    return dict(plan=True, marginal_pricing=True, frontier_pick="cells",
                sweep_cutoff=0.95, deep_sweep=False, harvest_first=True)


def load_recorded():
    d44 = json.loads((ROOT / "results/pbody_attrib_fix_1644.json")
                     .read_text(encoding="utf-8"))
    d46 = json.loads((ROOT / "results/pbody_alg_1646.json")
                     .read_text(encoding="utf-8"))
    rec = {}
    for b in ("B2", "C2"):
        rec[b] = {r["seed"]: r for r in d44["rows"]["base"][b]}
    for b in ("D2", "E2"):
        rec[b] = {r["seed"]: r for r in d46["rows"][b]["base"]}
    return rec


def replay_one(seed):
    cfg = perturbed_world("p_body", seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **base_kwargs())
    ag.reset()
    obs = env.reset()
    meals = moves = 0
    snaps = {}
    for t in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        if a.kind is ActionType.MOVE:
            moves += 1
        r = env.step(a)
        g = float(r.info.get("energy_gained", 0.0) or 0.0)
        if a.kind is ActionType.FORAGE and g > 0:
            meals += 1
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
        if t in SNAP_AT:
            known = [(eid, m) for eid, m in ag.ents.items()
                     if eid not in ag.depleted and m["rem"] > 0]
            md = min((math.hypot(obs.position[0] - m["x"],
                                 obs.position[1] - m["y"])
                      for _eid, m in known), default=999.0)
            snaps[t + 1] = {"energy": obs.energy, "known_n": len(known),
                            "meals": meals, "moves": moves,
                            "min_known_dist": md}
    return {"seed": seed, "surv": int(bool(obs.alive)), "meals": meals,
            "moves": moves, "snaps": snaps}


def auc(scores, labels):
    import bisect
    pos = [s for s, l in zip(scores, labels) if l == 1]
    neg = [s for s, l in zip(scores, labels) if l == 0]
    if not pos or not neg:
        return None
    neg_sorted = sorted(neg)
    win = 0.0
    for p in pos:
        lo = bisect.bisect_left(neg_sorted, p)
        hi = bisect.bisect_right(neg_sorted, p)
        win += lo + 0.5 * (hi - lo)
    return win / (len(pos) * len(neg))


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    rec = load_recorded()
    t0 = time.time()
    lives = {}
    drift = 0
    for b, seeds in (("B2", range(7400000, 7400080)),
                     ("C2", range(7450000, 7450080)),
                     ("D2", range(7500000, 7500080)),
                     ("E2", range(7550000, 7550080))):
        rr = []
        for s in seeds:
            row = replay_one(s)
            old = rec[b][s]
            bad = row["surv"] != old["surv"]
            if "meals" in old:
                bad = bad or row["meals"] != old["meals"]
            if bad:
                drift += 1
            rr.append(row)
        lives[b] = rr
    if drift:
        OUT.write_text(json.dumps({"verdict": "S1_replay_drift",
                                   "drift_n": drift}), encoding="utf-8")
        print("VERDICT: S1_replay_drift", drift)
        return 0
    out = {"exploratory_auc": {}, "n_alive_at": {}, "dead_n": 0}
    for t in (50, 100, 150, 200, 250):
        for f in ("energy", "known_n", "meals", "moves", "min_known_dist"):
            sc, lb = [], []
            for b in lives:
                for r in lives[b]:
                    snap = r["snaps"].get(t)
                    if snap is None:
                        continue
                    sc.append(snap[f])
                    lb.append(1 - r["surv"])
            a = auc(sc, lb)
            out["exploratory_auc"][f"{f}@{t}"] = round(a, 4) if a is not None else None
            out["n_alive_at"][f"{f}@{t}"] = len(sc)
    out["dead_n"] = sum(1 for b in lives for r in lives[b] if not r["surv"])
    out["limits"] = "EXPLORATORY only (non-frozen): late windows 150/200/250 " \
                    "added after docs/1654 prereg froze E2 at {50,100}; cannot " \
                    "change the 1654 verdict; zero-drift replay verified"
    out["elapsed_s"] = round(time.time() - t0, 1)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    for k, v in out["exploratory_auc"].items():
        print(k, v, f"(n={out['n_alive_at'][k]})")
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
