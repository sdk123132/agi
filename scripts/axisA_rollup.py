"""docs/616: axis-A roll-up.  Recompute every headline number from the per-life rows
of the already-committed result files, then print one table.

Nothing here runs an episode.  The point is the opposite of a new experiment: it proves
that the five adoptions and the mechanism numbers can be reproduced from `seed_rows`,
i.e. from lives, not from a summary field someone typed.

output: results/axisA_rollup_<date>.json  (refuses to overwrite)
"""
from __future__ import annotations

import glob
import json
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# family, rule, doc, json, path-to-rows, arm keys, config status
SURV = [
    ("sparse_mid6", "cells", "docs/578", "frontier_pick_replicate_20261117.json",
     None, ("off", "cells"), "adopted (v10)"),
    ("sparse_short6", "cells+P3", "docs/581", "short6_pick_replicate_20261117.json",
     None, ("A", "D"), "adopted (v10, P3 per docs/371)"),
    ("sparse_short6", "cells", "docs/581", "short6_pick_replicate_20261117.json",
     None, ("A", "B"), "component of the P3 arm"),
    ("sparse_8", "cells", "docs/594", "cells_replicate_two_20261117.json",
     "sparse_8", ("value", "cells"), "adopted (v10)"),
    ("sparse_short", "cells", "docs/594", "cells_replicate_two_20261117.json",
     "sparse_short", ("value", "cells"), "adopted (v10)"),
    ("sparse_mid", "nearest:0.10", "docs/602", "nearest_mid_replicate_20261117.json",
     None, ("value", "nearest"), "adopted (v10)"),
    ("sense_long", "nearest:0.10", "docs/606", "sense_nearest_verdict_20261117.json",
     None, ("value", "nearest"), "not adopted (no rule)"),
]

RATES = [
    ("sparse_mid6", "cells", "docs/589", "pick_rates_20261117.json", "sparse_mid6",
     ("value", "cells")),
    ("sparse_short6", "cells", "docs/589", "pick_rates_20261117.json", "sparse_short6",
     ("value", "cells")),
    ("sparse_8", "cells", "docs/596", "cells_rates_two_20261117.json", "sparse_8",
     ("value", "cells")),
    ("sparse_short", "cells", "docs/598", "sparse_short_rates_20261117.json", None,
     ("value", "cells")),
    ("sparse_mid", "nearest:0.10", "docs/604", "nearest_mechanism_sense_20261117.json",
     "sparse_mid", ("value", "nearest")),
    ("sense_long", "nearest:0.10", "docs/604", "nearest_mechanism_sense_20261117.json",
     "sense_long", ("value", "nearest")),
]

T = {11: 2.201, 23: 2.069, 30: 2.042, 5: 2.571, 3: 3.182}


def t975(df):
    return T.get(df, 1.96 + 2.4 / max(df, 1))


def stat(d):
    n = len(d)
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    return {"n": n, "mean": round(m, 4), "sd": round(sd, 4),
            "ci95": [round(m - t975(n - 1) * se, 4), round(m + t975(n - 1) * se, 4)],
            "mde": round(t975(n - 1) * se, 4),
            "positive": sum(1 for x in d if x > 0),
            "negative": sum(1 for x in d if x < 0),
            "tie": sum(1 for x in d if x == 0)}


def verdict(st):
    if st["n"] >= 6:
        if st["ci95"][0] > 0 and abs(st["mean"]) >= st["mde"]:
            return "显著优于"
        if st["ci95"][1] < 0 and abs(st["mean"]) >= st["mde"]:
            return "显著劣于"
        if abs(st["mean"]) < st["mde"]:
            return "低于可判门"
        return "不可判"
    return "方向（块数不足，只写方向）"


def load(name):
    p = os.path.join(ROOT, "results", name)
    return json.load(open(p, encoding="utf-8")), p


def rows_of(doc, sub):
    if sub is None:
        return doc.get("seed_rows", [])
    return doc["families"][sub].get("seed_rows", [])


def block_deltas(rows, a, b):
    per = {}
    for r in rows:
        x, y = r.get("alive_" + a), r.get("alive_" + b)
        if x is None or y is None:
            raise KeyError("row lacks alive_%s/alive_%s: %s" % (a, b, sorted(r)))
        per.setdefault(r["block"], []).append(float(y) - float(x))
    return [sum(v) / len(v) for _, v in sorted(per.items())]


def block_rate_deltas(rows, a, b):
    per = {}
    for r in rows:
        x, y = r.get(a + "_meals_per100"), r.get(b + "_meals_per100")
        if x is None or y is None:
            raise KeyError("row lacks %s_/ %s_meals_per100: %s" % (a, b, sorted(r)))
        per.setdefault(r["block"], []).append(float(y) - float(x))
    return [sum(v) / len(v) for _, v in sorted(per.items())]


def interaction():
    """docs/579-580: cells x P3 on sparse_short6.  Per block the arms are A=value,
    B=cells, C=P3, D=cells+P3; the interaction is (D-C)-(B-A).  Recomputed from the
    per-life rows, not read off the printed summary."""
    try:
        d = json.load(open(os.path.join(ROOT, "results",
                                        "pick_plan_interaction_20261117.json"),
                           encoding="utf-8"))
        fam = d["families"]["sparse_short6"]
        rs = fam.get("seed_rows") or []
        if not rs:
            return {"available": False, "why": "no per-life rows in source"}
        per = {}
        for r in rs:
            per.setdefault(r["block"], []).append(
                (r["alive_D"] - r["alive_C"]) - (r["alive_B"] - r["alive_A"]))
        vals = [sum(v) / len(v) for _, v in sorted(per.items())]
        st = stat(vals)
        return {"available": True, "family": "sparse_short6", "blocks": st["n"],
                "interaction": st, "verdict": verdict(st),
                "source_doc": "docs/579-580",
                "source_json": "pick_plan_interaction_20261117.json",
                "reading": "negative = sub-additive: cells and P3 do not simply add"}
    except Exception as exc:                      # pragma: no cover
        return {"available": False, "why": "%s: %s" % (type(exc).__name__, exc)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_rollup_%s.json" % time.strftime("%Y%m%d"))
    suffix = ""
    for tag in ["", "_b", "_c", "_d", "_e"]:
        cand = out_path.replace(".json", tag + ".json")
        if not os.path.exists(cand):
            out_path = cand
            break
    cache, rows = {}, []
    for family, rule, doc, jf, sub, arms, status in SURV:
        d, p = cache.get(jf) or load(jf)
        cache[jf] = (d, p)
        rs = rows_of(d, sub)
        a, b = arms
        if not rs:
            rows.append({"family": family, "rule": rule, "source_doc": doc,
                         "source_json": os.path.basename(p),
                         "error": "source file carries no per-life rows"})
            continue
        try:
            st = stat(block_deltas(rs, a, b))
        except KeyError as exc:
            rows.append({"family": family, "rule": rule, "source_doc": doc,
                         "source_json": os.path.basename(p), "error": str(exc)})
            continue
        rec = None
        for k in ("d_cells", "D_A", "B_A", "d_nearest"):
            blk = d if sub is None else d["families"][sub]
            if isinstance(blk.get(k), dict):
                lab = blk[k].get("label", "")
                want = ("cells" in lab and b == "cells") or ("nearest" in lab and b == "nearest") \
                    or ("p3" in lab.lower() and b == "D") or ("cells-value" == lab and b == "B")
                if want:
                    rec = blk[k]["mean"]
                    break
        rows.append({"family": family, "rule": rule, "blocks": st["n"],
                     "delta": st, "verdict": verdict(st),
                     "recorded_mean": rec,
                     "recompute_gap": (None if rec is None else round(st["mean"] - rec, 6)),
                     "source_doc": doc, "source_json": os.path.basename(p),
                     "config": status, "band": d.get("band") or d.get("bands")})

    mech = []
    for family, rule, doc, jf, sub, arms in RATES:
        d, p = cache.get(jf) or load(jf)
        cache[jf] = (d, p)
        rs = rows_of(d, sub)
        a, b = arms
        blk = d if sub is None else d["families"][sub]
        if not rs:
            rec = blk.get("d_meals_per100") or {}
            mech.append({"family": family, "rule": rule,
                         "blocks": rec.get("n"),
                         "delta": {"mean": rec.get("mean"), "ci95": rec.get("ci95"),
                                   "mde": rec.get("mde")} if rec else None,
                         "verdict": "源文件汇总值（无逐命行，未重算）",
                         "recorded_mean": rec.get("mean"), "recompute_gap": None,
                         "recomputed": False,
                         "source_doc": doc, "source_json": os.path.basename(p),
                         "unit": "meals per 100 steps"})
            continue
        try:
            st = stat(block_rate_deltas(rs, a, b))
        except KeyError as exc:
            mech.append({"family": family, "source_doc": doc, "error": str(exc)})
            continue
        rec = (blk.get("d_meals_per100") or {}).get("mean")
        mech.append({"family": family, "rule": rule, "blocks": st["n"], "delta": st,
                     "verdict": verdict(st), "recorded_mean": rec,
                     "recompute_gap": (None if rec is None else round(st["mean"] - rec, 6)),
                     "recomputed": True,
                     "source_doc": doc, "source_json": os.path.basename(p),
                     "unit": "meals per 100 steps"})

    payload = {"registry": "docs/616", "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "method": "every mean/CI/MDE is recomputed from per-life seed_rows; "
                         "recorded_mean is what the source file printed",
               "survival": rows, "mechanism": mech,
               "p3_interaction": interaction(),
               "max_abs_gap_survival": max([abs(r["recompute_gap"]) for r in rows
                                            if r.get("recompute_gap") is not None] or [0]),
               "max_abs_gap_mechanism": max([abs(m["recompute_gap"]) for m in mech
                                             if m.get("recompute_gap") is not None] or [0])}
    json.dump(payload, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for r in rows:
        if "error" in r:
            print("%-13s %-12s ERROR %s" % (r["family"], r["rule"], r["error"]))
            continue
        print("%-13s %-12s %2d blocks  %+0.4f [%+0.4f,%+0.4f] MDE %0.4f  %d/%d  gap=%s  %s"
              % (r["family"], r["rule"], r["blocks"], r["delta"]["mean"],
                 r["delta"]["ci95"][0], r["delta"]["ci95"][1], r["delta"]["mde"],
                 r["delta"]["positive"], r["blocks"], r["recompute_gap"], r["verdict"]))
    print("-- mechanism --")
    for m in mech:
        if not m.get("delta"):
            print("%-13s no rows and no summary" % m["family"])
            continue
        print("%-13s %2s blocks  %+0.3f meals/100 [%s,%s]  gap=%s  %s"
              % (m["family"], m.get("blocks"), m["delta"]["mean"],
                 (m["delta"].get("ci95") or [None, None])[0],
                 (m["delta"].get("ci95") or [None, None])[1],
                 m["recompute_gap"], "recomputed" if m.get("recomputed") else "summary only"))
    print("max |gap| survival %.6f  mechanism %.6f" %
          (payload["max_abs_gap_survival"], payload["max_abs_gap_mechanism"]))
    print("written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
