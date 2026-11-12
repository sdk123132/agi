"""docs/911: recompute the docs/910 verdicts with the harm clause exactly as registered.

The runner tested harm as "the early-mortality rise has a CI above zero" and omitted the
registered magnitude condition (rise >= 0.05).  This reads the same seed rows, applies the
written rule, and writes a separate file; results/ is append-only so the original stays.

usage: python scripts/lowfuel_verdict_fix.py
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "results", "lowfuel_commit_20261112.json")
OUT = os.path.join(ROOT, "results", "lowfuel_commit_20261112_verdictfix.json")
MDE, CUT, BOOT = 0.05, 50, 10000


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    d = json.load(open(SRC, encoding="utf-8"))
    rows, fams = d["seed_rows"], d["families"]

    def col(fam, arm, key):
        return np.array([r[key] for r in rows if r["family"] == fam and r["arm"] == arm], float)

    def died(fam, arm):
        return np.array([int(r["death_step"] is not None and r["death_step"] < CUT)
                         for r in rows if r["family"] == fam and r["arm"] == arm], float)

    rng = np.random.default_rng(20261121)
    detail, verdicts = {}, {}
    for arm in ("B", "C"):
        hits, harms, sig_ok = [], [], False
        for fam in d["families"]:
            dd = died(fam, arm) - died(fam, "A")
            idx = rng.integers(0, len(dd), size=(BOOT, len(dd)))
            m = dd[idx].mean(axis=1)
            lo, hi = float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))
            rise = float(dd.mean())
            harm = bool(rise >= MDE and lo > 0)
            if harm:
                harms.append(fam)
            detail.setdefault(arm, {})[fam] = {
                "mortality50_A": round(float(died(fam, "A").mean()), 4),
                "mortality50": round(float(died(fam, arm).mean()), 4),
                "rise": round(rise, 4), "ci95": [round(lo, 4), round(hi, 4)],
                "harm_registered": harm}
            if fams[fam]["delta"][arm]["pass"]:
                hits.append(fam)
        d8 = fams["sparse_8"]["delta"][arm]
        shorts = [fams[f]["delta"][arm]["mean"] for f in ("sparse_short5", "sparse_short6")]
        sig_ok = bool(d8["pass"] and all(d8["mean"] > s for s in shorts))
        fired = any(fams[f]["dose"][arm] >= 0.05 for f in d["families"])
        if harms:
            v = "rule_burns_fuel"
        elif not fired:
            v = "rule_never_fires"
        elif sig_ok:
            v = "one_step_short_converted"
        elif hits:
            v = "family_split_" + "_".join(sorted(hits))
        else:
            v = "gap_not_cashed"
        verdicts[arm] = {"verdict": v, "hits": hits, "harms_registered": harms,
                         "signature": sig_ok, "fired": fired}

    out = {"registry": "docs/911", "fixes": "docs/910",
           "rule_as_written": "harm = mortality@50 rise >= 0.05 AND ci95 low > 0",
           "rule_as_run": "harm = ci95 low > 0 (magnitude condition omitted)",
           "band": d["band"], "seeds": d["seeds"], "mde": MDE,
           "harm_detail": detail, "arms_judged": verdicts,
           "source_json": os.path.basename(SRC)}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for arm in ("B", "C"):
        print("arm", arm, "->", verdicts[arm]["verdict"],
              "| harms", verdicts[arm]["harms_registered"], "| hits", verdicts[arm]["hits"])
        for fam, e in detail[arm].items():
            print("   %-14s mort50 %.3f -> %.3f rise %+.4f %s harm=%s"
                  % (fam, e["mortality50_A"], e["mortality50"], e["rise"], e["ci95"],
                     e["harm_registered"]))
    print("json", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
