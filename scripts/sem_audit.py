"""Semantic memory audit (docs/35 §5): the operationalized "really lived" half of H3.

For every entry in a semantic memory store this script runs the §5-1 audit:

  (i)   ``source_log_sha256`` re-checked byte-for-byte against the surviving
        source log file;
  (ii)  the source log's own event-log hash chain verified
        (``JsonlEventLog.verify``, same implementation as replay);
  (iii) ``behavior_stats`` independently recomputed from the source log with
        the SAME implementation as ingestion (imported from
        ``viability_agi.semantic_memory`` — never copied) and compared
        field-by-field;
  (iv)  narrative numbers cross-disclosed against the recomputed statistics —
        disclosure ONLY: the narrative is LLM text and its numbers never
        change an entry's validity (docs/35 §5-1-iv), but any gap is recorded.

Plus two stricter-than-§5 mechanical provenance checks: controlled tags must
re-derive from (behavior_stats, family_summary), and ``memory_id`` must
re-derive from (generation, source_log, source_log_sha256).

``audited: true`` is written to ``audit/audit_log.jsonl`` (append-only; entry
files themselves are never touched). The full report goes to
``audit/audit_report.json``. Exit code 0 only when the store chain/manifest
verify clean and every entry passes.

Usage:
    .venv/Scripts/python.exe scripts/sem_audit.py --store results/semantic_memory_gen1
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.semantic_memory import (  # noqa: E402
    SCHEMA_VERSION,
    SemanticMemoryEntry,
    SemanticMemoryStore,
    derive_memory_id,
    derive_tags,
    read_jsonl,
    recompute_behavior_stats,
    sha256_bytes,
)

# Fields whose recomputed values are searched for in the narrative text.
# damage_count is v1-new (v0 narratives predate it), so its absence is reported
# but never judged.
DISCLOSURE_FIELDS = ("steps_survived", "forage_count", "energy_gained")


def _boundary_number_pattern(rendered: str) -> re.Pattern[str]:
    """Match a rendered number without matching inside a longer number."""
    return re.compile(rf"(?<![\d.]){re.escape(rendered)}(?![\d.])")


def narrative_disclosure(narrative: str, stats: dict) -> dict[str, bool]:
    """Which recomputed numbers appear in the narrative (disclosure only)."""
    renderings = {
        "steps_survived": str(int(stats["steps_survived"])),
        "forage_count": str(int(stats["forage_count"])),
        "energy_gained": f"{float(stats['energy_gained']):.1f}",
        "damage_count": str(int(stats["damage_count"])),
    }
    return {
        field: bool(_boundary_number_pattern(renderings[field]).search(narrative))
        for field in renderings
    }


def resolve_source_log(entry: SemanticMemoryEntry, project_root: Path) -> Path:
    path = Path(entry.source_log)
    if not path.is_absolute():
        path = project_root / path
    return path


def audit_entry(entry: SemanticMemoryEntry, project_root: Path) -> dict:
    """Run the §5-1 checks (plus the two mechanical provenance checks)."""
    result: dict = {
        "memory_id": entry.memory_id,
        "generation": entry.generation,
        "family_id": entry.family_id,
        "source_log": entry.source_log,
    }

    path = resolve_source_log(entry, project_root)
    result["source_log_resolved"] = path.as_posix()
    result["source_log_exists"] = path.exists()

    sha_match = False
    chain_valid = False
    stats_match = False
    recomputed = None
    if path.exists():
        sha_match = sha256_bytes(path.read_bytes()) == entry.source_log_sha256
        try:
            chain_valid = bool(JsonlEventLog(path).verify())
        except Exception as error:  # malformed log: audit reports, never crashes
            result["source_log_chain_error"] = repr(error)
            chain_valid = False
        try:
            recomputed = recompute_behavior_stats(read_jsonl(path))
            stats_match = recomputed == entry.behavior_stats
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            result["stats_recompute_error"] = repr(error)
            stats_match = False

    result["source_log_sha256_match"] = sha_match
    result["source_log_chain_valid"] = chain_valid
    result["behavior_stats_recompute_match"] = stats_match
    result["behavior_stats_entry"] = dict(entry.behavior_stats)
    result["behavior_stats_recomputed"] = recomputed

    result["tags_match_mechanical_derivation"] = (
        derive_tags(entry.behavior_stats, entry.family_summary) == list(entry.tags)
    )
    result["memory_id_matches_derivation"] = (
        derive_memory_id(entry.generation, entry.source_log, entry.source_log_sha256)
        == entry.memory_id
    )

    disclosure = narrative_disclosure(entry.narrative, entry.behavior_stats)
    result["narrative_disclosure"] = disclosure
    result["narrative_disclosure_complete"] = all(disclosure[f] for f in DISCLOSURE_FIELDS)
    result["narrative_note"] = (
        "disclosure-only per docs/35 §5-1-iv: narrative is LLM text; its numbers "
        "never enter validity judgments or behavior channels"
    )

    result["audited"] = bool(
        sha_match
        and chain_valid
        and stats_match
        and result["tags_match_mechanical_derivation"]
        and result["memory_id_matches_derivation"]
    )
    return result


def audit_store(store_dir: str | Path, project_root: Path | None = None) -> dict:
    """Audit a whole store; returns the report dict (writes nothing)."""
    root = Path(project_root) if project_root else PROJECT_ROOT
    store = SemanticMemoryStore(store_dir, verify_on_load=False)
    problems = store.verify()
    entry_reports = [audit_entry(entry, root) for entry in store.entries()]
    n_audited = sum(1 for report in entry_reports if report["audited"])
    return {
        "schema_version": SCHEMA_VERSION,
        "store_dir": Path(store_dir).resolve().as_posix(),
        "checked_utc": datetime.now(timezone.utc).isoformat(),
        "store_integrity": {
            "chain_and_manifest_valid": not problems,
            "problems": problems,
        },
        "n_entries": len(entry_reports),
        "n_audited": n_audited,
        "n_failed": len(entry_reports) - n_audited,
        "all_audited": (not problems) and n_audited == len(entry_reports),
        "entries": entry_reports,
    }


def write_audit_outputs(report: dict, store_dir: Path) -> None:
    """Write audit_report.json and append the audit_log.jsonl (docs/35 §2.5)."""
    audit_dir = store_dir / "audit"
    audit_dir.mkdir(parents=True, exist_ok=True)
    (audit_dir / "audit_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    lines = [
        json.dumps(
            {
                "checked_utc": report["checked_utc"],
                "memory_id": entry["memory_id"],
                "audited": entry["audited"],
                "source_log_sha256_match": entry["source_log_sha256_match"],
                "source_log_chain_valid": entry["source_log_chain_valid"],
                "behavior_stats_recompute_match": entry["behavior_stats_recompute_match"],
                "tags_match_mechanical_derivation": entry["tags_match_mechanical_derivation"],
                "memory_id_matches_derivation": entry["memory_id_matches_derivation"],
                "narrative_disclosure": entry["narrative_disclosure"],
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        for entry in report["entries"]
    ]
    lines.append(
        json.dumps(
            {
                "event": "audit-summary",
                "checked_utc": report["checked_utc"],
                "n_entries": report["n_entries"],
                "n_audited": report["n_audited"],
                "store_integrity_valid": report["store_integrity"]["chain_and_manifest_valid"],
                "all_audited": report["all_audited"],
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    with (audit_dir / "audit_log.jsonl").open("a", encoding="utf-8") as handle:
        for line in lines:
            handle.write(line + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--store",
        default="results/semantic_memory_gen1",
        help="semantic memory store directory (default: results/semantic_memory_gen1)",
    )
    parser.add_argument(
        "--project-root",
        default=str(PROJECT_ROOT),
        help="root used to resolve relative source_log paths",
    )
    args = parser.parse_args(argv)

    store_dir = Path(args.store)
    if not store_dir.is_absolute():
        store_dir = PROJECT_ROOT / store_dir
    report = audit_store(store_dir, Path(args.project_root))
    write_audit_outputs(report, store_dir)

    integrity = report["store_integrity"]
    print(f"store: {report['store_dir']}")
    print(
        f"store integrity: {'OK' if integrity['chain_and_manifest_valid'] else 'FAILED'}"
    )
    for problem in integrity["problems"]:
        print(f"  - {problem}")
    print(f"entries: {report['n_entries']}  audited: {report['n_audited']}  failed: {report['n_failed']}")
    for entry in report["entries"]:
        status = "PASS" if entry["audited"] else "FAIL"
        print(f"  [{status}] {entry['memory_id']}  ({entry['source_log']})")
    print(f"all_audited: {report['all_audited']}")
    print(f"report: {(store_dir / 'audit' / 'audit_report.json').as_posix()}")
    return 0 if report["all_audited"] else 1


if __name__ == "__main__":
    sys.exit(main())
