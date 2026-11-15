"""p_dynamics residual diagnosis (docs/65 §4): why does A' still survive more than
C-TR+AG despite AG matching the forage success rate?

Compares three arms on the SAME seeds (320600-321699): A', C-TR, C-TR+AG.
Focus: exploration vs approach (move steps with/without a visible resource),
energy economics, spatial coverage, death cause, and the paired subset where
A' survived but the other arm died. Stdlib only; runs on the AC922.
Writes results/h1v2genag_residual.json.
"""

from __future__ import annotations

import json
import math
import statistics
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULTS = PROJECT_ROOT / "results"
COND = "p_dynamics"


def life(path: Path) -> dict:
    steps = alive = 0
    move = move_explore = move_approach = 0
    att = succ = 0
    gained = 0.0
    min_e = None
    end_e = 0.0
    end_i = 0.0
    positions = set()
    with path.open(encoding="utf-8") as h:
        for line in h:
            if not line.strip():
                continue
            r = json.loads(line)
            et = r.get("event_type")
            if et == "reset":
                obs = r["payload"]["observation"]
                min_e = float(obs["energy"])
                end_i = float(obs["integrity"])
                continue
            if et != "step":
                continue
            steps += 1
            obs = r["payload"]["observation"]
            pos = obs["position"]
            positions.add((round(float(pos[0]), 1), round(float(pos[1]), 1)))
            tgt = r["payload"].get("action") or {}
            kind = tgt.get("kind")
            info = r["payload"].get("info") or {}
            if kind == "move":
                move += 1
                if obs.get("visible_resources"):
                    move_approach += 1
                else:
                    move_explore += 1
            elif kind == "forage":
                att += 1
                if info.get("consumed_resource_id") is not None:
                    succ += 1
                    gained += float(info.get("energy_gained", 0.0) or 0.0)
            e = float(obs["energy"])
            min_e = e if min_e is None else min(min_e, e)
            end_e = e
            end_i = float(obs["integrity"])
            alive = bool(obs.get("alive", False))
    if alive:
        cause = "survived"
    elif end_e <= 1e-6:
        cause = "starvation"
    elif end_i <= 1e-6:
        cause = "damage"
    else:
        cause = "other"
    return {"steps": steps, "survived": alive, "cause": cause, "move": move,
            "move_approach": move_approach, "move_explore": move_explore,
            "forage_att": att, "forage_succ": succ, "energy": gained,
            "min_e": min_e, "end_e": end_e, "coverage": len(positions)}


def idx(directory: Path, pattern: str, ex) -> dict[int, dict]:
    out = {}
    for p in sorted(directory.glob(pattern)):
        s = ex(p)
        if s is not None:
            out[s] = life(p)
    return out


def agg(arm: dict[int, dict]) -> dict:
    n = len(arm)
    if n == 0:
        return {"n": 0}
    sv = arm.values()
    att = sum(m["forage_att"] for m in arm.values())
    suc = sum(m["forage_succ"] for m in arm.values())
    return {
        "n": n,
        "survival_rate": sum(1 for m in sv if m["survived"]) / n,
        "mean_steps": statistics.fmean(m["steps"] for m in arm.values()),
        "starvation": sum(1 for m in arm.values() if m["cause"] == "starvation"),
        "damage_death": sum(1 for m in arm.values() if m["cause"] == "damage"),
        "move": statistics.fmean(m["move"] for m in arm.values()),
        "move_approach": statistics.fmean(m["move_approach"] for m in arm.values()),
        "move_explore": statistics.fmean(m["move_explore"] for m in arm.values()),
        "energy": statistics.fmean(m["energy"] for m in arm.values()),
        "succ_rate": (suc / att) if att else 0.0,
        "coverage": statistics.fmean(m["coverage"] for m in arm.values()),
        "min_e": statistics.fmean(m["min_e"] for m in arm.values() if m["min_e"] is not None),
    }


def main() -> int:
    ap = idx(RESULTS / "h1v2gen_aprime_p_dynamics", "target-*.jsonl", lambda p: int(p.stem.split("-", 1)[1]))
    ctr = idx(RESULTS / "h1v2gen_ctr_p_dynamics", f"{COND}_*.jsonl", lambda p: int(p.stem.rsplit("_", 1)[1]))
    ag = idx(RESULTS / "h1v2genag_ctrag_p_dynamics", f"{COND}_*.jsonl", lambda p: int(p.stem.rsplit("_", 1)[1]))
    seeds = sorted(set(ap) & set(ctr) & set(ag))
    report = {"condition": COND, "n_pairs": len(seeds),
              "a_prime": agg(ap), "c_tr": agg(ctr), "ag": agg(ag)}

    # subset: A' survived, AG died  (the residual gap lives here)
    sub = [s for s in seeds if ap[s]["survived"] and not ag[s]["survived"]]
    report["ap_surv_ag_die_n"] = len(sub)
    if sub:
        def subagg(d):
            lives = [d[s] for s in sub]
            att = sum(m["forage_att"] for m in lives)
            suc = sum(m["forage_succ"] for m in lives)
            return {
                "mean_steps": statistics.fmean(m["steps"] for m in lives),
                "move": statistics.fmean(m["move"] for m in lives),
                "move_explore": statistics.fmean(m["move_explore"] for m in lives),
                "move_approach": statistics.fmean(m["move_approach"] for m in lives),
                "energy": statistics.fmean(m["energy"] for m in lives),
                "succ_rate": (suc / att) if att else 0.0,
                "coverage": statistics.fmean(m["coverage"] for m in lives),
                "min_e": statistics.fmean(m["min_e"] for m in lives),
            }
        report["ap_surv_ag_die"] = {"a_prime": subagg(ap), "ag": subagg(ag), "c_tr": subagg(ctr)}

    for name in ("a_prime", "c_tr", "ag"):
        v = report[name]
        print(f"{name:8s} surv={v['survival_rate']:.4f} steps={v['mean_steps']:.1f} "
              f"move={v['move']:.1f}(app {v['move_approach']:.1f}/exp {v['move_explore']:.1f}) "
              f"energy={v['energy']:.1f} succ={v['succ_rate']:.3f} cov={v['coverage']:.1f} "
              f"minE={v['min_e']:.1f} cause(s/d)={v['starvation']}/{v['damage_death']}", flush=True)
    print(f"subset A' surv & AG die: n={len(sub)}")
    if sub:
        d = report["ap_surv_ag_die"]
        for name in ("a_prime", "ag", "c_tr"):
            v = d[name]
            print(f"  {name:8s} steps={v['mean_steps']:.1f} move={v['move']:.1f}"
                  f"(exp {v['move_explore']:.1f}/app {v['move_approach']:.1f}) "
                  f"energy={v['energy']:.1f} succ={v['succ_rate']:.3f} "
                  f"cov={v['coverage']:.1f} minE={v['min_e']:.1f}", flush=True)
    (RESULTS / "h1v2genag_residual.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote results/h1v2genag_residual.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
