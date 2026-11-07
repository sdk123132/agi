"""docs/240: does the raw entity set carry a linear signal about future energy change?

Six source-family lives, ten observation-only features, label = energy(t+5)-energy(t),
leave-one-life-out OLS. No training, no new bands.

output: results/entity_signal_probe_20261107.json
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "scripts", "src"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

FAMILY = "sparse_mid6"
SEEDS = [950_100 + i for i in range(6)]
H = 5


def entity_features(obs) -> list[float]:
    px, py = obs.position
    res = list(obs.visible_resources)
    haz = list(obs.visible_hazards)

    def dist(e):
        return float(np.hypot(e.x - px, e.y - py))

    d_res = [dist(e) for e in res]
    d_haz = [dist(e) for e in haz]
    near = min(res, key=dist) if res else None
    feats = [
        float(len(res)),
        float(min(d_res)) if d_res else -1.0,
        float(near.remaining_energy) if near is not None and near.remaining_energy is not None else -1.0,
        float(np.mean([e.remaining_energy for e in res if e.remaining_energy is not None]))
        if any(e.remaining_energy is not None for e in res) else -1.0,
        float(len(haz)),
        float(min(d_haz)) if d_haz else -1.0,
        float((near.x - px) / (dist(near) + 1e-9)) if near is not None else 0.0,
        float((near.y - py) / (dist(near) + 1e-9)) if near is not None else 0.0,
        float(obs.energy),
        float(obs.integrity),
    ]
    return feats


def collect(seed: int):
    from viability_agi.environment import ViabilityEnv
    from viability_agi.perturbations import transfer_world
    from scripts.curiosity_exploration import CuriosityAgent
    import l2real_neural_transfer as R

    class Null:
        def __init__(self):
            from neural_carrier import NeuralCarrier
            self._c = NeuralCarrier(seed=7, lr=0.0)

        def predict(self, x):
            return self._c.predict(x)

        def train_step(self, x, y, w):
            return 0.0

    cfg = transfer_world(FAMILY, seed)
    hook = R.make_hook(Null(), {})
    agent = CuriosityAgent(cfg, plan=True, theta=dict(R.THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    trail = []
    for _ in range(R.HORIZON):
        if not obs.alive:
            break
        trail.append((entity_features(obs), float(obs.energy), int(obs.step)))
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
    X, y, steps = [], [], []
    for i in range(len(trail) - H):
        energy_now = trail[i][1]
        energy_next = None
        t0 = trail[i][2]
        for j in range(i + 1, len(trail)):
            if trail[j][2] - t0 >= H:
                energy_next = trail[j][1]
                break
        if energy_next is None:
            continue
        X.append(trail[i][0])
        y.append(energy_next - energy_now)
        steps.append(trail[i][2])
    return np.asarray(X, float), np.asarray(y, float), len(trail)


def r2(y, pred):
    ss_res = float(np.sum((y - pred) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    return 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")


def main() -> int:
    lives = []
    for s in SEEDS:
        X, y, n_steps = collect(s)
        lives.append({"seed": s, "steps": n_steps, "n_samples": len(y)})
        lives[-1]["_X"], lives[-1]["_y"] = X, y

    oos = []
    variants = {"own_state(2)": [8, 9], "entities(8)": list(range(8)), "all(10)": list(range(10))}
    variant_scores = {}
    for name, cols in variants.items():
        scores = []
        for i in range(len(lives)):
            tr = [l for j, l in enumerate(lives) if j != i]
            te = lives[i]
            Xtr = np.vstack([l["_X"] for l in tr])[:, cols]
            ytr = np.concatenate([l["_y"] for l in tr])
            A = np.hstack([Xtr, np.ones((len(Xtr), 1))])
            coef, *_ = np.linalg.lstsq(A, ytr, rcond=None)
            Ate = np.hstack([te["_X"][:, cols], np.ones((len(te["_X"]), 1))])
            scores.append(r2(te["_y"], Ate @ coef))
        variant_scores[name] = {"folds": scores, "mean": float(np.mean(scores))}
    for i in range(len(lives)):
        tr = [l for j, l in enumerate(lives) if j != i]
        te = lives[i]
        Xtr = np.vstack([l["_X"] for l in tr])
        ytr = np.concatenate([l["_y"] for l in tr])
        A = np.hstack([Xtr, np.ones((len(Xtr), 1))])
        coef, *_ = np.linalg.lstsq(A, ytr, rcond=None)
        Ate = np.hstack([te["_X"], np.ones((len(te["_X"]), 1))])
        oos.append(r2(te["_y"], Ate @ coef))

    Xall = np.vstack([l["_X"] for l in lives])
    yall = np.concatenate([l["_y"] for l in lives])
    A = np.hstack([Xall, np.ones((len(Xall), 1))])
    coef, *_ = np.linalg.lstsq(A, yall, rcond=None)
    r2_in = r2(yall, A @ coef)

    mean_oos = float(np.mean(oos))
    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "registry": "docs/240",
        "design": {"family": FAMILY, "seeds": SEEDS, "horizon_label": H,
                   "features": 10, "note": "observation-only features, label = energy delta"},
        "lives": [{k: v for k, v in l.items() if not k.startswith("_")} for l in lives],
        "n_samples": int(len(yall)),
        "r2_in_sample": r2_in,
        "r2_leave_one_life_out": oos,
        "r2_oos_mean": mean_oos,
        "variant_leave_one_life_out": variant_scores,
        "P1_threshold": 0.10,
        "P1_pass": bool(mean_oos >= 0.10),
        "verdict": ("raw entity set carries linear signal" if mean_oos >= 0.10
                    else "no linear signal in raw entity set"),
    }
    out = ROOT / "results" / "entity_signal_probe_20261107.json"
    if out.exists():
        print("existing result kept; writing variants to a new file", file=sys.stderr)
        out = ROOT / "results" / "entity_signal_variants_20261107.json"
    if out.exists():
        print("REFUSING to overwrite", out, file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("samples", len(yall), "in-sample R2", round(r2_in, 4))
    print("leave-one-life-out R2", [round(v, 4) for v in oos], "mean", round(mean_oos, 4))
    for name, s in variant_scores.items():
        print(f"  variant {name:14s} mean {s['mean']:+.4f}  folds {[round(v,3) for v in s['folds']]}")
    print("P1 (>=", payload["P1_threshold"], "):", payload["P1_pass"], "|", payload["verdict"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
