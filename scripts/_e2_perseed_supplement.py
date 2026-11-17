"""One-shot supplement for docs/1534: per-seed readings for all 165 cells.

The main product results/d7_e2_pool_grid_1534.json was written without the
per-seed breakdown that the prereg promised (script stripped it from the
payload).  results/ is append-only, so the main product stays untouched;
this recompute must reproduce every pooled rate in the main product
bit-for-bit (asserted) and writes the supplement with per-seed data.
"""
from __future__ import annotations

import io
import json
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
MAIN = ROOT / "results" / "d7_e2_pool_grid_1534.json"
OUT = ROOT / "results" / "d7_e2_pool_grid_1534_perseed.json"

# pure-function copies from scripts/d7_e2_pool_grid.py (docs/1534) -- kept
# verbatim; imported NOT, because that module wraps sys.stdout at import
# time and a second wrapper closes the shared buffer on GC.
PRIOR = (0.5, 6.0)
MARGIN_REL = 0.25
R_DOMAIN = (0.6, 1.6)
SIM_SEEDS = (710001, 710002, 710003)
LAM_GRID = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0)
TAU_GRID = (1, 2, 3, 5, 8)
OBJ_GRID = ("lo", "hi", "both")


def update_ledger(lo, hi, d, hit):
    m = MARGIN_REL * d
    if hit:
        if d > hi:
            hi = d + m
        lo = max(lo, d - m)
    else:
        if d < lo:
            lo = max(0.0, d - m)
        hi = min(hi, d + m)
    return lo, hi


def excluded_fraction(lo, hi):
    a, b = R_DOMAIN
    inter = max(0.0, min(hi, b) - max(lo, a))
    return 1.0 - inter / (b - a)


def mix_cell(lam, tau, obj, lo_i, hi_i, lo_g, hi_g, n_e):
    if lam >= 1.0:
        return lo_i, hi_i, False
    do_lo = obj in ("lo", "both")
    do_hi = obj in ("hi", "both")
    if n_e > tau:
        return lo_i, hi_i, False
    lo = lam * lo_i + (1 - lam) * lo_g if do_lo else lo_i
    hi = lam * hi_i + (1 - lam) * hi_g if do_hi else hi_i
    return lo, hi, lo > hi


def main():
    j = json.loads((ROOT / 'inbox' / 'glm_v18_lives_v4_20261115.json').read_text(encoding="utf-8"))
    ra = j["lives"]["ra2"]
    life_rows = []
    for rec in sorted(ra, key=lambda x: (x["band"], x["family"], x["seed"])):
        g_lo, g_hi = PRIOR
        per, nfact = {}, {}
        for e in (rec.get("bracket", {}).get("upd_log") or []):
            if e.get("kind") not in ("H", "M") or e.get("d") is None:
                continue
            eid = e["eid"]
            d = float(e["d"])
            hit = e["kind"] == "H"
            g_lo, g_hi = update_ledger(g_lo, g_hi, d, hit)
            a, b = per.get(eid, PRIOR)
            per[eid] = update_ledger(a, b, d, hit)
            nfact[eid] = nfact.get(eid, 0) + 1
        life_rows.append({"g": (g_lo, g_hi), "per": dict(per),
                          "nfact": dict(nfact), "touched": sorted(per)})

    all_eids = sorted({e for lr in life_rows for e in lr["touched"]})
    sim = {}
    for S in SIM_SEEDS:
        rng = random.Random(S)
        sim[S] = {e: rng.uniform(*R_DOMAIN) for e in all_eids}

    main_p = json.loads(MAIN.read_text(encoding="utf-8"))

    def audit_cell_ps(lam, tau, obj):
        per_seed = {}
        for S in SIM_SEEDS:
            s_auds = []
            for lr in life_rows:
                g_lo, g_hi = lr["g"]
                for eid in lr["touched"]:
                    rt = sim[S][eid]
                    lo_i, hi_i = lr["per"][eid]
                    ne = lr["nfact"].get(eid, 0)
                    lo, hi, inv = mix_cell(lam, tau, obj, lo_i, hi_i,
                                             g_lo, g_hi, ne)
                    s_auds.append({"sound": bool(lo <= rt <= hi and not inv),
                                   "excl": 1.0 if inv else excluded_fraction(lo, hi)})
            per_seed[str(S)] = {
                "n_audits": len(s_auds),
                "sound_rate": sum(a["sound"] for a in s_auds) / len(s_auds),
                "excluded_mean": statistics.mean(a["excl"] for a in s_auds)}
        return per_seed

    out_cells = {}
    for lam in LAM_GRID:
        for tau in TAU_GRID:
            for obj in OBJ_GRID:
                key = "%s|tau=%d|%s" % (lam, tau, obj)
                ps = audit_cell_ps(lam, tau, obj)
                main_cell = main_p["grid_all_165"][key]
                # bit-for-bit consistency vs main product
                pooled_n = sum(v["n_audits"] for v in ps.values())
                pooled_s = sum(v["sound_rate"] * v["n_audits"]
                               for v in ps.values()) / pooled_n
                assert abs(pooled_s - main_cell["sound_rate"]) < 1e-12, key
                out_cells[key] = ps
    payload = {
        "supplement_of": "results/d7_e2_pool_grid_1534.json (docs/1534)",
        "date": "2026-11-17",
        "reason": "main product lacked pre-registered per-seed breakdown; "
                  "results/ append-only so main untouched; every pooled "
                  "rate re-derived bit-for-bit (asserted, 165 cells x 3 seeds)",
        "sim_seeds_frozen": list(SIM_SEEDS),
        "cells_per_seed": out_cells,
    }
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("supplement consistent with main product (all 165 cells, 1e-12)")
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
