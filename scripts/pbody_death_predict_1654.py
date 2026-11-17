"""docs/1654 -- p_body death predictability: world structure (E1) vs early
agent-available signals (E2), plus mechanism readout (E3).

Zero-drift replay of the base arm on already-consumed bands B2/C2 (docs/1644)
and D2/E2 (docs/1646). No new bands, no src change, no fitted model: AUC via
Mann-Whitney rank statistics with tie correction.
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

OUT = ROOT / "results" / "pbody_death_predict_1654.json"
SRC1644 = ROOT / "results" / "pbody_attrib_fix_1644.json"
SRC1646 = ROOT / "results" / "pbody_alg_1646.json"
# band -> (source product, recorded base rows)
PLAN = {
    "B2": (SRC1644, None), "C2": (SRC1644, None),
    "D2": (SRC1646, None), "E2": (SRC1646, None),
}
assert HORIZON == 300


def base_kwargs():
    return dict(plan=True, marginal_pricing=True, frontier_pick="cells",
                sweep_cutoff=0.95, deep_sweep=False, harvest_first=True)


def load_recorded():
    d44 = json.loads(SRC1644.read_text(encoding="utf-8"))
    d46 = json.loads(SRC1646.read_text(encoding="utf-8"))
    rec = {}
    for b in ("B2", "C2"):
        rec[b] = {r["seed"]: r for r in d44["rows"]["base"][b]}
    for b in ("D2", "E2"):
        rec[b] = {r["seed"]: r for r in d46["rows"][b]["base"]}
    return rec


def world_features(cfg):
    res = list(cfg.resources)
    hz = list(cfg.hazards)
    spawn = tuple(cfg.initial_position)
    xs = [r.x for r in res]
    ys = [r.y for r in res]
    nn = []
    for i, a in enumerate(res):
        best = min(math.hypot(a.x - b.x, a.y - b.y)
                   for j, b in enumerate(res) if j != i)
        nn.append(best)
    f = {
        "n_res": len(res),
        "total_energy": sum(r.energy for r in res),
        "nn_mean": sum(nn) / len(nn) if nn else None,
        "nn_min": min(nn) if nn else None,
        "spatial_std": ((sum(x * x for x in xs) / len(xs) -
                         (sum(xs) / len(xs)) ** 2) +
                        (sum(y * y for y in ys) / len(ys) -
                         (sum(ys) / len(ys)) ** 2)) ** 0.5,
        "hazard_n": len(hz),
        "spawn_to_nearest": min(math.hypot(r.x - spawn[0], r.y - spawn[1])
                                for r in res),
    }
    return f, spawn


def replay_one(seed):
    cfg = perturbed_world("p_body", seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **base_kwargs())
    ag.reset()
    obs = env.reset()
    wf, spawn = world_features(cfg)
    meals = gained = empty = moves = rests = 0
    snaps = {}
    death_step = None
    known_dist_hist = []
    for t in range(HORIZON):
        if not obs.alive:
            death_step = t
            break
        a = ag.act(obs)
        if a.kind is ActionType.MOVE:
            moves += 1
        elif a.kind is ActionType.REST:
            rests += 1
        r = env.step(a)
        g = float(r.info.get("energy_gained", 0.0) or 0.0)
        if a.kind is ActionType.FORAGE:
            if g > 0:
                meals += 1
                gained += g
            else:
                empty += 1
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
        if t in (49, 99):  # early-window snapshots (t=50, t=100 1-based)
            known = [(eid, m) for eid, m in ag.ents.items()
                     if eid not in ag.depleted and m["rem"] > 0]
            md = min((math.hypot(obs.position[0] - m["x"],
                                 obs.position[1] - m["y"])
                      for _eid, m in known), default=999.0)
            snaps[t + 1] = {"energy": obs.energy, "known_n": len(known),
                            "meals": meals, "moves": moves,
                            "min_known_dist": md}
    if not obs.alive and death_step is None:
        death_step = HORIZON  # died on the final step's effect
    return {"seed": seed, "surv": int(bool(obs.alive)), "meals": meals,
            "gained": gained, "empty": empty, "moves": moves, "rests": rests,
            "death_step": death_step, "final_energy": obs.energy,
            "snaps": snaps, "world": wf}


def auc(scores, labels):
    """Mann-Whitney AUC with tie correction; higher score -> label 1."""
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
    drift = []
    for b, seeds in (("B2", range(7400000, 7400080)),
                     ("C2", range(7450000, 7450080)),
                     ("D2", range(7500000, 7500080)),
                     ("E2", range(7550000, 7550080))):
        rr = []
        for s in seeds:
            row = replay_one(s)
            old = rec[b][s]
            checks = [("surv", row["surv"], old["surv"])]
            if "meals" in old:
                checks += [("meals", row["meals"], old["meals"]),
                           ("moves", row["moves"], old["moves"])]
            for name, new, oldv in checks:
                if new != oldv:
                    drift.append({"band": b, "seed": s, "field": name,
                                  "replay": new, "recorded": oldv})
            rr.append(row)
        lives[b] = rr
        n_dead = sum(1 for r in rr if not r["surv"])
        print(f"band{b}: alive={sum(r['surv'] for r in rr)}/80 "
              f"dead={n_dead} [{time.time()-t0:.0f}s]", flush=True)
    if drift:
        payload = {"docs": "1654", "verdict": "S1_replay_drift",
                   "drift": drift[:50], "drift_n": len(drift)}
        OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        print("VERDICT: S1_replay_drift", len(drift), "mismatches")
        return 0

    # ---- E1: world features -> death ----
    labels = {b: [1 - r["surv"] for r in lives[b]] for b in lives}
    e1 = {}
    feat_names = list(lives["B2"][0]["world"].keys())
    pooled_rows = [r for b in lives for r in lives[b]]
    pooled_labels = [l for b in lives for l in labels[b]]
    band_keys = list(lives.keys())
    for f in feat_names:
        e1[f] = {}
        for b in band_keys:
            sc = [r["world"][f] for r in lives[b]]
            e1[f][b] = round(auc(sc, labels[b]), 4) \
                if not any(v is None for v in sc) else None
        sc = [r["world"][f] for r in pooled_rows]
        e1[f]["pooled"] = round(auc(sc, pooled_labels), 4) \
            if not any(v is None for v in sc) else None
    # world score = best single feature by pooled AUC (disclosed multi-compare)
    best_f = max((f for f in e1 if e1[f]["pooled"] is not None),
                 key=lambda f: max(e1[f]["pooled"], 1 - e1[f]["pooled"]))
    best_auc = max(e1[best_f]["pooled"], 1 - e1[best_f]["pooled"])
    band_aucs = [max(e1[best_f][b], 1 - e1[best_f][b]) for b in band_keys
                 if e1[best_f][b] is not None]
    e1_strong = (best_auc >= 0.75 and len(band_aucs) == 4
                 and all(a >= 0.65 for a in band_aucs))
    e1_weak = best_auc <= 0.65

    # ---- E2: early agent-available signals -> death ----
    # Denominator = lives ALIVE at time t (the real decision problem: "given
    # I am alive at t with these readings, will I die before horizon?").
    # Lives already dead before t are excluded, not imputed; counts disclosed.
    e2 = {}
    e2_n = {}
    for t in (50, 100):
        for f in ("energy", "known_n", "meals", "moves", "min_known_dist"):
            key = f"{f}@{t}"
            sc, lb = [], []
            for b in lives:
                for r in lives[b]:
                    snap = r["snaps"].get(t)
                    if snap is None:
                        continue  # dead before t; trivially dead, excluded
                    sc.append(snap[f])
                    lb.append(1 - r["surv"])
            e2_n[key] = len(sc)
            e2[key] = round(auc(sc, lb), 4) if sc else None
    e2_alive_at = {t: sum(1 for b in lives for r in lives[b]
                          if t in r["snaps"]) for t in (50, 100)}
    valid_e2 = {k: v for k, v in e2.items() if v is not None}
    best_e2_key = max(valid_e2, key=lambda k: max(valid_e2[k], 1 - valid_e2[k])) \
        if valid_e2 else None
    best_e2 = max(valid_e2[best_e2_key], 1 - valid_e2[best_e2_key]) \
        if valid_e2 else None
    e2_strong = best_e2 is not None and best_e2 >= 0.75
    e2_weak = bool(valid_e2) and all(
        max(valid_e2[k], 1 - valid_e2[k]) <= 0.65 for k in valid_e2)

    # ---- E3: mechanism readout ----
    dead = [r for r in pooled_rows if not r["surv"]]
    alive = [r for r in pooled_rows if r["surv"]]

    def med(v):
        v = sorted(v)
        n = len(v)
        return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2

    e3 = {
        "dead_n": len(dead), "alive_n": len(alive),
        "death_step_med": med([r["death_step"] for r in dead]),
        "death_step_min": min(r["death_step"] for r in dead),
        "death_step_max": max(r["death_step"] for r in dead),
        "dead_moves_med": med([r["moves"] for r in dead]),
        "alive_moves_med": med([r["moves"] for r in alive]),
        "dead_rests_med": med([r["rests"] for r in dead]),
        "alive_rests_med": med([r["rests"] for r in alive]),
        "dead_meals_med": med([r["meals"] for r in dead]),
        "alive_meals_med": med([r["meals"] for r in alive]),
        "dead_final_energy_med": med([r["final_energy"] for r in dead]),
        "dead_within_last50_pct": round(sum(1 for r in dead
                                            if r["death_step"] >= 250)
                                        / len(dead), 4),
    }

    if e1_strong and e2_strong:
        verdict = "S1_both_strong"
    elif e1_strong:
        verdict = "S1_world_predicted"
    elif e2_strong:
        verdict = "S1_agent_detectable"
    elif e1_weak and e2_weak:
        verdict = "S1_death_behavioral"
    else:
        verdict = "S1_mixed"
    payload = {
        "docs": "1654", "prereg": "docs/1654",
        "authorization": "D-2026-11-17-05 overnight delegation",
        "bands": {b: [min(r["seed"] for r in rows),
                      max(r["seed"] for r in rows)]
                  for b, rows in lives.items()},
        "E1": e1, "E1_best_feature": best_f, "E1_best_auc": round(best_auc, 4),
        "E1_strong": e1_strong, "E1_weak": e1_weak,
        "E2": e2, "E2_n_alive_at": e2_n, "E2_lives_alive_at_t": e2_alive_at,
        "E2_best_feature": best_e2_key,
        "E2_best_auc": round(best_e2, 4) if best_e2 is not None else None,
        "E2_strong": e2_strong, "E2_weak": e2_weak,
        "E3": e3, "verdict": verdict,
        "elapsed_s": round(time.time() - t0, 1),
        "limits": "offline diagnosis on consumed bands only (zero-drift "
                  "replay); E1 uses world truth (diagnostic, not agent-"
                  "actionable); E2 agent-available; no model fitted; "
                  "multi-compare disclosed (10 E2 features reported)"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("E1 best:", best_f, round(best_auc, 4), "| E2 best:",
          best_e2_key, round(best_e2, 4))
    print("E3:", json.dumps(e3, ensure_ascii=False))
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
