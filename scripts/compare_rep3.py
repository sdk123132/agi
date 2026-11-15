"""docs/83: clean n=3000 three-arm comparison."""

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
    c = "clean"
    ctr = idx_by_name(RESULTS / "rep3_ctr_clean", f"{c}_*.jsonl", lambda q: int(q.stem.rsplit("_", 1)[1]))
    ap = idx_by_name(RESULTS / "rep3_aprime_clean", "target-*.jsonl", lambda q: int(q.stem.split("-", 1)[1]))
    p = idx_by_name(RESULTS / "rep3_path_clean", f"{c}_*.jsonl", lambda q: int(q.stem.rsplit("_", 1)[1]))
    if not (ctr and ap and p):
        print(f"missing ctr={len(ctr)} ap={len(ap)} path={len(p)}")
        return 1
    rep = {"what": "docs/83 clean n=3000", "n": len(p),
           "path_minus_c_tr": cmp(ctr, p), "path_minus_a_prime": cmp(ap, p),
           "mech_path": arm_mech(p), "mech_c_tr": arm_mech(ctr), "mech_a_prime": arm_mech(ap)}
    (RESULTS / "rep3_comparisons.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    a1 = rep["path_minus_c_tr"]; a2 = rep["path_minus_a_prime"]
    print(f"clean n={len(p)}")
    print(f"  path-C-TR steps {a1['steps_mean_diff']:+.3f} {a1['steps_state']} | surv {a1['surv_mean_diff']:+.4f}[{a1['surv_ci95'][0]:+.4f},{a1['surv_ci95'][1]:+.4f}] {a1['surv_state']}")
    print(f"  path-A'   steps {a2['steps_mean_diff']:+.3f} {a2['steps_state']} | surv {a2['surv_mean_diff']:+.4f}[{a2['surv_ci95'][0]:+.4f},{a2['surv_ci95'][1]:+.4f}] {a2['surv_state']}")
    print(f"  surv C {rep['mech_c_tr']['survival_rate']:.4f} path {rep['mech_path']['survival_rate']:.4f} "
          f"A' {rep['mech_a_prime']['survival_rate']:.4f} | path succ {rep['mech_path']['succ_rate']:.3f}")
    print("wrote results/rep3_comparisons.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
