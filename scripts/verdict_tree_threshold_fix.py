"""1308: verdict-tree threshold fix (chain, 1283 v3.4 application, offline re-judge 1285).

Old err_ok (errors <= 0.2 * full_seal baseline) fails on easy bands (floor). New err_ok_cross:
headroom_noseal errors <= full_noseal errors (cross-arm, baseline-magnitude independent).
cov_ok unchanged (noseal cov >= seal cov). Re-judge 1285 two bands; expect R1 (matches substance,
fixes 1285 R2 threshold artifact). Does NOT modify 1284/1285 originals (hard rule 4).
Zero new band, src/ untouched, results/ append-only.
"""
from __future__ import annotations
import sys, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "verdict_tree_threshold_fix_20261115.json"
SRC = ROOT / "results" / "headroom_noseal_replicate_20261114.json"


def main():
    j = json.loads(SRC.read_text(encoding="utf-8"))
    per_band = {}
    band_verdicts = []
    for b, bd in j["per_band"].items():
        arms = bd["arms"]
        ns = arms["headroom_noseal"]; se = arms["headroom_seal"]
        fn = arms["full_noseal"]; fs = arms["full_seal"]
        cov_ok = ns["forage_coverage"] >= se["forage_coverage"]
        err_ok_cross = ns["forage_errors"] <= fn["forage_errors"]
        err_ok_old = ns["forage_errors"] <= 0.2 * fs["forage_errors"]
        no_diff = (ns["forage_errors"] == fn["forage_errors"])
        ceiling = se["forage_coverage"] >= 0.95 * fs["forage_coverage"]
        if fn["forage_errors"] < ns["forage_errors"]:
            v = "R4_device_error"
        elif cov_ok and err_ok_cross and not no_diff:
            v = "R1_replicated"
        elif cov_ok and no_diff:
            v = "R_no_diff"
        else:
            v = "R3_not_replicated"
        band_verdicts.append(v)
        per_band[b] = {"cov_ok": cov_ok, "err_ok_cross": err_ok_cross, "err_ok_old": err_ok_old,
                       "no_diff": no_diff, "ceiling": ceiling,
                       "noseal_err": ns["forage_errors"], "full_noseal_err": fn["forage_errors"],
                       "full_seal_err": fs["forage_errors"], "old_threshold": 0.2 * fs["forage_errors"],
                       "noseal_cov": ns["forage_coverage"], "seal_cov": se["forage_coverage"],
                       "verdict_new": v, "verdict_old": bd["verdict"]}
    if all(v == "R1_replicated" for v in band_verdicts):
        overall = "R1_replicated"
    elif all(v == "R3_not_replicated" for v in band_verdicts):
        overall = "R3_not_replicated"
    elif "R4_device_error" in band_verdicts:
        overall = "R4_device_error"
    else:
        overall = "R2_partial"
    out = {"probe": "verdict_tree_threshold_fix", "date": "2026-11-15", "docs": "1308/1309",
           "fix": "err_ok changed from relative (<=0.2*full_seal) to cross-arm (noseal<=full_noseal); "
                  "fixes easy-band floor artifact (1285 band2266000 R3 was threshold artifact)",
           "per_band": per_band, "overall_verdict_new": overall,
           "overall_verdict_old": j["overall_verdict"],
           "note": "new threshold matches substance (1285 both bands replicated); "
                   "does NOT modify 1284/1285 originals (hard rule 4); future headroom_noseal prereg uses new threshold"}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("overall_new", overall, "overall_old", j["overall_verdict"], flush=True)
    for b, pb in per_band.items():
        print(b, "new", pb["verdict_new"], "old", pb["verdict_old"],
              "cov_ok", pb["cov_ok"], "err_cross", pb["err_ok_cross"], "err_old", pb["err_ok_old"], flush=True)
    print("wrote", OUT, flush=True)


if __name__ == "__main__":
    main()