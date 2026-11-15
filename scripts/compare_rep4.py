"""docs/85: p_dynamics / p_hazard n=3000 three-arm comparisons."""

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

CONDS = ["p_dynamics", "p_hazard"]


def main() -> int:
    rep = {"what": "docs/85 p_dynamics/p_hazard n=3000", "conditions": {}}
    ok = True
    for c in CONDS:
        ctr = idx_by_name(RESULTS / f"rep4_ctr_{c}", f"{c}_*.jsonl", lambda q: int(q.stem.rsplit("_", 1)[1]))
        ap = idx_by_name(RESULTS / f"rep4_aprime_{c}", "target-*.jsonl", lambda q: int(q.stem.split("-", 1)[1]))
        p = idx_by_name(RESULTS / f"rep4_path_{c}", f"{c}_*.jsonl", lambda q: int(q.stem.rsplit("_", 1)[1]))
        if not (ctr and ap and p):
            print(f"{c}: missing ctr={len(ctr)} ap={len(ap)} path={len(p)}")
            ok = False
            continue
        rep["conditions"][c] = {
            "n": len(p),
            "path_minus_c_tr": cmp(ctr, p), "path_minus_a_prime": cmp(ap, p),
            "mech_path": arm_mech(p), "mech_c_tr": arm_mech(ctr), "mech_a_prime": arm_mech(ap)}
        a1 = rep["conditions"][c]["path_minus_c_tr"]
        a2 = rep["conditions"][c]["path_minus_a_prime"]
        v = rep["conditions"][c]
        print(f"{c} n={len(p)}")
        print(f"  path-C-TR steps {a1['steps_mean_diff']:+.3f} {a1['steps_state']} | surv {a1['surv_mean_diff']:+.4f}[{a1['surv_ci95'][0]:+.4f},{a1['surv_ci95'][1]:+.4f}] {a1['surv_state']}")
        print(f"  path-A'   steps {a2['steps_mean_diff']:+.3f} {a2['steps_state']} | surv {a2['surv_mean_diff']:+.4f}[{a2['surv_ci95'][0]:+.4f},{a2['surv_ci95'][1]:+.4f}] {a2['surv_state']}")
        print(f"  surv C {v['mech_c_tr']['survival_rate']:.4f} path {v['mech_path']['survival_rate']:.4f} "
              f"A' {v['mech_a_prime']['survival_rate']:.4f} | path succ {v['mech_path']['succ_rate']:.3f}")
    (RESULTS / "rep4_comparisons.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote results/rep4_comparisons.json")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
