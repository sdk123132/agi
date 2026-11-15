"""docs/1022 C0a/C0b: zero-drift anchor reproduction, in memory, no overwrite.

C0a: rerun the v0.14 arm on the registered band and compare per-condition
     survival counts with results/curiosity_v014_formal.json; band sum must be
     Fraction(57,16) == 3.5625.
C0b: rerun the v0.11 anchor (CuriosityAgent(cfg, plan=True), the construction
     of scripts/v011_formal.py:32) and compare with
     results/curiosity_v011_formal.json; band sum must be Fraction(241,80) == 3.0125.

Writes results/hf_adop1022_c0.json. Never touches the archives.
Run: .venv/Scripts/python.exe scripts/hf_adop1022_c0.py
"""
import sys, json, time
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from viability_agi.environment import ViabilityEnv, ActionType
from viability_agi.perturbations import perturbed_world, SEED_BANDS

_PLAN[0] = True
CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
KWARGS = {"v014": dict(plan=True, marginal_pricing=True, frontier_pick="cells"),
          "v011": dict(plan=True)}
EXPECT = {"v014": (Fraction(57, 16), "3.5625"),
          "v011": (Fraction(241, 80), "3.0125")}
ARCHIVE = {"v014": "curiosity_v014_formal.json",
           "v011": "curiosity_v011_formal.json"}


def run(task):
    cond, seed, arm = task
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **KWARGS[arm])
    ag.reset()
    obs = env.reset()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    return dict(cond=cond, seed=seed, arm=arm, surv=int(bool(obs.alive)))


def check(arm, rows):
    arch = json.loads((ROOT / "results" / ARCHIVE[arm]).read_text(encoding="utf-8"))
    per_cond, mism = {}, []
    for c in CONDS:
        surv = sum(r["surv"] for r in rows if r["cond"] == c)
        old = arch["conds"][c]["cur_surv"]
        per_cond[c] = {"surv": surv, "archive": old, "match": surv == old}
        if surv != old:
            mism.append(f"{c}|{surv}!={old}")
    total = sum(Fraction(per_cond[c]["surv"], 80) for c in CONDS)
    want, want_s = EXPECT[arm]
    return {"per_cond": per_cond, "mismatched": mism,
            "sum_fraction": f"{total.numerator}/{total.denominator}",
            "sum_float": float(total),
            "sum_matches": total == want,
            "expected_fraction": f"{want.numerator}/{want.denominator}",
            "expected_float_str": want_s,
            "archive_total_float": arch.get("total_v014", arch.get("total_curiosity")),
            "pass": (not mism) and total == want}


def main():
    t0 = time.time()
    out = {}
    for arm in ("v014", "v011"):
        tasks = [(c, s, arm) for c in CONDS for s in SEED_BANDS[c]]
        with Pool(3) as pool:
            rows = pool.map(run, tasks, chunksize=4)
        rows.sort(key=lambda r: (r["cond"], r["seed"]))
        out[arm] = check(arm, rows)
        print(f"-- C0 {arm}: pass={out[arm]['pass']} "
              f"sum={out[arm]['sum_float']:.4f} "
              f"({out[arm]['sum_fraction']}) mismatched={out[arm]['mismatched']}")
    out["elapsed_s"] = time.time() - t0
    out["c0_pass"] = out["v014"]["pass"] and out["v011"]["pass"]
    dst = ROOT / "results/hf_adop1022_c0.json"
    dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("Saved ->", dst)
    return 0 if out["c0_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
