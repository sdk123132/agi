"""LLM narrative memory pipeline (v0 legacy + v1 store mode; docs/23 §Week-3, docs/35 §2/§4/§8).

Turns an individual's episode logs into short language memories via the
on-server Qwen 3.8-27B (llama.cpp, port 8080, key in AC922-交接/凭据.md and
cached below). Hard discipline boundaries (docs/23 §5, docs/22 §三):

  * LLM output is ALWAYS marked ``llm_generated: true`` and never enters the
    evidence chain — it is retrieval scaffolding for future lives (H3), not
    data, not reward, not an evaluator;
  * the environment physics, metrics and verdicts stay fully deterministic
    and replayable; narration is a view, never a source;
  * every narration records the source episode's log path + hash so a memory
    can always be traced back to the raw events that earned it.

Legacy v0 mode (unchanged behavior — same args, same files, same prints):
    ./venv_std/bin/python scripts/llm_narrate.py \
        --logs results/neval_mlp_v5 --out results/semantic_memory_v0 --limit 8

v1 store mode (docs/35 §2.5/§3.4/§8 Day 2): builds full validated entries
(deterministic behavior_stats + controlled tags) and appends them to a
SemanticMemoryStore with manifest and hash chain:
    ./venv_std/bin/python scripts/llm_narrate.py \
        --logs results/neval_mlp_v5 --store results/semantic_memory_v1 \
        --generation 1 --family-json configs/h2_families/s1.json [--audit]

v1 specifics:
  * ``--generation`` (required in store mode) stamps the沉淀代数 (docs/35 §2.1-4);
  * ``--family-json`` takes a bare canonical family JSON (a docs/34 §2.1
    per-family file, whose file SHA-256 IS the family digest); provenance
    must be "rule" (docs/35 §7-6). Omitted -> the table world;
  * ``--audit`` verifies each source log's event hash chain before ingestion
    (docs/35 §4.1 ④) and refuses broken logs;
  * server-offline degradation (docs/35 §10 D8): an unreachable narration
    service yields narrative="" and model="degraded:offline" while the
    structured fields are ingested as usual — the structured channel never
    blocks on LLM availability. Degradation applies in store mode only; the
    legacy mode keeps failing loudly, as it always did.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.semantic_memory import (  # noqa: E402
    SemanticMemoryStore,
    build_entry_from_episode_log,
    family_summary_from_family,
)
from viability_agi.world_families import (  # noqa: E402
    TABLE_WORLD_FAMILY,
    family_digest,
    family_from_json,
)

API_URL = "http://127.0.0.1:8080/v1/chat/completions"
# 2026-11-01 GitHub hygiene: the on-server llama.cpp API key moved out of the
# source tree. Set AGI_LLM_API_KEY in the environment (or a local untracked
# file) on the AC922 before running this script.
API_KEY = os.environ.get("AGI_LLM_API_KEY", "")

PIPELINE_VERSION = "llm-narrate-v1"
DEGRADED_MODEL = "degraded:offline"


def narrate_episode(records: list[dict], controller: str) -> str:
    """One compact behavioral summary request. The prompt reports ONLY what
    the event log already contains — nothing the body did not experience."""
    steps = [r for r in records if r["event_type"] == "step"]
    food = sum(1 for r in steps if r["payload"]["info"].get("consumed_resource_id"))
    energy = sum(float(r["payload"]["info"].get("energy_gained", 0.0)) for r in steps)
    survived = bool(steps[-1]["payload"]["observation"]["alive"]) if steps else False
    prompt = (
        "你是一个记录员。用不超过两个中文句子，概括下面这段人工个体的生存经历"
        "（只陈述事实，不评价，不推测）：\n"
        f"存活到第 {len(steps)} 步（{'活满' if survived else '死亡'}）；"
        f"进食 {food} 次；获得能量 {energy:.1f}。"
    )
    body = json.dumps({
        "model": "qwen3.8-27b",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 512,
        "temperature": 0.3,
    }).encode("utf-8")
    request = urllib.request.Request(
        API_URL, data=body, headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
        }
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return payload["choices"][0]["message"]["content"].strip()


def narrate_or_degrade(records: list[dict], controller: str) -> tuple[str, str]:
    """v1: (narrative, model) with the D8 offline degradation.

    Only service *unavailability* degrades (connection/timeout/HTTP errors);
    a malformed payload from a live server fails loudly — that is a pipeline
    bug, not an outage.
    """
    try:
        return narrate_episode(records, controller), "qwen3.8-27b"
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
        return "", DEGRADED_MODEL


def _resolve_family(family_json: str | None):
    """(family_id, family_digest, family_summary) for store mode."""
    if family_json is None:
        print(
            "no --family-json given: defaulting to the table world "
            f"({TABLE_WORLD_FAMILY.family_id})",
            flush=True,
        )
        family = TABLE_WORLD_FAMILY
    else:
        try:
            family = family_from_json(Path(family_json).read_text(encoding="utf-8"))
        except ValueError as error:
            raise SystemExit(f"--family-json {family_json}: {error}")
        if family.provenance != "rule":
            raise SystemExit(
                f"--family-json {family_json}: provenance={family.provenance!r}; "
                "v1 semantic memory only ingests rule families (docs/35 §7-6)"
            )
    return family.family_id, family_digest(family), family_summary_from_family(family)


def _run_store_mode(args) -> int:
    """v1 pipeline: validated entries -> SemanticMemoryStore (append-only)."""
    if args.generation is None:
        raise SystemExit("--generation is required with --store (docs/35 §2.1-4)")
    if args.generation < 1:
        raise SystemExit("--generation must be >= 1")
    family_id, digest, family_summary = _resolve_family(args.family_json)

    store = SemanticMemoryStore(args.store)
    logs = sorted(Path(args.logs).glob("*.jsonl"))
    narrated = degraded = appended = skipped = refused = 0
    for log_path in logs:
        if narrated >= args.limit:
            break
        records = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
        if not records or records[0]["event_type"] != "reset":
            continue  # audit ledgers are not episodes
        if args.audit and not JsonlEventLog(log_path).verify():
            print(f"REFUSED (broken event chain): {log_path}", flush=True)
            refused += 1
            continue
        controller = records[0]["payload"].get("controller", "unknown")
        narrative, model = narrate_or_degrade(records, controller)
        if model == DEGRADED_MODEL:
            degraded += 1
        else:
            narrated += 1
        entry = build_entry_from_episode_log(
            log_path,
            generation=args.generation,
            family_id=family_id,
            family_digest=digest,
            family_summary=family_summary,
            narrative=narrative,
            model=model,
            source_log=log_path.as_posix(),
            pipeline_version=PIPELINE_VERSION,
        )
        status = store.append(entry, verify_source_log=True)
        if status == "appended":
            appended += 1
        else:
            skipped += 1
        print(f"{log_path.name}: {narrative}", flush=True)
    problems = store.verify()
    if problems:
        raise SystemExit(f"store failed verification after ingest: {problems}")
    print(
        f"narrated {narrated} (degraded {degraded}) episodes; "
        f"store {args.store}: {appended} appended, {skipped} skipped, "
        f"{refused} refused; manifest {store.manifest_path}",
        flush=True,
    )
    return 1 if refused else 0


def _run_legacy_mode(args) -> None:
    """The v0 pipeline, byte-for-byte unchanged behavior."""
    out = Path(args.out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"refusing to write into non-empty directory {out}")
    out.mkdir(parents=True, exist_ok=True)

    logs = sorted(Path(args.logs).glob("*.jsonl"))
    narrated = 0
    for log_path in logs:
        if narrated >= args.limit:
            break
        records = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
        if not records or records[0]["event_type"] != "reset":
            continue  # audit ledgers are not episodes
        controller = records[0]["payload"].get("controller", "unknown")
        narrative = narrate_episode(records, controller)
        entry = {
            "llm_generated": True,
            "model": "qwen3.8-27b",
            "source_log": str(log_path),
            "source_log_sha256": hashlib.sha256(log_path.read_bytes()).hexdigest(),
            "narrative": narrative,
        }
        (out / f"{log_path.stem}.memory.json").write_text(
            json.dumps(entry, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        narrated += 1
        print(f"{log_path.name}: {narrative}", flush=True)
    print(f"narrated {narrated} episodes into {out}")


def main(argv: list[str] | None = None) -> int | None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", required=True, help="directory of episode .jsonl logs")
    parser.add_argument("--out", default=None, help="legacy v0 mode: directory of bare .memory.json files")
    parser.add_argument("--limit", type=int, default=8, help="max episodes to narrate")
    parser.add_argument("--store", default=None, help="v1 mode: SemanticMemoryStore directory to append to")
    parser.add_argument("--generation", type=int, default=None, help="v1 mode:沉淀代数 stamped into every entry (>= 1)")
    parser.add_argument(
        "--family-json",
        default=None,
        help="v1 mode: bare canonical family JSON (docs/34 §2.1 per-family file); "
        "omitted -> the table world",
    )
    parser.add_argument(
        "--audit",
        action="store_true",
        help="v1 mode: verify each source log's event hash chain before ingestion",
    )
    args = parser.parse_args(argv)

    if args.store is not None and args.out is not None:
        raise SystemExit("use --store (v1 pipeline) or --out (legacy), not both")
    if args.store is None:
        if args.out is None:
            raise SystemExit("--out is required (or use --store for the v1 pipeline)")
        if args.generation is not None or args.family_json is not None or args.audit:
            raise SystemExit("--generation/--family-json/--audit require --store")
        _run_legacy_mode(args)
        return None
    return _run_store_mode(args)


if __name__ == "__main__":
    sys.exit(main() or 0)
