"""docs/64 registered comparison: C-TR+AG vs C-TR and vs A' on the docs/62
registered seeds (paired, same worlds). Uses the registered bootstrap CI.

Runs on the AC922 (needs viability_agi). Reads:
  results/h1v2genag_ctrag_<c>/<c>_<seed>.jsonl   (new AG arm)
  results/h1v2gen_ctr_<c>/<c>_<seed>.jsonl       (baseline, docs/62)
  results/h1v2gen_aprime_<c>/target-<seed>.jsonl (baseline, docs/62)
Writes results/h1v2genag_comparisons.json.
"""

from __future__ import annotations

import json
import math
import statistics
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULTS = PROJECT_ROOT / "results"
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.episodic_action_probe import paired_bootstrap_ci  # noqa: E402

CONDITIONS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
              "p_hazard", "p_body", "p_scarcity")
RADIUS = 1.0  # interaction_radius for docs/62 worlds (recorded per run)


def life(path: Path) -> dict:
    steps = 0
    alive = False
    attempts = 0
    success = 0
    out_fail = 0
    with path.open(encoding="utf-8") as h:
        for line in h:
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("event_type") != "step":
                continue
            steps += 1
            obs = r["payload"]["observation"]
            alive = bool(obs.get("alive", False))
            act = r["payload"].get("action") or {}
            if act.get("kind") != "forage":
                continue
            attempts += 1
            ok = (r["payload"].get("info") or {}).get("consumed_resource_id") is not None
            if ok:
                success += 1
            else:
                vis = obs.get("visible_resources") or []
                if vis:
                    px, py = obs["position"][:2]
                    d = min(math.hypot(px - v["x"], py - v["y"]) for v in vis)
                    if d > RADIUS:
                        out_fail += 1
    return {"steps": steps, "survived": alive, "attempts": attempts,
            "success": success, "out_fail": out_fail}


def idx_by_name(directory: Path, pattern: str, extract) -> dict[int, dict]:
    out = {}
    for p in sorted(directory.glob(pattern)):
        s = extract(p)
        if s is not None:
            out[s] = life(p)
    return out


def state(low, high):
    if low > 0:
        return "pass"
    if high < 0:
        return "confirmed_failure"
    return "indeterminate"


def paired(base: dict[int, dict], other: dict[int, dict]) -> dict:
    seeds = sorted(set(base) & set(other))
    d_steps = [other[s]["steps"] - base[s]["steps"] for s in seeds]
    low, high = paired_bootstrap_ci(d_steps)
    return {
        "n": len(seeds),
        "steps_mean_diff": statistics.fmean(d_steps),
        "steps_ci95": [low, high],
        "steps_state": state(low, high),
        "surv_mean_diff": statistics.fmean(
            float(other[s]["survived"]) - float(base[s]["survived"]) for s in seeds),
    }


def arm_mech(arm: dict[int, dict]) -> dict:
    att = sum(m["attempts"] for m in arm.values())
    suc = sum(m["success"] for m in arm.values())
    return {
        "attempts": att, "success": suc,
        "succ_rate": (suc / att) if att else 0.0,
        "out_fail": sum(m["out_fail"] for m in arm.values()),
        "survival_rate": sum(1 for m in arm.values() if m["survived"]) / len(arm),
    }


def main() -> int:
    report = {"what": "docs/64 C-TR+AG paired comparison (registered bootstrap)",
              "conditions": {}}
    for c in CONDITIONS:
        ag = idx_by_name(RESULTS / f"h1v2genag_ctrag_{c}", f"{c}_*.jsonl",
                         lambda p: int(p.stem.rsplit("_", 1)[1]))
        ctr = idx_by_name(RESULTS / f"h1v2gen_ctr_{c}", f"{c}_*.jsonl",
                          lambda p: int(p.stem.rsplit("_", 1)[1]))
        ap = idx_by_name(RESULTS / f"h1v2gen_aprime_{c}", "target-*.jsonl",
                         lambda p: int(p.stem.split("-", 1)[1]))
        if not ag or not ctr or not ap:
            print(f"{c}: missing logs AG={len(ag)} CTR={len(ctr)} AP={len(ap)}")
            continue
        report["conditions"][c] = {
            "vs_c_tr": paired(ctr, ag),      # AG - C-TR
            "vs_a_prime": paired(ap, ag),    # AG - A'
            "mech_c_tr": arm_mech(ctr),
            "mech_ag": arm_mech(ag),
            "mech_a_prime": arm_mech(ap),
        }
        v1 = report["conditions"][c]["vs_c_tr"]
        v2 = report["conditions"][c]["vs_a_prime"]
        m = report["conditions"][c]
        print(f"[{c}] AG-C-TR {v1['steps_mean_diff']:+.3f} "
              f"[{v1['steps_ci95'][0]:+.3f},{v1['steps_ci95'][1]:+.3f}] {v1['steps_state']} | "
              f"AG-A' {v2['steps_mean_diff']:+.3f} "
              f"[{v2['steps_ci95'][0]:+.3f},{v2['steps_ci95'][1]:+.3f}] {v2['steps_state']} | "
              f"surv C-TR {m['mech_c_tr']['survival_rate']:.3f} AG {m['mech_ag']['survival_rate']:.3f} "
              f"A' {m['mech_a_prime']['survival_rate']:.3f} | "
              f"succ C-TR {m['mech_c_tr']['succ_rate']:.3f} AG {m['mech_ag']['succ_rate']:.3f} | "
              f"outfail C-TR {m['mech_c_tr']['out_fail']} AG {m['mech_ag']['out_fail']}", flush=True)
    out = RESULTS / "h1v2genag_comparisons_all.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
