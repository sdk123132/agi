"""AC922 large-band paired evaluation (process-parallel, deterministic).

Why this exists (docs/104): marginal pricing gained +0.250 on the seven
registered 80-seed bands but only +0.037 on one held-out 80-seed band
(paired sign test p = 0.42). With 80 seeds per condition the effect is simply
not identified. This driver settles it by running EVERY arm on the SAME fresh
seeds, paired per seed, with n up to several thousand per condition.

It also scans price_scale so we can ask whether the value derived from the
ledger (1.0 = charge only the move surcharge) is special, or whether any
cheaper trip price would do just as well.

Fresh bands start at 400_000 + 20_000 * condition_index; they intersect none
of the registered eval set (0-79), held-out (80-119), SEED_BANDS (0-79 /
500-979 / 50_000-50_079), baseline B (1_000-8_999), baseline C
(100_000-107_999), candidate training (1_000_000+) or calibration (2_000_000+).

Run on ac922:
  cd /home/debian/curiosity_v03/v013check
  python3 scripts/large_band_driver.py --n 3000 --chunk 100 --workers 32

Output: results/curiosity_large_band.json
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

_PLAN[0] = True

CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
# (marginal_pricing, price_scale). v011 is the frozen docs/103 configuration.
ARMS = {
    "v011": (False, 1.0),
    "s050": (True, 0.50),
    "s075": (True, 0.75),
    "s100": (True, 1.00),   # ledger-derived counterfactual price
    "s125": (True, 1.25),
    "s150": (True, 1.50),
}
BAND_BASE = 400_000
BAND_STRIDE = 20_000


def episode(cond: str, seed: int, marginal: bool, scale: float):
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, plan=True, marginal_pricing=marginal,
                        price_scale=scale)
    ag.reset()
    obs = env.reset()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    return obs.alive, obs.step


def work(task):
    """One (condition, seed chunk). Returns aggregate counts only."""
    cond, start, chunk = task
    _PLAN[0] = True  # fork-safe: each worker sets its own module state
    out = {
        "cond": cond, "start": start, "n": chunk,
        "surv": {a: 0 for a in ARMS},
        "steps": {a: 0.0 for a in ARMS},
        "wins": {a: 0 for a in ARMS},
        "losses": {a: 0 for a in ARMS},
    }
    for seed in range(start, start + chunk):
        base = None
        for arm, (mp, sc) in ARMS.items():
            alive, steps = episode(cond, seed, mp, sc)
            out["surv"][arm] += int(alive)
            out["steps"][arm] += steps
            if arm == "v011":
                base = alive
            elif alive and not base:
                out["wins"][arm] += 1
            elif base and not alive:
                out["losses"][arm] += 1
    return out


def ci_and_p(w: int, l: int, n: int):
    """Paired (McNemar-style) rate difference, Wald CI on discordant pairs,
    and a two-sided normal-approximation sign-test p."""
    d = (w - l) / n
    var = max(0.0, (w + l) - (w - l) ** 2 / n)
    se = math.sqrt(var) / n
    z = (w - l) / math.sqrt(w + l) if (w + l) else 0.0
    p = math.erfc(abs(z) / math.sqrt(2.0))
    return d, (d - 1.96 * se, d + 1.96 * se), p


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=3000,
                    help="fresh seeds per condition (default 3000)")
    ap.add_argument("--chunk", type=int, default=100)
    ap.add_argument("--workers", type=int, default=32)
    ap.add_argument("--band-base", type=int, default=BAND_BASE,
                    help="start of the fresh seed bands (default 400000)")
    ap.add_argument("--tag", default="")
    args = ap.parse_args()

    tasks = []
    for i, cond in enumerate(CONDS):
        start0 = args.band_base + i * BAND_STRIDE
        for off in range(0, args.n, args.chunk):
            tasks.append((cond, start0 + off,
                          min(args.chunk, args.n - off)))
    print(f"tasks={len(tasks)} arms={len(ARMS)} seeds/cond={args.n} "
          f"episodes={len(tasks) * args.chunk * len(ARMS)} "
          f"workers={args.workers}", flush=True)

    agg = {c: {"n": 0, "surv": {a: 0 for a in ARMS},
               "steps": {a: 0.0 for a in ARMS},
               "wins": {a: 0 for a in ARMS},
               "losses": {a: 0 for a in ARMS}} for c in CONDS}
    t0 = time.time()
    done = 0
    results = []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(work, t) for t in tasks]
        for f in as_completed(futs):
            results.append(f.result())
            done += 1
            if done % 50 == 0 or done == len(tasks):
                print(f"  {done}/{len(tasks)} chunks  "
                      f"{time.time()-t0:.0f}s", flush=True)
    # deterministic reduction: parallel completion order must not change the
    # floating-point sum of mean_steps (survival counts are integers anyway).
    for r in sorted(results, key=lambda x: (x["cond"], x["start"])):
        a = agg[r["cond"]]
        a["n"] += r["n"]
        for arm in ARMS:
            a["surv"][arm] += r["surv"][arm]
            a["steps"][arm] += r["steps"][arm]
            a["wins"][arm] += r["wins"][arm]
            a["losses"][arm] += r["losses"][arm]

    rows = {}
    total = {a: 0.0 for a in ARMS}
    total_w = {a: 0 for a in ARMS}
    total_l = {a: 0 for a in ARMS}
    print("\n=== per-condition survival ===", flush=True)
    print(f"{'condition':20s} " + " ".join(f"{a:>7s}" for a in ARMS), flush=True)
    for cond in CONDS:
        a = agg[cond]
        n = a["n"]
        rows[cond] = {}
        for arm in ARMS:
            surv = a["surv"][arm] / n
            w, l = a["wins"][arm], a["losses"][arm]
            d, ci, p = ci_and_p(w, l, n)
            rows[cond][arm] = {
                "survival": round(surv, 6),
                "delta": round(d, 6),
                "ci95": [round(x, 6) for x in ci],
                "p_sign": round(p, 6),
                "wins": w, "losses": l,
                "mean_steps": round(a["steps"][arm] / n, 2),
            }
            total[arm] += surv
            total_w[arm] += w
            total_l[arm] += l
        print(f"{cond:20s} "
              + " ".join(f"{rows[cond][x]['survival']:>7.4f}" for x in ARMS),
              flush=True)
    print(f"{'TOTAL':20s} "
          + " ".join(f"{total[x]:>7.4f}" for x in ARMS), flush=True)

    n_all = sum(agg[c]["n"] for c in CONDS)  # 7 x n paired seeds
    print("\n=== paired delta vs v0.11 (pooled over 7 conditions) ===", flush=True)
    summary = {}
    for arm in ARMS:
        if arm == "v011":
            continue
        w, l = total_w[arm], total_l[arm]
        d, ci, p = ci_and_p(w, l, n_all)
        summary[arm] = {"delta_total": round(total[arm] - total["v011"], 6),
                        "paired_delta_avg": round(d, 6),
                        "ci95": [round(x, 6) for x in ci],
                        "wins": w, "losses": l, "p_sign": round(p, 6)}
        print(f"  {arm}: total {total[arm]-total['v011']:+.4f}  "
              f"paired {d:+.5f} 95%CI [{ci[0]:+.5f},{ci[1]:+.5f}]  "
              f"wins/losses {w}/{l}  p={p:.4g}", flush=True)

    out = ROOT / "results" / (f"curiosity_large_band{args.tag}.json")
    out.write_text(json.dumps({
        "version": "0.13-large-band",
        "n_per_condition": args.n,
        "chunk": args.chunk, "workers": args.workers,
        "band_base": args.band_base,
        "bands": {c: [args.band_base + i * BAND_STRIDE,
                      args.band_base + i * BAND_STRIDE + args.n - 1]
                  for i, c in enumerate(CONDS)},
        "arms": {k: list(v) for k, v in ARMS.items()},
        "rows": rows, "totals": total, "paired_summary": summary,
        "elapsed_s": round(time.time() - t0, 1),
    }, indent=2))
    print(f"\nelapsed {time.time()-t0:.0f}s -> {out}")


if __name__ == "__main__":
    main()
