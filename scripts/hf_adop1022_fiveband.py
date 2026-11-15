"""docs/1023 appendix S1: five-band descriptive aggregate for v0.15.

PURELY DESCRIPTIVE — per docs/1022 section 9 and docs/1019 section 3.4 this
introduces NO new threshold and NO post-hoc combined test. It reads the five
already-archived band artifacts, reports per-band sums/deltas, the median,
the range and sign consistency, and stops.

Writes results/hf_adop1022_fiveband.json.
Run: .venv/Scripts/python.exe scripts/hf_adop1022_fiveband.py
"""
import json, statistics
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BANDS = [
    ("registered_0", "harvest_first_confirm_off0.json", 80),
    ("off3700000", "harvest_first_confirm_off3700000.json", 80),
    ("off3800000", "harvest_first_confirm_off3800000.json", 80),
    ("off3900000", "hf1020_path_r2_off3900000.json", 240),
    ("off4100000", "hf_adop1022_verdict_r1.json", 240),
]


def main():
    rows = []
    for name, art, layout_n in BANDS:
        d = json.loads((ROOT / "results" / art).read_text(encoding="utf-8"))
        if "sums" in d:  # confirm/path artifacts
            s14, s15 = d["sums"]["v014"], d["sums"]["harvest_first"]
        else:  # verdict artifact
            s14, s15 = d["sum_v014"], d["sum_v015"]
        rows.append({"band": name, "artifact": f"results/{art}",
                     "p_resource_layout_n": layout_n,
                     "v014_sum": s14, "v015_sum": s15,
                     "delta": s15 - s14})
    deltas = [r["delta"] for r in rows]
    out = {
        "bands": rows,
        "delta_median": statistics.median(deltas),
        "delta_min": min(deltas), "delta_max": max(deltas),
        "delta_range": max(deltas) - min(deltas),
        "n_bands_delta_positive": sum(1 for x in deltas if x > 0),
        "n_bands": len(rows),
        "v015_sum_median": statistics.median(r["v015_sum"] for r in rows),
        "v015_sum_min": min(r["v015_sum"] for r in rows),
        "v015_sum_max": max(r["v015_sum"] for r in rows),
        "v015_sum_range": (max(r["v015_sum"] for r in rows)
                           - min(r["v015_sum"] for r in rows)),
        "v014_sum_median": statistics.median(r["v014_sum"] for r in rows),
        "v014_sum_min": min(r["v014_sum"] for r in rows),
        "v014_sum_max": max(r["v014_sum"] for r in rows),
        "v014_sum_range": (max(r["v014_sum"] for r in rows)
                           - min(r["v014_sum"] for r in rows)),
        "declarations": [
            "purely descriptive; no new threshold introduced",
            "no post-hoc combined test (docs/1019 s3.4 lesson)",
            "bands off3900000/off4100000 use p_resource_layout n=240; "
            "sum precision differs from the 80-seed bands",
            "fifth band delta is exact: 41/80 (Fraction)",
        ],
        "fifth_band_delta_fraction": "41/80",
    }
    dst = ROOT / "results/hf_adop1022_fiveband.json"
    dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
    for r in rows:
        print(f"{r['band']:>14s} v014 {r['v014_sum']:.4f} v015 {r['v015_sum']:.4f} "
              f"delta {r['delta']:+.4f} (layout_n={r['p_resource_layout_n']})")
    print(f"median {out['delta_median']:+.4f} range {out['delta_min']:+.4f}.."
          f"{out['delta_max']:+.4f} positive {out['n_bands_delta_positive']}/{out['n_bands']}")
    print("Saved ->", dst)


if __name__ == "__main__":
    main()
