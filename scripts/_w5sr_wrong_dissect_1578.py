"""docs/1578: dissect the 9 stubborn wrongs (band C flagship b0.30_n1_k2.00).

Walks the docs/1574 artifact's band-C rows with the frozen score semantics
(n1/k2.00/b0.30), collects every wrong cert, reconstructs the deterministic
world (r_true per resource from seed) exactly like run_life_w5 does, and
decomposes each wrong into geometry excess / sensor noise / lo_act radius
error.  Also scores each wrong's persistence across n in {1,8,32} and
builds a Band-A nearest-miss control pool.

G0 gate: recomputed wrong count must equal the stored grid reading (9).
Zero new bands, zero device changes; product append-only.
"""
from __future__ import annotations

import ctypes
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import d7_paid_resample as paid
from d7_paid_resample import resample_obs_distance
from d7_w4_passive_half import SUPPORT_PRIOR

SRC = ROOT / "results" / "d7_w5sr_band3_1574.json"
SRC_1570 = ROOT / "results" / "d7_w5s_strict_cert_1570.json"
OUT = ROOT / "results" / "w5sr_wrong_dissect_1578_v2.json"
BAND_W, NBUY, K_CONS, SIGMA = 0.30, 1, 2.00, 0.05
PERSIST_N = (1, 8, 32)
DATE = "2026-11-17"


def reconstruct_rmap(seed):
    """Replicate run_life_w5's deterministic per-resource radius draw."""
    import dataclasses
    from viability_agi.world_families import WorldFamilyConfig, generate_world

    cfg = generate_world(WorldFamilyConfig(passive_energy_cost=0.5,
                                           sensor_noise_std=SIGMA), seed)
    rng = random.Random(90000 + seed)
    nr = tuple(dataclasses.replace(r, interaction_radius=rng.uniform(0.6, 1.6))
               for r in cfg.resources)
    return {r.entity_id: float(r.interaction_radius) for r in nr}


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    try:
        ctypes.windll.kernel32.SetPriorityClass(
            ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:
        pass

    src = json.loads(SRC.read_text(encoding="utf-8"))
    BAND_C = (2425000, 2426000, 2427000)
    BAND_A = (2416000, 2417000, 2418000)
    rows_c = [r for r in src["new_rows_full"] if r["band"] in BAND_C]
    stored_flagship = src["band_C"]["grid"]["b0.30_n1_k2.00"]
    rows_a = [r for r in src["new_rows_full"] if r["band"] in BAND_A]

    paid.SIGMA = SIGMA
    assert paid.SIGMA == SIGMA

    def walk(rows, k):
        wrongs = []
        tot_c = tot_w = 0
        for r in rows:
            for o in r["opps"]:
                near = abs(o["d_obs"] - o["lo_act"]) <= BAND_W
                n_eff = 1
                if near and BAND_W > 0 and NBUY > 1:
                    n_eff = NBUY
                ds = resample_obs_distance(r["seed"], o["eid"], o["step"],
                                           o["apos"], o["tpos"], n_eff)
                mean_d = sum(ds) / len(ds)
                claim = mean_d + k * paid.SIGMA / math.sqrt(len(ds)) \
                    <= o["lo_act"]
                if o["fact"] or claim:
                    tot_c += 1
                    if not o["reachable"]:
                        tot_w += 1
                        wrongs.append((r["seed"], o))
        return tot_c, tot_w, wrongs

    tot_c, tot_w, wrongs = walk(rows_c, K_CONS)
    g0_ok = (tot_c == stored_flagship["n_cert"]
             and tot_w == stored_flagship["n_wrong"])
    if not g0_ok:
        print("G0 FAIL: recomputed %d/%d vs stored %d/%d"
              % (tot_c, tot_w, stored_flagship["n_cert"],
                 stored_flagship["n_wrong"]))
        return 1

    # per-wrong decomposition
    dissect = []
    for seed, o in sorted(wrongs, key=lambda z: (z[0], z[1]["step"],
                                                 z[1]["eid"])):
        rmap = reconstruct_rmap(seed)
        r_true = rmap[o["eid"]]
        apos, tpos = o["apos"], o["tpos"]
        if isinstance(apos, list):
            apos = tuple(apos)
        if isinstance(tpos, list):
            tpos = tuple(tpos)
        d_true = math.dist(apos, tpos)
        excess = d_true - r_true
        noise = o["d_obs"] - d_true
        radius_err = o["lo_act"] - r_true
        req_k = (o["lo_act"] - o["d_obs"]) / SIGMA
        # persistence across n at k2.00
        pers = {}
        for nb in PERSIST_N:
            ds = resample_obs_distance(seed, o["eid"], o["step"], apos, tpos,
                                       nb)
            mean_d = sum(ds) / len(ds)
            pers["n%d" % nb] = bool(mean_d + K_CONS * SIGMA / math.sqrt(len(ds))
                                    <= o["lo_act"])
        if excess > abs(noise):
            cls = "H_geo"
        elif radius_err > 0 and excess <= abs(noise):
            cls = "H_lo"
        elif abs(noise) > excess and req_k <= 3:
            cls = "H_noise"
        else:
            cls = "H_mixed"
        dissect.append({
            "seed": seed, "eid": o["eid"], "step": o["step"],
            "d_obs": o["d_obs"], "d_true": d_true, "lo_act": o["lo_act"],
            "r_true": r_true, "fact": bool(o["fact"]),
            "excess": excess, "noise": noise, "radius_err": radius_err,
            "required_k": req_k, "claim_at_n": pers, "cluster": cls})

    # Band A control pool (rows live in the 1570 artifact): nearest-miss
    # wrongs at the same cell semantics
    src1570 = json.loads(SRC_1570.read_text(encoding="utf-8"))
    rows_a = [r for r in src1570["new_rows_full"]
              if r["band"] in (2416000, 2417000, 2418000)]
    _, _, wrongs_a = walk(rows_a, 0.0)
    ctrl = []
    for seed, o in sorted(wrongs_a,
                          key=lambda z: (z[1]["lo_act"] - z[1]["d_obs"]))[:9]:
        rmap = reconstruct_rmap(seed)
        r_true = rmap[o["eid"]]
        apos, tpos = o["apos"], o["tpos"]
        if isinstance(apos, list):
            apos = tuple(apos)
        if isinstance(tpos, list):
            tpos = tuple(tpos)
        d_true = math.dist(apos, tpos)
        ctrl.append({
            "seed": seed, "eid": o["eid"], "step": o["step"],
            "d_obs": o["d_obs"], "d_true": d_true, "lo_act": o["lo_act"],
            "r_true": r_true, "fact": bool(o["fact"]),
            "excess": d_true - r_true, "noise": o["d_obs"] - d_true,
            "radius_err": o["lo_act"] - r_true,
            "required_k": (o["lo_act"] - o["d_obs"]) / SIGMA})

    def agg(rows):
        if not rows:
            return {}
        return {
            "n": len(rows),
            "excess_median": sorted(r["excess"] for r in rows)[len(rows) // 2],
            "noise_median": sorted(r["noise"] for r in rows)[len(rows) // 2],
            "radius_err_median": sorted(r["radius_err"]
                                        for r in rows)[len(rows) // 2],
            "required_k_median": sorted(r["required_k"]
                                        for r in rows)[len(rows) // 2],
            "required_k_max": max(r["required_k"] for r in rows),
            "clusters": {c: sum(1 for r in rows if r.get("cluster") == c)
                         for c in ("H_geo", "H_noise", "H_lo", "H_mixed")},
            "fact_channel": sum(1 for r in rows if r["fact"]),
            "persist_n32": sum(1 for r in rows
                               if r.get("claim_at_n", {}).get("n32"))}

    # case life lo_act history: the wrong life's full opp stream (global
    # lo_act evolution -- when did it reach 0.814?)
    case_seeds = sorted({r["seed"] for r in dissect})
    lo_history = []
    for r in rows_c:
        if r["seed"] in case_seeds:
            for o in sorted(r["opps"], key=lambda z: z["step"]):
                lo_history.append({"seed": r["seed"], "step": o["step"],
                                   "eid": o["eid"], "lo_act": o["lo_act"],
                                   "d_obs": o["d_obs"],
                                   "reachable": bool(o["reachable"])})

    payload = {
        "prereg": "docs/1578", "date": DATE,
        "g0_gate": {"recomputed": [tot_c, tot_w],
                    "stored": [stored_flagship["n_cert"],
                               stored_flagship["n_wrong"]], "ok": g0_ok},
        "wrongs": dissect, "control_bandA_nearest9": ctrl,
        "agg_bandC_flagship9": agg(dissect),
        "agg_control_bandA9": agg(ctrl),
        "case_life_lo_history": lo_history,
        "limits": "9 wrongs is a small sample: cluster proportions are "
                  "descriptive, no statistical extrapolation; exploratory "
                  "mechanism attribution only -- no fix claim here (fix "
                  "hypotheses need their own prereg)",
    }
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("G0 ok:", g0_ok, "| wrongs:", len(dissect))
    for r in dissect:
        print("  seed=%d eid=%s step=%d d_obs=%.3f d_true=%.3f lo=%.3f "
              "r=%.3f excess=%+.3f noise=%+.3f rad_err=%+.3f req_k=%.2f "
              "fact=%s n32_wrong=%s %s"
              % (r["seed"], r["eid"], r["step"], r["d_obs"], r["d_true"],
                 r["lo_act"], r["r_true"], r["excess"], r["noise"],
                 r["radius_err"], r["required_k"], r["fact"],
                 r["claim_at_n"]["n32"], r["cluster"]))
    print("agg C:", json.dumps(payload["agg_bandC_flagship9"],
                               ensure_ascii=False))
    print("agg control A:", json.dumps(payload["agg_control_bandA9"],
                                       ensure_ascii=False))
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
