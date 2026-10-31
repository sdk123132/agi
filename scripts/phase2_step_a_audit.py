"""docs/17 §10.2 Step A: one training-domain diagnostic rerun, no evaluation.

Only the update audit changes. The recipe is the registered one
(``TRAIN_SEED_OFFSET``, budget 468 900, horizon 300) and the output goes to a
new directory so the formal phase-1 artifacts are untouched. No seven-condition
book, no held-out or unseen condition, no ``fixN``.
"""

from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path
import statistics
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.candidate import (  # noqa: E402
    DEFAULT_FORAGE_THRESHOLD,
    DEFAULT_TRAIN_BUDGET,
    TRAIN_SEED_OFFSET,
    train_candidate,
)
from viability_agi.event_log import JsonlEventLog  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget-steps", type=int, default=DEFAULT_TRAIN_BUDGET)
    parser.add_argument("--horizon", type=int, default=300)
    parser.add_argument("--out", default=str(PROJECT_ROOT / "results" / "phase2_step_a_audit_v1"))
    args = parser.parse_args()

    out = Path(args.out)
    update_log_path = out / "model_updates.jsonl"
    if out.exists() and any(out.iterdir()):
        # Never overwrite a diagnostic run: a silently replaced audit trail is
        # exactly what makes a later comparison unauditable. Any non-empty
        # directory is refused, not just the two files this run would write
        # (docs/17 §13.4-4) — a leftover from another tool is just as fatal.
        raise SystemExit(
            f"refusing to write into non-empty directory {out}; "
            "choose a new --out directory or remove it deliberately"
        )
    out.mkdir(parents=True, exist_ok=True)
    log = JsonlEventLog(update_log_path, agent_id="candidate-model")

    candidate, training = train_candidate(
        budget_steps=args.budget_steps,
        horizon=args.horizon,
        update_log=log,
    )

    rows = [json.loads(line) for line in update_log_path.read_text(encoding="utf-8").splitlines()]
    payloads = [row["payload"] for row in rows]
    events = collections.Counter(item.get("decision") for item in payloads)
    accepted = [item for item in payloads if item.get("decision") == "accepted"]
    comparable = [item for item in accepted if item.get("delta_raw") is not None]
    same_signature = [item for item in accepted if item.get("signature_changed") is False]
    changed_signature = [item for item in accepted if item.get("signature_changed") is True]
    deltas = [item["delta_raw"] for item in comparable]

    report = {
        "protocol": {
            "train_seed_offset": TRAIN_SEED_OFFSET,
            "budget_steps": args.budget_steps,
            "horizon": args.horizon,
            "forage_threshold": DEFAULT_FORAGE_THRESHOLD,
            "purpose": "docs/17 10.2 Step A: audit only, no evaluation",
        },
        "training": training.to_dict() if hasattr(training, "to_dict") else dict(training),
        "update_audit": {
            "events": dict(events),
            "accepted": len(accepted),
            "rolled_back": events.get("rolled_back", 0),
            "accepted_with_comparable_delta": len(comparable),
            "accepted_signature_unchanged": len(same_signature),
            "accepted_signature_changed": len(changed_signature),
            "delta_raw_min": min(deltas) if deltas else None,
            "delta_raw_max": max(deltas) if deltas else None,
            "delta_raw_mean": statistics.fmean(deltas) if deltas else None,
            "delta_raw_nonzero_count": sum(1 for value in deltas if value != 0.0),
        },
        "log": str(update_log_path),
    }
    (out / "summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
