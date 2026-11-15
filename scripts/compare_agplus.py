"""docs/69 comparison: C-TR+AG+ vs AG (docs/65) and vs C-TR / A' on the docs/62
registered seeds. Pairwise, registered bootstrap. Runs on the AC922.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULTS = PROJECT_ROOT / "results"
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.compare_h1v2genag import idx_by_name, paired, arm_mech  # noqa: E402

CONDITIONS = ("clean", "p_dynamics", "p_hazard")


def load(directory: Path, c: str):
    return idx_by_name(directory, f"{c}_*.jsonl", lambda p: int(p.stem.rsplit("_", 1)[1]))


def main() -> int:
    report = {"what": "docs/69 C-TR+AG+ paired comparison", "conditions": {}}
    for c in CONDITIONS:
        agp = load(RESULTS / f"h1v2genagplus_{c}", c)
        ag = load(RESULTS / f"h1v2genag_ctrag_{c}", c)
        ctr = load(RESULTS / f"h1v2gen_ctr_{c}", c)
        ap = idx_by_name(RESULTS / f"h1v2gen_aprime_{c}", "target-*.jsonl",
                         lambda p: int(p.stem.split("-", 1)[1]))
        if not (agp and ag and ctr and ap):
            print(f"{c}: missing AG+={len(agp)} AG={len(ag)} CTR={len(ctr)} AP={len(ap)}")
            continue
        report["conditions"][c] = {
            "agp_minus_ag": paired(ag, agp),
            "agp_minus_c_tr": paired(ctr, agp),
            "agp_minus_a_prime": paired(ap, agp),
            "mech_ag": arm_mech(ag), "mech_agp": arm_mech(agp),
            "mech_c_tr": arm_mech(ctr), "mech_a_prime": arm_mech(ap),
        }
        v = report["conditions"][c]
        a1, a2, a3 = v["agp_minus_ag"], v["agp_minus_c_tr"], v["agp_minus_a_prime"]
        print(f"[{c}] AG+-AG {a1['steps_mean_diff']:+.3f} "
              f"[{a1['steps_ci95'][0]:+.3f},{a1['steps_ci95'][1]:+.3f}] {a1['steps_state']} | "
              f"AG+-C-TR {a2['steps_mean_diff']:+.3f} [{a2['steps_ci95'][0]:+.3f},{a2['steps_ci95'][1]:+.3f}] {a2['steps_state']} | "
              f"AG+-A' {a3['steps_mean_diff']:+.3f} [{a3['steps_ci95'][0]:+.3f},{a3['steps_ci95'][1]:+.3f}] {a3['steps_state']} | "
              f"surv C {v['mech_c_tr']['survival_rate']:.3f} AG {v['mech_ag']['survival_rate']:.3f} "
              f"AG+ {v['mech_agp']['survival_rate']:.3f} A' {v['mech_a_prime']['survival_rate']:.3f}", flush=True)
    out = RESULTS / "h1v2genagplus_comparisons.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
