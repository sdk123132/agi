"""docs/621: apply the pre-registered three-band rule to sense_long.

Loads the three result files (docs/620 band plus the two new bands), recomputes every
per-band and pooled difference from the per-life rows, and writes the verdict.  The
adoption rule is the one frozen in docs/621 section 3 - it is not re-derived here.

output: results/axisA_sense_multi_20261118.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ["axisA_sense_farthest_safe_20261118.json",
         "axisA_sense_b2_20261118.json",
         "axisA_sense_b3_20261118.json"]
ARMS = ["cells", "nearest", "farthest", "safe"]
ORDER = ["safe", "farthest"]          # docs/621 section 3
T = {23: 2.069, 71: 1.994}


def stat(d):
    n = len(d)
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    t = T.get(n - 1, 1.96 + 2.4 / max(n - 1, 1))
    return {"n": n, "mean": round(m, 4), "sd": round(sd, 4),
            "ci95": [round(m - t * se, 4), round(m + t * se, 4)],
            "mde": round(t * se, 4),
            "positive": sum(1 for x in d if x > 0),
            "negative": sum(1 for x in d if x < 0),
            "tie": sum(1 for x in d if x == 0)}


def per_block(rows, arm):
    per = {}
    for r in rows:
        per.setdefault(r["block"], []).append(float(r["alive_" + arm])
                                               - float(r["alive_value"]))
    return {b: sum(v) / len(v) for b, v in per.items()}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_sense_multi_20261118.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    bands, pooled = [], {a: [] for a in ARMS}
    for f in FILES:
        d = json.load(open(os.path.join(ROOT, "results", f), encoding="utf-8"))
        rows = d["seed_rows"]
        entry = {"file": f, "band": d["band"], "blocks": d["blocks"],
                 "survival": d["survival"], "device": d["device"], "arms": {}}
        for a in ARMS:
            vals = per_block(rows, a)
            st = stat([vals[b] for b in sorted(vals)])
            ok = bool(st["ci95"][0] > 0 and st["mean"] >= st["mde"]
                      and d["device"][a] >= 0.10)
            entry["arms"][a] = {"effect": st, "device": d["device"][a], "pass": ok,
                                "verdict": ("显著优于" if ok else
                                            ("显著劣于" if (st["ci95"][1] < 0
                                                         and abs(st["mean"]) >= st["mde"])
                                             else "低于可判门"))}
            pooled[a].extend(vals[b] for b in sorted(vals))
        bands.append(entry)

    cands = []
    for a in ORDER:
        passes = sum(1 for b in bands if b["arms"][a]["pass"])
        st = stat(pooled[a])
        pooled_ok = bool(st["ci95"][0] > 0 and st["mean"] >= st["mde"])
        cands.append({"arm": a, "bands_passed": passes, "bands": len(bands),
                      "pooled": st, "pooled_ok": pooled_ok,
                      "adopt": bool(passes >= 2 and pooled_ok)})
    winner = next((c for c in cands if c["adopt"]), None)
    out = {"registry": "docs/621", "families": "sense_long",
           "bands": bands, "candidates": cands,
           "decision": ("adopt" if winner else "seal"),
           "adopted_arm": winner["arm"] if winner else None,
           "rule": "candidate needs >=2/3 bands passing AND pooled 72-block CI lower > 0 "
                   "and mean >= pooled MDE (docs/621 section 3)"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for b in bands:
        print("band %d value=%.4f " % (b["band"], b["survival"]["value"])
              + " ".join("%s:%+.3f%s" % (a, b["arms"][a]["effect"]["mean"],
                                         "*" if b["arms"][a]["pass"] else "")
                         for a in ARMS))
    for c in cands:
        print("%-9s bands %d/%d pooled %+.4f [%+.4f,%+.4f] mde=%.4f -> %s"
              % (c["arm"], c["bands_passed"], c["bands"], c["pooled"]["mean"],
                 c["pooled"]["ci95"][0], c["pooled"]["ci95"][1], c["pooled"]["mde"],
                 "ADOPT" if c["adopt"] else "no"))
    print("decision:", out["decision"], out["adopted_arm"])
    print("written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
