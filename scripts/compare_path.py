"""docs/71 comparison: AG-path vs AG, C-TR, A' on the docs/62 validation band.
Survival paired diff gets its own bootstrap CI. Runs on the AC922.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULTS = PROJECT_ROOT / "results"
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.compare_h1v2genag import idx_by_name, arm_mech  # noqa: E402
from scripts.episodic_action_probe import paired_bootstrap_ci  # noqa: E402

CONDITIONS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
              "p_hazard", "p_body", "p_scarcity")


def load(directory: Path, c: str):
    return idx_by_name(directory, f"{c}_*.jsonl", lambda p: int(p.stem.rsplit("_", 1)[1]))


def cmp(base: dict, other: dict) -> dict:
    seeds = sorted(set(base) & set(other))
    ds = [other[s]["steps"] - base[s]["steps"] for s in seeds]
    dv = [float(other[s]["survived"]) - float(base[s]["survived"]) for s in seeds]
    lo, hi = paired_bootstrap_ci(ds)
    if len(set(dv)) > 1:
        slo, shi = paired_bootstrap_ci(dv)
    else:
        slo = shi = dv[0] if dv else 0.0
    return {
        "n": len(seeds),
        "steps_mean_diff": statistics.fmean(ds) if ds else 0.0,
        "steps_ci95": [lo, hi],
        "steps_state": "pass" if lo > 0 else ("confirmed_failure" if hi < 0 else "indeterminate"),
        "surv_mean_diff": statistics.fmean(dv) if dv else 0.0,
        "surv_ci95": [slo, shi],
        "surv_state": "pass" if slo > 0 else ("confirmed_failure" if shi < 0 else "indeterminate"),
    }


def main() -> int:
    report = {"what": "docs/71 AG-path paired comparison", "conditions": {}}
    for c in CONDITIONS:
        p = load(RESULTS / f"h1v2genpath_{c}", c)
        ag = load(RESULTS / f"h1v2genag_ctrag_{c}", c)
        ctr = load(RESULTS / f"h1v2gen_ctr_{c}", c)
        ap = idx_by_name(RESULTS / f"h1v2gen_aprime_{c}", "target-*.jsonl",
                         lambda q: int(q.stem.split("-", 1)[1]))
        if not (p and ag and ctr and ap):
            print(f"{c}: missing path={len(p)} AG={len(ag)} CTR={len(ctr)} AP={len(ap)}")
            continue
        report["conditions"][c] = {
            "path_minus_ag": cmp(ag, p),
            "path_minus_c_tr": cmp(ctr, p),
            "path_minus_a_prime": cmp(ap, p),
            "mech_ag": arm_mech(ag), "mech_path": arm_mech(p),
            "mech_c_tr": arm_mech(ctr), "mech_a_prime": arm_mech(ap),
        }
        v = report["conditions"][c]
        a1, a2, a3 = v["path_minus_ag"], v["path_minus_c_tr"], v["path_minus_a_prime"]
        print(f"[{c}] path-AG steps {a1['steps_mean_diff']:+.3f} {a1['steps_state']} | "
              f"surv {a1['surv_mean_diff']:+.4f} [{a1['surv_ci95'][0]:+.4f},{a1['surv_ci95'][1]:+.4f}] {a1['surv_state']} | "
              f"path-A' steps {a3['steps_mean_diff']:+.3f} {a3['steps_state']} | "
              f"surv rates C {v['mech_c_tr']['survival_rate']:.3f} AG {v['mech_ag']['survival_rate']:.3f} "
              f"path {v['mech_path']['survival_rate']:.3f} A' {v['mech_a_prime']['survival_rate']:.3f} | "
              f"succ {v['mech_path']['succ_rate']:.3f} outfail {v['mech_path']['out_fail']}", flush=True)
    out = RESULTS / "h1v2genpath_comparisons_all.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
