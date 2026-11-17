"""docs/1621 -- D5 TRUE exhaustive sweep: margin grid x R1/R3 ablation x 6 bands.

Owner asked "d5 真的尽力了吗?" -- the answer was NO: docs/1620 ran ONE config
(margin=25.0, both mechanisms on) and that config is MIS-CALIBRATED for the
de-injected arm: the R3 guard blocks 98.17% of attempts (32,636 blocks vs 609
fires) because `proj` sums only DISCOVERED resource charge while margin=25.0 was
calibrated in the INJECTED era where the ledger held every resource.

This sweep fills the parameter space (D-2026-11-16-03's definition of "爆破").

Grid (frozen in docs/1621 before running):
  margin in {0,5,10,15,20,25,30,40,60}   (0 = guard off, DIAGNOSTIC ONLY)
  combo  in {both, R1only, R3only, neither}
  R1only/neither do not depend on margin -> run once each.
  Total 9*800 + 9*800 + 800 + 800 = 16,000 lives.

Two reconciliation gates BEFORE trusting anything:
  neither  must equal base bit-for-bit (device self-check)
  both@25  must reproduce docs/1620 bit-for-bit (anchor)

The frozen decision gate stays +1.5/80. Sweeping margin is a PARAMETER search,
NOT a lowering of the decision threshold.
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
sys.path.insert(0, str(ROOT / "inbox"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON  # noqa: E402
from viability_agi.environment import ViabilityEnv, ActionType  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402
from glm_h5_device_20261114 import H5Agent, MARGIN_DEFAULT  # noqa: E402

OUT = ROOT / "results" / "d5_sweep_1621.json"
SEEDS = (list(range(900, 980)) + list(range(3700900, 3700980)) +
         list(range(3800900, 3800980)) + list(range(4300700, 4300780)) +
         list(range(4400900, 4401140)) + list(range(5000900, 5001140)))
MARGINS = (0, 5, 10, 15, 20, 25, 30, 40, 60)
GATE_PER_80 = 1.5
BANDS = ("confirm0", "confirm3700000", "confirm3800000",
         "enum1026_s2", "ds1030_4400000", "ds1030_5000000")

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


class SweepAgent(H5Agent, CuriosityAgent):
    """H5 composition with R1/R3 individually switchable (docs/1621 ablation).

    The inbox device is imported read-only; ablation is done by overriding the
    two branch guards here, not by editing inbox files.
    """

    def __init__(self, cfg, margin, r1_on, r3_on):
        super().__init__(cfg, plan=True, marginal_pricing=True,
                         frontier_pick="cells", sweep_cutoff=0.95,
                         deep_sweep=False, harvest_first=True)
        self._h5_init(mode="u2", margin=margin)
        self.r1_on = bool(r1_on)
        self.r3_on = bool(r3_on)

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
        if not self.r1_on and not self.r3_on:
            return a0                      # neither: pure v0.15
        if self.r1_on and self.r3_on:
            return self._h5_act(obs, a0)   # both: verbatim H5 path
        # single-mechanism arms: reuse the H5 logic but neutralise the other
        branch = (self.last_focus or {}).get("branch", "?") \
            if self.last_focus is not None else "?"
        if not self.r1_on and a0.kind is ActionType.FORAGE and branch == "forage":
            return a0                      # skip R1 gate
        if not self.r3_on and a0.kind is ActionType.REST and branch == "rest_hold":
            return a0                      # skip R3 walk
        return self._h5_act(obs, a0)


def run_one(seed, margin, r1_on, r3_on):
    cfg = perturbed_world("p_body", seed)
    env = ViabilityEnv(cfg)
    ag = SweepAgent(cfg, margin, r1_on, r3_on)
    ag.reset()
    obs = env.reset()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)                    # NO injection: own belief only
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    return {"seed": seed, "surv": int(bool(obs.alive)),
            "death_step": obs.step, "end_energy": obs.energy,
            "r1_blocks": ag.h5_r1_blocks, "r3_fires": ag.h5_r3_fires,
            "r3_guard_block": ag.h5_r3_guard_block}


def score(rows, base):
    by = {r["seed"]: r for r in rows}
    seeds = sorted(by)
    out = {}
    for b in BANDS:
        bs = [s for s in seeds if band_of(s) == b]
        n = len(bs)
        cl = sum(1 for s in bs if by[s]["surv"] and not base[str(s)]["surv"])
        rg = sum(1 for s in bs if base[str(s)]["surv"] and not by[s]["surv"])
        out[b] = {"n": n, "net": cl - rg, "net_per_80": (cl - rg) * 80.0 / n,
                  "closures": cl, "regressions": rg}
    cl = sum(1 for s in seeds if by[s]["surv"] and not base[str(s)]["surv"])
    rg = sum(1 for s in seeds if base[str(s)]["surv"] and not by[s]["surv"])
    passes = [b for b, v in out.items() if v["net_per_80"] >= GATE_PER_80]
    negs = [b for b, v in out.items() if v["net_per_80"] < -GATE_PER_80]
    return {"bands": out, "total_net": cl - rg,
            "total_net_per_80": (cl - rg) * 80.0 / len(seeds),
            "pass_bands": passes, "neg_bands": negs,
            "stable_pass": len(passes) >= 2 and not negs,
            "dose": sum(r["r1_blocks"] + r["r3_fires"] for r in rows)}


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    base = json.loads((ROOT / "inbox" / "glm_h5_base_20261114.json")
                      .read_text(encoding="utf-8"))
    prev = json.loads((ROOT / "results" / "d5_deinject_1619.json")
                      .read_text(encoding="utf-8"))
    prev_by = {r["seed"]: r for r in prev["rows"]}
    seeds = sorted(SEEDS)
    t0 = time.time()
    results = {}

    # --- gate 1: neither must equal base ---
    print("gate1: neither vs base ...", flush=True)
    rows = [run_one(s, 25, False, False) for s in seeds]
    bad = [r["seed"] for r in rows if r["surv"] != base[str(r["seed"])]["surv"]]
    g1 = {"n": len(rows), "mismatch": len(bad), "pass": not bad}
    print("  gate1:", json.dumps(g1), flush=True)
    if bad:
        print("DEVICE SELF-CHECK FAILED -- abort", flush=True)
        OUT.write_text(json.dumps({"gate1": g1, "abort": "device_broken"},
                                  ensure_ascii=False), encoding="utf-8")
        return 2
    results["neither"] = {"margin": None, "score": score(rows, base)}

    # --- gate 2: both@25 must reproduce 1620 ---
    print("gate2: both@25 vs docs/1620 ...", flush=True)
    rows = [run_one(s, 25, True, True) for s in seeds]
    bad2 = [r["seed"] for r in rows
            if r["surv"] != prev_by[r["seed"]]["surv"]
            or r["r1_blocks"] != prev_by[r["seed"]]["r1_blocks"]
            or r["r3_fires"] != prev_by[r["seed"]]["r3_fires"]]
    g2 = {"n": len(rows), "mismatch": len(bad2), "pass": not bad2}
    print("  gate2:", json.dumps(g2), flush=True)
    if bad2:
        print("ANCHOR MISMATCH -- abort", flush=True)
        OUT.write_text(json.dumps({"gate1": g1, "gate2": g2,
                                  "abort": "anchor_mismatch"},
                                 ensure_ascii=False), encoding="utf-8")
        return 3

    # --- R1only (margin-independent) ---
    print("R1only ...", flush=True)
    rows = [run_one(s, 25, True, False) for s in seeds]
    results["R1only"] = {"margin": None, "score": score(rows, base)}
    print("  R1only net:", results["R1only"]["score"]["total_net"], flush=True)

    # --- margin grids for both / R3only ---
    for combo, r1, r3 in (("both", True, True), ("R3only", False, True)):
        for m in MARGINS:
            key = f"{combo}@{m}"
            rr = [run_one(s, m, r1, r3) for s in seeds]
            results[key] = {"margin": m, "score": score(rr, base)}
            sc = results[key]["score"]
            print(f"  {key:14s} net={sc['total_net']:+4d} "
                  f"per80={sc['total_net_per_80']:+6.2f} "
                  f"pass={len(sc['pass_bands'])} neg={len(sc['neg_bands'])} "
                  f"stable={sc['stable_pass']}  [{time.time()-t0:.0f}s]", flush=True)

    # --- verdict ---
    cand = {k: v for k, v in results.items()
            if v["score"]["stable_pass"] and v.get("margin") != 0}
    any_pass = any(v["score"]["pass_bands"] for k, v in results.items()
                   if v.get("margin") != 0)
    if cand:
        verdict = "S1_stable_pass"
    elif any_pass:
        verdict = "S1_some_pass_unstable"
    else:
        verdict = "S1_all_fail"

    payload = {
        "docs": "1621", "prereg": "docs/1621",
        "authorization": "D-2026-11-17-02",
        "purpose": "TRUE exhaustive sweep after owner challenged 1620's single config",
        "gate1_neither_vs_base": g1, "gate2_both25_vs_1620": g2,
        "margins": list(MARGINS), "gate_per_80_frozen": GATE_PER_80,
        "n_lives_total": len(seeds) * (2 + 2 * len(MARGINS)),
        "results": results,
        "stable_pass_configs": sorted(cand),
        "verdict": verdict,
        "elapsed_s": round(time.time() - t0, 1),
        "limits": "margin=0 is guard-off DIAGNOSTIC ONLY, never an adoption "
                  "candidate; same seeds new arms, NOT new independent bands; "
                  "decision gate +1.5/80 never lowered (sweeping margin is a "
                  "parameter search, not a threshold change); isolated peaks "
                  "must be checked against neighbouring margins (1382 precedent)",
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("stable_pass_configs:", sorted(cand))
    print("VERDICT:", verdict)
    print("elapsed:", payload["elapsed_s"], "s")
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())