"""docs/1155 (main line): world-difficulty stratification of the sparse_8
capture-rate decline.  PURE OFFLINE -- zero new band, zero new lives.

Rebuilds each life's post-switch world from its recorded phase_seed via the
deterministic transfer_world(), VERIFIES the rebuilt layout hash against the
hash stored in the product (gate G-recon), then stratifies by low-dimensional
difficulty proxies (nn_mean / spread) instead of the over-dispersed hash.

Reuses capdecl1049_decomp loaders/factor definitions verbatim (import).
Verdict tree frozen in docs/1155 s4.  Refuses overwrite.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import capdecl1049_decomp as D  # noqa: E402
import multitrig1039_device as DEV  # noqa: E402

PREREG = ROOT / "docs" / ("1155_预注册_主线世界难度低维化再分层_离线重建坐标算间距密度_"
                          "哈希逐位对账_零新带.md")
OUT = ROOT / "results" / "capdiff1155_worlddiff_20261114.json"
BASE = ROOT / "results" / "capdecl1049_decomp.json"
FAM = "sparse_8"
CTRL = "sparse_short6"
MIN_FIRED = 10
BIDX = (1, 2, 3)
DIMS = ("nn_mean", "spread")


def layout_sha(cfg):
    """Verbatim device _world_digest layout hash (multitrig1039_device:152-155)."""
    return hashlib.sha1(
        json.dumps([[r.entity_id, round(r.x, 6), round(r.y, 6)]
                    for r in sorted(cfg.resources, key=lambda r: r.entity_id)],
                   sort_keys=True).encode()).hexdigest()[:12]


def difficulty(cfg):
    pts = [(float(r.x), float(r.y)) for r in cfg.resources]
    n = len(pts)
    if n < 2:
        return None
    nn = []
    for i, (x, y) in enumerate(pts):
        d = min(math.hypot(x - x2, y - y2) for j, (x2, y2) in enumerate(pts) if j != i)
        nn.append(d)
    cx = sum(p[0] for p in pts) / n
    cy = sum(p[1] for p in pts) / n
    spread = sum(math.hypot(x - cx, y - cy) for x, y in pts) / n
    return {"nn_mean": sum(nn) / n, "nn_max": max(nn), "spread": spread,
            "energy_total": sum(float(r.energy) for r in cfg.resources)}


def _fval(d):
    return d["float"] if "float" in d else d["float4"]


def benefit_ci(vals):
    draws = {b: D.boot_means(np.array(vals[b], dtype=float),
                             np.random.default_rng(D.SEEDS[b])) for b in BIDX}
    diff = draws[1] - draws[3]
    lo, hi, lo4, hi4 = D.pct_ci(diff)
    means = {b: D.r4(float(np.mean(vals[b]))) for b in BIDX}
    return {"n_fired": {b: len(vals[b]) for b in BIDX}, "means": means,
            "diff_b1_b3": D.r4(float(np.mean(diff))), "ci95": [lo4, hi4],
            "excludes_zero": D.ci_excludes_0(lo4, hi4),
            "monotone_decline": bool(means[1] > means[2] > means[3]),
            "monotone_rise": bool(means[1] < means[2] < means[3])}


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1155 on disk first"
    t0 = time.time()

    bands = {i + 1: D.load_band(e) for i, e in enumerate(D.BANDS)}
    base = json.loads(BASE.read_text(encoding="utf-8"))
    lives_all = {b: {f: D.paired(bands[b], f) for f in (FAM, CTRL)} for b in BIDX}
    fts = {b: {f: D.factor_table(bands[b], f, lives_all[b][f]) for f in (FAM, CTRL)}
           for b in BIDX}

    # ---- G0 reconciliation ----
    g0_bad, g1_bad = [], []
    for b in BIDX:
        for f in (FAM, CTRL):
            ft, ref = fts[b][f], base["factor_tables"][str(b)][f]
            for k in ("rate_exposed", "exposure_share", "fired_benefit",
                      "denominator_dq2", "rate_all", "D_trig", "D_q2"):
                if abs(_fval(ft[k]) - _fval(ref[k])) > 1e-9:
                    g0_bad.append((b, f, k, "float"))
                if str(ft[k]["fraction"]) != str(ref[k]["fraction"]):
                    g0_bad.append((b, f, k, "fraction"))
            for ck, cv in ft["counts"].items():
                if int(cv) != int(ref["counts"][ck]):
                    g0_bad.append((b, f, "counts." + ck))
            if ft["counts"]["nonfired_alive_violations"] != 0:
                g1_bad.append((b, f, "nonfired_alive"))
    sep_base = D.separability(lives_all, FAM)
    base_ci = sep_base["fired_benefit"]["ci95"]
    baseline_match = (abs(base_ci[0] + 0.0234) < 1e-9 and abs(base_ci[1] - 0.1873) < 1e-9)

    # ---- rebuild worlds + G-recon ----
    recon_bad, recon_n, no_switch = [], 0, 0
    metrics = {}   # (band, seed) -> difficulty dict
    for b in BIDX:
        for lr in lives_all[b][FAM]:
            row = bands[b]["index"][(FAM, lr["s"], "v015t_S")]
            sw = row.get("switches") or []
            if not sw:
                no_switch += 1
                continue
            s0 = sw[0]
            cfg = DEV.transfer_world(FAM, int(s0["phase_seed"]))
            got = layout_sha(cfg)
            recon_n += 1
            if got != s0.get("res_positions_sha"):
                recon_bad.append({"band": b, "seed": lr["s"],
                                  "rebuilt": got, "recorded": s0.get("res_positions_sha")})
            dd = difficulty(cfg)
            if dd is not None:
                metrics[(b, lr["s"])] = dd
    recon_ok = not recon_bad

    # ---- tertile cut points pooled across bands (frozen, shared by all bands) ----
    cuts = {}
    for dim in DIMS:
        vals = sorted(m[dim] for m in metrics.values())
        if vals:
            cuts[dim] = [float(np.quantile(vals, 1 / 3)), float(np.quantile(vals, 2 / 3))]

    def layer_of(dd, dim):
        c = cuts[dim]
        v = dd[dim]
        return "low" if v <= c[0] else ("mid" if v <= c[1] else "high")

    dims_out = {}
    for dim in DIMS:
        vals, counts, dsum = {}, {}, {}
        for b in BIDX:
            for lr in lives_all[b][FAM]:
                dd = metrics.get((b, lr["s"]))
                if dd is None:
                    continue
                k = layer_of(dd, dim)
                counts.setdefault(k, {}).setdefault(b, 0)
                counts[k][b] += 1
                dsum.setdefault(k, []).append(dd[dim])
                if lr["fired"]:
                    vals.setdefault(k, {}).setdefault(b, []).append(lr["at"] - lr["ac"])
        kept, dropped = {}, {}
        for k, v in vals.items():
            for b in BIDX:
                v.setdefault(b, [])
            if all(len(v[b]) >= MIN_FIRED for b in BIDX):
                kept[k] = benefit_ci(v)
                kept[k]["n_all"] = counts.get(k, {})
                kept[k]["difficulty_mean"] = round(sum(dsum[k]) / len(dsum[k]), 4)
            else:
                dropped[k] = {"n_fired": {b: len(v[b]) for b in BIDX}}
        total = sum(sum(c.values()) for c in counts.values())
        dims_out[dim] = {"cut_points": cuts.get(dim), "kept": kept, "dropped": dropped,
                         "n_strata": len(counts), "G2_complete": total == len(metrics),
                         "rows_total": total, "rows_expected": len(metrics)}

    hits_dec = [(d, k) for d in DIMS for k, r in dims_out[d]["kept"].items()
                if r["excludes_zero"] and r["monotone_decline"]]
    hits_rev = [(d, k) for d in DIMS for k, r in dims_out[d]["kept"].items()
                if r["excludes_zero"] and r["monotone_rise"]]
    any_mono = any(r["monotone_decline"] for d in DIMS
                   for r in dims_out[d]["kept"].values())
    n_kept = sum(len(dims_out[d]["kept"]) for d in DIMS)
    g2_ok = all(dims_out[d]["G2_complete"] for d in DIMS)

    if not recon_ok:
        verdict = "world_reconstruction_mismatch_refused"
    elif g0_bad or not baseline_match:
        verdict = "reconciliation_failed_refused"
    elif g1_bad:
        verdict = "identity_violation_refused"
    elif n_kept == 0:
        verdict = "no_stratum_with_enough_fired_lives"
    elif hits_dec:
        verdict = "difficulty_stratified_separation_found"
    elif hits_rev:
        verdict = "difficulty_stratified_reverse"
    elif any_mono:
        verdict = "still_underpowered_after_difficulty_stratification"
    else:
        verdict = "difficulty_stratification_dissolves_trend"

    payload = {"probe": "capdiff1155_worlddiff", "prereg": "docs/1155",
               "line": "main_algorithm", "verdict": verdict,
               "verdict_tree": "docs/1155 s4 first match frozen",
               "offline": True, "new_band": False, "new_lives": 0,
               "src_modified": False, "device_modified": False,
               "reuse": "capdecl1049_decomp loaders/factors/bootstrap imported verbatim; "
                        "transfer_world called read-only (perturbations.py is a known "
                        "gate red for CRLF only, docs/859; NOT modified)",
               "family_verdict": FAM, "min_fired_per_band": MIN_FIRED,
               "boot": D.BOOT, "seeds": D.SEEDS,
               "gates": {"G_recon": {"pass": recon_ok, "checked": recon_n,
                                     "n_mismatch": len(recon_bad),
                                     "examples": recon_bad[:5],
                                     "lives_without_switch": no_switch},
                         "G0_reconciliation": {"pass": not g0_bad and baseline_match,
                                               "mismatches": g0_bad,
                                               "unstratified_benefit_ci": base_ci,
                                               "baseline_match": baseline_match},
                         "G1_identity": {"pass": not g1_bad, "violations": g1_bad},
                         "G2_strata_complete": {"pass": g2_ok},
                         "G3_determinism": "fixed default_rng seeds per band"},
               "unstratified_separability": sep_base,
               "dimensions": dims_out,
               "hits_decline": hits_dec, "hits_reverse": hits_rev,
               "limits": ["nn_mean/spread are PROXIES; failure does not imply world "
                          "difficulty is irrelevant",
                          "2 dims x 3 layers = 6 tests: EXPLORATORY, positives need a "
                          "fresh independent band (hard rule 3)",
                          "stratification adds no samples, only reduces within-layer variance",
                          "docs/1050 verdict and trend warning unchanged"],
               "resource": "free mem 12.52GB -> workers<=4; single offline process; "
                           "BelowNormal; ProcessorAffinity=0xFFFF",
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1, default=str),
                   encoding="utf-8")
    print("G-recon:", recon_ok, "checked", recon_n, "mismatch", len(recon_bad),
          "no_switch", no_switch)
    print("G0:", not g0_bad, "baseline_match:", baseline_match, "CI:", base_ci)
    print("G1:", not g1_bad, "G2:", g2_ok)
    for d, v in dims_out.items():
        print(f"{d}: cuts={v['cut_points']} strata={v['n_strata']} "
              f"kept={len(v['kept'])} dropped={len(v['dropped'])}")
        for k, r in v["kept"].items():
            print(f"   {k}: n={r['n_fired']} diff_mean={r['difficulty_mean']} "
                  f"means={r['means']} d={r['diff_b1_b3']} CI={r['ci95']} "
                  f"excl0={r['excludes_zero']} mono_dec={r['monotone_decline']}")
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())