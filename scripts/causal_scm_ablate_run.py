"""docs/747: ablate the three changes of SCM v2 on one batch of lives.

docs/745 attributed the transport improvement (0.0495 -> 0.0154) to the interaction terms by
elimination: the anchor census read 0/0/2304 and every inverse weight was 1, so de-conditioning
and IPW were both vacuous.  That attribution was never ablated.  This script does it the only
way that cannot be confounded by seed noise: it runs the same lives once and fits four model
specifications to the same arrays.

  plain     interactions off, weights 1        (the v1 specification)
  inter     interactions on,  weights 1
  full      interactions on,  IPW weights      (the v2 specification of docs/744)
  ipw_only  interactions off, IPW weights

Part A uses the exact bands of docs/745, so the same seeds and the same lives are rebuilt and
the `repro` block re-runs 745's own arithmetic (band mean against band mean) to prove the
device still produces 0.0154 / 0.0152.  Part B first censuses early mortality in six families
(200 lives each) and then repeats the ablation in the family with the most lives lost before
anchor 20, which is the only place where IPW can stop being a no-op.

output: results/causal_scm_ablation_20261120.json
usage : python scripts/causal_scm_ablate_run.py [--smoke]
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.causal_scm_v2_run import ANCHORS, ARMS, ARM_KW, P6  # noqa: E402
from scripts.curiosity_exploration import CuriosityAgent  # noqa: E402
from scripts.l2real_neural_transfer import HORIZON, THETA  # noqa: E402
from viability_agi.causal.gates import cluster_robust_mean  # noqa: E402
from viability_agi.causal.scm_v2 import WeightedSCM  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

BLOCKS, SEEDS = 24, 8

FIT_A = [2090000, 2095000, 2100000, 2105000, 2110000, 2115000]
TEST_A = [2120000, 2125000, 2130000, 2135000, 2140000, 2145000]

PROBE_BAND = 2150000
PROBE_BLOCKS, PROBE_SEEDS = 25, 4
PROBE_FAMILIES = ["sparse_short4", "sparse_short5", "sparse_short6",
                  "sparse_mid4", "sparse_mid6", "sparse_8"]

FIT_B = [2160000 + 5000 * i for i in range(6)]
TEST_B = [2170000 + 5000 * i for i in range(6)]

EARLY_SHARE = 0.05
SPECS = {
    "plain": dict(interactions=False, ipw=False),
    "inter": dict(interactions=True, ipw=False),
    "full": dict(interactions=True, ipw=True),
    "ipw_only": dict(interactions=False, ipw=True),
}
SPEC_ORDER = ["plain", "inter", "ipw_only", "full"]
STORE_745 = os.path.join(ROOT, "results", "causal_scm_v2_20261120.json")


# --------------------------------------------------------------------------- device


def run_life_in(family: str, seed: int, kw_extra: dict) -> dict:
    """One life, byte-for-byte the logic of scripts/causal_scm_v2_run.run_life."""
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    kw.update(kw_extra)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    spawn = min(math.hypot(r.x - obs.position[0], r.y - obs.position[1]) for r in cfg.resources)
    steps, meals = 0, 0
    last = None
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
        if steps in ANCHORS:
            last = {"anchor": steps, "E20": obs.energy, "M20": float(meals),
                    "C20": float(len(agent.obs_cells))}
    alive = int(steps >= HORIZON and obs.alive)
    # docs/850: this is the copy that run_jobs actually uses (the same loop also exists in
    # causal_scm_v2_run.py; both now carry steps/death_step so the schema cannot diverge).
    return {"alive": alive, "spawn": spawn, "last": last, "steps": steps,
            "death_step": None if alive else steps}


def cell(job) -> dict:
    family, band, b, s = job
    return {"band": band, "block": b, "seed": s,
            "arms": {k: run_life_in(family, band + 100 * b + s, ARM_KW[k]) for k in ARMS}}


def stack(rows, bands, arm=None) -> dict:
    keys = ("A", "S", "E20", "M20", "C20", "Y", "anchor", "band", "block")
    out = {k: [] for k in keys}
    for r in rows:
        if bands is not None and r["band"] not in bands:
            continue
        for name, code in ARMS.items():
            if arm is not None and name != arm:
                continue
            v = r["arms"][name]
            if not v["last"]:
                continue
            out["A"].append(code)
            out["S"].append(v["spawn"])
            out["E20"].append(v["last"]["E20"])
            out["M20"].append(v["last"]["M20"])
            out["C20"].append(v["last"]["C20"])
            out["Y"].append(float(v["alive"]))
            out["anchor"].append(v["last"]["anchor"])
            out["band"].append(r["band"])
            out["block"].append(r["block"])
    return {k: np.asarray(v, dtype=float) for k, v in out.items()}


def weights_for(d) -> np.ndarray:
    w = np.ones_like(d["A"])
    for code in (0.0, 1.0):
        for a in ANCHORS:
            mask = (d["A"] == code) & (d["anchor"] == a)
            n_arm = int((d["A"] == code).sum())
            if n_arm == 0:
                continue
            p = mask.sum() / n_arm
            if p > 0:
                w[mask] = min(5.0, 1.0 / p)
    return w


def fit_spec(d, spec):
    w = weights_for(d) if spec["ipw"] else np.ones_like(d["A"])
    return WeightedSCM(interactions=spec["interactions"]).fit(d, w), w


def transport_paired(scm, rows, test_bands, src, tgt, tgt_code) -> dict:
    """Per-life paired difference: same block+seed, src state, do(A=tgt) vs tgt arm observed."""
    clusters, per_band = {}, {}
    for band in test_bands:
        keep = [r for r in rows if r["band"] == band and r["arms"][src]["last"]]
        if not keep:
            continue
        d = {"A": [], "S": [], "E20": [], "M20": [], "C20": [], "Y": [], "anchor": []}
        for r in keep:
            v = r["arms"][src]
            d["A"].append(ARMS[src])
            d["S"].append(v["spawn"])
            d["E20"].append(v["last"]["E20"])
            d["M20"].append(v["last"]["M20"])
            d["C20"].append(v["last"]["C20"])
            d["Y"].append(float(v["alive"]))
            d["anchor"].append(v["last"]["anchor"])
        d = {k: np.asarray(v, dtype=float) for k, v in d.items()}
        cf = scm.counterfactual(d, tgt_code)["Y"]
        obs = np.asarray([float(r["arms"][tgt]["alive"]) for r in keep])
        diff = cf - obs
        clusters[band] = diff.tolist()
        per_band[str(band)] = round(float(diff.mean()), 6)
    cr = cluster_robust_mean(clusters)
    return {"per_band_mean": per_band, "mean": cr["mean"], "ci95": cr["ci95"],
            "mde": cr["mde"], "g": cr["g"], "n": cr["n"], "t": cr.get("t"),
            "abs": round(abs(cr["mean"]), 6)}


def repro_745(scm, rows, test_bands=None) -> dict:
    """docs/745's own arithmetic: band-mean prediction against band-mean observation."""
    test_bands = list(test_bands or TEST_A)
    out = {}
    for name, src, tgt, code in (("T1_base_to_cand", "cells", "cand", 1.0),
                                 ("T2_cand_to_base", "cand", "cells", 0.0)):
        sub = stack(rows, set(test_bands), arm=src)
        cf = scm.counterfactual(sub, code)["Y"]
        preds, obs, pos = [], [], 0
        for band in test_bands:
            n, band_obs = 0, []
            for r in rows:
                if r["band"] != band:
                    continue
                v = r["arms"][src]
                if v["last"]:
                    n += 1
                band_obs.append(float(r["arms"][tgt]["alive"]))
            preds.append(float(np.mean(cf[pos:pos + n])) if n else float("nan"))
            obs.append(float(np.mean(band_obs)))
            pos += n
        diffs = [p - o for p, o in zip(preds, obs)]
        cr = cluster_robust_mean({b: [dv] for b, dv in zip(test_bands, diffs)})
        out[name] = {"mean_diff": cr["mean"], "ci95": cr["ci95"],
                     "abs": round(abs(cr["mean"]), 6) if cr["mean"] is not None else None}
    return out


def census(rows, fit_bands) -> dict:
    kept = 0
    anchors = {str(a): 0 for a in ANCHORS}
    nolast = 0
    total = 0
    for r in rows:
        if fit_bands is not None and r["band"] not in fit_bands:
            continue
        for name in ARMS:
            total += 1
            v = r["arms"][name]
            if not v["last"]:
                nolast += 1
                continue
            kept += 1
            anchors[str(v["last"]["anchor"])] = anchors.get(str(v["last"]["anchor"]), 0) + 1
    return {"lives": total, "with_anchor": kept, "dropped_before_anchor_5": nolast,
            "anchor_counts": anchors,
            "early_death_share": round(1.0 - (anchors.get("20", 0) / total), 6)}


def digest_seeds(bands, blocks, seeds) -> str:
    h = hashlib.sha256()
    for band in bands:
        for b in range(blocks):
            for s in range(seeds):
                h.update(b"%d,%d,%d;" % (band, b, s))
    return h.hexdigest()[:16]


def run_jobs(jobs, workers):
    with Pool(workers) as pool:
        return pool.map(cell, jobs, chunksize=2)


# --------------------------------------------------------------------------- analysis


def ablation(rows, fit, test, part: str, workers_note: str) -> dict:
    d_fit = stack(rows, set(fit))
    d_test = stack(rows, set(test))
    res = {"part": part, "fit_bands": fit, "test_bands": test,
           "lives_fit": int(len(d_fit["A"])), "lives_test": int(len(d_test["A"])),
           "census_fit": census(rows, set(fit)),
           "seed_rows": {"formula": "band + 100*block + seed",
                         "bands": fit + test, "blocks": BLOCKS, "seeds": SEEDS,
                         "sha256_16": digest_seeds(fit + test, BLOCKS, SEEDS)},
           "specs": {}}
    fits = {}
    for name in SPEC_ORDER:
        spec = SPECS[name]
        scm, w = fit_spec(d_fit, spec)
        fits[name] = scm
        res["specs"][name] = {
            "interactions": spec["interactions"], "ipw": spec["ipw"],
            "weight_min": round(float(w.min()), 6), "weight_max": round(float(w.max()), 6),
            "weight_share_not_one": round(float((w != 1.0).mean()), 6),
            "ate_fit": round(scm.ate(d_fit), 6),
            "coef": {k: [round(float(x), 6) for x in v] for k, v in scm.coef.items()},
            "transports": {},
        }
        for label, src, tgt, code in (("T1_base_to_cand", "cells", "cand", 1.0),
                                      ("T2_cand_to_base", "cand", "cells", 0.0)):
            res["specs"][name]["transports"][label] = transport_paired(
                scm, rows, test, src, tgt, code)

    res["ate_observed_test"] = round(float(d_test["Y"][d_test["A"] == 1].mean()
                                           - d_test["Y"][d_test["A"] == 0].mean()), 6)
    # device check: with all weights 1 the plain/inter pair must be the ipw_only/full pair
    dev = {}
    for a, b in (("plain", "ipw_only"), ("inter", "full")):
        worst = max(float(np.max(np.abs(fits[a].coef[k] - fits[b].coef[k])))
                    for k in fits[a].coef)
        dev[a + "_vs_" + b] = round(worst, 12)
    res["device"] = {"coef_max_abs_diff": dev}
    res["workers_note"] = workers_note
    return res


def attribute(res: dict) -> dict:
    """The four registered decision rules, computed only from the stored arrays."""
    out = {}
    for label in ("T1_base_to_cand", "T2_cand_to_base"):
        tp = res["specs"]["plain"]["transports"][label]
        ti = res["specs"]["inter"]["transports"][label]
        band_d = []
        for band, mv in tp["per_band_mean"].items():
            band_d.append(abs(mv) - abs(ti["per_band_mean"][band]))
        out[label] = {"miss_plain": tp["abs"], "miss_inter": ti["abs"],
                      "D": round(tp["abs"] - ti["abs"], 6),
                      "D_bands_positive": int(sum(1 for x in band_d if x > 0)),
                      "D_bands": len(band_d),
                      "D_band_values": [round(x, 6) for x in band_d],
                      "mde_plain": tp["mde"], "mde_inter": ti["mde"]}
    return out


def main() -> int:
    smoke = "--smoke" in sys.argv
    global BLOCKS, SEEDS
    fit_a, test_a, fit_b, test_b = FIT_A, TEST_A, FIT_B, TEST_B
    probe_blocks, probe_seeds, probe_fams = PROBE_BLOCKS, PROBE_SEEDS, PROBE_FAMILIES
    if smoke:
        BLOCKS, SEEDS = 2, 2
        fit_a, test_a = [2090000, 2095000], [2120000, 2125000]
        fit_b, test_b = [2160000, 2165000], [2170000, 2175000]
        probe_blocks, probe_seeds, probe_fams = 2, 2, PROBE_FAMILIES[:1]
        out_path = os.path.join(ROOT, "logs", "smoke_scm_ablation.json")
    else:
        out_path = os.path.join(ROOT, "results", "causal_scm_ablation_20261120.json")
        if os.path.exists(out_path):
            print("REFUSING to overwrite", out_path)
            return 2
    workers = int(os.environ.get("AXIS_WORKERS", "6"))
    t0 = time.time()

    # ---- Part A: the same lives as docs/745 -------------------------------------
    jobs_a = [("sparse_8", band, b, s) for band in fit_a + test_a
              for b in range(BLOCKS) for s in range(SEEDS)]
    rows_a = run_jobs(jobs_a, workers)
    res_a = ablation(rows_a, fit_a, test_a, "A_sparse_8", "AXIS_WORKERS=%d" % workers)
    res_a["repro_745"] = repro_745(fits_cache(res_a, rows_a, fit_a, "inter"), rows_a, test_a)
    res_a["attribute"] = attribute(res_a)

    # ---- Part B: which family actually loses lives before anchor 20? --------------
    probe = {}
    for fam in probe_fams:
        jobs_p = [(fam, PROBE_BAND, b, s) for b in range(probe_blocks)
                  for s in range(probe_seeds)]
        rows_p = run_jobs(jobs_p, workers)
        probe[fam] = census(rows_p, None)
    eligible = [(v["early_death_share"], -i, fam)
                for i, (fam, v) in enumerate(probe.items()) if v["early_death_share"] >= EARLY_SHARE]
    chosen = max(eligible)[2] if eligible else None
    res_b = {"probe": probe, "probe_bands": [PROBE_BAND, PROBE_BAND + 100 * probe_blocks],
             "early_share_threshold": EARLY_SHARE, "chosen_family": chosen}
    if chosen:
        jobs_b = [(chosen, band, b, s) for band in fit_b + test_b
                  for b in range(BLOCKS) for s in range(SEEDS)]
        rows_b = run_jobs(jobs_b, workers)
        res_b.update(ablation(rows_b, fit_b, test_b, "B_" + chosen,
                              "AXIS_WORKERS=%d" % workers))
        res_b["attribute"] = attribute(res_b)

    # ---- verdicts ---------------------------------------------------------------
    a = res_a["attribute"]
    t1, t2 = a["T1_base_to_cand"], a["T2_cand_to_base"]
    a1 = (0.040 <= t1["miss_plain"] <= 0.060) and (0.040 <= t2["miss_plain"] <= 0.060)
    stored = json.load(open(STORE_745, encoding="utf-8"))["transports"] \
        if os.path.exists(STORE_745) else {}
    a2 = all(abs(res_a["repro_745"][k]["mean_diff"] - stored[k]["mean_diff"]) <= 1e-6
             for k in stored) if stored else False
    a3_ok = (t1["D"] > 0.020 and t1["D_bands_positive"] >= 5) and \
            (t2["D"] > 0.020 and t2["D_bands_positive"] >= 5)
    a3_any = (t1["D"] > 0.020 and t1["D_bands_positive"] >= 5) or \
             (t2["D"] > 0.020 and t2["D_bands_positive"] >= 5)
    ate_i = res_a["specs"]["inter"]["ate_fit"]
    obs_ate = res_a["ate_observed_test"]
    p5_gap = round(abs((obs_ate - ate_i) - abs(t1["miss_inter"])), 6)
    a4 = p5_gap <= 0.010
    verdict = {"A1_v1_reproduced": bool(a1), "A2_745_bitwise": bool(a2),
               "A3_both_rules": bool(a3_ok), "A3_any_rule": bool(a3_any),
               "A4_p5_consistency": bool(a4), "A4_gap": p5_gap,
               "A4_ate_plain": res_a["specs"]["plain"]["ate_fit"],
               "A4_ate_inter": ate_i, "A4_ate_observed": obs_ate,
               "attribution": ("attribution_interactions_confirmed" if a3_ok else
                               "attribution_partial" if a3_any else
                               "attribution_not_established")}
    if chosen:
        b = res_b["attribute"]
        bb = res_b["attribute"]["T1_base_to_cand"]
        b2 = res_b["specs"]["full"]["weight_share_not_one"] >= 0.05
        b3 = bb["D"] > 0.020
        b4 = abs(res_b["specs"]["full"]["transports"]["T1_base_to_cand"]["abs"]
                 - res_b["specs"]["inter"]["transports"]["T1_base_to_cand"]["abs"])
        verdict.update({"B1_family_over_threshold": True, "B2_weights_vary": bool(b2),
                        "B3_interactions_dominate": bool(b3),
                        "B4_ipw_shift": round(b4, 6),
                        "B4": "ipw_nonvacuous_secondary" if b4 <= 0.010 else "ipw_material"})
    else:
        verdict.update({"B1_family_over_threshold": False,
                        "B_ipw": "ipw_untested_again"})

    out = {"registry": "docs/747", "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
           "part_a": res_a, "part_b": res_b, "verdict": verdict,
           "p6_target": P6, "seconds": round(time.time() - t0, 1)}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("A lives fit %d | observed test ATE %.4f" % (res_a["lives_fit"], obs_ate))
    print("A anchors", res_a["census_fit"]["anchor_counts"],
          "| dropped before anchor 5", res_a["census_fit"]["dropped_before_anchor_5"])
    for k, v in a.items():
        print("%-18s plain %.4f inter %.4f | D %+.4f (%d/%d bands) | mde %.4f"
              % (k, v["miss_plain"], v["miss_inter"], v["D"], v["D_bands_positive"],
                 v["D_bands"], v["mde_inter"]))
    print("repro745", {k: v["mean_diff"] for k, v in res_a["repro_745"].items()},
          "| stored", {k: v["mean_diff"] for k, v in stored.items()})
    print("device", res_a["device"])
    print("probe", {k: v["early_death_share"] for k, v in probe.items()}, "-> chosen", chosen)
    if chosen:
        print("B anchors", res_b["census_fit"]["anchor_counts"],
              "| weights not one", res_b["specs"]["full"]["weight_share_not_one"])
        for k, v in res_b["attribute"].items():
            print("B %-18s plain %.4f inter %.4f | D %+.4f (%d/%d)"
                  % (k, v["miss_plain"], v["miss_inter"], v["D"],
                     v["D_bands_positive"], v["D_bands"]))
    print("verdict", json.dumps(verdict, ensure_ascii=False))
    print("json", out_path, "|", out["seconds"], "s")
    return 0


def fits_cache(res_a, rows, fit, name):
    """Re-fit one spec for the 745 reproduction block (kept separate from the stored fits)."""
    d = stack(rows, set(fit))
    scm, _ = fit_spec(d, SPECS[name])
    return scm


if __name__ == "__main__":
    raise SystemExit(main())
