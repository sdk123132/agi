"""Migrate the 8 v0 LLM narrative artifacts into the gen-1 semantic memory store.

docs/35 §8 Day 2: "对 v0 目录重放迁移：8 条 v0 条目补全字段重算入库
(generation=1, table_world)". For every ``results/semantic_memory_v0/*.memory.json``
product:

  1. the recorded ``source_log`` is resolved and hashed byte-for-byte; a
     mismatch with the product's ``source_log_sha256`` aborts the migration;
  2. ``behavior_stats`` are recomputed deterministically from that episode log
     (``event-log-recompute``口径 — the LLM narrative numbers are never
     trusted, docs/35 §2.1-2);
  3. controlled tags are derived mechanically; the narrative text and model
     name are imported verbatim from the v0 product (display/audit view only);
  4. the entry enters ``results/semantic_memory_gen1`` through the store's
     double gate (entry validation + source-log hash re-check), with the
     manifest appended line-by-line.

Re-running is idempotent: same source log -> same memory_id -> skipped.

Usage:
    .venv/Scripts/python.exe scripts/import_semantic_v0.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.semantic_memory import (  # noqa: E402
    SemanticMemoryStore,
    build_entry_from_episode_log,
    family_summary_from_family,
    read_jsonl,
    sha256_bytes,
)
from viability_agi.world_families import (  # noqa: E402
    TABLE_WORLD_FAMILY,
    family_digest,
    generate_world,
)

V0_DIR = PROJECT_ROOT / "results" / "semantic_memory_v0"
OUT_DIR = PROJECT_ROOT / "results" / "semantic_memory_gen1"
GENERATION = 1

# docs/35 §2.1 records the table-world family digest; asserted, never trusted.
EXPECTED_FAMILY_DIGEST = (
    "9b411080e57f0fa1ed1af1f856ebfe2140b7856f46ab16462f95d85c0dd54ac7"
)


def main() -> int:
    products = sorted(V0_DIR.glob("*.memory.json"))
    if not products:
        print(f"no v0 products found in {V0_DIR.as_posix()}")
        return 1

    digest = family_digest(TABLE_WORLD_FAMILY)
    if digest != EXPECTED_FAMILY_DIGEST:
        print(
            "abort: table-world family digest drifted from the design document "
            f"({digest} != {EXPECTED_FAMILY_DIGEST})"
        )
        return 1

    family_summary = family_summary_from_family(TABLE_WORLD_FAMILY)
    # Ground the family_summary in actual generation output (compute-dont-guess):
    # the degenerate family must place exactly its target counts for seed 0.
    world = generate_world(TABLE_WORLD_FAMILY, 0)
    if len(world.resources) != family_summary["resource_count"] or len(world.hazards) != family_summary["hazard_count"]:
        print("abort: generated world entity counts disagree with the family config")
        return 1

    store = SemanticMemoryStore(OUT_DIR)
    appended = skipped = 0
    for product_path in products:
        product = json.loads(product_path.read_text(encoding="utf-8"))
        if product.get("llm_generated") is not True:
            print(f"abort: {product_path.name} is not marked llm_generated=true")
            return 1
        source_rel = product["source_log"]
        source_path = PROJECT_ROOT / source_rel
        actual_sha = sha256_bytes(source_path.read_bytes())
        if actual_sha != product["source_log_sha256"]:
            print(
                f"abort: {product_path.name} source log hash mismatch "
                f"({source_rel}: recorded {product['source_log_sha256']}, actual {actual_sha})"
            )
            return 1

        records = read_jsonl(source_path)
        world_seed = int(records[0]["payload"]["world_seed"])
        entry = build_entry_from_episode_log(
            source_path,
            generation=GENERATION,
            family_id=TABLE_WORLD_FAMILY.family_id,
            family_digest=digest,
            family_summary=family_summary,
            world_seed=world_seed,
            narrative=product["narrative"],
            model=product.get("model"),
            source_log=source_rel,
        )
        status = store.append(entry, verify_source_log=True)
        stats = entry.behavior_stats
        print(
            f"{status}: {entry.memory_id}  steps={stats['steps_survived']} "
            f"forage={stats['forage_count']} energy={stats['energy_gained']:.1f} "
            f"damage={stats['damage_count']} died={stats['died']}  tags={entry.tags}"
        )
        if status == "appended":
            appended += 1
        else:
            skipped += 1

    print(
        f"store {OUT_DIR.as_posix()}: {len(store)} entries "
        f"({appended} appended, {skipped} skipped this run)"
    )
    print(f"manifest: {store.manifest_path.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
