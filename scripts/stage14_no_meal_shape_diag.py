"""docs/1126 Stage14: offline shape diagnosis of the "no meal" claims induced in
Stage13 / Stage13b (docs/1123, docs/1125).

Zero new band, zero new lives: reads ONLY the two existing result JSONs.

Motivation (a possible artifact in our own positive result): a sample probe life
had steps=26, n_probe_empty=26/26 and forage_ranges=[[-1.0,-1.0]] with a single
forage claim.  Such a life may never have eaten at all, in which case its lone
negative claim is just the learner's "first sighting of this action -> single-case
extrapolation" root claim, NOT a negative edge carved out of a region that also
holds positive evidence.  If ALL no-meal lives are of that kind, the Stage13/13b
metric ("no-meal claims 0 -> 80") overstates what was demonstrated.

Stratification per probe life:
  has_positive : any recorded forage interval with energy_hi > 0
  all_negative : forage claims exist and every recorded interval has energy_hi <= 0
  mixed        : both positive and negative intervals recorded
Recorded ranges are capped at 8 per life by the producing script; truncation is
reported explicitly and lives with n_forage_claims > 8 are flagged.

Verdict branches (fixed before reading the aggregates):
  no_meal_artifact_no_positive_life   -> every no-meal life lacks positive evidence
  no_meal_genuine_with_positive_life  -> at least one no-meal life also holds positive
  no_negative_claims_found            -> nothing to diagnose
Refuses overwrite.  src/ and the device are untouched.
"""
from __future__ import annotations

import io
import json
import sys
import time
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]

OUT = ROOT / "results" / "stage14_no_meal_shape_20261113.json"
SRC = {
    "band_2210100": ROOT / "results" / "stage13_selection_bias_2210100_20261113.json",
    "band_2212100": ROOT / "results" / "stage13b_selection_bias_2212100_20261113.json",
}
TOL = 1e-9
RANGE_CAP = 8
STEP_BINS = [(0, 50), (50, 100), (100, 200), (200, 301)]


def classify(probe):
    ranges = probe.get("forage_ranges", [])
    n_claims = probe.get("n_forage_claims", 0)
    pos = [r for r in ranges if r[1] > TOL]
    neg = [r for r in ranges if r[1] <= TOL]
    if n_claims == 0:
        kind = "no_forage_claim"
    elif pos and neg:
        kind = "mixed"
    elif pos:
        kind = "all_positive"
    elif neg:
        kind = "all_negative"
    else:
        kind = "ranges_missing"
    return kind, len(pos), len(neg), n_claims > RANGE_CAP


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    for p in SRC.values():
        assert p.exists(), f"missing source product: {p}"
    t0 = time.time()

    bands = {}
    tot = {"no_meal_lives": 0, "no_meal_with_positive": 0,
           "no_meal_all_negative": 0, "no_meal_mixed": 0,
           "no_meal_ranges_missing": 0, "truncated_lives": 0,
           "probe_lives": 0, "observe_no_meal_lives": 0}
    detail = []

    for tag, path in SRC.items():
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data["rows"]
        b = {"n_rows": len(rows), "no_meal_lives": 0,
             "no_meal_with_positive": 0, "no_meal_all_negative": 0,
             "no_meal_mixed": 0, "no_meal_ranges_missing": 0,
             "truncated_lives": 0, "observe_no_meal_lives": 0,
             "by_step_bin": {}, "by_family": {},
             "empty_share_of_no_meal_lives": [], "steps_of_no_meal_lives": []}
        for lo, hi in STEP_BINS:
            b["by_step_bin"][f"{lo}-{hi}"] = {"lives": 0, "no_meal": 0,
                                              "no_meal_with_positive": 0}
        for r in rows:
            fam = r["family"]
            pr = r["probe"]
            ob = r["observe"]
            b.setdefault("by_family", {}).setdefault(
                fam, {"lives": 0, "no_meal": 0, "no_meal_with_positive": 0})
            bf = b["by_family"][fam]
            bf["lives"] += 1
            tot["probe_lives"] += 1
            if ob.get("n_no_meal", 0) > 0:
                b["observe_no_meal_lives"] += 1
                tot["observe_no_meal_lives"] += 1
            kind, npos, nneg, trunc = classify(pr)
            if trunc:
                b["truncated_lives"] += 1
                tot["truncated_lives"] += 1
            steps = pr["steps"]
            bin_key = next((f"{lo}-{hi}" for lo, hi in STEP_BINS
                            if lo <= steps < hi), None)
            if bin_key:
                b["by_step_bin"][bin_key]["lives"] += 1
            if pr.get("n_no_meal", 0) > 0:
                b["no_meal_lives"] += 1
                tot["no_meal_lives"] += 1
                bf["no_meal"] += 1
                if bin_key:
                    b["by_step_bin"][bin_key]["no_meal"] += 1
                has_pos = kind in ("mixed", "all_positive")
                if kind == "mixed":
                    b["no_meal_mixed"] += 1
                    tot["no_meal_mixed"] += 1
                elif kind == "all_negative":
                    b["no_meal_all_negative"] += 1
                    tot["no_meal_all_negative"] += 1
                elif kind == "ranges_missing":
                    b["no_meal_ranges_missing"] += 1
                    tot["no_meal_ranges_missing"] += 1
                if has_pos:
                    b["no_meal_with_positive"] += 1
                    tot["no_meal_with_positive"] += 1
                    bf["no_meal_with_positive"] += 1
                    if bin_key:
                        b["by_step_bin"][bin_key]["no_meal_with_positive"] += 1
                share = (pr["n_probe_empty"] / pr["n_probe"]) if pr["n_probe"] else None
                b["empty_share_of_no_meal_lives"].append(share)
                b["steps_of_no_meal_lives"].append(steps)
                detail.append({"band": tag, "family": fam, "seed": r["seed"],
                               "steps": steps, "kind": kind,
                               "n_forage_claims": pr["n_forage_claims"],
                               "n_no_meal": pr["n_no_meal"],
                               "ranges": pr["forage_ranges"],
                               "empty_share": share, "truncated": trunc})
        es = [x for x in b["empty_share_of_no_meal_lives"] if x is not None]
        st = b["steps_of_no_meal_lives"]
        b["empty_share_mean"] = (sum(es) / len(es)) if es else None
        b["empty_share_all_one"] = sum(1 for x in es if x >= 1.0 - TOL)
        b["steps_mean"] = (sum(st) / len(st)) if st else None
        b["steps_min"] = min(st) if st else None
        b["steps_max"] = max(st) if st else None
        bands[tag] = b

    if tot["no_meal_lives"] == 0:
        verdict = "no_negative_claims_found"
    elif tot["no_meal_with_positive"] == 0:
        verdict = "no_meal_artifact_no_positive_life"
    else:
        verdict = "no_meal_genuine_with_positive_life"

    payload = {"probe": "stage14_no_meal_shape", "doc": "docs/1126",
               "offline": True, "new_band_consumed": False, "new_lives_run": 0,
               "src_modified": False,
               "sources": {k: str(v.relative_to(ROOT)) for k, v in SRC.items()},
               "verdict": verdict,
               "limits": ["forage_ranges capped at 8 per life by producing script",
                          "when-conditions not recorded in source products",
                          "single-case root claim vs carved negative edge cannot be "
                          "separated by claim id alone"],
               "totals": tot, "bands": bands, "no_meal_life_detail": detail,
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("totals:", tot)
    for tag, b in bands.items():
        print(f"\n{tag}: no_meal_lives={b['no_meal_lives']} "
              f"with_positive={b['no_meal_with_positive']} "
              f"all_negative={b['no_meal_all_negative']} mixed={b['no_meal_mixed']} "
              f"ranges_missing={b['no_meal_ranges_missing']}")
        print(f"  steps mean={b['steps_mean']} min={b['steps_min']} max={b['steps_max']}; "
              f"empty_share mean={b['empty_share_mean']} all_one={b['empty_share_all_one']}")
        print("  by_step_bin:", b["by_step_bin"])
        print("  by_family:", b["by_family"])
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())