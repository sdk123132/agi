"""docs/80 replication comparison for clean / p_hazard (fresh bands)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULTS = PROJECT_ROOT / "results"
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.compare_path import cmp  # noqa: E402
from scripts.compare_h1v2genag import idx_by_name, arm_mech  # noqa: E402

CONDS = ("clean", "p_hazard")


def main() -> int:
    report = {"what": "docs/80 replication clean/p_hazard", "conditions": {}}
    for c in CONDS:
        ctr = idx_by_name(RESULTS / f"rep2_ctr_{c}", f"{c}_*.jsonl", lambda q: int(q.stem.rsplit("_", 1)[1]))
        ap = idx_by_name(RESULTS / f"rep2_aprime_{c}", "target-*.jsonl", lambda q: int(q.stem.split("-", 1)[1]))
        p = idx_by_name(RESULTS / f"rep2_path_{c}", f"{c}_*.jsonl", lambda q: int(q.stem.rsplit("_", 1)[1]))
        if not (ctr and ap and p):
            print(f"{c}: missing ctr={len(ctr)} ap={len(ap)} path={len(p)}")
            continue
        report["conditions"][c] = {
            "path_minus_c_tr": cmp(ctr, p),
            "path_minus_a_prime": cmp(ap, p),
            "mech_path": arm_mech(p), "mech_c_tr": arm_mech(ctr), "mech_a_prime": arm_mech(ap),
        }
        a1 = report["conditions"][c]["path_minus_c_tr"]; a2 = report["conditions"][c]["path_minus_a_prime"]
        print(f"[{c}] path-C-TR steps {a1['steps_mean_diff']:+.3f} {a1['steps_state']} "
              f"surv {a1['surv_mean_diff']:+.4f} {a1['surv_state']} | "
              f"path-A' steps {a2['steps_mean_diff']:+.3f} {a2['steps_state']} "
              f"surv {a2['surv_mean_diff']:+.4f}[{a2['surv_ci95'][0]:+.4f},{a2['surv_ci95'][1]:+.4f}] {a2['surv_state']} | "
              f"surv C {report['conditions'][c]['mech_c_tr']['survival_rate']:.3f} "
              f"path {report['conditions'][c]['mech_path']['survival_rate']:.3f} "
              f"A' {report['conditions'][c]['mech_a_prime']['survival_rate']:.3f}", flush=True)
    (RESULTS / "rep2_comparisons.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote results/rep2_comparisons.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
