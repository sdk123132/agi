"""Night audit (2026-11-12): recompute the axisA mainline deltas from seed_rows.

docs/861 (_v2, band 1850000), docs/865 (_b3, band 1856000), docs/869 (search_arm _b2,
band 1860000) store flat per-life seed_rows (death_A/B[/C] per row).  This script
recomputes mortality@50 per arm, the paired deltas, a bootstrap CI replicating the
device rng order (single default_rng(20261121), families in stored order, one
integers() draw per bootstrapped comparison), and dose rates; it then checks three
things: (1) stored JSON means, (2) the numbers the RESULT DOC printed (hardcoded
below from docs/861 §/865 §/869 §2), (3) the sign convention: the audit defines
delta = control - arm throughout (docs/860 P1 wording).

output: results/audit_delta_recompute_20261112.json (append-only, new file)
usage : python scripts/_audit_delta_recompute.py
"""
from __future__ import annotations

import json
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOT = 10000
RNG_SEED = 20261121
CUT = 50
K = 15
BLOCK = 8
MDE = 0.05

# doc-claimed numbers, hardcoded from the result documents (not from the JSONs)
DOC_EXPECT = {
    "docs861": {"deltas": {"sparse_short5": 0.100, "sparse_short6": 0.070, "sparse_8": 0.335}},
    "docs865": {"deltas": {"sparse_short5": 0.090, "sparse_short6": 0.070, "sparse_8": 0.285}},
    "docs869": {"mortality": {"sparse_short5": {"A": 0.115, "B": 0.010, "C": 0.160},
                              "sparse_short6": {"A": 0.075, "B": 0.015, "C": 0.085},
                              "sparse_8": {"A": 0.270, "B": 0.010, "C": 0.255}},
                "delta_C": {"sparse_short5": -0.045, "sparse_short6": -0.010, "sparse_8": 0.015},
                "delta_B": {"sparse_short5": 0.105, "sparse_short6": 0.060, "sparse_8": 0.260},
                "dose_C": {"sparse_short5": 0.381, "sparse_short6": 0.247, "sparse_8": 0.644},
                "dose_B": {"sparse_short5": 0.182, "sparse_short6": 0.133, "sparse_8": 0.313}},
}

FILES = [
    ("docs861", "results/axisA_death_race_20261121_v2.json", ("A", "B"), "overrides"),
    ("docs865", "results/axisA_death_race_20261121_b3.json", ("A", "B"), "overrides"),
    ("docs865_void_b2", "results/axisA_death_race_20261121_b2.json", ("A", "B"), "overrides"),
    ("docs861_invalid", "results/axisA_death_race_20261121.json", ("A", "B"), "overrides"),
    ("docs869", "results/axisA_search_arm_20261121_b2.json", ("A", "B", "C"), "ovr"),
    ("docs869_signvoid", "results/axisA_search_arm_20261121.json", ("A", "B", "C"), "ovr"),
]


def boot_ci(diffs: np.ndarray, rng: np.random.Generator) -> list[float]:
    n = len(diffs)
    idx = rng.integers(0, n, size=(BOOT, n))
    means = diffs[idx].mean(axis=1)
    return [round(float(np.percentile(means, 2.5)), 4),
            round(float(np.percentile(means, 97.5)), 4)]


def audit_file(tag: str, rel: str, arms: tuple, ovr_key: str) -> dict:
    doc = json.load(open(os.path.join(ROOT, rel), encoding="utf-8"))
    rows = doc["seed_rows"]
    fams = []
    for r in rows:
        if r["family"] not in fams:
            fams.append(r["family"])
    out = {"file": rel, "band_stored": doc.get("band"),
           "verdict_stored": doc.get("verdict"), "n_seed_rows": len(rows),
           "families": {}, "notes": []}
    seeds = sorted({r["seed"] for r in rows})
    if seeds and max(seeds) < 1000:
        out["notes"].append("seed_rows carry raw seeds 0..199 - BAND never entered the seed")
    if seeds and abs(seeds[0] - int(doc.get("band", 0))) > 1:
        out["notes"].append("seed_rows start at band+0 as registered")

    rng = np.random.default_rng(RNG_SEED)
    exp = DOC_EXPECT.get(tag, {})
    for fam in fams:
        frows = [r for r in rows if r["family"] == fam]
        n = len(frows)
        mort = {a: round(sum(1 for r in frows
                             if r[f"death_{a}"] is not None and r[f"death_{a}"] < CUT) / n, 4)
                for a in arms}
        fo = {"lives_per_arm": n, "mortality50_recomputed": mort,
              "mortality50_stored": doc.get("families", {}).get(fam, {}).get("mortality50"),
              "deltas": {}}
        if "mortality" in exp:
            fo["mortality_matches_doc"] = all(
                mort[a] == exp["mortality"][fam][a] for a in arms)
        for a in arms:
            if a == "A":
                continue
            diffs = np.array([float(int(r[f"death_A"] is not None and r[f"death_A"] < CUT))
                              - float(int(r[f"death_{a}"] is not None and r[f"death_{a}"] < CUT))
                              for r in frows])
            mean = round(float(diffs.mean()), 4)
            ci = boot_ci(diffs, rng)
            entry = {"mean": mean, "ci95": ci}
            stored = doc.get("families", {}).get(fam, {}).get("delta", {})
            if isinstance(stored, dict) and "mean" in stored:
                entry["stored_mean"] = stored.get("mean")
            elif isinstance(stored, dict) and f"{a}_minus_A" in stored:
                # search_arm stores the value under key f"{a}_minus_A" while the
                # number itself follows the control-minus-arm convention
                sub = stored[f"{a}_minus_A"]
                entry["stored_mean"] = sub.get("mean")
                entry["stored_key"] = f"{a}_minus_A"
            if exp.get("deltas", {}).get(fam) is not None and a == "B":
                entry["doc_mean"] = exp["deltas"][fam]
                entry["matches_doc"] = abs(exp["deltas"][fam] - mean) < 5e-4
            if f"delta_{a}" in exp:
                entry["doc_mean"] = exp[f"delta_{a}"][fam]
                entry["matches_doc"] = abs(exp[f"delta_{a}"][fam] - mean) < 5e-4
            if entry.get("stored_mean") is not None:
                entry["mean_matches_stored"] = abs(entry["stored_mean"] - mean) < 5e-4
            fo["deltas"][f"A-{a}"] = entry
        for a in ("B", "C"):
            if a in arms:
                over = sum(r[f"{ovr_key}_{a}"] for r in frows)
                fo[f"dose_rate_{a}"] = round(over / (n * K), 4)
                if f"dose_{a}" in exp:
                    fo[f"dose_{a}_matches_doc"] = abs(
                        exp[f"dose_{a}"][fam] - fo[f"dose_rate_{a}"]) < 5e-4
        out["families"][fam] = fo
    return out


def main() -> int:
    report = {"registry": "night-audit-20261112", "cutoff": CUT, "mde": MDE,
              "rng_seed": RNG_SEED, "sign_convention": "delta = control - arm",
              "files": {}}
    lines, mismatch = [], 0
    for tag, rel, arms, ovr in FILES:
        rep = audit_file(tag, rel, arms, ovr)
        report["files"][tag] = rep
        for fam, fo in rep["families"].items():
            for dk, dv in fo["deltas"].items():
                ok = True
                if "matches_doc" in dv and not dv["matches_doc"]:
                    ok = False
                if "mean_matches_stored" in dv and not dv["mean_matches_stored"]:
                    ok = False
                if not ok:
                    mismatch += 1
                lines.append("%-16s %-13s %-5s mean %+0.4f%s%s -> %s"
                             % (tag, fam, dk, dv["mean"],
                                (" doc %+0.4f" % dv["doc_mean"]) if "doc_mean" in dv else "",
                                (" stored %+0.4f" % dv["stored_mean"]) if "stored_mean" in dv else "",
                                "OK" if ok else "MISMATCH"))
            for note_flag in ("mortality_matches_doc", "dose_B_matches_doc", "dose_C_matches_doc"):
                if note_flag in fo and not fo[note_flag]:
                    mismatch += 1
                    lines.append("%-16s %-13s %-22s FALSE" % (tag, fam, note_flag))
        for note in rep["notes"]:
            lines.append("%-16s NOTE %s" % (tag, note))
    out_path = os.path.join(ROOT, "results", "audit_delta_recompute_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    report["mismatches"] = mismatch
    json.dump(report, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for ln in lines:
        print(ln)
    print("json", os.path.relpath(out_path, ROOT), "| mismatches", mismatch)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
