"""1344: joint fine+headroom no_seal optional enhancement evaluation (chain, new bands).

headroom_noseal adopted as base repair (1333); 1315 showed joint advantage band-dependent.
Quantify joint vs headroom increment on two new bands (2270100/2270200). Reuse
joint_noseal_replicate band_worker/gen_log. Enhancement condition evaluation NOT new variant search.
src/ untouched, results/ append-only.
"""
from __future__ import annotations
import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)
import argparse, json, sys, time
from multiprocessing import Pool
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))
import joint_noseal_replicate as JR

OUT = ROOT / "results" / "joint_noseal_enhance_20261115.json"
BANDS = (2_270_100, 2_270_200)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    if OUT.exists():
        print("REFUSING to overwrite", OUT); return 2
    t0 = time.time()
    with Pool(args.workers) as pool:
        results = pool.map(JR.band_worker, list(BANDS))
    per_band = {}
    for band, out in results:
        head = out["headroom_noseal"]; joint = out["fine_headroom_noseal"]; fine = out["fine_noseal"]
        he = head["forage_errors"]; je = joint["forage_errors"]
        increment = je - he  # negative = joint better
        joint_strict_better = je < he
        joint_equal = je == he
        joint_worse = je > he
        if joint_worse:
            v = "E4_joint_worse"
        elif joint_strict_better:
            v = "E1_joint_enhances"
        elif joint_equal:
            v = "E2_joint_neutral"
        else:
            v = "E2_joint_neutral"
        per_band[str(band)] = {"headroom_err": he, "joint_err": je, "fine_err": fine["forage_errors"],
                               "increment_joint_minus_head": increment,
                               "headroom_cov": head["forage_coverage"], "joint_cov": joint["forage_coverage"],
                               "headroom_width": head["width"], "joint_width": joint["width"],
                               "joint_strict_better": joint_strict_better, "verdict": v}
    vs = [p["verdict"] for p in per_band.values()]
    if all(v == "E4_joint_worse" for v in vs):
        overall = "E4_joint_worse"
    elif all(v == "E1_joint_enhances" for v in vs):
        overall = "E1_joint_enhances"
    elif all(v == "E2_joint_neutral" for v in vs):
        overall = "E2_joint_neutral"
    elif "E5_device_error" in vs:
        overall = "E5_device_error"
    else:
        overall = "E3_mixed"
    payload = {"probe": "joint_noseal_enhance", "date": "2026-11-15", "docs": "1344/1345",
               "bands": list(BANDS), "per_band": per_band, "overall_verdict": overall,
               "note": "enhancement condition evaluation NOT new variant search; headroom_noseal base adopted 1333; "
                       "1315 band-dependent (Stage6 joint 157<head 174, new bands joint=head); "
                       "increment=joint_err-head_err (negative=joint better); width cost disclosed; "
                       "60 seeds/family subset NOT adoption; joint fine optional enhancement owner tradeoff",
               "elapsed_s": round(time.time() - t0, 1)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("overall", overall, flush=True)
    for b, p in per_band.items():
        print(b, p["verdict"], "head_err", p["headroom_err"], "joint_err", p["joint_err"],
              "increment", p["increment_joint_minus_head"], "head_w", p["headroom_width"],
              "joint_w", p["joint_width"], flush=True)
    print("wrote", OUT, "elapsed", payload["elapsed_s"], flush=True)


if __name__ == "__main__":
    main()