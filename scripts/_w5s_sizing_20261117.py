"""W5S sizing precheck (docs/1570 feasibility trio).

Reads the two sigma=0.05 band artifacts, computes per-cell certs/life,
the lives needed for a 30,000-cert Rule-of-Three strict J1 gate, and
Poisson expectations for candidate true rates.  Also times 8 fresh
run_life_w5 calls at 8 workers for throughput calibration.
Zero side effects beyond stdout + a small results/ sizing json.
"""
from __future__ import annotations
import json, sys, time, math
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

SRC_1562 = ROOT / "results" / "d7_w5_sigma_axis_1562.json"
SRC_1568 = ROOT / "results" / "d7_w5r_band2_1568.json"
OUT = ROOT / "results" / "w5s_sizing_precheck_1570.json"

def load_grid(path, band=None):
    d = json.loads(path.read_text(encoding="utf-8"))
    if "per_band" in d:
        return d["per_band"][band]["grid"]
    return d["band"]["grid"]

g1562 = load_grid(SRC_1562, "2412000")
g1568 = load_grid(SRC_1568)

rows = []
for name in sorted(g1562):
    a, b = g1562[name], g1568.get(name, {})
    n1, n2 = a.get("n_cert", 0) or 0, b.get("n_cert", 0) or 0
    if n1 and n2:
        rows.append({"cell": name, "certs_per_life_1562": n1 / 80.0,
                     "certs_per_life_1568": n2 / 80.0,
                     "certs_per_life_mean": (n1 + n2) / 160.0})

def main():
    b030 = [r for r in rows if r["cell"].startswith("b0.30_")]
    b030_min = min(r["certs_per_life_mean"] for r in b030)
    b030_max = max(r["certs_per_life_mean"] for r in b030)

    lives_for_30k = math.ceil(30000.0 / b030_min)
    lives_for_44k = math.ceil(44000.0 / b030_min)

    # Poisson expectations at n=44000 certs
    pois = []
    for true_rate in (0.0, 5e-5, 1e-4, 2e-4, 3.66e-4, 1e-3):
        lam = true_rate * 44000.0
        p0 = math.exp(-lam)
        pois.append({"true_rate": true_rate, "expected_wrong": lam,
                     "p_zero_wrong": p0,
                     "p_le1_wrong": p0 * (1 + lam),
                     "p_le3_wrong": p0 * (1 + lam + lam**2/2 + lam**3/6)})

    # throughput calibration: 8 fresh lives at 8 workers
    from d7_w5_sigma_axis import run_life_w5
    from d7_w4_passive_half import STEPS, PASSIVE_HALF
    t0 = time.time()
    jobs = [(2412000, s, STEPS, PASSIVE_HALF, 0.05) for s in
            (2412100, 2412101, 2412102, 2412103, 2412104, 2412105,
             2412106, 2412107)]
    with ProcessPoolExecutor(max_workers=8) as ex:
        out_rows = list(ex.map(run_life_w5, jobs))
    dt = time.time() - t0
    throughput_8w = len(jobs) / dt

    payload = {
        "n_cells_scored_both_bands": len(rows),
        "b030_certs_per_life_min_mean": b030_min,
        "b030_certs_per_life_max_mean": b030_max,
        "lives_for_30000_certs": lives_for_30k,
        "lives_for_44000_certs": lives_for_44k,
        "poissons_at_44k": pois,
        "timing": {"lives": len(jobs), "workers": 8, "wall_s": dt,
                   "lives_per_min_at_8w": throughput_8w * 60.0},
        "proj_5400_lives_min_at_8w": 5400.0 / (throughput_8w * 60.0),
        "proj_5400_lives_min_at_12w": 5400.0 / (throughput_8w * 12.0 / 8.0 * 60.0),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(json.dumps(payload, indent=1))


if __name__ == "__main__":
    main()
