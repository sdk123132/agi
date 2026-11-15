"""Locate the price_scale optimum on a THIRD independent large seed band.

docs/104: two 3000-seed/condition bands agree that relaxing the trip price
helps, and that the ledger-derived value (scale = 1.0, charge exactly the move
surcharge) is FAR from optimal: 0.50 is better on both. So the "correct
counterfactual cost" story is wrong; this looks like an exploration-budget
knob.  Where is its peak? A wide plateau would mean a robust budget
relaxation; a sharp interior spike would mean a tuned constant. scale = 0.0
is known to collapse (registered-band total 2.100), so the peak is interior.

Third fresh band starts at 800_000, disjoint from the 400k / 600k large bands
and every reserved band in the project.

Run on ac922:
  cd /home/debian/curiosity_v03/v013check
  python3 scripts/low_scale_scan.py --n 1500 --chunk 100 --workers 48
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.large_band_driver import (  # noqa: E402
    BAND_STRIDE, CONDS, ci_and_p, episode,
)
from scripts.curiosity_exploration import _PLAN  # noqa: E402

_PLAN[0] = True

ARMS = {
    "v011": (False, 1.0),
    "s010": (True, 0.10),
    "s020": (True, 0.20),
    "s030": (True, 0.30),
    "s040": (True, 0.40),
    "s050": (True, 0.50),
    "s060": (True, 0.60),
}
BAND_BASE = 800_000


def work(task):
    cond, start, chunk = task
    _PLAN[0] = True
    out = {"cond": cond, "start": start, "n": chunk,
           "surv": {a: 0 for a in ARMS},
           "wins": {a: 0 for a in ARMS}, "losses": {a: 0 for a in ARMS}}
    for seed in range(start, start + chunk):
        base = None
        for arm, (mp, sc) in ARMS.items():
            alive, _ = episode(cond, seed, mp, sc)
            out["surv"][arm] += int(alive)
            if arm == "v011":
                base = alive
            elif alive and not base:
                out["wins"][arm] += 1
            elif base and not alive:
                out["losses"][arm] += 1
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1500)
    ap.add_argument("--chunk", type=int, default=100)
    ap.add_argument("--workers", type=int, default=48)
    args = ap.parse_args()

    tasks = [(c, BAND_BASE + i * BAND_STRIDE + off,
              min(args.chunk, args.n - off))
             for i, c in enumerate(CONDS)
             for off in range(0, args.n, args.chunk)]
    print(f"tasks={len(tasks)} arms={len(ARMS)} seeds/cond={args.n} "
          f"workers={args.workers}", flush=True)

    agg = {c: {"n": 0, "surv": {a: 0 for a in ARMS},
               "wins": {a: 0 for a in ARMS},
               "losses": {a: 0 for a in ARMS}} for c in CONDS}
    t0 = time.time()
    results = []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(work, t) for t in tasks]
        for k, f in enumerate(as_completed(futs), 1):
            results.append(f.result())
            if k % 50 == 0 or k == len(tasks):
                print(f"  {k}/{len(tasks)} chunks {time.time()-t0:.0f}s",
                      flush=True)
    for r in sorted(results, key=lambda x: (x["cond"], x["start"])):
        a = agg[r["cond"]]
        a["n"] += r["n"]
        for arm in ARMS:
            a["surv"][arm] += r["surv"][arm]
            a["wins"][arm] += r["wins"][arm]
            a["losses"][arm] += r["losses"][arm]

    totals = {a: 0.0 for a in ARMS}
    rows = {}
    print(f"\n{'condition':20s} " + " ".join(f"{a:>7s}" for a in ARMS),
          flush=True)
    for cond in CONDS:
        a = agg[cond]
        rows[cond] = {}
        for arm in ARMS:
            s = a["surv"][arm] / a["n"]
            rows[cond][arm] = round(s, 6)
            totals[arm] += s
        print(f"{cond:20s} "
              + " ".join(f"{rows[cond][x]:>7.4f}" for x in ARMS), flush=True)
    print(f"{'TOTAL':20s} "
          + " ".join(f"{totals[x]:>7.4f}" for x in ARMS), flush=True)

    n_all = sum(agg[c]["n"] for c in CONDS)
    print("\n=== paired vs v0.11 ===", flush=True)
    paired = {}
    for arm in ARMS:
        if arm == "v011":
            continue
        w = sum(agg[c]["wins"][arm] for c in CONDS)
        l = sum(agg[c]["losses"][arm] for c in CONDS)
        d, ci, p = ci_and_p(w, l, n_all)
        paired[arm] = {"delta_total": round(totals[arm] - totals["v011"], 6),
                       "paired_delta": round(d, 6),
                       "ci95": [round(x, 6) for x in ci],
                       "wins": w, "losses": l, "p": round(p, 8)}
        print(f"  {arm}: total {totals[arm]-totals['v011']:+.4f}  "
              f"paired {d:+.5f} CI [{ci[0]:+.5f},{ci[1]:+.5f}]  "
              f"w/l {w}/{l} p={p:.3g}", flush=True)

    best = max((a for a in ARMS if a != "v011"),
               key=lambda a: totals[a])
    print(f"\nbest arm by total: {best} (scale "
          f"{ARMS[best][1]:.2f})", flush=True)

    out = ROOT / "results" / "curiosity_low_scale_scan.json"
    out.write_text(json.dumps({
        "version": "0.13-low-scale", "band_base": BAND_BASE,
        "n_per_condition": args.n, "arms": {k: list(v) for k, v in ARMS.items()},
        "rows": rows, "totals": totals, "paired": paired, "best": best,
        "elapsed_s": round(time.time() - t0, 1),
    }, indent=2))
    print(f"elapsed {time.time()-t0:.0f}s -> {out}")


if __name__ == "__main__":
    main()
