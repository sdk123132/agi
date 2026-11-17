"""docs/1627 -- V-A adoption confirmation on TWO NEW bands N/O.

Discovery bands J/K (1624) are NOT confirmation bands. Frozen criteria:
paired bootstrap CI (2000 resamples, seed 12345) excludes 0 positively on BOTH
bands AND lost == 0 on both (zero-regression is V-A's load-bearing property).
"""
from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from viability_agi.environment import ViabilityEnv, ActionType  # noqa: E402
from viability_agi.episode import make_world  # noqa: E402
from invariant_chain_agent import InvariantChainAgent  # noqa: E402

OUT = ROOT / "results" / "va_confirm_1627.json"
BANDS = {"N": list(range(6700000, 6700200)),
         "O": list(range(6750000, 6750200))}
HORIZON = 300


def run_one(seed, guard):
    cfg = make_world(seed)
    env = ViabilityEnv(cfg)
    flags = {"out_energy_guard": True, "out_guard_margin": 10.0} if guard else {}
    ag = InvariantChainAgent(cfg, precision="mean", certify=True, n_poly=32,
                             **flags)
    ag.reset()
    obs = env.reset()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        headroom_ok = obs.energy < cfg.max_energy
        sr = env.step(a)
        if a.kind == ActionType.FORAGE:
            eid = sr.info.get("consumed_resource_id")
            gain = float(sr.info.get("energy_gained", 0.0) or 0.0)
            ag.bite(tuple(obs.position), eid is not None, eid, obs.step, gain,
                    headroom_ok)
        obs = sr.observation
        if sr.done:
            break
    return {"seed": seed, "surv": int(bool(obs.alive)),
            "guard_block": ag.n_out_guard_block}


def boot_ci(diffs, n_boot=2000, seed=12345):
    rng = random.Random(seed)
    n = len(diffs)
    means = sorted(sum(diffs[rng.randrange(n)] for _ in range(n)) / n
                   for _ in range(n_boot))
    return (means[int(0.025 * n_boot)], means[int(0.975 * n_boot)])


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    t0 = time.time()
    stats = {}
    rows = {}
    for b, seeds in BANDS.items():
        base = {r["seed"]: r for r in (run_one(s, False) for s in seeds)}
        var = {r["seed"]: r for r in (run_one(s, True) for s in seeds)}
        rows[b] = {"base": list(base.values()), "VA": list(var.values())}
        diffs = [var[s]["surv"] - base[s]["surv"] for s in seeds]
        lo, hi = boot_ci(diffs)
        g = sum(1 for d in diffs if d > 0)
        l = sum(1 for d in diffs if d < 0)
        stats[b] = {"n": len(seeds), "net": sum(diffs), "gained": g, "lost": l,
                    "ci_lo": lo, "ci_hi": hi, "positive": lo > 0,
                    "base_alive": sum(base[s]["surv"] for s in seeds),
                    "va_alive": sum(var[s]["surv"] for s in seeds),
                    "guard_block": sum(var[s]["guard_block"] for s in seeds)}
        print(f"band{b} net={sum(diffs):+d} g={g} l={l} "
              f"CI=[{lo:+.4f},{hi:+.4f}] pos={lo>0} [{time.time()-t0:.0f}s]",
              flush=True)

    both_pos = all(stats[b]["positive"] for b in BANDS)
    zero_reg = all(stats[b]["lost"] == 0 for b in BANDS)
    if both_pos and zero_reg:
        verdict = "S1_adopted_optional"
    elif both_pos:
        verdict = "S1_repro_with_regression"
    else:
        verdict = "S1_repro_fail"

    payload = {"docs": "1627", "prereg": "docs/1627",
               "authorization": "D-2026-11-17-03 item 2",
               "bands": {k: [v[0], v[-1]] for k, v in BANDS.items()},
               "stats": stats, "verdict": verdict,
               "elapsed_s": round(time.time() - t0, 1), "rows": rows,
               "limits": "confirmation bands N/O distinct from discovery J/K; "
                         "InvariantChainAgent + make_world single phase n_poly=32; "
                         "adoption form default-off optional, src pure function "
                         "with zero wiring; no default switch, no p_body extrapolation"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())