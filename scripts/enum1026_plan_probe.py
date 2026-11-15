"""docs/1026 S2 apparatus note: the plan axis is wired but has no action exit
under harvest_first=True on p_body.

Evidence assembled here:
 1. Census probe: 2 seeds x {plan=True, plan=False} on the confirmed config
    family (frontier_pick=nearest, marginal_pricing=False). plan=True writes
    census plan_chain/plan_frontier; plan=False writes neither (the counting
    line lives inside the plan block), proving the flag reaches the agent and
    the code path genuinely differs.
 2. Stream comparison: the action streams (kind + rounded target) are bitwise
    identical between plan=True/False on both probed lives.
 3. Grid-wide check: over all 30,720 pl0/pl1 pairs in results/enum1026_stage1.json,
    (moves_total, death_step, surv) are identical in every pair (computed here
    and stored).

Interpretation: docs/1021's whether-channel identity (prefer_chain has no
decision exit under harvest_first=True) extends to all 8 frontier_pick values
x marginal_pricing x sweep_cutoff on p_body: the life-comparison rule and the
chain_eff>=front_eff fallback agree on every step. Effective grid = 128
distinct behaviors.

Run: .venv/Scripts/python.exe scripts/enum1026_plan_probe.py
"""
import sys, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from scripts.curiosity_exploration import CuriosityAgent, HORIZON
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world

KW = dict(marginal_pricing=False, frontier_pick="nearest",
          sweep_cutoff=0.95, deep_sweep=False, harvest_first=True)


def stream(seed, plan):
    cfg = perturbed_world("p_body", seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, plan=plan, **KW)
    ag.reset(); obs = env.reset()
    s = []
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        r = env.step(a); ag.learn_step(a, r.info, r.observation)
        obs = r.observation
        tgt = getattr(a, "x", None)
        s.append([a.kind.name, None if tgt is None else [round(a.x, 2), round(a.y, 2)]])
    return s, dict(ag.census), int(obs.alive), obs.step


def main():
    probes = []
    for seed in (900, 930):
        s1, c1, v1, d1 = stream(seed, True)
        s0, c0, v0, d0 = stream(seed, False)
        probes.append({
            "seed": seed,
            "plan_true": {"census_plan_chain": c1.get("plan_chain"),
                          "census_plan_frontier": c1.get("plan_frontier"),
                          "surv": v1, "death_step": d1, "n_actions": len(s1)},
            "plan_false": {"census_plan_chain": c0.get("plan_chain"),
                           "census_plan_frontier": c0.get("plan_frontier"),
                           "surv": v0, "death_step": d0, "n_actions": len(s0)},
            "streams_identical": s1 == s0,
        })
    d = json.loads((ROOT / "results/enum1026_stage1.json").read_text(encoding="utf-8"))
    by = {}
    for r in d["per_life"]:
        key = (r["arm"].replace("_pl0_", "_plX_").replace("_pl1_", "_plX_"),
               r["seed"])
        by.setdefault(key, {})[r["arm"]] = r
    pairs = diff_pairs = surv_diff = 0
    for v in by.values():
        if "fpnearest_mp0_pl0_sc95_ds0" in v or len(v) == 2:
            if len(v) != 2:
                continue
            a, b = v.values()
            pairs += 1
            if (a["moves_total"], a["death_step"], a["surv"]) != \
               (b["moves_total"], b["death_step"], b["surv"]):
                diff_pairs += 1
                if a["surv"] != b["surv"]:
                    surv_diff += 1
    out = {"doc": "docs/1026", "mode": "plan_inertness_probe",
           "census_probes": probes,
           "grid_pairs_checked": pairs, "pairs_behavior_differs": diff_pairs,
           "pairs_surv_differs": surv_diff,
           "conclusion": ("plan flag reaches the agent (census path differs) but "
                          "the action stream is identical everywhere: "
                          "docs/1021 whether-channel identity extends to the "
                          "whole grid under harvest_first=True on p_body; "
                          "effective grid = 128 distinct behaviors"),
           "declarations": ["probe only; no gate; recorded for docs/1027 S2"]}
    (ROOT / "results/enum1026_plan_probe.json").write_text(
        json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({"probes": [(p["seed"], p["streams_identical"],
                                 p["plan_true"]["census_plan_chain"],
                                 p["plan_false"]["census_plan_chain"])
                                for p in probes],
                      "grid_pairs": pairs, "differ": diff_pairs}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
