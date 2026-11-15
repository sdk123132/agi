"""docs/1053 derived readings: every ratio / percentage / Wilson interval cited in
the result doc is computed here FROM the primary artifacts and persisted, so the
doc is fully traceable (project citation discipline: table + artifact path).

worlds_run = 0.  No existing artifact is modified.
"""
from __future__ import annotations

import io
import json
import math
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
RES = os.path.join(ROOT, "results")
OUT = os.path.join(RES, "kb1052_derived.json")
Z = 1.959963984540054


def wilson(k, n):
    p = k / n
    d = 1 + Z * Z / n
    c = (p + Z * Z / (2 * n)) / d
    h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return {"k": k, "n": n, "pct": round(p * 100, 2),
            "ci95_pct": [round((c - h) * 100, 2), round((c + h) * 100, 2)]}


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    det = json.load(open(os.path.join(RES, "kb1052_detail.json"), encoding="utf-8"))
    jud = json.load(open(os.path.join(RES, "kb1052_judgement.json"), encoding="utf-8"))
    fl = json.load(open(os.path.join(RES, "kb1052_firelabel.json"), encoding="utf-8"))
    main_ = json.load(open(os.path.join(RES, "kb1052_main.json"), encoding="utf-8"))

    from viability_agi.perturbations import transfer_world
    radii = {}
    for fam in ("sparse_8", "sparse_short6", "source", "same_density"):
        c = transfer_world(fam, 5400000)
        radii[fam] = {"sensor_radius": c.sensor_radius, "n_resources": len(c.resources),
                      "energy_each": c.resources[0].energy,
                      "max_move_distance": c.max_move_distance,
                      "interaction_radius": c.interaction_radius}

    # ---- hard floor Wilson intervals (new band + band3 reference) ------------
    floor_ci = {}
    for fam, v in det["hard_floor_new_band"].items():
        n = v["n_G2_in_probe"]
        floor_ci[fam] = {
            "unreachable": wilson(v["n_zero_vis"] + v["n_subnoise"], n),
            "zero_vis": wilson(v["n_zero_vis"], n),
            "reachable": wilson(v["n_reachable"], n),
            "reachable_pct": round(v["n_reachable"] / n * 100, 1) if n else None}
    floor_ci["sparse_8_band3_docs1051"] = {"unreachable": wilson(42, 58)}
    floor_ci["sensor_radius_ratio_short6_over_sparse8"] = round(
        radii["sparse_short6"]["sensor_radius"] / radii["sparse_8"]["sensor_radius"], 1)

    # ---- distinct-ID vs event-count ratios -----------------------------------
    ratios = {}
    for k, v in det["distinct_and_energy"].items():
        d, e = v["mean_distinct_contra_ids"], v["mean_contra_events_post"]
        ratios[k] = {
            "events_over_distinct": round(e / d, 2) if d else None,
            "events_ge3_over_distinct_ge3": (round(v["n_events_ge_3"] / v["n_distinct_ge_3"], 1)
                                             if v["n_distinct_ge_3"] else None),
            "post_fires_energy_lt25_pct": (round(v["n_post_fires_energy_lt_25"]
                                                 / v["n_post_fires"] * 100, 2)
                                           if v["n_post_fires"] else None)}

    # ---- G2 newly-fired share, and net-gain complement -----------------------
    g2 = {}
    for fam, v in jud["G2_descriptive"].items():
        g2[fam] = {"n_G2": v["n_G2"],
                   "kb1_newly_fired_pct": round(v["kb1"]["n_newly_fired"] / v["n_G2"] * 100, 1),
                   "kb2_newly_fired_pct": round(v["kb2"]["n_newly_fired"] / v["n_G2"] * 100, 1)}
    split = {}
    for fam, v in det["gain_split_G2_vs_nonG2"].items():
        tot = v["total_net"]
        split[fam] = {"G2_share_pct": round(v["G2_exposed_never_fired"]["net"] / tot * 100, 2),
                      "nonG2_share_pct": round(v["non_G2"]["net"] / tot * 100, 2),
                      "total_net": tot}

    # ---- capture remainder ---------------------------------------------------
    capture = {}
    for fam, v in jud["means_and_capture_descriptive"].items():
        capture[fam] = {"capture_kb1": v["capture_kb1"],
                        "uncaptured_pct": round((1 - v["capture_kb1"]) * 100, 1)}

    # ---- quiet identity + phase-0 absence, recomputed and persisted ----------
    by = {(r["cell"], r["family"], r["global_s"]): r for r in main_["seed_rows"]}
    IGN = {"cell", "arm", "triggers", "trig_fired_total", "first_fire_step"}

    def norm(r):
        return json.dumps({k: v for k, v in r.items() if k not in IGN},
                          sort_keys=True, ensure_ascii=False)
    tot = bad = 0
    for fam in main_["families"]:
        for s in range(main_["band_segment"]["n"]):
            ref = norm(by[("v015_T", fam, s)])
            for cell in ("kb1_T", "kb2_T", "kb3_T"):
                tot += 1
                if norm(by[(cell, fam, s)]) != ref:
                    bad += 1
    pre = post = 0
    for r in main_["seed_rows"]:
        for t in (r.get("triggers") or []):
            if t["step"] < 100:
                pre += 1
            else:
                post += 1

    out = {"doc": "docs/1053 derived readings (traceability for every cited ratio)",
           "worlds_run": 0,
           "sources": ["results/kb1052_detail.json", "results/kb1052_judgement.json",
                       "results/kb1052_firelabel.json", "results/kb1052_main.json"],
           "world_parameters": radii,
           "hard_floor_wilson": floor_ci,
           "distinct_event_ratios": ratios,
           "G2_newly_fired_share": g2,
           "net_gain_split_pct": split,
           "capture_remainder": capture,
           "quiet_bitwise_identity": {"n_compared": tot, "mismatch": bad,
                                      "identical": tot - bad, "pass": bad == 0,
                                      "ignored_label_fields": sorted(IGN)},
           "fire_phase": {"n_fires_phase0": pre, "n_fires_post_switch": post,
                          "phase0_absent": pre == 0},
           "band3_reference_provenance": "docs/1051 s5 (42/58), restated not re-measured"}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: out[k] for k in ("hard_floor_wilson", "distinct_event_ratios",
                                          "G2_newly_fired_share", "net_gain_split_pct",
                                          "capture_remainder", "quiet_bitwise_identity",
                                          "fire_phase")}, ensure_ascii=False, indent=1))
    print("wrote", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())