"""docs/17 §14.4: one training-domain formal phase-2 start checkpoint.

The recipe is the registered one (``TRAIN_SEED_OFFSET``, budget 468 900,
horizon 300). The training summary must reproduce the frozen phase-1 formal
candidate numbers exactly — any drift stops generation, because a checkpoint
whose provenance disagrees with the registered training is not a phase-2 start.

No evaluation, no probes, no pilot: this only produces the checkpoint, its
manifest, the training ledger and a generation report with every file hash,
so the directory can be registered externally.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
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

# The frozen formal phase-1 candidate (results/phase1_candidate_v2_frozen/
# ablation.json, "training"."candidate"). A generation whose training summary
# disagrees with any of these is refused (docs/17 §14.4).
FROZEN_TRAINING = {
    "steps": 400257,
    "episodes": 1563,
    "model_version": 53,
    "model_accepts": 53,
    "model_rollbacks": 13,
    "mean_episode_steps": 256.083,
    "late_mean_steps": 256.774,
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget-steps", type=int, default=DEFAULT_TRAIN_BUDGET)
    parser.add_argument("--horizon", type=int, default=300)
    parser.add_argument("--out", default=str(PROJECT_ROOT / "results" / "phase2_checkpoint_v1"))
    args = parser.parse_args()

    out = Path(args.out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit(
            f"refusing to write into non-empty directory {out}; "
            "a formal checkpoint directory is written once and never rebuilt"
        )
    out.mkdir(parents=True, exist_ok=True)
    # docs/17 §14.4: the manifest carries *relative* paths so the registered
    # artifact set stays portable; absolute paths would pin it to one machine.
    try:
        out_relative = out.resolve().relative_to(PROJECT_ROOT)
    except ValueError:
        out_relative = out
    ledger_path = out_relative / "model_updates.jsonl"
    log = JsonlEventLog(ledger_path, agent_id="candidate-model")

    candidate, training = train_candidate(
        budget_steps=args.budget_steps,
        horizon=args.horizon,
        update_log=log,
    )
    training_dict = training.to_dict() if hasattr(training, "to_dict") else dict(training)

    drift = {
        key: {"frozen": expected, "actual": training_dict.get(key)}
        for key, expected in FROZEN_TRAINING.items()
        if training_dict.get(key) != expected
    }
    if drift:
        raise SystemExit(
            "training summary drift against the frozen formal candidate — "
            f"refusing to generate the checkpoint: {json.dumps(drift, indent=2)}"
        )
    if not log.verify():
        raise SystemExit("training ledger hash chain does not verify; refusing to continue")

    training_note = {
        "protocol": {
            "train_seed_offset": TRAIN_SEED_OFFSET,
            "budget_steps": args.budget_steps,
            "horizon": args.horizon,
            "forage_threshold": DEFAULT_FORAGE_THRESHOLD,
            "world_seed_count": 80,
        },
        "training": training_dict,
    }
    checkpoint_path = out_relative / "phase2_start.json"
    candidate.save_checkpoint(
        checkpoint_path,
        training=training_note,
        life_id="life-1",
        arm_id="",
    )

    rows = [json.loads(line) for line in ledger_path.read_text(encoding="utf-8").splitlines()]
    manifest = json.loads(
        (out / "phase2_start.json.manifest.json").read_text(encoding="utf-8")
    )
    report = {
        "protocol": {
            **training_note["protocol"],
            "purpose": "docs/17 14.4: formal phase-2 start checkpoint",
            "life_id": "life-1",
            "arm_id": "",
            "parent_checkpoint_sha256": None,
        },
        "training_consistency": {
            "checked_against": "results/phase1_candidate_v2_frozen/ablation.json",
            "fields_checked": sorted(FROZEN_TRAINING),
            "drift": {},
        },
        "update_ledger": {
            "path": str(ledger_path),
            "events": len(rows),
            "chain_verified": log.verify(),
            "chain_head": rows[-1]["record_hash"] if rows else None,
        },
        "manifest": manifest,
        "files_sha256": {
            path.name: sha256(path)
            for path in sorted(out.iterdir())
            if path.is_file()
        },
    }
    (out / "generation_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
