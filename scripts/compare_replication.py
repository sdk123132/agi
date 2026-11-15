"""docs/78 replication comparison: path vs C-TR and vs A' on the fresh band
994600-995699. Reuses compare_path.load / cmp. Runs on the AC922.
"""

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


def main() -> int:
    c = "p_dynamics"
    p = idx_by_name(RESULTS / "rep_path_p_dynamics", f"{c}_*.jsonl",
                    lambda q: int(q.stem.rsplit("_", 1)[1]))
    ctr = idx_by_name(RESULTS / "rep_ctr_p_dynamics", f"{c}_*.jsonl",
                      lambda q: int(q.stem.rsplit("_", 1)[1]))
    ap = idx_by_name(RESULTS / "rep_aprime_p_dynamics", "target-*.jsonl",
                     lambda q: int(q.stem.split("-", 1)[1]))
    if not (p and ctr and ap):
        print(f"missing path={len(p)} ctr={len(ctr)} ap={len(ap)}")
        return 1
    report = {
        "what": "docs/78 replication (band 994600-995699)",
        "n_path": len(p), "n_c_tr": len(ctr), "n_a_prime": len(ap),
        "path_minus_c_tr": cmp(ctr, p),
        "path_minus_a_prime": cmp(ap, p),
        "mech_path": arm_mech(p), "mech_c_tr": arm_mech(ctr), "mech_a_prime": arm_mech(ap),
    }
    (RESULTS / "rep_comparisons.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    a1 = report["path_minus_c_tr"]; a2 = report["path_minus_a_prime"]
    print(f"REPLICATION p_dynamics (n={len(p)})")
    print(f"  path-C-TR steps {a1['steps_mean_diff']:+.3f} [{a1['steps_ci95'][0]:+.3f},{a1['steps_ci95'][1]:+.3f}] {a1['steps_state']} | "
          f"surv {a1['surv_mean_diff']:+.4f}[{a1['surv_ci95'][0]:+.4f},{a1['surv_ci95'][1]:+.4f}] {a1['surv_state']}")
    print(f"  path-A'   steps {a2['steps_mean_diff']:+.3f} [{a2['steps_ci95'][0]:+.3f},{a2['steps_ci95'][1]:+.3f}] {a2['steps_state']} | "
          f"surv {a2['surv_mean_diff']:+.4f}[{a2['surv_ci95'][0]:+.4f},{a2['surv_ci95'][1]:+.4f}] {a2['surv_state']}")
    print(f"  surv C {report['mech_c_tr']['survival_rate']:.4f} path {report['mech_path']['survival_rate']:.4f} "
          f"A' {report['mech_a_prime']['survival_rate']:.4f} | path succ {report['mech_path']['succ_rate']:.3f}")
    print("wrote results/rep_comparisons.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
