"""docs/1010 zero-drift gate for the marginal_frontier flag.

Adding marginal_frontier (default False) must NOT change the default branch.
Run the v0.11 default config and the v0.14 explicit config on the 7x80
registered bands and compare per-condition survival counts to the stored
formal artifacts. Writes a NEW file; never overwrites the formal artifacts.

Run: .venv/Scripts/python.exe scripts/_mf_zero_drift.py
"""
import sys, json
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world, SEED_BANDS

_PLAN[0] = True
CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
ARMS = {
    "v011": dict(plan=True),
    "v014": dict(plan=True, marginal_pricing=True, frontier_pick="cells"),
}


def run(task):
    cond, seed, arm = task
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **ARMS[arm])
    ag.reset()
    obs = env.reset()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    return (cond, seed, arm, int(bool(obs.alive)))


def main() -> int:
    tasks = [(c, s, a) for a in ARMS for c in CONDS for s in SEED_BANDS[c]]
    with Pool(6) as pool:
        rows = pool.map(run, tasks, chunksize=4)
    rows.sort(key=lambda r: (r[0], r[1], r[2]))  # deterministic reduction

    ref = {
        "v011": json.load(open(ROOT / "results/curiosity_v011_formal.json", encoding="utf-8")),
        "v014": json.load(open(ROOT / "results/curiosity_v014_formal.json", encoding="utf-8")),
    }
    refkey = {"v011": "curiosity", "v014": "v014"}
    out = {"gate": "marginal_frontier default-off zero-drift", "arms": {}}
    all_ok = True
    for arm in ARMS:
        counts = {c: 0 for c in CONDS}
        for c, s, a, surv in rows:
            if a == arm:
                counts[c] += surv
        total = 0.0
        per = {}
        for c in CONDS:
            rate = counts[c] / len(SEED_BANDS[c])
            exp = ref[arm]["conds"][c][refkey[arm]]
            ok = abs(rate - exp) < 1e-9
            all_ok = all_ok and ok
            per[c] = {"got": rate, "expected": exp, "surv": counts[c], "match": ok}
            total += rate
        out["arms"][arm] = {"total": total, "conds": per}
        print(f"{arm}: total={total:.4f} expected="
              f"{ref[arm].get('total_curiosity', ref[arm].get('total_v014')):.4f} "
              f"all_match={all(p['match'] for p in per.values())}")
        for c in CONDS:
            if not per[c]["match"]:
                print(f"  MISMATCH {c}: got {per[c]['got']} exp {per[c]['expected']}")
    out["all_match"] = all_ok
    dst = ROOT / "results/mf_zero_drift.json"
    dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("ALL_MATCH", all_ok, "->", dst)
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())