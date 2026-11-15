"""1326: anchor-age ttl3 coverage independent-band replication (chain, new bands 2269000/2269100).

Replicate 1217 ge3_frac 0.9402 (ttl3 reaches majority of violations) on two new bands (hard rule 3).
Import stage2_anchor_age_patch, monkeypatch BAND (pseed uses module BAND). Run D6/D6r arms,
compute ge3_frac. A1 behavior gate skipped (new bands have no archive; 1217 already verified A1).
src/ untouched, results/ append-only.
"""
from __future__ import annotations
import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)
import argparse, json, sys, time
from multiprocessing import Pool
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))
import stage2_anchor_age_patch as AP

OUT = ROOT / "results" / "anchor_age_replicate_20261115.json"
BANDS = (2_269_000, 2_269_100)


def band_worker(band):
    AP.BAND = band  # monkeypatch: pseed uses module-level BAND
    tasks = []
    for fam in AP.FAMS:
        for s in range(AP.N):
            tasks += [("D6", fam, s, "S"), ("D6r", fam, s, "S"),
                      ("D6", fam, s, "T"), ("D6r", fam, s, "T")]
    rows = [AP.worker(t) for t in tasks]
    viols = []
    for r in rows:
        if r["arm"] in ("D6", "D6r"):
            for v in r.get("violations_sample", []):
                viols.append(v)
    n_viol = len(viols)
    with_age = [v for v in viols if v.get("anchor_age_min") is not None]
    ages = [v["anchor_age_min"] for v in with_age]
    a2_frac = len(with_age) / n_viol if n_viol else 0.0
    ge3 = sum(1 for a in ages if a >= 3) / len(ages) if ages else 0.0
    short = sum(1 for a in ages if a < 3) / len(ages) if ages else 0.0
    a3 = any(a > 0 for a in ages)
    if n_viol == 0 or a2_frac < 0.50:
        v = "V4_floor"
    elif ge3 >= 0.80:
        v = "V1_replicated"
    elif short >= 0.50:
        v = "V3_not_replicated"
    else:
        v = "V3_not_replicated"
    return band, {"n_violations": n_viol, "n_with_age": len(with_age),
                  "a2_frac": round(a2_frac, 4), "ge3_frac": round(ge3, 4),
                  "short_lt3_frac": round(short, 4), "a3_nonzero": a3, "verdict": v}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    if OUT.exists():
        print("REFUSING to overwrite", OUT); return 2
    t0 = time.time()
    with Pool(args.workers) as pool:
        results = pool.map(band_worker, list(BANDS))
    per_band = {str(b): r for b, r in results}
    vs = [r["verdict"] for r in per_band.values()]
    if all(v == "V4_floor" for v in vs):
        overall = "V4_floor"
    elif all(v == "V1_replicated" for v in vs):
        overall = "V1_replicated"
    elif "V1_replicated" in vs:
        overall = "V2_partial"
    else:
        overall = "V3_not_replicated"
    payload = {"probe": "anchor_age_replicate", "date": "2026-11-15", "docs": "1326/1327",
               "bands": list(BANDS), "per_band": per_band, "overall_verdict": overall,
               "a1_note": "A1 behavior gate skipped: new bands have no stage2_v06 archive; "
                          "1217 already verified A1 mism0 (patch correctness); this round focuses ge3_frac replication",
               "elapsed_s": round(time.time() - t0, 1)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("overall", overall, flush=True)
    for b, r in per_band.items():
        print(b, r["verdict"], "n_viol", r["n_violations"], "ge3", r["ge3_frac"],
              "short", r["short_lt3_frac"], "a2", r["a2_frac"], flush=True)
    print("wrote", OUT, "elapsed", payload["elapsed_s"], flush=True)


if __name__ == "__main__":
    main()