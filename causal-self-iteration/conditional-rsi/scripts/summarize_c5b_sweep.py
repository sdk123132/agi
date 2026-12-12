"""Print top failure regions from an exploratory C5b sweep summary."""
from __future__ import annotations

import json
import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    path = Path(argv[0])
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for key, value in data["groups"].items():
        rows.append((value["failure"] / value["n"], value["mean_mae"], key, value))
    rows.sort(reverse=True)
    print(json.dumps({
        "runs": data["runs"],
        "failures": data["failure_count"],
        "failure_rate": round(data["failure_count"] / data["runs"], 4),
        "elapsed_seconds": data["elapsed_seconds"],
        "variants": data["variants"],
        "workers": data["workers"],
    }, ensure_ascii=False))
    print("TOP_WORST")
    for rate, mae, key, value in rows[:15]:
        print(f"{rate:.4f}\tmae={mae:.3f}\t{key}\tn={value['n']}\tfail={value['failure']}")
    print("TOP_BEST")
    for rate, mae, key, value in rows[-10:]:
        print(f"{rate:.4f}\tmae={mae:.3f}\t{key}\tn={value['n']}\tfail={value['failure']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))