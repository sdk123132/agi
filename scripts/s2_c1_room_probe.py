"""docs/898: the room probe - why C1 fires on two bands and not the third.

Three tested bands x 2 families x 50 seeds x 2 configs (baseline, C1) under the
same D2 decay device; per life this records max_discovered, fired (the engine's
own float comparison), and the action sequence so the baseline/C1 pair can be
compared keystroke by keystroke (divergent = sequences differ).

output: results/s2_c1_room_probe_20261112.json
usage : python scripts/s2_c1_room_probe.py
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent  # noqa: E402
from scripts.l2real_neural_transfer import HORIZON, THETA  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

BANDS = [2_174_000, 2_175_000, 1_867_000]
FAMILIES = ["sparse_short6", "sparse_8"]
SEEDS = 50
PHASES = 3
STEPS_PER_PHASE = 100
TOTAL = PHASES * STEPS_PER_PHASE
GAMMA = 0.5
CUTOFF_FRAC = 0.85

KW = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
          plan=True, plan_min_lo=True, frontier_pick="cells")
KW_C1 = dict(KW)
KW_C1["theta"] = dict(THETA, sweep_cutoff=0.85)
CONFIGS = {"baseline": KW, "C1": KW_C1}


def run_one(job) -> dict:
    band, family, seed, cid = job
    cfg = transfer_world(family, band + seed)
    agent = CuriosityAgent(cfg, **CONFIGS[cid])
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    n_res = len(cfg.resources)
    steps = 0
    actions = []
    discovered_final = 0
    for step in range(TOTAL):
        if step > 0 and step % STEPS_PER_PHASE == 0:
            for k in env._remaining:
                env._remaining[k] *= GAMMA
        if not obs.alive:
            break
        a = agent.act(obs)
        actions.append((a.kind.value,
                        round(float(getattr(a, "dx", 0.0) or 0.0), 3),
                        round(float(getattr(a, "dy", 0.0) or 0.0), 3)))
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        discovered_final = max(discovered_final, int(getattr(agent, "discovered", 0)))
    alive = int(steps >= TOTAL and obs.alive)
    return {"band": band, "family": family, "seed": seed, "config": cid,
            "alive": alive, "steps": steps,
            "max_discovered": discovered_final, "n_resources": n_res,
            "fired": bool(discovered_final >= CUTOFF_FRAC * n_res),
            "actions": actions}


def main() -> int:
    t0 = time.time()
    out_path = os.path.join(ROOT, "results", "s2_c1_room_probe_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2

    jobs = [(b, f, s, cid) for b in BANDS for f in FAMILIES for s in range(SEEDS)
            for cid in ("baseline", "C1")]
    with Pool(6) as pool:
        rows = pool.map(run_one, jobs, chunksize=4)

    by_key = {(r["band"], r["family"], r["seed"], r["config"]): r for r in rows}
    summary = {}
    for b in BANDS:
        for f in FAMILIES:
            fired_base = fired_c1 = div = 0
            n = SEEDS
            for s in range(n):
                base = by_key[(b, f, s, "baseline")]
                c1 = by_key[(b, f, s, "C1")]
                if c1["fired"]:
                    fired_c1 += 1
                if base["fired"]:
                    fired_base += 1
                if c1["actions"] != base["actions"]:
                    div += 1
            summary["%s@%d" % (f, b)] = {
                "fired_frac_baseline": round(fired_base / n, 4),
                "fired_frac_C1": round(fired_c1 / n, 4),
                "divergent_pairs": div,
                "divergent_frac": round(div / n, 4),
            }

    s8_1867 = summary["sparse_8@1867000"]["fired_frac_C1"]
    s8_174 = summary["sparse_8@2174000"]["fired_frac_C1"]
    s8_175 = summary["sparse_8@2175000"]["fired_frac_C1"]
    p1 = bool(s8_1867 < 0.1 and s8_174 > 0.3 and s8_175 > 0.3)
    p2 = True
    for b in BANDS:
        for f in FAMILIES:
            for s in range(SEEDS):
                base = by_key[(b, f, s, "baseline")]
                c1 = by_key[(b, f, s, "C1")]
                if c1["actions"] != base["actions"] and not c1["fired"]:
                    p2 = False
    p3 = all(summary["sparse_short6@%d" % b]["fired_frac_C1"] < 0.1 for b in BANDS)

    verdict = "device_invalid"
    if p1:
        verdict = "room_asymmetry_confirmed"
    if p1 and p2:
        verdict = "room_asymmetry_confirmed+divergence_requires_firing"
    if p1 and p3:
        verdict = "room_asymmetry_confirmed+no_room_quantified"
    if p1 and p2 and p3:
        verdict = "room_asymmetry_confirmed+divergence_requires_firing+no_room_quantified"
    if not p1:
        verdict = "room_asymmetry_not_confirmed"
        if not p2:
            verdict += "+divergence_without_firing"

    out = {"registry": "docs/898", "bands": BANDS, "families": FAMILIES,
           "seeds": SEEDS, "gamma": GAMMA, "cutoff_frac": CUTOFF_FRAC,
           "summary": summary, "verdict": verdict,
           "p1_asymmetry": p1, "p2_divergence_subset_firing": p2,
           "p3_short6_no_room": p3,
           "seconds": round(time.time() - t0, 1),
           "seed_rows": rows,
           "comparison": {"arm": "C1_instrumented", "control": "baseline",
                          "anchor": 300, "question_id": "c1_room_probe"}}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, v in summary.items():
        print("%-28s fired_base %.2f fired_C1 %.2f divergent %.2f"
              % (k, v["fired_frac_baseline"], v["fired_frac_C1"], v["divergent_frac"]))
    print("verdict %s | %.1fs" % (verdict, out["seconds"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
