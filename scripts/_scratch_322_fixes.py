"""docs/322: close audit I2/I3/I4 with computed numbers, not arithmetic in prose.

I3: the non-inferiority interval must be ONE-SIDED t(0.95, 7) = 1.894579, not the
two-sided 2.364624 that docs/320/321 mislabelled as "one-sided".
I2: with MDNI = t_one * sd / sqrt(8), the mean needed for a lower bound >= -2 is
MDNI - 2 - which is a positive advantage, i.e. the gate is a disguised superiority gate.
I4: compare the two 1,200-row ledgers per seed and per arm, not just 16 aggregates.

output: results/audit_322_fixes_20261108.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
T_TWO = 2.364624      # t(0.975, 7)
T_ONE = 1.894579      # t(0.95, 7)


def load(name):
    return json.loads((R / name).read_text(encoding="utf-8"))


def main() -> int:
    out_path = R / "audit_322_fixes_20261108.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2

    sparse = load("segment_stats_20261108.json")
    sense = load("seg_stats_senselong_20261108.json")

    res = {}
    for fam, d in (("sparse_short6", sparse), ("sense_long", sense)):
        sd = d["summary"]["E1_sd_pp"]
        mdni_two = T_TWO * sd / math.sqrt(8)
        mdni_one = T_ONE * sd / math.sqrt(8)
        res[fam] = {
            "E1_sd_pp": sd,
            "MDNI_two_sided_t_2.3646": mdni_two,
            "MDNI_one_sided_t_1.8946": mdni_one,
            "mean_needed_for_lower_ge_minus2_one_sided": mdni_one - 2.0,
            "clusters_for_2pp_one_sided": math.ceil((T_ONE * sd / 2.0) ** 2),
            "clusters_for_2pp_two_sided": math.ceil((T_TWO * sd / 2.0) ** 2),
        }

    # I4: per-seed comparison of the anchor rerun against the original ledger
    orig = load("segment_seed_ledger_20261108.json")
    anch = load("anchor_and_resolution_20261108.json")
    key = lambda r: (r["seed"], r["arm"])
    a = {key(r): (r["alive"], r["meals50"]) for r in orig["seed_rows"]}
    b = {key(r): (r["alive"], r["meals50"]) for r in anch["seed_rows"]}
    common = sorted(set(a) & set(b))
    diff = [{"seed": s, "arm": arm, "ledger": list(a[(s, arm)]), "anchor": list(b[(s, arm)])}
            for (s, arm) in common if a[(s, arm)] != b[(s, arm)]]
    per_seed = {"rows_compared": len(common), "only_ledger": len(set(a) - set(b)),
                "only_anchor": len(set(b) - set(a)), "mismatches": len(diff),
                "exact": not diff and not (set(a) ^ set(b)), "sample_diff": diff[:5]}

    out = {"registry": "docs/322", "fixes": {"I2_I3_mdni": res, "I4_per_seed_anchor": per_seed},
           "t_values": {"two_sided_0.975_7": T_TWO, "one_sided_0.95_7": T_ONE}}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    for fam, v in res.items():
        print(fam, "sd %.3f | MDNI 2-sided %.3f | MDNI 1-sided %.3f | mean needed %.3f | k*(1s) %d | k*(2s) %d"
              % (v["E1_sd_pp"], v["MDNI_two_sided_t_2.3646"], v["MDNI_one_sided_t_1.8946"],
                 v["mean_needed_for_lower_ge_minus2_one_sided"],
                 v["clusters_for_2pp_one_sided"], v["clusters_for_2pp_two_sided"]))
    print("per-seed compare:", per_seed["rows_compared"], "rows, mismatches",
          per_seed["mismatches"], "exact", per_seed["exact"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
