"""Exhaustive (brute-force) audit of the docs/122 theta space.

Why this exists
---------------
docs/122 registered a *hill climb* over five decision constants, which can
only ever report "the optimiser did not find a better theta".  This script
replaces the search with a **complete enumeration** of the registered grid
(11 x 5 x 4 x 4 x 3 = 2640 combos, plus the default theta which the grid
itself cannot represent because 0.95 is not a grid point).

Everything is evaluated on BOTH families on BOTH seed bands, so every claim
below is a two-band claim:

  registered band : source 740000+  target same_density 720000+
  independent band: source 750000+  target same_density 760000+

Records per episode the number of steps survived (0..300), not just the
binary alive flag, so the landscape can be read at a finer resolution while
the registered criterion (alive at 300) stays exactly reproducible.

Outputs (results/):
  l2real_exhaustive_<band>_<family>.npz   steps-survived matrix (n_theta x n_world)
  l2real_exhaustive.json                  all summaries below
  l2real_exhaustive_progress.log          append-only progress

Analysis (all written before the numbers exist):
  A. headroom      best theta on the target family vs default (paired CI)
  B. transfer      source-optimal theta carried to target (paired CI)
  C. sharedness    Spearman(source mean, target mean) over the whole grid
  D. replication   the same three statistics on the independent band, plus
                   per-theta cross-band correlation of the target landscape
  E. main effects  marginal survival by level of each of the five constants
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

_PLAN[0] = True

DOMAINS = {
    "sweep_cutoff": [round(0.5 + 0.1 * i, 1) for i in range(11)],
    "top_k_frontier": [4, 8, 12, 16, 24],
    "field_ratio_cap": [1.5, 3.0, 5.0, 8.0],
    "cal_prior_w": [5.0, 15.0, 30.0, 60.0],
    "forage_est": [0.3, 0.6, 0.9],
}
DEFAULT_THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
                 "field_ratio_cap": 5.0, "cal_prior_w": 30.0,
                 "forage_est": 0.6}
KEYS = list(DOMAINS)

STAGES = [
    ("reg", "source", 740_000, 200),
    ("reg", "same_density", 720_000, 400),
    ("ind", "source", 750_000, 200),
    ("ind", "same_density", 760_000, 400),
]

BOOTSTRAP_ITERS = 20_000
BOOTSTRAP_SEED = 20261105


def grid() -> list[dict]:
    combos = [dict(zip(KEYS, values)) for values in itertools.product(*DOMAINS.values())]
    combos.append(dict(DEFAULT_THETA))          # index 2640 = baseline arm
    return combos


def run_theta(task):
    """One task = one theta on n worlds; returns steps survived per world."""
    idx, theta, kind, base, n = task
    out = np.empty(n, dtype=np.uint16)
    for i in range(n):
        cfg = transfer_world(kind, base + i)
        env = ViabilityEnv(cfg)
        agent = CuriosityAgent(cfg, plan=True, theta=theta)
        agent.reset()
        observation = env.reset()
        steps = 0
        for _ in range(HORIZON):
            if not observation.alive:
                break
            action = agent.act(observation)
            result = env.step(action)
            agent.learn_step(action, result.info, result.observation)
            observation = result.observation
            steps += 1
        out[i] = steps
    return idx, out.tobytes()


def spearman(a: np.ndarray, b: np.ndarray) -> float:
    def rank(x):
        order = np.argsort(x, kind="mergesort")
        ranks = np.empty(len(x), float)
        ranks[order] = np.arange(len(x), dtype=float)
        # average ties
        _, inverse, counts = np.unique(x, return_inverse=True, return_counts=True)
        if np.any(counts > 1):
            sums = np.zeros(len(counts))
            np.add.at(sums, inverse, ranks)
            ranks = (sums / counts)[inverse]
        return ranks
    ra, rb = rank(a), rank(b)
    ra = ra - ra.mean()
    rb = rb - rb.mean()
    denom = np.sqrt((ra ** 2).sum() * (rb ** 2).sum())
    return float((ra * rb).sum() / denom) if denom else 0.0


def paired_ci(diffs: np.ndarray, seed: int = BOOTSTRAP_SEED,
              iters: int = BOOTSTRAP_ITERS) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(diffs), size=(iters, len(diffs)))
    means = diffs[idx].mean(axis=1)
    return float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def paired_stats(a: np.ndarray, b: np.ndarray) -> dict:
    d = a.astype(float) - b.astype(float)
    se = float(d.std(ddof=1) / np.sqrt(len(d))) if len(d) > 1 else float("nan")
    lo, hi = paired_ci(d)
    return {"mean": float(d.mean()), "paired_se": se,
            "ci95": [lo, hi], "ci_lower_gt0": lo > 0.0}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=28)
    ap.add_argument("--stages", default="",
                    help="comma list of stage labels, e.g. reg:source; default all")
    ap.add_argument("--analyze-only", action="store_true")
    ap.add_argument("--out", default="l2real_exhaustive")
    args = ap.parse_args()

    combos = grid()
    log_path = ROOT / "results" / f"{args.out}_progress.log"

    def log(msg: str) -> None:
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    mats: dict[tuple[str, str], np.ndarray] = {}
    todo = [s for s in STAGES
            if not args.stages or f"{s[0]}:{s[1]}" in args.stages.split(",")]

    if not args.analyze_only:
        from multiprocessing import Pool
        for band, family, base, n in todo:
            path = ROOT / "results" / f"{args.out}_{band}_{family}.npz"
            if path.exists():
                mats[(band, family)] = np.load(path)["mat"]
                log(f"skip {band}/{family} (cached {path.name})")
                continue
            mat = np.zeros((len(combos), n), dtype=np.uint16)
            t0 = time.time()
            tasks = ((i, combos[i], family, base, n) for i in range(len(combos)))
            with Pool(args.workers) as pool:
                done = 0
                for idx, raw in pool.imap_unordered(run_theta, tasks, chunksize=1):
                    mat[idx] = np.frombuffer(raw, dtype=np.uint16)
                    done += 1
                    if done % 200 == 0 or done == len(combos):
                        rate = done / max(1e-9, time.time() - t0)
                        eta = (len(combos) - done) / rate
                        log(f"{band}/{family}: {done}/{len(combos)} "
                            f"({rate:.1f}/s, eta {eta/60:.1f} min)")
            np.savez_compressed(path, mat=mat)
            mats[(band, family)] = mat
            log(f"{band}/{family}: done in {(time.time()-t0)/60:.1f} min -> {path.name}")

    # ---------------- analysis ----------------
    def load(band, family):
        if (band, family) in mats:
            return mats[(band, family)]
        return np.load(ROOT / "results" / f"{args.out}_{band}_{family}.npz")["mat"]

    steps = {(b, f): load(b, f) for b, f, *_ in STAGES}
    alive = {k: (v >= HORIZON).mean(axis=1) for k, v in steps.items()}
    mean_steps = {k: v.mean(axis=1) for k, v in steps.items()}

    dflt = len(combos) - 1
    report: dict = {"version": "L2-real-exhaustive", "grid_size": len(combos) - 1,
                    "n_combos_with_default": len(combos),
                    "domains": DOMAINS, "stages": [
                        {"band": b, "family": f, "base": base, "n": n}
                        for b, f, base, n in STAGES]}

    for band in ("reg", "ind"):
        src_a = alive[(band, "source")]
        tgt_a = alive[(band, "same_density")]
        src_s = mean_steps[(band, "source")]
        tgt_s = mean_steps[(band, "same_density")]

        star = int(np.lexsort((np.arange(len(src_a)), -src_s, -src_a))[0])
        best_tgt = int(np.lexsort((np.arange(len(tgt_a)), -tgt_s, -tgt_a))[0])

        tgt_steps = steps[(band, "same_density")]
        tgt_alive_vec = (tgt_steps >= HORIZON).astype(float)
        gain_slice = (tgt_alive_vec - tgt_alive_vec[dflt])[:dflt]

        block = {
            "default": {"theta": combos[dflt],
                        "source_alive": float(src_a[dflt]),
                        "target_alive": float(tgt_a[dflt]),
                        "target_mean_steps": float(tgt_s[dflt])},
            "theta_star_source": {"theta": combos[star],
                                  "source_alive": float(src_a[star]),
                                  "target_alive": float(tgt_a[star]),
                                  "target_rank_pct": float((tgt_a < tgt_a[star]).mean())},
            "transfer": paired_stats(tgt_alive_vec[star], tgt_alive_vec[dflt]),
            "best_target": {"theta": combos[best_tgt],
                            "target_alive": float(tgt_a[best_tgt]),
                            "source_alive": float(src_a[best_tgt]),
                            "source_rank_pct": float((src_a < src_a[best_tgt]).mean())},
            "headroom_vs_default": paired_stats(tgt_alive_vec[best_tgt],
                                                tgt_alive_vec[dflt]),
            "headroom_steps_vs_default": paired_stats(
                tgt_steps[best_tgt].astype(float), tgt_steps[dflt].astype(float)),
            "grid_stats": {
                "source_alive_min": float(src_a.min()), "source_alive_max": float(src_a.max()),
                "target_alive_min": float(tgt_a.min()), "target_alive_max": float(tgt_a.max()),
                "target_alive_mean": float(tgt_a.mean()),
                "target_alive_sd_across_theta": float(tgt_a.std()),
                "source_alive_mean": float(src_a.mean()),
                "n_theta_beating_default_p<0.05": int(
                    ((gain_slice.mean(axis=1) /
                      np.maximum(1e-9, gain_slice.std(axis=1, ddof=1) / np.sqrt(tgt_a.size))) > 1.96).sum()),
            },
            "sharedness_spearman_alive": spearman(src_a[:dflt], tgt_a[:dflt]),
            "sharedness_spearman_steps": spearman(src_s[:dflt], tgt_s[:dflt]),
            "main_effects_target": {}, "main_effects_source": {},
        }
        for k, levels in DOMAINS.items():
            arr = np.array([combos[i][k] for i in range(dflt)], dtype=float)
            block["main_effects_target"][k] = {
                str(v): float(tgt_a[:dflt][arr == v].mean()) for v in levels}
            block["main_effects_source"][k] = {
                str(v): float(src_a[:dflt][arr == v].mean()) for v in levels}
        report[band] = block
        log(f"{band}: star={combos[star]} src={src_a[star]:.3f} "
            f"tgt={tgt_a[star]:.3f} dflt_tgt={tgt_a[dflt]:.3f}")

    # cross-band replication of the landscape itself
    rep = {
        "spearman_target_alive_reg_vs_ind": spearman(alive[("reg", "same_density")][:dflt],
                                                     alive[("ind", "same_density")][:dflt]),
        "spearman_source_alive_reg_vs_ind": spearman(alive[("reg", "source")][:dflt],
                                                     alive[("ind", "source")][:dflt]),
        "spearman_target_steps_reg_vs_ind": spearman(mean_steps[("reg", "same_density")][:dflt],
                                                     mean_steps[("ind", "same_density")][:dflt]),
    }
    d_reg = alive[("reg", "same_density")] - alive[("reg", "same_density")][dflt]
    d_ind = alive[("ind", "same_density")] - alive[("ind", "same_density")][dflt]
    rep["spearman_per_theta_target_gain_reg_vs_ind"] = spearman(d_reg[:dflt], d_ind[:dflt])
    report["replication"] = rep

    # cross-band selection: the only unbiased way to price "pick the best on
    # one band, deploy on another" (within-band max is inflated by selection).
    def sel(selector_band, family, value_band="same_density"):
        a = alive[(selector_band, family)]
        # argmax on selector band, tie-break by mean steps, then stable index
        i = int(np.lexsort((np.arange(len(a)), -mean_steps[(selector_band, family)], -a))[0])
        tgt_steps_v = steps[(value_band, "same_density")]
        vec = (tgt_steps_v >= HORIZON).astype(float)
        st = paired_stats(vec[i], vec[dflt])
        st.update({"theta": combos[i], "selector_band": selector_band,
                   "selected_on": family, "evaluated_on_band": value_band,
                   "selector_alive": float(a[i]),
                   "value_alive": float(vec[i].mean())})
        return st

    report["cross_band"] = {}
    for value_band in ("reg", "ind"):
        selector_band = "ind" if value_band == "reg" else "reg"
        report["cross_band"][f"select_target_on_{selector_band}_eval_{value_band}"] = sel(
            selector_band, "same_density", value_band)
        report["cross_band"][f"select_source_on_{selector_band}_eval_{value_band}"] = sel(
            selector_band, "source", value_band)

    # does source performance predict target performance at all? (slope, R2)
    fits = {}
    for band in ("reg", "ind"):
        x = alive[(band, "source")][:dflt]
        y = alive[(band, "same_density")][:dflt]
        slope, intercept = np.polyfit(x, y, 1)
        pred = slope * x + intercept
        ss_res = ((y - pred) ** 2).sum()
        ss_tot = ((y - y.mean()) ** 2).sum()
        fits[band] = {"slope": float(slope), "intercept": float(intercept),
                      "r2": float(1 - ss_res / ss_tot) if ss_tot else 0.0}
    report["source_to_target_fit"] = fits

    out = ROOT / "results" / f"{args.out}.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    log(f"saved -> {out}")

    # console verdict table
    print("\n== summary ==")
    for band in ("reg", "ind"):
        b = report[band]
        print(f"[{band}] default target {b['default']['target_alive']:.3f}  "
              f"| source* -> target {b['transfer']['mean']:+.4f} "
              f"CI {b['transfer']['ci95']}  "
              f"| best target {b['best_target']['target_alive']:.3f} "
              f"(gain {b['headroom_vs_default']['mean']:+.4f} "
              f"CI {b['headroom_vs_default']['ci95']}) "
              f"| rho(src,tgt) {b['sharedness_spearman_alive']:+.3f}")
    print("replication:", json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()
