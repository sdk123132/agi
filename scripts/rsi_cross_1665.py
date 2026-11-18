"""docs/1665 -- cross-device RSI formal run: two families x two bands x three
arms x 80 lives. base_v014 / RSI-c (self-adopt harvest_first) / oracle_v015.
Frozen: RSI-c alive >=10/80 AND meals>0 AND RSI-c >= 0.8*oracle_v015, per
family both bands.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON  # noqa: E402
from scripts.rsi_curiosity_1665 import RSICuriosityAgent  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

OUT = ROOT / "results" / "rsi_cross_1665.json"
PLAN = {"p_body": {"T2": 8400000, "U2": 8450000},
        "clean": {"V3": 8500000, "W3": 8550000}}
N = 80
assert HORIZON == 300


def base_kwargs():
    return dict(plan=True, marginal_pricing=True, frontier_pick="cells",
                sweep_cutoff=0.95, deep_sweep=False, harvest_first=False)


def run_one(cfg, arm):
    kw = base_kwargs()
    if arm == "RSI-c":
        ag = RSICuriosityAgent(cfg, **kw, rsi_c_enabled=True)
    elif arm == "oracle_v015":
        kw.pop("harvest_first")
        ag = CuriosityAgent(cfg, **kw, harvest_first=True)
    else:
        ag = CuriosityAgent(cfg, **kw)
    ag.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    meals = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        r = env.step(a)
        if r.info.get("consumed_resource_id"):
            meals += 1
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    jr = getattr(ag, "rsi_c_journal", [])
    return {"surv": int(bool(obs.alive)), "meals": meals,
            "adopted_step": jr[0]["step"] if jr else None}


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    t0 = time.time()
    stats, rows = {}, {}
    for fam, bands in PLAN.items():
        rows[fam] = {}
        for b, start in bands.items():
            rows[fam][b] = {}
            key = fam + "/" + b
            for arm in ("base_v014", "RSI-c", "oracle_v015"):
                rr = []
                for s in range(start, start + N):
                    cfg = perturbed_world(fam, s)
                    r = run_one(cfg, arm)
                    r["seed"] = s
                    rr.append(r)
                rr.sort(key=lambda r: r["seed"])
                rows[fam][b][arm] = rr
                alive = sum(r["surv"] for r in rr)
                stats.setdefault(arm, {})[key] = alive
                meals = sum(r.get("meals") or 0 for r in rr)
                stats.setdefault(arm + "_meals", {})[key] = meals
            print("%s %s: base=%d RSI-c=%d oracle=%d [%.0fs]" % (
                fam, b, stats["base_v014"][key], stats["RSI-c"][key],
                stats["oracle_v015"][key], time.time() - t0), flush=True)
    # adoption timing
    steps = [r["adopted_step"] for fam in PLAN for b in PLAN[fam]
             for r in rows[fam][b]["RSI-c"] if r["adopted_step"] is not None]
    adopt_n = len(steps)
    per_fam_pass = {}
    for fam in PLAN:
        ok = True
        for b in PLAN[fam]:
            key = fam + "/" + b
            ra = stats["RSI-c"][key]
            ro = stats["oracle_v015"][key]
            rm = stats["RSI-c_meals"][key]
            ok = ok and ra >= 10 and rm > 0 and ra >= 0.8 * ro
        per_fam_pass[fam] = ok
    if adopt_n == 0:
        verdict = "S1_no_self_trigger"
    elif all(per_fam_pass.values()):
        verdict = "S1_cross_closed"
    else:
        verdict = "S1_cross_fail"
    payload = {"docs": "1665", "prereg": "docs/1665",
               "authorization": "D-2026-11-18-01 (a)",
               "plan": {f: {b: [s, s + N - 1] for b, s in bs.items()}
                        for f, bs in PLAN.items()},
               "stats": stats, "adopted_n": adopt_n,
               "adopt_step_min": min(steps) if steps else None,
               "adopt_step_max": max(steps) if steps else None,
               "per_family_pass": per_fam_pass, "verdict": verdict,
               "elapsed_s": round(time.time() - t0, 1), "rows": rows,
               "limits": "cross-device RSI: CuriosityAgent host self-adopts "
                         "the certified harvest_first fix; KBTrigger(v0.16) "
                         "out of library; cross-device claim limited to "
                         "MechAgent + CuriosityAgent"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("adopted:", adopt_n, "steps", min(steps) if steps else "-",
          max(steps) if steps else "-")
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
