"""docs/242: does a representation learned on the source family transfer to targets?

Stage 1 (prediction level only). Features = the 10 observation features from
docs/240, label = energy(t+5)-energy(t). Representation = PCA to 8 dims (closed
form). Head = ridge (lambda fixed at 1.0). Three arms on identical eval lives:
transfer / scratch / random-projection.

output: results/representation_transfer_stage1_20261107.json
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

sys.path.insert(0, str(ROOT / "scripts"))
from _scratch_240_entity_signal import collect  # noqa: E402

SRC_FAMILY, SRC_SEEDS = "sparse_mid6", [950_100 + i for i in range(40)]
TARGETS = [("A", "sense_long", 949_100), ("A", "sparse_short6", 949_100),
           ("B", "sense_long", 949_600), ("B", "sparse_short6", 949_600)]
N_TGT = 20
DIM = 8
LAM = 1.0
RANDOM_SEED = 20261107


def r2(y, pred):
    ss_res = float(np.sum((y - pred) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    return 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")


def pca_fit(X, dim):
    mu = X.mean(axis=0)
    Xc = X - mu
    _, _, vt = np.linalg.svd(Xc, full_matrices=False)
    return mu, vt[:dim].T


def pca_apply(mu, W, X):
    return (X - mu) @ W


def ridge_fit(Z, y, lam):
    Z1 = np.hstack([Z, np.ones((len(Z), 1))])
    A = Z1.T @ Z1 + lam * np.eye(Z1.shape[1])
    A[-1, -1] -= lam          # do not penalise the intercept
    return np.linalg.solve(A, Z1.T @ y)


def ridge_pred(coef, Z):
    return np.hstack([Z, np.ones((len(Z), 1))]) @ coef


def gather(seeds, family=None):
    Xs, ys = [], []
    for s in seeds:
        X, y, _ = collect(s) if family is None else collect_for(family, s)
        if len(y):
            Xs.append(X)
            ys.append(y)
    return np.vstack(Xs), np.concatenate(ys)


def main() -> int:
    # source data (its own family)
    Xs, ys = [], []
    for s in SRC_SEEDS:
        X, y, _ = collect(s)
        if len(y):
            Xs.append(X)
            ys.append(y)
    Xsrc, ysrc = np.vstack(Xs), np.concatenate(ys)
    mu_s, W_s = pca_fit(Xsrc, DIM)

    out = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "registry": "docs/242",
        "design": {"source_family": SRC_FAMILY, "source_lives": len(SRC_SEEDS),
                   "dim": DIM, "lambda": LAM, "n_target_lives": N_TGT,
                   "label": "energy delta over 5 steps", "features": 10},
        "source_samples": int(len(ysrc)),
        "targets": {},
    }

    rng = np.random.default_rng(RANDOM_SEED)
    W_rand, _ = np.linalg.qr(rng.normal(size=(10, DIM)))

    for band, fam, base in TARGETS:
        seeds = [base + i for i in range(N_TGT)]
        fit_seeds, eval_seeds = seeds[: N_TGT // 2], seeds[N_TGT // 2:]
        Xf, yf = [], []
        Xe, ye = [], []
        for s in fit_seeds:
            X, y, _ = collect_family(fam, s)
            if len(y):
                Xf.append(X); yf.append(y)
        for s in eval_seeds:
            X, y, _ = collect_family(fam, s)
            if len(y):
                Xe.append(X); ye.append(y)
        Xf, yf = np.vstack(Xf), np.concatenate(yf)
        Xe, ye = np.vstack(Xe), np.concatenate(ye)

        arms = {}
        # transfer: source PCA, head on target-fit lives
        Zf = pca_apply(mu_s, W_s, Xf)
        Ze = pca_apply(mu_s, W_s, Xe)
        arms["transfer"] = r2(ye, ridge_pred(ridge_fit(Zf, yf, LAM), Ze))
        # scratch: PCA on the same target-fit lives
        mu_t, W_t = pca_fit(Xf, DIM)
        arms["scratch"] = r2(ye, ridge_pred(ridge_fit(pca_apply(mu_t, W_t, Xf), yf, LAM),
                                            pca_apply(mu_t, W_t, Xe)))
        # random projection
        arms["random"] = r2(ye, ridge_pred(ridge_fit(Xf @ W_rand, yf, LAM), Xe @ W_rand))

        best_rival = max(arms["scratch"], arms["random"])
        out["targets"][f"{band}|{fam}"] = {
            "fit_lives": len(fit_seeds), "eval_lives": len(eval_seeds),
            "fit_samples": int(len(yf)), "eval_samples": int(len(ye)),
            "r2": arms,
            "margin_over_best_rival": arms["transfer"] - best_rival,
            "T1_pass_cell": bool(arms["transfer"] - best_rival >= 0.05),
        }

    cells = out["targets"].values()
    out["T1"] = {
        "criterion": "transfer - max(scratch, random) >= 0.05 on BOTH families",
        "pass": all(c["T1_pass_cell"] for c in cells),
        "cells_passing": sum(1 for c in cells if c["T1_pass_cell"]),
        "cells_total": len(cells),
    }
    out["verdict"] = ("representation transfers at prediction level" if out["T1"]["pass"]
                      else "no prediction-level transfer")

    path = ROOT / "results" / "representation_transfer_stage1_20261107.json"
    if path.exists():
        print("REFUSING to overwrite", path, file=sys.stderr)
        return 2
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    for k, v in out["targets"].items():
        print(f"{k:22s} transfer={v['r2']['transfer']:+.3f} scratch={v['r2']['scratch']:+.3f} "
              f"random={v['r2']['random']:+.3f} margin={v['margin_over_best_rival']:+.3f} "
              f"pass={v['T1_pass_cell']}")
    print("T1", out["T1"], "->", out["verdict"])
    return 0


def collect_family(family, seed):
    """Same as docs/240 collect() but for an arbitrary family."""
    from viability_agi.environment import ViabilityEnv
    from viability_agi.perturbations import transfer_world
    from scripts.curiosity_exploration import CuriosityAgent
    import l2real_neural_transfer as R
    from _scratch_240_entity_signal import entity_features
    from scripts.neural_carrier import NeuralCarrier

    class Null:
        def __init__(self):
            self._c = NeuralCarrier(seed=7, lr=0.0)

        def predict(self, x):
            return self._c.predict(x)

        def train_step(self, x, y, w):
            return 0.0

    cfg = transfer_world(family, seed)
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
    X, y = [], []
    for i in range(len(trail) - 1):
        t0 = trail[i][2]
        nxt = None
        for j in range(i + 1, len(trail)):
            if trail[j][2] - t0 >= 5:
                nxt = trail[j][1]
                break
        if nxt is None:
            continue
        X.append(trail[i][0])
        y.append(nxt - trail[i][1])
    return np.asarray(X, float), np.asarray(y, float), len(trail)


if __name__ == "__main__":
    raise SystemExit(main())
