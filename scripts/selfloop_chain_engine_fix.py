"""docs/713: engine v1.1 - a chain must also point the same way as the total effect.

v1 asked whether the mediator moves with the knob and whether it predicts survival, but never
asked whether those two links multiply out to the sign of the actual gain.  All three
mediators fail that: the knob raises early coverage and lowers survival per unit, which
predicts a loss the experiment did not find.

reads:  results/selfloop_chain_engine_20261119.json
writes: results/selfloop_chain_engine_20261119_b.json
        configs/selfloop_proposals/chain_v1_20261119_withdrawal.json
"""
from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "results", "selfloop_chain_engine_20261119.json")
DST = os.path.join(ROOT, "results", "selfloop_chain_engine_20261119_b.json")
WD = os.path.join(ROOT, "configs", "selfloop_proposals",
                  "chain_v1_20261119_withdrawal.json")


def sgn(x):
    return 0 if abs(x) < 1e-12 else (1 if x > 0 else -1)


def main() -> int:
    if os.path.exists(DST):
        print("REFUSING to overwrite", DST)
        return 2
    d = json.load(open(SRC, encoding="utf-8"))
    w1 = d["worlds"]["W1"]
    total = sgn(w1["survival"]["cand"] - w1["survival"]["base"])
    ex = w1["excluded_before_anchor"]
    n = d["blocks"] * d["seeds"]
    excl_gap = abs(ex["cand"] - ex["base"]) / n

    rows = {}
    consistent = []
    for med, v in d["chains"].items():
        a = sgn(v["W1"]["A"]["delta"]["mean"])
        b = v["W1"]["B"]["fit"]["slope"] or 0.0
        b = sgn(b)
        path = a * b
        ok = bool(path != 0 and path == total)
        rows[med] = {"sign_parent_to_child": a, "sign_child_to_outcome": b,
                     "path_sign": path, "total_sign": total,
                     "direction_consistent": ok,
                     "v1_verdict": v["verdict"],
                     "verdict": ("chain_supported" if ok and
                                 v["verdict"] == "chain_supported"
                                 else "direction_inconsistent")}
        if rows[med]["verdict"] == "chain_supported":
            consistent.append(med)

    out = {"registry": "docs/713", "source": os.path.basename(SRC),
           "total_effect_W1": {"base": w1["survival"]["base"],
                               "cand": w1["survival"]["cand"],
                               "sign": total},
           "exclusion_before_anchor": ex, "exclusion_gap_pp": round(excl_gap, 4),
           "chains": rows, "supported_after_sign_check": consistent,
           "engine_verdict": ("chain_supported" if consistent
                              else "no_chain_survives_sign_and_specificity"),
           "note": "specificity rejects a mediator that moves in both worlds; the sign "
                   "check rejects one whose two links multiply to the wrong direction"}
    json.dump(out, open(DST, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    if not consistent and not os.path.exists(WD):
        os.makedirs(os.path.dirname(WD), exist_ok=True)
        json.dump({"withdrawal_of": "chain_v1_20261119.json",
                   "line": "rsi", "registry": "docs/713", "status": "withdrawn",
                   "policy_untouched": True,
                   "reason": "every chain is either non-discriminating across worlds or "
                             "direction-inconsistent: the parent-to-child and "
                             "child-to-outcome links multiply to the opposite of the "
                             "measured gain"},
                  open(WD, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for med, r in rows.items():
        print("%-6s A%+d  B%+d  path%+d  total%+d  -> %s"
              % (med, r["sign_parent_to_child"], r["sign_child_to_outcome"],
                 r["path_sign"], r["total_sign"], r["verdict"]))
    print("excluded before anchor:", ex, "gap %.1f pp" % (100 * excl_gap))
    print("supported:", consistent or "none", "->", out["engine_verdict"])
    print("json", DST)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
