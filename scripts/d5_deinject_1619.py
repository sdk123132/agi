"""docs/1619 -- D5 DE-INJECTED arm: tank rhythm R1/R3 running on the agent's OWN
belief only (no oracle injection).

This is the arm docs/1380 explicitly never ran ("B 单臂不判否证 ... 须先造去注入臂").
Authorized by D-2026-11-17-01 item 2.

Three arms, same seeds, two NEW independent bands (verified free by exact seed
-field scan over 1492 result JSONs: 0 hits):
    A base      : mode=base, inject=False  -> v0.15 verbatim
    B deinject  : mode=u2,   inject=False  -> R1/R3 on own belief  [THE SUBJECT]
    C inject_ctl: mode=u2,   inject=True   -> reproduces H5's +43 footing;
                  CONTROL ONLY, never a deployable-gain claim.

C exists to separate "de-injection killed the gain" from "this band has no gain":
without C those two explanations are indistinguishable.

The inbox H5 device is imported READ-ONLY; de-injection is achieved by simply not
calling h5_inject, exactly as run_one's `inject = mode != "base"` switch does.
No inbox file is modified.

Frozen gate: net >= +1.5 per 80 lives, BOTH bands. Never lowered.
"""
from __future__ import annotations

import ctypes
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "inbox"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON  # noqa: E402
from viability_agi.environment import ViabilityEnv, ActionType  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402
from glm_h5_device_20261114 import H5Agent, h5_inject, MARGIN_DEFAULT  # noqa: E402

OUT = ROOT / "results" / "d5_deinject_1619.json"
# PRE-RUN REVISION (docs/1619 s3): the injection timetable is keyed by the
# ORIGINAL H5 seeds, so new bands would leave the C control arm injecting nothing.
# We therefore run arm B on the SAME 800 seeds and reconcile A/C against the
# existing products. Independence comes from B never having been run on these
# seeds (history has base/u1/u2/u3 only) -- this is "same seeds, new arm", NOT
# "two new independent bands", and that limit must travel with the headline.
SEEDS = (list(range(900, 980)) + list(range(3700900, 3700980)) +
         list(range(3800900, 3800980)) + list(range(4300700, 4300780)) +
         list(range(4400900, 4401140)) + list(range(5000900, 5001140)))
GATE_PER_80 = 1.5

assert HORIZON == 300


def band_of(seed):
    if 900 <= seed <= 979:
        return "confirm0"
    if 3700900 <= seed <= 3700979:
        return "confirm3700000"
    if 3800900 <= seed <= 3800979:
        return "confirm3800000"
    if 4300700 <= seed <= 4300779:
        return "enum1026_s2"
    if 4400900 <= seed <= 4401139:
        return "ds1030_4400000"
    if 5000900 <= seed <= 5001139:
        return "ds1030_5000000"
    raise ValueError(seed)


class H5PBodyAgent(H5Agent, CuriosityAgent):
    """Verbatim mirror of inbox/glm_h5_run_20261114.py's agent composition."""

    def __init__(self, cfg, mode="base", margin=MARGIN_DEFAULT):
        super().__init__(cfg, plan=True, marginal_pricing=True,
                         frontier_pick="cells", sweep_cutoff=0.95,
                         deep_sweep=False, harvest_first=True)
        self._h5_init(mode=mode, margin=margin)

    def reset(self):
        super().reset()
        self._h5_counters_reset()

    def _move_toward(self, pos, tx, ty):
        a = self._h5_move_toward(pos, tx, ty)
        if a is not None:
            return a
        return super()._move_toward(pos, tx, ty)

    def act(self, obs):
        a0 = super().act(obs)
        return self._h5_act(obs, a0)


def run_one(seed, tt):
    """Arm B: mode=u2 (R1/R3 fully on) but NO injection."""
    cfg = perturbed_world("p_body", seed)
    env = ViabilityEnv(cfg)
    ag = H5PBodyAgent(cfg, mode="u2")
    ag.reset()
    obs = env.reset()
    gained = 0.0
    bites = moves = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        # NO h5_inject call -- this is the whole point of the arm.
        a = ag.act(obs)
        if a.kind is ActionType.MOVE:
            moves += 1
        r = env.step(a)
        g = float(r.info.get("energy_gained", 0.0) or 0.0)
        if g > 0:
            bites += 1
            gained += g
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    return {
        "seed": seed, "band": band_of(seed),
        "surv": int(bool(obs.alive)), "death_step": obs.step,
        "end_energy": obs.energy, "gained": gained, "bites": bites,
        "moves": moves, "integrity": obs.integrity,
        "discovered": ag.discovered,
        "r1_blocks": ag.h5_r1_blocks, "r3_fires": ag.h5_r3_fires,
        "r3_guard_block": ag.h5_r3_guard_block, "r3_short": ag.h5_r3_short,
        "inject_new": ag.h5_inject_new,
    }


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    tt = json.loads((ROOT / "inbox" / "glm_h5_timetable_20261114.json")
                    .read_text(encoding="utf-8"))
    base = json.loads((ROOT / "inbox" / "glm_h5_base_20261114.json")
                      .read_text(encoding="utf-8"))
    u2 = json.loads((ROOT / "inbox" / "glm_h5_u2_20261114.json")
                    .read_text(encoding="utf-8"))

    seeds = sorted(SEEDS)
    # --- reconcile A/C against docs/1380 BEFORE trusting anything ---
    cl = sum(1 for s in seeds if u2[str(s)]["surv"] and not base[str(s)]["surv"])
    rg = sum(1 for s in seeds if base[str(s)]["surv"] and not u2[str(s)]["surv"])
    recon = {"closures": cl, "regressions": rg, "net": cl - rg,
             "expected_1380": {"closures": 138, "regressions": 95, "net": 43},
             "match": (cl == 138 and rg == 95)}
    print("A/C reconciliation vs 1380:", json.dumps(recon))
    if not recon["match"]:
        print("RECONCILIATION FAILED -- aborting, results would be untrustworthy")
        return 2

    t0 = time.time()
    rows = []
    for i, s in enumerate(seeds):
        rows.append(run_one(s, tt))
        if (i + 1) % 100 == 0:
            print(f"  {i+1}/{len(seeds)}  {time.time()-t0:.1f}s", flush=True)
    rows.sort(key=lambda r: r["seed"])          # deterministic reduction

    by_seed = {r["seed"]: r for r in rows}
    bands = {}
    for b in ("confirm0", "confirm3700000", "confirm3800000",
              "enum1026_s2", "ds1030_4400000", "ds1030_5000000"):
        bs = [s for s in seeds if band_of(s) == b]
        n = len(bs)
        cl_b = sum(1 for s in bs if by_seed[s]["surv"] and not base[str(s)]["surv"])
        rg_b = sum(1 for s in bs if base[str(s)]["surv"] and not by_seed[s]["surv"])
        net = cl_b - rg_b
        bands[b] = {
            "n": n, "closures": cl_b, "regressions": rg_b, "net": net,
            "net_per_80": net * 80.0 / n,
            "base_alive": sum(base[str(s)]["surv"] for s in bs),
            "B_alive": sum(by_seed[s]["surv"] for s in bs),
            "C_alive": sum(u2[str(s)]["surv"] for s in bs),
            "r1_blocks": sum(by_seed[s]["r1_blocks"] for s in bs),
            "r3_fires": sum(by_seed[s]["r3_fires"] for s in bs),
            "r3_guard_block": sum(by_seed[s]["r3_guard_block"] for s in bs),
        }

    tot_cl = sum(1 for s in seeds if by_seed[s]["surv"] and not base[str(s)]["surv"])
    tot_rg = sum(1 for s in seeds if base[str(s)]["surv"] and not by_seed[s]["surv"])
    dose = sum(r["r1_blocks"] + r["r3_fires"] for r in rows)
    pass_bands = [b for b, v in bands.items() if v["net_per_80"] >= GATE_PER_80]
    neg_bands = [b for b, v in bands.items() if v["net_per_80"] < -GATE_PER_80]

    if dose == 0:
        verdict = "S1_B_no_dose"
    elif len(pass_bands) >= 2 and not neg_bands:
        verdict = "S1_B_gate_passes_multiband"
    elif len(pass_bands) == 1:
        verdict = "S1_B_gate_passes_one"
    else:
        verdict = "S1_B_gate_fails"

    payload = {
        "docs": "1619", "prereg": "docs/1619 (pre-run revision s3)",
        "authorization": "D-2026-11-17-01 item 2",
        "arm_B": "mode=u2 (R1/R3 on), inject=False -- own belief only",
        "reconciliation_AC": recon,
        "n_lives": len(seeds), "horizon": HORIZON,
        "gate_per_80_frozen": GATE_PER_80,
        "total": {"closures": tot_cl, "regressions": tot_rg,
                  "net": tot_cl - tot_rg,
                  "net_per_80": (tot_cl - tot_rg) * 80.0 / len(seeds),
                  "B_alive": sum(r["surv"] for r in rows),
                  "base_alive": sum(base[str(s)]["surv"] for s in seeds),
                  "C_alive": sum(u2[str(s)]["surv"] for s in seeds)},
        "dose_total": dose,
        "bands": bands, "pass_bands": pass_bands, "neg_bands": neg_bands,
        "verdict": verdict,
        "elapsed_s": round(time.time() - t0, 2),
        "rows": rows,
        "limits": "SAME seeds as H5, NEW arm -- NOT two new independent bands; "
                  "independence is layered consistency across six existing bands; "
                  "C (injected) is a CONTROL and its +43 is NOT deployable gain; "
                  "gate +1.5/80 frozen, never lowered; zero-regression criterion "
                  "remains an owner item (1380), net difference is the primary "
                  "criterion as in 1379/1380",
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("TOTAL:", json.dumps(payload["total"]))
    print("dose_total:", dose)
    for b, v in bands.items():
        print(f"  {b:22s} net={v['net']:+4d} per80={v['net_per_80']:+6.2f} "
              f"r1={v['r1_blocks']:5d} r3={v['r3_fires']:5d}")
    print("pass_bands:", pass_bands, "neg_bands:", neg_bands)
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())