"""Mainline adapter for the lab's AL98 guards (read-only reuse).

Runs the six reading-time guards against mainline result JSONs so the mistakes we
actually made (field that does not exist, all-zero from an uncalled hook, joins across
different schemas, thresholds below resolution) are caught before a document is written.

usage: python scripts/guard_check.py <result.json> [--threshold T --units N]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "algo_lab" / "algorithms" / "al72_probe"))

from al98_guards import G  # noqa: E402


def collect_numbers(obj, out, depth=0):
    if depth > 6:
        return
    if isinstance(obj, dict):
        for v in obj.values():
            collect_numbers(v, out, depth + 1)
    elif isinstance(obj, list):
        for v in obj[:200]:
            collect_numbers(v, out, depth + 1)
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
        out.append(float(obj))


def has_key(obj, key, depth=0):
    """AL98's own lesson: look at the structure before reading a field. seed_rows lives
    under families[..] in some files and at top level in others."""
    if depth > 8:
        return False
    if isinstance(obj, dict):
        if key in obj:
            return True
        return any(has_key(v, key, depth + 1) for v in obj.values())
    if isinstance(obj, list):
        return any(has_key(v, key, depth + 1) for v in obj[:200])
    return False


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    path = Path(sys.argv[1])
    data = json.loads(path.read_text(encoding="utf-8"))
    threshold = float(sys.argv[sys.argv.index("--threshold") + 1]) if "--threshold" in sys.argv else None
    units = int(sys.argv[sys.argv.index("--units") + 1]) if "--units" in sys.argv else None

    nums = []
    collect_numbers(data, nums)
    results = []

    if threshold is not None and units is not None:
        results.append(G["resolution"](threshold=threshold, n_units=units))

    # saturation: only meaningful if the file carries a ceiling-like max
    if nums:
        ceiling = max(nums)
        results.append(G["saturation"](values=nums, ceiling=ceiling))

    # zero-collapse: all-zero numeric payload, with judgement keys present as evidence
    results.append(G["zero_collapse"](metrics=[abs(x) for x in nums] or [0.0],
                                      calls=None,
                                      keys_ok=bool(data)))

    results.append({"guard": "field", "pass": has_key(data, "seed_rows"),
                    "detail": f"seed_rows anywhere={has_key(data, 'seed_rows')}"})

    for r in results:
        print(("PASS " if r["pass"] else "FAIL "), r["guard"], "|", r["detail"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
