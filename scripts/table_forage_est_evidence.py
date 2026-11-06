"""Regenerate the evidence table of docs/177 (forage_est default) from the JSONs.

Reads results/l2real_{theta_*,fe_*}.json and prints the markdown rows used in
docs/177 §2, restricted to fe in [0.90, 1.25]. No numbers are typed by hand.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

# doc id -> result file, in the order used by docs/177 §2
SOURCES = [
    ("docs/172", "l2real_theta_fine.json"),
    ("docs/173", "l2real_theta_cliff.json"),
    ("docs/174", "l2real_fe_default.json"),
    ("docs/175", "l2real_fe_h450.json"),
    ("docs/176", "l2real_fe_h450_cliff.json"),
]
LO, HI = 0.90, 1.25


def main() -> int:
    print("| 来源 | HORIZON | n | fe | C1 | C2 | C3 |")
    print("|---|---|---:|---:|---:|---:|---:|")
    n_rows = 0
    for doc, name in SOURCES:
        path = RESULTS / name
        if not path.exists():
            print(f"| {doc} | – | – | – | MISSING {name} | – | – |")
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        horizon = data.get("horizon")
        n = data.get("n")
        for row in data.get("rows", []):
            fe = row.get("fe")
            if fe is None or not (LO - 1e-9 <= fe <= HI + 1e-9):
                continue
            print("| %s | %s | %s | %.2f | %+.2f | %+.2f | %+.2f |"
                  % (doc, horizon, n, fe, row["C1_worst_pp"],
                     row["C2_worst_band_pp"], row["C3_pp"]))
            n_rows += 1
    print(f"\nrows: {n_rows}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
