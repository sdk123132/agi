"""docs/227 probe: does the decision interface react to the frozen linear solution?

Three arms on the same worlds:
  null       NeuralCarrier(seed=7, lr=0.0), never trained  (docs/195 null arm)
  frozen_ols 11 slopes + intercept from results/ols_frozen_20261107.json, md5-checked
  constant0  predict() -> 0.0                              (docs/191 Frozen)

Cells: 2 target families x 2 bands x 200 seeds = 800 lives per arm, 2400 total.
Primary metric is exactly the registered one: per-step action differences against
constant0, divided by compared steps. Secondary (diagnostic only, not a criterion):
first divergent step, because once trajectories diverge every later step differs.

usage: python interface_probe.py [--smoke] [--workers N]
output: results/interface_probe_20261107.json
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import datetime
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "scripts", "src"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

COEF_FILE = ROOT / "results" / "ols_frozen_20261107.json"
EXPECT_MD5 = "462d653e3f31033348a15ffc608335d4"
FAMILIES = ["sense_long", "sparse_short6"]
BANDS = {"A": 949_100, "B": 949_600}
N = 200
ARMS = ("null", "frozen_ols", "constant0")


def load_coef():
    d = json.loads(COEF_FILE.read_text(encoding="utf-8"))
    vec = [float(c) for c in d["coef_vector"]]
    blob = json.dumps([round(c, 12) for c in vec]).encode()
    md5 = hashlib.md5(blob).hexdigest()
    if md5 != EXPECT_MD5:
        raise SystemExit(f"coefficient md5 mismatch: {md5} != {EXPECT_MD5}")
    return {"slopes": vec[:11], "intercept": vec[11], "md5": md5}


class OLS:
    def __init__(self, coef):
        self.s = np.asarray(coef["slopes"], dtype=float)
        self.b = float(coef["intercept"])

    def predict(self, x):
        return float(np.dot(self.s, np.asarray(x, dtype=float)[:11]) + self.b)

    def train_step(self, x, y, w):
        return 0.0


class Constant0:
    def predict(self, x):
        return 0.0

    def train_step(self, x, y, w):
        return 0.0


class Null:
    def __init__(self):
        from neural_carrier import NeuralCarrier
        self._c = NeuralCarrier(seed=7, lr=0.0)

    def predict(self, x):
        return self._c.predict(x)

    def train_step(self, x, y, w):
        return 0.0


def run(carrier, cfg, record: bool):
    import l2real_neural_transfer as R
    from viability_agi.environment import ViabilityEnv
    from scripts.curiosity_exploration import CuriosityAgent

    hook = R.make_hook(carrier, {})
    agent = CuriosityAgent(cfg, plan=True, theta=dict(R.THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    acts = []
    steps = 0
    for _ in range(R.HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if record:
            acts.append(str(a))
    return {"steps": steps, "meals": float(agent.census.get("forage", 0)),
            "acts": acts if record else None}


def one_cell(task):
    band, family, seed = task
    from viability_agi.perturbations import transfer_world
    cfg = transfer_world(family, seed)
    out = {"band": band, "family": family, "seed": seed}
    out["null"] = run(Null(), cfg, record=False)
    out["constant0"] = run(Constant0(), cfg, record=True)
    out["frozen_ols"] = run(OLS(load_coef()), cfg, record=True)
    return out


def main() -> int:
    smoke = "--smoke" in sys.argv
    workers = 1
    if "--workers" in sys.argv:
        workers = int(sys.argv[sys.argv.index("--workers") + 1])
    n = 2 if smoke else N

    t0 = time.time()
    coef = load_coef()
    tasks = [(b, f, base + i) for b, base in BANDS.items()
             for f in FAMILIES for i in range(n)]
    if smoke:
        rows = [one_cell(t) for t in tasks]
    else:
        with Pool(workers) as pool:
            rows = pool.map(one_cell, tasks, chunksize=4)

    compared = diff = 0
    first_div = []
    meals = {"null": [], "frozen_ols": [], "constant0": []}
    for r in rows:
        a, b = r["frozen_ols"], r["constant0"]
        k = min(len(a["acts"]), len(b["acts"]))
        compared += k
        d = [i for i in range(k) if a["acts"][i] != b["acts"][i]]
        diff += len(d)
        first_div.append(d[0] if d else None)
        for arm in meals:
            meals[arm].append(r[arm]["meals"])

    def paired(x, y):
        arr = np.asarray(x, float) - np.asarray(y, float)
        rng = np.random.default_rng(20261107)
        idx = rng.integers(0, len(arr), size=(20000, len(arr)))
        m = arr[idx].mean(axis=1)
        return {"delta": float(arr.mean()),
                "ci": [float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))]}

    change_rate = diff / compared if compared else float("nan")
    per_cell = {}
    for b in BANDS:
        for f in FAMILIES:
            sel = [r for r in rows if r["band"] == b and r["family"] == f]
            c = t = 0
            for r in sel:
                k = min(len(r["frozen_ols"]["acts"]), len(r["constant0"]["acts"]))
                t += k
                c += sum(1 for i in range(k)
                         if r["frozen_ols"]["acts"][i] != r["constant0"]["acts"][i])
            per_cell[f"{b}|{f}"] = {"lives": len(sel), "compared_steps": t,
                                    "changed_steps": c,
                                    "change_rate": (c / t if t else float("nan"))}

    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "registry": "docs/227",
        "smoke": smoke,
        "coef": {"md5": coef["md5"], "n_params": len(coef["slopes"]) + 1},
        "design": {"families": FAMILIES, "bands": BANDS, "seeds_per_cell": n,
                   "arms": list(ARMS), "lives": len(rows) * 3},
        "action_change_rate": change_rate,
        "changed_steps": diff, "compared_steps": compared,
        "per_cell": per_cell,
        "diagnostics": {
            "lives_diverging": sum(1 for x in first_div if x is not None),
            "lives_total": len(first_div),
            "median_first_divergence_step": (float(np.median([x for x in first_div
                                                              if x is not None]))
                                             if any(x is not None for x in first_div) else None),
            "note": "secondary only; the registered metric is action_change_rate",
        },
        "meals": {k: float(np.mean(v)) for k, v in meals.items()},
        "delta_meals_frozen_vs_null": paired(meals["frozen_ols"], meals["null"]),
        "rows": rows if smoke else None,
        "seconds": round(time.time() - t0, 1),
    }
    out = ROOT / "results" / ("interface_probe_smoke_20261107.json" if smoke
                              else "interface_probe_20261107.json")
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"change_rate={change_rate:.4f} ({diff}/{compared}) "
          f"lives_diverging={payload['diagnostics']['lives_diverging']}/{len(first_div)}")
    for k, v in per_cell.items():
        print(f"  {k:22s} rate={v['change_rate']:.4f} steps={v['compared_steps']}")
    print("meals", payload["meals"], "delta", payload["delta_meals_frozen_vs_null"])
    print("seconds", payload["seconds"], "->", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
