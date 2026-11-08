"""docs/450: recompute docs/448's buckets with capacity and denominators separated.

AL146/F231: survivors' "unreachable" share (0.566) is an artefact - their last meal
is at step 300 with a full tank, so gain = min(rem, 25, 0) = 0 and every trip is
negative regardless of distance. The bucket measured range, not behaviour.

AL146/F232: 115 of 384 lives have no break point at all (59 deaths that never ate,
56 survivors that ate at step 300) and were silently dropped from the table.

This script recounts everything and re-buckets with an explicit fourth case:
  no_capacity  gain == 0 (tank full) - distance is undecidable here

output: results/breakpoint_fix_20261112.json
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"


def main() -> int:
    out_path = R / "breakpoint_fix_20261112.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    rows = json.loads((R / "breakpoint_probe_20261112.json").read_text(encoding="utf-8"))["rows"]

    total = len(rows)
    no_break = [r for r in rows if not r["break"]]
    nb_dead = [r for r in no_break if not r["alive"]]
    nb_alive = [r for r in no_break if r["alive"]]
    at_cap = [r for r in nb_alive if r["last_meal"] == 300]

    def buckets(g):
        from collections import Counter
        c = Counter()
        for r in g:
            b = r["break"]
            if b is None:
                c["no_break"] += 1
            elif (b["gain"] or 0) <= 0:
                c["no_capacity"] += 1
            elif b["bucket"] == "unreachable":
                c["too_far"] += 1
            else:
                c[b["bucket"]] += 1
        n = len(g)
        return {"n": n, "counts": dict(c), "shares": {k: v / n for k, v in c.items()}}

    dead = [r for r in rows if not r["alive"]]
    alive = [r for r in rows if r["alive"]]
    out = {"registry": "docs/450", "total": total,
           "no_break": {"n": len(no_break), "deaths": len(nb_dead),
                        "survivors": len(nb_alive), "survivors_at_cap": len(at_cap)},
           "denominator_check": {"total": total,
                                 "with_break": total - len(no_break),
                                 "sum_parts": (total - len(no_break)) + len(no_break)},
           "deaths": buckets(dead), "survivors": buckets(alive),
           "note": "no_capacity = gain 0 (tank full); distance is undecidable there"}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print("total %d | no break %d (deaths %d, survivors %d, of which at cap %d)"
          % (total, len(no_break), len(nb_dead), len(nb_alive), len(at_cap)))
    print("with_break %d + no_break %d = %d"
          % (total - len(no_break), len(no_break),
             (total - len(no_break)) + len(no_break)))
    for name in ("deaths", "survivors"):
        b = out[name]
        print("%-9s n=%d | %s" % (name, b["n"],
              " ".join("%s=%.2f" % (k, v) for k, v in sorted(b["shares"].items()))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
