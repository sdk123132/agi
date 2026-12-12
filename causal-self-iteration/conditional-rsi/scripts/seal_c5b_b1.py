"""One-off: seal B1 into the C5b portfolio ledger (append-only)."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from conditional_receiver.c5b_portfolio import (  # noqa: E402
    append,
    empty_ledger,
    load_ledger,
    next_branch,
    portfolio_verdict,
    register_worlds,
)


def main() -> int:
    path = ROOT / "results" / "c5b_portfolio_ledger.json"
    if path.exists():
        print(f"NOOP_EXISTS {path}")
        return 3
    ledger = empty_ledger()
    ledger = append(ledger, {
        "branch": "B1",
        "state": "preregistered",
        "prereg": "docs/0023_预注册_C5b_表示扩展_2026-12-01.md",
        "evidence": [],
    })
    ledger = register_worlds(ledger, "B1", (
        "c5b_b1_stepdown_world",
        "c5b_b1_stepup_world",
        "c5b_b1_plateau_world",
    ))
    ledger = append(ledger, {
        "branch": "B1",
        "state": "implemented",
        "evidence": ["docs/0024_结果_C5b_B1本地执行_2026-12-01.md"],
    })
    ledger = append(ledger, {
        "branch": "B1",
        "state": "executed",
        "evidence": [
            "results/C5b_B1_run1.json",
            "results/C5b_B1_run2.json",
            "results/C5b_B1_replication.json",
            "results/C5b_B1_cloud_adjudication.json",
        ],
    })
    ledger = append(ledger, {
        "branch": "B1",
        "state": "adjudicated",
        "verdict": "C5B_NO_GAIN",
        "sub_reason": "AMBIGUOUS_VARIANT_SET",
        "evidence": [
            "results/C5b_B1_adjudication.json",
            "results/C5b_B1_cloud_adjudication.json",
        ],
    })
    ledger = load_ledger(ledger)
    text = json.dumps(ledger, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")
    print(json.dumps({
        "ledger": str(path.relative_to(ROOT)),
        "portfolio_verdict": portfolio_verdict(ledger),
        "next_branch": next_branch(ledger),
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())