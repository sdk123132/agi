"""Summarize the docs/71 gate-lab pilot runs (results/gatelab_*/summary.json)."""

from __future__ import annotations

import glob
import json
import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(PROJECT_ROOT, "results")


def main() -> int:
    rows = []
    for d in sorted(glob.glob(os.path.join(RESULTS, "gatelab_*"))):
        sp = os.path.join(d, "summary.json")
        if not os.path.isfile(sp):
            continue
        data = json.load(open(sp, encoding="utf-8"))
        c = (data.get("conditions") or [{}])[0]
        rows.append((os.path.basename(d), c.get("episodes"), c.get("survived"),
                     c.get("mean_steps")))
    print(f"{'tag':22s} {'n':>5s} {'survived':>8s} {'surv_rate':>9s} {'mean_steps':>10s}")
    for tag, n, s, m in rows:
        rate = (s / n) if n else 0.0
        print(f"{tag:22s} {n:5} {s:8} {rate:9.4f} {m:10.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
