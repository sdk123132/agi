"""v0.12 experiment: room_walk (move toward known food when the tank is too
full for the chain to price a meal) vs v0.11 rest_hold.

Both arms run the SAME code with one flag; default False must reproduce the
v0.11 baseline (total 3.013) exactly.

Run: .venv\\Scripts\\python.exe scripts\\v012_room_walk.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN  # noqa: E402
from scripts.floor_feasibility import oracle_episode  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import SEED_BANDS, perturbed_world  # noqa: E402

_PLAN[0] = True
CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")


def episode(cond, seed, room_walk, arm):
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    if arm == "oracle":
        return oracle_episode(env)["survived"]
    ag = CuriosityAgent(cfg, plan=True, room_walk=room_walk)
    ag.reset()
    obs = env.reset()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    return obs.alive


def main() -> None:
    rows = {}
    tot = {"off": 0.0, "on": 0.0, "oracle": 0.0}
    print(f"{'condition':20s} {'v0.11':>7s} {'room_walk':>10s} {'delta':>7s} "
          f"{'oracle':>7s}")
    for cond in CONDS:
        band = list(SEED_BANDS[cond])
        n = len(band)
        off = sum(episode(cond, s, False, "curiosity") for s in band) / n
        on = sum(episode(cond, s, True, "curiosity") for s in band) / n
        orc = sum(episode(cond, s, False, "oracle") for s in band) / n
        rows[cond] = {"v011": off, "room_walk": on, "oracle": orc, "n": n}
        tot["off"] += off
        tot["on"] += on
        tot["oracle"] += orc
        print(f"{cond:20s} {off:>7.3f} {on:>10.3f} {on-off:>+7.3f} {orc:>7.3f}",
              flush=True)
    print("-" * 55)
    print(f"{'TOTAL':20s} {tot['off']:>7.3f} {tot['on']:>10.3f} "
          f"{tot['on']-tot['off']:>+7.3f} {tot['oracle']:>7.3f}")

    out = ROOT / "results" / "curiosity_v012_room_walk.json"
    out.write_text(json.dumps({"version": "0.12-experiment",
                               "what": "room_walk on/off, 7x80",
                               "rows": rows, "totals": tot}, indent=2))
    print(f"\nSaved → {out}")


if __name__ == "__main__":
    main()
