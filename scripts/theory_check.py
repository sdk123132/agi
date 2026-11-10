"""docs/741: measure the two quantities the theory needs - precision budget and world entropy.

Nothing here is an experiment on the agent; it measures the world and the design.  The
output is what any claim about "scaling up" has to be compared against.
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src"))

from viability_agi.perturbations import transfer_world  # noqa: E402
from viability_agi.theory import (  # noqa: E402
    bands_needed,
    decision_information_bits,
    mde,
    policy_class_size,
    se_of_estimate,
    signature_entropy_bits,
    world_signature,
)

OUT = os.path.join(ROOT, "results", "theory_check_20261120.json")
FAMILIES = ("sparse_8", "sparse_mid4", "sparse_mid6", "sparse_short4",
            "sparse_short6", "sparse_short")
SEEDS = 400
BASE = 2100000


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    out = {"registry": "docs/741", "families": list(FAMILIES), "seeds_per_family": SEEDS}

    per_family = {}
    pooled = []
    for fam in FAMILIES:
        sigs = [world_signature(transfer_world(fam, BASE + i)) for i in range(SEEDS)]
        per_family[fam] = signature_entropy_bits(sigs)
        pooled.extend(sigs)
    out["world_entropy"] = {"per_family": per_family,
                            "all_families": signature_entropy_bits(pooled)}

    n_pol = policy_class_size()
    out["policy_class"] = {"size": n_pol,
                           "information_bits": round(decision_information_bits(), 4)}

    # precision budget, calibrated with the band SE already measured in docs/732
    band_se = 0.0402
    m = 24
    sigma = band_se * m ** 0.5
    out["precision"] = {
        "band_se_used": band_se, "blocks_per_band": m,
        "sigma_within_band": round(sigma, 4),
        "se_k6": round(se_of_estimate(6, m, sigma), 4),
        "mde_k6": round(mde(6, m, sigma), 4),
        "bands_for_half_width": {str(t): bands_needed(t, m, sigma)
                                  for t in (0.05, 0.03, 0.02)},
        "empirical_bands_for_0.03_from_docs_732": 7,
    }

    # capacity comparison: how much information a "big" model would have to be told
    world_bits = out["world_entropy"]["all_families"]["entropy_bits"]
    pol_bits = out["policy_class"]["information_bits"]
    out["capacity_vs_information"] = {
        "distinct_worlds_in_sample": out["world_entropy"]["all_families"]["distinct"],
        "world_bits": world_bits,
        "policy_bits": pol_bits,
        "joint_bits": round(world_bits + pol_bits, 4),
        "sample_floor_for_bits": int(2 ** (world_bits + pol_bits)),
        "note": "joint_bits is an upper bound on the decision-relevant information "
                "available in this sample; a model with vastly more capacity than this "
                "cannot add decision-relevant information, only fit noise",
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, v in per_family.items():
        print("%-14s distinct %3d/%d  entropy %.3f bits  dups %d"
              % (fam, v["distinct"], v["n"], v["entropy_bits"], v["duplicates"]))
    print("all families: distinct %d/%d entropy %.3f bits"
          % (out["world_entropy"]["all_families"]["distinct"],
             out["world_entropy"]["all_families"]["n"],
             out["world_entropy"]["all_families"]["entropy_bits"]))
    print("policy class: %d poses = %.2f bits" % (n_pol, pol_bits))
    print("precision: se(k=6)=%.4f mde=%.4f | bands for 0.03 = %d (empirical 7)"
          % (out["precision"]["se_k6"], out["precision"]["mde_k6"],
             out["precision"]["bands_for_half_width"]["0.03"]))
    print("joint information: %.2f bits" % out["capacity_vs_information"]["joint_bits"])
    print("json", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
