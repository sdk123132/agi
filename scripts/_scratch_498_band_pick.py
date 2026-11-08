"""docs/498: band picker - one call replaces the hand-rolled grep every round.

Inputs:
  results/band_ledger_20261113.json   bands actually used by results/
  docs/, scripts/, configs/, registered_configs/   literal mentions (declarations)

Rule (conservative, same as the last ten rounds): a band is a candidate only if
  1. it is not inside any ledger range, and
  2. its number appears nowhere in docs/scripts/configs/registered_configs.
Start scanning after the ledger's highest band; stop at the requested count.

This is a picker, not an allocator: the chosen bands are printed for the docs to declare.
It still cannot see a band that is declared only in a lab ledger outside this repo.

output: results/band_pick_20261113.json  (refuses to overwrite)
"""
from __future__ import annotations

import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")
NEED = 31
LEDGER = "band_ledger_20261113.json"


def main() -> int:
    out_path = os.path.join(RES, "band_pick_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    led = json.load(open(os.path.join(RES, LEDGER), encoding="utf-8"))
    used = set(int(b) for b in led["per_band"])
    start = max(used) + 100
    texts = []
    for pat in ("docs/*.md", "scripts/*.py", "configs/*", "registered_configs/*"):
        for p in glob.glob(os.path.join(ROOT, pat)):
            try:
                texts.append(open(p, encoding="utf-8", errors="ignore").read())
            except Exception:
                pass

    picked, rejected, b = [], [], start
    while len(picked) < NEED and b < start + 200000:
        if b in used:
            rejected.append({"band": b, "why": "in ledger"})
        elif any(str(b) in t for t in texts):
            rejected.append({"band": b, "why": "literal hit"})
        else:
            picked.append(b)
        b += 100
    out = {"registry": "docs/498", "start": start, "need": NEED,
           "picked": picked, "rejected": rejected[:40],
           "ledger_bands": len(used), "literal_hit_rejects": sum(
               1 for r in rejected if r["why"] == "literal hit")}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("start %d | picked %d | rejected %d (literal %d)"
          % (start, len(picked), len(rejected), out["literal_hit_rejects"]))
    print("picked:", picked)
    if rejected:
        print("first rejects:", rejected[:6])
    return 0


if __name__ == "__main__":
    sys.exit(main())
