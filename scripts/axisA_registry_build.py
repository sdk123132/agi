"""docs/740: give every delta a comparison identity, then rebuild the family table.

docs/735 refused to pool the stored deltas because they answer different questions.  This
script builds the missing identity: each delta is tagged with the arm, the control, the anchor
and a question id, and only deltas sharing a question id are pooled.  Numbers are read from
the source files rather than transcribed.

output: results/comparison_registry_20261120.json
        results/axisA_family_table_v2_20261120.json
"""
from __future__ import annotations

import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src"))

from viability_agi.causal.gates import random_effects  # noqa: E402

R = os.path.join(ROOT, "results")
REG = os.path.join(R, "comparison_registry_20261120.json")
TAB = os.path.join(R, "axisA_family_table_v2_20261120.json")
Z = 2.069

AGGR = "nearest:0.20+h1.5"
MILD = "nearest:0.10+h1.0"
FAR30 = "farthest:0.30+h1.5"


def jload(name):
    with open(os.path.join(R, name), encoding="utf-8") as f:
        return json.load(f)


def se_from_ci(ci):
    return (ci[1] - ci[0]) / (2 * Z)


def entry(fam, band, blocks, mean, ci, question, arm, control, source, se_kind="paired_ci"):
    return {"family": fam, "band": band, "blocks": blocks, "mean": round(mean, 6),
            "ci95": [round(ci[0], 6), round(ci[1], 6)], "question_id": question,
            "arm": arm, "control": control, "source": source, "se_kind": se_kind}


def main() -> int:
    for p in (REG, TAB):
        if os.path.exists(p):
            print("REFUSING to overwrite", p)
            return 2
    entries = []

    # Q1: the adopted rule against cells on sparse_8, six historical bands
    six = jload("axisA_six_bands_20261119_b.json")
    for b in six["bands"]:
        if not b.get("ci95") or b["ci95"][0] is None:
            entries.append({"family": "sparse_8", "band": b["band"],
                            "blocks": b["blocks"], "mean": b["mean"], "ci95": None,
                            "question_id": "Q1_adopted_rule_s8", "arm": AGGR,
                            "control": "cells", "source": "axisA_six_bands_20261119_b.json",
                            "se_kind": "missing_interval_excluded"})
            continue
        entries.append(entry("sparse_8", b["band"], b["blocks"], b["mean"], b["ci95"],
                             "Q1_adopted_rule_s8", AGGR, "cells",
                             "axisA_six_bands_20261119_b.json"))

    # Q1 continued: the two replication runs, per band from stored survival
    for fname, q in (("causal_chain_framework_v6_20261119_b.json", "Q1_adopted_rule_s8"),
                     ("causal_chain_framework_v7_20261120.json", "Q1_adopted_rule_s8")):
        d = jload(fname)
        pb = d["per_band_survival"]["effect"]
        for band, arms in pb.items():
            p0, p1 = arms["base"], arms["cand"]
            n = 24 * 8
            se = math.sqrt(p1 * (1 - p1) / n + p0 * (1 - p0) / n)
            entries.append({"family": "sparse_8", "band": int(band), "blocks": 24,
                            "mean": round(p1 - p0, 6),
                            "ci95": [round(p1 - p0 - Z * se, 6),
                                     round(p1 - p0 + Z * se, 6)],
                            "question_id": q, "arm": AGGR, "control": "cells",
                            "source": fname, "se_kind": "binomial"})

    # Q2: the same rule on five neighbouring families, one band each
    for fam, v in jload("axisA_neighbors_20261119.json")["families"].items():
        entries.append(entry(fam, 1580000, 24, v["delta"]["mean"], v["delta"]["ci95"],
                             "Q2_neighbours", AGGR, "cells",
                             "axisA_neighbors_20261119.json"))

    # Q3: the same rule on the 4x-spacing tier
    for fam, v in jload("axisA_two_coordinate_20261119.json")["families"].items():
        entries.append(entry(fam, v["band"], 48, v["delta"]["mean"], v["delta"]["ci95"],
                             "Q3_tier_4x", AGGR, "cells",
                             "axisA_two_coordinate_20261119.json"))

    # Q4: the mild pose on three families
    mild = jload("axisA_mild_pose_20261119.json")
    for fam, v in mild["families"].items():
        entries.append(entry(fam, v["band"], 48, v["delta"]["mean"], v["delta"]["ci95"],
                             "Q4_mild_pose", MILD, "cells",
                             "axisA_mild_pose_20261119.json"))

    # Q5: the far end of a wide band, two families
    pos = jload("axisA_pose_by_world_20261119.json")
    for fam, v in pos["worlds"].items():
        entries.append(entry(fam, v["band"], 48, v["delta"]["mean"], v["delta"]["ci95"],
                             "Q5_far_band", FAR30, "cells",
                             "axisA_pose_by_world_20261119.json"))

    usable = [e for e in entries if e["ci95"]]
    groups: dict[str, list[dict]] = {}
    for e in usable:
        groups.setdefault(e["question_id"], []).append(e)

    table = {}
    for q, es in groups.items():
        # per family inside the question
        by_fam: dict[str, list[dict]] = {}
        for e in es:
            by_fam.setdefault(e["family"], []).append(e)
        table[q] = {}
        for fam, rows in by_fam.items():
            ds = [r["mean"] for r in rows]
            ses = [se_from_ci(r["ci95"]) for r in rows]
            if len(rows) >= 2:
                ro = random_effects(ds, ses)
                table[q][fam] = {"k": len(rows), "pooled": ro["pooled"],
                                 "ci95": ro["ci95"], "tau": ro["tau"],
                                 "status": "pooled",
                                 "se_kinds": sorted({r["se_kind"] for r in rows})}
            else:
                table[q][fam] = {"k": 1, "pooled": rows[0]["mean"],
                                 "ci95": rows[0]["ci95"], "tau": None,
                                 "status": "single_band",
                                 "se_kinds": [rows[0]["se_kind"]]}

    reg = {"registry": "docs/740", "entries": len(entries), "usable": len(usable),
           "questions": {q: sorted({e["family"] for e in es}) for q, es in groups.items()},
           "excluded_missing_interval": [e["band"] for e in entries if not e["ci95"]],
           "entries_detail": entries}
    json.dump(reg, open(REG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"registry": "docs/740", "table": table,
               "rule": "only deltas sharing a question_id are pooled; a family with one "
                       "delta in a question is single_band"},
              open(TAB, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("registry entries:", len(entries), "usable:", len(usable))
    for q, fams in reg["questions"].items():
        print("  %-22s families: %s" % (q, ",".join(fams)))
    for q, fams in table.items():
        for fam, v in fams.items():
            if v["status"] == "pooled":
                print("%-22s %-14s k=%2d %+.4f [%+.4f,%+.4f] tau %.4f %s"
                      % (q, fam, v["k"], v["pooled"], v["ci95"][0], v["ci95"][1],
                         v["tau"], ",".join(v["se_kinds"])))
            else:
                print("%-22s %-14s SINGLE   %+.4f [%+.4f,%+.4f]"
                      % (q, fam, v["pooled"], v["ci95"][0], v["ci95"][1]))
    print("excluded (no interval):", reg["excluded_missing_interval"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
