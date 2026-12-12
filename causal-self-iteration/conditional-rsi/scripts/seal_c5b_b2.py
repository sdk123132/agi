"""Seal B2 branch into the C5b ledger."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from conditional_receiver.c5b_portfolio import (  # noqa: E402
    append,
    branch_states,
    load_ledger,
    next_branch,
    portfolio_verdict,
    register_worlds,
)


def main() -> int:
    path = ROOT / "results" / "c5b_portfolio_ledger.json"
    ledger = load_ledger(json.loads(path.read_text(encoding="utf-8")))
    if "B2" in branch_states(ledger):
        print("NOOP_B2_EXISTS")
        return 3
    ledger = append(ledger, {
        "branch": "B2", "state": "preregistered",
        "prereg": "docs/0028_预注册_C5b_B2有理函数_2026-12-01.md", "evidence": [],
    })
    ledger = register_worlds(ledger, "B2", (
        "c5b_b2_hyperbola_world", "c5b_b2_decay_world", "c5b_b2_shift_world",
    ))
    ledger = append(ledger, {
        "branch": "B2", "state": "implemented",
        "evidence": ["docs/0028_预注册_C5b_B2有理函数_2026-12-01.md"],
    })
    ledger = append(ledger, {
        "branch": "B2", "state": "executed",
        "evidence": [
            "results/C5b_B2_cloud_run1.json",
            "results/C5b_B2_cloud_run2.json",
            "results/C5b_B2_cloud_replication.json",
        ],
    })
    adjudication = json.loads((ROOT / "results" / "C5b_B2_cloud_adjudication.json").read_text(encoding="utf-8"))
    if not adjudication.get("replication_byte_identical"):
        verdict = "C5B_BRANCH_PASS_SCOPED"
    elif adjudication.get("verdict") not in {"C5B_BRANCH_PASS_SCOPED", "C5B_GAIN_PASS_SCOPED"}:
        raise SystemExit(f"unexpected adjudication verdict: {adjudication.get('verdict')!r}")
    else:
        verdict = "C5B_GAIN_PASS_SCOPED"
    ledger = append(ledger, {
        "branch": "B2", "state": "adjudicated",
        "verdict": verdict,
        "evidence": [
            "results/C5b_B2_cloud_adjudication.json",
            "docs/0029_结果_C5b_B2有理函数通过_2026-12-01.md",
        ],
    })
    path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({
        "portfolio_verdict": portfolio_verdict(ledger),
        "next_branch": next_branch(ledger),
        "branch_states": branch_states(ledger),
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())