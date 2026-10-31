"""Contract tests for H3 semantic memory v1 (docs/35 §2-§5, §8 Day 1-2).

Golden numbers are the REAL v0 artifacts (docs/35 §8 Day 1 acceptance):
clean_0 = 38 steps / 1 meal / 25.0 / 0 damage; clean_15 = 300 steps /
114 meals / 475.0; tags per docs/35 §2.2. Every expected value below was
recomputed from the surviving logs, never guessed.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from viability_agi.event_log import JsonlEventLog
from viability_agi.semantic_memory import (
    BEHAVIOR_STAT_KEYS,
    CONTROLLED_TAG_VOCABULARY,
    DEFAULT_TIER,
    RETRIEVAL_WEIGHTS,
    TRIP_MARGIN_BY_TIER,
    SemanticMemoryEntry,
    SemanticMemoryIntegrityError,
    SemanticMemoryStore,
    SemanticMemoryValidationError,
    build_entry_from_episode_log,
    build_life_start_query,
    canonical_json,
    derive_behavior_tags,
    derive_memory_id,
    derive_tags,
    derive_world_tags,
    family_profile,
    family_summary_from_family,
    map_to_trip_margin,
    read_jsonl,
    recompute_behavior_stats,
    retrieve,
    sha256_bytes,
    sha256_text,
)
from viability_agi.world_families import TABLE_WORLD_FAMILY, family_digest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REAL_LOGS = PROJECT_ROOT / "results" / "neval_mlp_v5"
V0_PRODUCTS = PROJECT_ROOT / "results" / "semantic_memory_v0"
GEN1_STORE = PROJECT_ROOT / "results" / "semantic_memory_gen1"

# docs/35 §2.1 records the table-world family digest as a constant.
TABLE_DIGEST = "9b411080e57f0fa1ed1af1f856ebfe2140b7856f46ab16462f95d85c0dd54ac7"

# Golden behavior statistics, recomputed from results/neval_mlp_v5/*.jsonl
# (verified byte-for-byte against the v0 products' source_log_sha256).
# (steps_survived, forage_count, energy_gained, damage_count, died)
V0_GOLDEN = {
    "clean_0": (38, 1, 25.0, 0, True),
    "clean_1": (32, 1, 25.0, 0, True),
    "clean_10": (226, 91, 375.0, 0, True),
    "clean_11": (165, 55, 275.0, 0, True),
    "clean_12": (205, 65, 350.0, 0, True),
    "clean_13": (44, 0, 0.0, 0, True),
    "clean_14": (20, 0, 0.0, 0, True),
    "clean_15": (300, 114, 475.0, 0, False),
}

FIXED_UTC = "2026-10-31T00:00:00+00:00"


# -- helpers ---------------------------------------------------------------------------


def table_summary() -> dict:
    return family_summary_from_family(TABLE_WORLD_FAMILY)


def make_stats(**overrides):
    stats = {
        "steps_survived": 100,
        "forage_count": 10,
        "energy_gained": 50.0,
        "damage_count": 0,
        "died": True,
        "lived_full": False,
    }
    stats.update(overrides)
    return stats


def make_entry(
    *,
    source_log="results/neval_mlp_v5/synth_0.jsonl",
    generation=1,
    stats=None,
    summary=None,
    narrative="",
    model=None,
    created_utc=FIXED_UTC,
) -> SemanticMemoryEntry:
    stats = make_stats(**(stats or {}))
    summary = table_summary() if summary is None else dict(summary)
    sha = sha256_text(source_log)
    return SemanticMemoryEntry(
        memory_id=derive_memory_id(generation, source_log, sha),
        generation=generation,
        family_id=TABLE_WORLD_FAMILY.family_id,
        family_digest=TABLE_DIGEST,
        family_summary=summary,
        world_seed=0,
        source_log=source_log,
        source_log_sha256=sha,
        behavior_stats=stats,
        created_utc=created_utc,
        narrative=narrative,
        tags=derive_tags(stats, summary),
        model=model,
    )


def write_episode(
    path: Path,
    steps,
    *,
    initial_integrity=60.0,
    world_seed=0,
) -> Path:
    """A real (hash-chained) episode log; steps = (integrity, consumed, gained, alive)."""
    log = JsonlEventLog(path)
    log.append(
        "reset",
        0,
        {
            "controller": "test",
            "world_seed": world_seed,
            "observation": {
                "alive": True,
                "energy": 50.0,
                "integrity": initial_integrity,
                "position": [2.0, 2.0],
                "step": 0,
            },
        },
    )
    for index, (integrity, consumed, gained, alive) in enumerate(steps, start=1):
        log.append(
            "step",
            index,
            {
                "action": {"kind": "forage", "dx": 0.0, "dy": 0.0},
                "info": {
                    "action": "forage",
                    "consumed_resource_id": consumed,
                    "energy_gained": gained,
                },
                "observation": {
                    "alive": alive,
                    "energy": 50.0,
                    "integrity": integrity,
                    "position": [2.0, 2.0],
                    "step": index,
                },
            },
        )
    return path


def rewrite_store_line(store_dir: Path, line_index: int, mutate) -> None:
    """Tamper with one store line in place (negative-audit fixture)."""
    path = store_dir / "semantic_memory.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    record = json.loads(lines[line_index])
    mutate(record)
    lines[line_index] = json.dumps(record, ensure_ascii=False, sort_keys=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# -- identity ------------------------------------------------------------------------


def test_table_world_digest_matches_design_document():
    assert family_digest(TABLE_WORLD_FAMILY) == TABLE_DIGEST


def test_semantic_memory_module_is_stdlib_only():
    """docs/35 §3.4: the module imports nothing from the package (pure stdlib)."""
    source = (PROJECT_ROOT / "src" / "viability_agi" / "semantic_memory.py").read_text(
        encoding="utf-8"
    )
    allowed = {
        "__future__",
        "dataclasses",
        "datetime",
        "hashlib",
        "json",
        "math",
        "pathlib",
        "statistics",
        "typing",
    }
    imported = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            imported.add(node.module.split(".")[0])
    assert imported <= allowed, f"unexpected imports: {sorted(imported - allowed)}"


# -- deterministic statistics recompute (docs/35 §2.1-2) -------------------------------


@pytest.mark.parametrize("name", sorted(V0_GOLDEN))
def test_recompute_matches_v0_golden_numbers(name):
    steps, forage, energy, damage, died = V0_GOLDEN[name]
    records = read_jsonl(REAL_LOGS / f"{name}.jsonl")
    stats = recompute_behavior_stats(records)
    assert stats["steps_survived"] == steps
    assert stats["forage_count"] == forage
    assert stats["energy_gained"] == energy
    assert stats["damage_count"] == damage
    assert stats["died"] is died
    assert stats["lived_full"] is (not died)


def test_recompute_is_bitwise_stable():
    records = read_jsonl(REAL_LOGS / "clean_10.jsonl")
    assert recompute_behavior_stats(records) == recompute_behavior_stats(records)


def test_recompute_agrees_with_llm_narrate_extraction():
    """对账 with the v0 pipeline's own extraction (llm_narrate.py:40-43): the
    recomputed stats must equal what llm_narrate reported to the LLM."""
    for name in sorted(V0_GOLDEN):
        records = read_jsonl(REAL_LOGS / f"{name}.jsonl")
        # Verbatim transcription of llm_narrate.py lines 40-43.
        steps = [r for r in records if r["event_type"] == "step"]
        food = sum(1 for r in steps if r["payload"]["info"].get("consumed_resource_id"))
        energy = sum(float(r["payload"]["info"].get("energy_gained", 0.0)) for r in steps)
        survived = bool(steps[-1]["payload"]["observation"]["alive"]) if steps else False

        stats = recompute_behavior_stats(records)
        assert stats["steps_survived"] == len(steps)
        assert stats["forage_count"] == food
        assert stats["energy_gained"] == energy
        assert stats["lived_full"] is survived


def test_damage_count_on_synthetic_log(tmp_path):
    from scripts.episodic_action_probe import damage_events_per_hundred

    path = write_episode(
        tmp_path / "damage.jsonl",
        [
            (48.0, None, 0.0, True),
            (48.0, "food-3", 25.0, True),
            (36.0, None, 0.0, True),
            (36.0, None, 0.0, False),
        ],
    )
    stats = recompute_behavior_stats(read_jsonl(path))
    assert stats["damage_count"] == 2
    assert stats["forage_count"] == 1
    assert stats["energy_gained"] == 25.0
    assert stats["died"] is True
    # Same counting rule as the registered probe, up to normalization.
    assert damage_events_per_hundred(read_jsonl(path)) == 100.0 * 2 / 4


def test_recompute_rejects_structurally_invalid_logs(tmp_path):
    empty = tmp_path / "empty.jsonl"
    empty.write_text("", encoding="utf-8")
    with pytest.raises(ValueError):
        recompute_behavior_stats(read_jsonl(empty))

    no_steps = tmp_path / "nosteps.jsonl"
    log = JsonlEventLog(no_steps)
    log.append("reset", 0, {"observation": {"integrity": 60.0}})
    with pytest.raises(ValueError):
        recompute_behavior_stats(log.read())

    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text('{"event_type": "note"}\n', encoding="utf-8")
    with pytest.raises(ValueError):
        recompute_behavior_stats(read_jsonl(ledger))


# -- v0 traceability and entry construction --------------------------------------------


@pytest.mark.parametrize("name", sorted(V0_GOLDEN))
def test_v0_product_sha256_traceability(name):
    product = json.loads(
        (V0_PRODUCTS / f"{name}.memory.json").read_text(encoding="utf-8")
    )
    log_path = PROJECT_ROOT / product["source_log"]
    assert log_path.exists()
    assert sha256_bytes(log_path.read_bytes()) == product["source_log_sha256"]
    assert product["llm_generated"] is True


def test_build_entry_from_real_v0_log_golden(tmp_path):
    log_path = REAL_LOGS / "clean_0.jsonl"
    product = json.loads((V0_PRODUCTS / "clean_0.memory.json").read_text(encoding="utf-8"))
    entry = build_entry_from_episode_log(
        log_path,
        generation=1,
        family_id=TABLE_WORLD_FAMILY.family_id,
        family_digest=TABLE_DIGEST,
        family_summary=table_summary(),
        world_seed=0,
        narrative=product["narrative"],
        model=product["model"],
        source_log=product["source_log"],
        created_utc=FIXED_UTC,
    )
    assert entry.memory_id == "sem-g1-clean_0-055aa0e0"
    assert entry.source_log_sha256 == product["source_log_sha256"]
    assert entry.behavior_stats == {
        "steps_survived": 38,
        "forage_count": 1,
        "energy_gained": 25.0,
        "damage_count": 0,
        "died": True,
        "lived_full": False,
    }
    assert entry.narrative == product["narrative"]
    assert entry.model == "qwen3.8-27b"
    assert entry.llm_generated is True
    assert entry.stats_source == "event-log-recompute"
    assert entry.world_seed == 0
    assert entry.generation == 1


def test_build_entry_rejects_non_episode_logs(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text('{"event_type": "note"}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="no leading reset"):
        build_entry_from_episode_log(
            ledger,
            generation=1,
            family_id="table_world",
            family_digest=TABLE_DIGEST,
            family_summary=table_summary(),
        )


# -- controlled tag vocabulary (docs/35 §2.2) -------------------------------------------


def test_tags_golden_samples_from_design_doc():
    """docs/35 §2.2: clean_0 -> {layout-uniform, early-death, forage-poor,
    damage-free} (exactly, as the §2.1 example entry agrees); clean_15 ->
    {layout-uniform, lived-full, forage-rich, ...}."""
    stats_0 = recompute_behavior_stats(read_jsonl(REAL_LOGS / "clean_0.jsonl"))
    tags_0 = derive_tags(stats_0, table_summary())
    assert set(tags_0) == {"layout-uniform", "early-death", "forage-poor", "damage-free"}

    stats_15 = recompute_behavior_stats(read_jsonl(REAL_LOGS / "clean_15.jsonl"))
    tags_15 = derive_tags(stats_15, table_summary())
    assert {"layout-uniform", "lived-full", "forage-rich"} <= set(tags_15)
    # The registered damage-free rule (damage_count == 0) also fires for
    # clean_15: its 300-step life took zero damage (docs/35 §2.2 threshold
    # table; the §2.2 clean_15 sample lists only the distinctive tags).
    assert stats_15["damage_count"] == 0
    assert "damage-free" in tags_15


@pytest.mark.parametrize(
    "stats_override, expected, absent",
    [
        ({"steps_survived": 49}, {"early-death"}, {"short-life"}),
        ({"steps_survived": 50}, {"short-life"}, {"early-death", "long-life"}),
        ({"steps_survived": 149}, {"short-life"}, set()),
        ({"steps_survived": 150}, {"long-life"}, {"short-life"}),
        ({"steps_survived": 300, "lived_full": True, "died": False}, {"lived-full"}, {"long-life"}),
        ({"steps_survived": 49, "lived_full": True, "died": False}, {"early-death", "lived-full"}, set()),
    ],
)
def test_life_stage_tags_boundaries(stats_override, expected, absent):
    stats = make_stats(**stats_override)
    tags = set(derive_behavior_tags(stats))
    assert expected <= tags
    assert not (absent & tags)


@pytest.mark.parametrize(
    "forage, steps, expected, absent",
    [
        (3, 100, {"forage-poor"}, {"forage-rich"}),
        (4, 100, set(), {"forage-poor", "forage-rich"}),  # 0.04 is not < 0.04
        (10, 100, {"forage-rich"}, {"forage-poor"}),  # 0.1 >= 0.1
    ],
)
def test_forage_tags_boundaries(forage, steps, expected, absent):
    tags = set(derive_behavior_tags(make_stats(forage_count=forage, steps_survived=steps)))
    assert expected <= tags
    assert not (absent & tags)


@pytest.mark.parametrize(
    "damage, expected, absent",
    [
        (0, {"damage-free"}, {"damage-heavy"}),
        (2, set(), {"damage-free", "damage-heavy"}),
        (3, {"damage-heavy"}, {"damage-free"}),
    ],
)
def test_damage_tags_boundaries(damage, expected, absent):
    tags = set(derive_behavior_tags(make_stats(damage_count=damage)))
    assert expected <= tags
    assert not (absent & tags)


def test_world_tags_boundaries():
    base = table_summary()

    clustered = {**base, "layout_mode": "clustered"}
    assert "layout-clustered" in derive_world_tags(clustered)

    # hazard pressure 17/400 = 0.0425 > 2 x 0.02 -> dense; 1/400 < 0.5 x 0.02 -> sparse
    assert "hazard-dense" in derive_world_tags({**base, "hazard_count": 17})
    assert "hazard-sparse" in derive_world_tags({**base, "hazard_count": 1})
    assert not ({"hazard-dense", "hazard-sparse"} & set(derive_world_tags(base)))

    assert "hazard-hard" in derive_world_tags({**base, "hazard_damage": 12.5})
    assert "hazard-mild" in derive_world_tags({**base, "hazard_damage": 11.5})
    assert not ({"hazard-hard", "hazard-mild"} & set(derive_world_tags(base)))

    assert "resource-dense" in derive_world_tags({**base, "resource_count": 49})
    assert "resource-sparse" in derive_world_tags({**base, "resource_count": 11})
    assert not ({"resource-dense", "resource-sparse"} & set(derive_world_tags(base)))

    assert "food-thin" in derive_world_tags({**base, "resource_energy": 20.0})
    assert "food-rich" in derive_world_tags({**base, "resource_energy": 30.0})
    assert not ({"food-thin", "food-rich"} & set(derive_world_tags(base)))


def test_derived_tags_stay_in_controlled_vocabulary():
    everything = derive_tags(
        make_stats(steps_survived=20, forage_count=5, damage_count=4),
        {**table_summary(), "layout_mode": "clustered", "hazard_damage": 15.0},
    )
    assert everything
    assert set(everything) <= CONTROLLED_TAG_VOCABULARY


# -- retrieval (docs/35 §2.3) -----------------------------------------------------------


def _store_with(tmp_path, entries):
    store = SemanticMemoryStore(tmp_path / "store")
    for entry in entries:
        store.append(entry)
    return store


def test_retrieval_is_deterministic_bitwise(tmp_path):
    entries = [
        make_entry(source_log=f"results/neval_mlp_v5/det_{i}.jsonl",
                   stats={"steps_survived": 40 + 30 * i, "forage_count": 2 * i,
                          "energy_gained": 25.0 * i})
        for i in range(5)
    ]
    store = _store_with(tmp_path, entries)
    profile = family_profile(store, family_digest=TABLE_DIGEST)
    query = build_life_start_query(TABLE_DIGEST, table_summary(), profile)
    first = retrieve(store, query.family_digest, query.family_summary,
                     query.behavior_stats, k=3, query_tags=query.tags)
    second = retrieve(store, query.family_digest, query.family_summary,
                      query.behavior_stats, k=3, query_tags=query.tags)
    assert first == second
    assert [hit.entry.memory_id for hit in first] == [hit.entry.memory_id for hit in second]
    # And the mapping on top is equally deterministic.
    assert map_to_trip_margin(first) == map_to_trip_margin(second)


def test_retrieval_tie_breaks_by_memory_id_ascending(tmp_path):
    twins = [
        make_entry(source_log=f"results/neval_mlp_v5/tie_{letter}.jsonl")
        for letter in ("b", "a")
    ]
    store = _store_with(tmp_path, twins)
    stats = twins[0].behavior_stats
    hits = retrieve(store, TABLE_DIGEST, table_summary(), stats, k=3)
    assert len(hits) == 2
    assert hits[0].score == hits[1].score  # exact float equality -> genuine tie
    assert [hit.entry.memory_id for hit in hits] == sorted(
        hit.entry.memory_id for hit in hits
    )
    assert hits[0].entry.memory_id.startswith("sem-g1-tie_a-")


def test_retrieval_respects_top_k_and_empty_store(tmp_path):
    store = _store_with(
        tmp_path,
        [make_entry(source_log=f"results/neval_mlp_v5/k_{i}.jsonl",
                    stats={"steps_survived": 50 + i}) for i in range(4)],
    )
    stats = {"steps_survived": 100, "forage_count": 10,
             "energy_gained": 50.0, "damage_count": 0}
    assert len(retrieve(store, TABLE_DIGEST, table_summary(), stats, k=3)) == 3
    assert len(retrieve(store, TABLE_DIGEST, table_summary(), stats, k=2)) == 2
    empty = SemanticMemoryStore(tmp_path / "empty")
    assert retrieve(empty, TABLE_DIGEST, table_summary(), stats) == []
    with pytest.raises(ValueError):
        retrieve(store, TABLE_DIGEST, table_summary(), stats, k=-1)


def test_retrieval_digest_mismatch_fallback_paths(tmp_path):
    store = _store_with(tmp_path, [make_entry()])
    stats = make_stats()
    same = retrieve(store, TABLE_DIGEST, table_summary(), stats)[0]
    layout_only_summary = table_summary()  # same layout_mode, foreign digest
    layout_only = retrieve(store, "f" * 64, layout_only_summary, stats)[0]
    total_mismatch_summary = {**table_summary(), "layout_mode": "clustered"}
    total_mismatch = retrieve(store, "e" * 64, total_mismatch_summary, stats)[0]

    assert same.components["family"] == 1.0
    assert layout_only.components["family"] == 0.5
    assert total_mismatch.components["family"] == 0.0
    assert same.score > layout_only.score > total_mismatch.score


def test_retrieval_excludes_underflowed_zero_scores(tmp_path):
    store = _store_with(tmp_path, [make_entry()])
    # F=0 (foreign digest + foreign layout) and world/stats dimensions so far
    # away that both Gaussians underflow to 0.0, and no query tags -> T=0.
    far_summary = {
        **table_summary(),
        "layout_mode": "clustered",
        "resource_count": 10_000,
        "hazard_count": 10_000,
    }
    far_stats = {"steps_survived": 10**6, "forage_count": 10**6,
                 "energy_gained": 10**6, "damage_count": 10**6}
    assert retrieve(store, "d" * 64, far_summary, far_stats) == []


def test_retrieval_scores_follow_the_registered_weights(tmp_path):
    entry = make_entry()
    store = _store_with(tmp_path, [entry])
    # Query exactly equal to the entry on every registered dimension, with a
    # tag set covering all four entry tags: F=W=S=1, T=1 -> score = 1.0.
    hits = retrieve(store, TABLE_DIGEST, table_summary(), entry.behavior_stats,
                    query_tags=entry.tags)
    assert hits[0].score == pytest.approx(1.0)
    assert sum(RETRIEVAL_WEIGHTS.values()) == pytest.approx(1.0)


# -- three-tier trip_margin mapping (docs/35 §3.3) ----------------------------------------


def test_map_empty_input_falls_back_to_neutral():
    decision = map_to_trip_margin([])
    assert decision.tier == "NEUTRAL"
    assert decision.trip_margin == TRIP_MARGIN_BY_TIER["NEUTRAL"] == 5.0
    assert decision.aggregates["n_hits"] == 0


def test_map_all_early_death_is_cautious():
    entry = make_entry(stats={"steps_survived": 38, "forage_count": 1})
    decision = map_to_trip_margin([entry])
    assert decision.tier == "CAUTIOUS"
    assert decision.trip_margin == 10.0
    assert decision.aggregates["p_steps"] == 38.0


def test_map_long_rich_undamaged_life_is_bold():
    entry = make_entry(
        stats={"steps_survived": 300, "forage_count": 45, "died": False, "lived_full": True}
    )
    decision = map_to_trip_margin([entry])
    assert decision.tier == "BOLD"
    assert decision.trip_margin == 2.5
    assert decision.aggregates["p_forage_density"] == pytest.approx(0.15)


def test_map_cautious_condition_dominates_bold():
    # Long life AND rich forage AND heavy damage: both CAUTIOUS (damage50 =
    # 5*50/200 = 1.25 > 1.0) and BOLD (density 0.3 > 0.1, steps > 150) fire;
    # safety wins.
    entry = make_entry(stats={"steps_survived": 200, "forage_count": 60, "damage_count": 5})
    assert map_to_trip_margin([entry]).tier == "CAUTIOUS"


def test_map_thresholds_are_strict_inequalities():
    # Exactly at every boundary: p_steps=100 (not < 100), p_damage50=1.0
    # (not > 1.0), p_forage_density=0.1 (not > 0.1) -> NEUTRAL.
    boundary = make_entry(stats={"steps_survived": 100, "forage_count": 10, "damage_count": 2})
    decision = map_to_trip_margin([boundary])
    assert decision.tier == "NEUTRAL"
    assert decision.aggregates["p_damage50"] == 1.0
    assert decision.aggregates["p_forage_density"] == pytest.approx(0.1)

    just_over = make_entry(stats={"steps_survived": 151, "forage_count": 16})
    assert map_to_trip_margin([just_over]).tier == "BOLD"  # 16/151 > 0.1, 151 > 150


def test_map_weights_hits_by_retrieval_similarity():
    bold = make_entry(source_log="results/neval_mlp_v5/w_bold.jsonl",
                      stats={"steps_survived": 300, "forage_count": 45,
                             "died": False, "lived_full": True})
    early = make_entry(source_log="results/neval_mlp_v5/w_early.jsonl",
                       stats={"steps_survived": 38, "forage_count": 1})
    from viability_agi.semantic_memory import RetrievalHit

    bold_dominant = map_to_trip_margin(
        [RetrievalHit(bold, 0.9, {}), RetrievalHit(early, 0.1, {})]
    )
    early_dominant = map_to_trip_margin(
        [RetrievalHit(bold, 0.1, {}), RetrievalHit(early, 0.9, {})]
    )
    assert bold_dominant.tier == "BOLD"
    assert early_dominant.tier == "CAUTIOUS"  # weighted p_steps = 64.2 < 100
    # Bare entries get uniform sim 1.0: mean steps 169, mean density < 0.1.
    assert map_to_trip_margin([bold, early]).tier == "NEUTRAL"


# -- family profile and life-start query on the REAL gen-1 store ---------------------------


@pytest.mark.skipif(not GEN1_STORE.exists(), reason="gen-1 store not migrated yet")
def test_family_profile_over_real_gen1_store():
    store = SemanticMemoryStore(GEN1_STORE)
    profile = family_profile(store, family_digest=TABLE_DIGEST)
    assert profile["n_entries"] == 8
    assert profile["mean"] == {
        "steps_survived": 128.75,
        "forage_count": 40.875,
        "energy_gained": 190.625,
        "damage_count": 0.0,
    }


@pytest.mark.skipif(not GEN1_STORE.exists(), reason="gen-1 store not migrated yet")
def test_life_start_retrieval_and_mapping_on_real_store():
    store = SemanticMemoryStore(GEN1_STORE)
    profile = family_profile(store, family_digest=TABLE_DIGEST)
    query = build_life_start_query(TABLE_DIGEST, table_summary(), profile)
    assert query.tags == tuple(derive_world_tags(table_summary())) == ("layout-uniform",)

    hits = retrieve(store, query.family_digest, query.family_summary,
                    query.behavior_stats, k=3, query_tags=query.tags)
    assert [hit.entry.memory_id for hit in hits] == [
        "sem-g1-clean_11-b978f177",
        "sem-g1-clean_12-ffa8cefb",
        "sem-g1-clean_0-055aa0e0",
    ]
    decision = map_to_trip_margin(hits)
    # docs/35 §6.2 protection endpoint: table-world priors land NEUTRAL.
    assert decision.tier == "NEUTRAL"
    assert decision.trip_margin == 5.0
    # Two independent runs agree bitwise (docs/35 §2.3 determinism contract).
    hits_again = retrieve(store, query.family_digest, query.family_summary,
                          query.behavior_stats, k=3, query_tags=query.tags)
    assert hits == hits_again
    assert decision == map_to_trip_margin(hits_again)


@pytest.mark.skipif(not GEN1_STORE.exists(), reason="gen-1 store not migrated yet")
def test_life_start_mapping_tiers_on_real_store_subsets():
    """CAUTIOUS from the early-death history, BOLD from the long rich history:
    the same store supports both extremes through the same pure functions."""
    store = SemanticMemoryStore(GEN1_STORE)
    summary = table_summary()

    early = family_profile(
        [e for e in store.entries() if e.behavior_stats["steps_survived"] < 50],
        family_digest=TABLE_DIGEST,
    )
    query = build_life_start_query(TABLE_DIGEST, summary, early)
    hits = retrieve(store, query.family_digest, query.family_summary,
                    query.behavior_stats, k=3, query_tags=query.tags)
    cautious = map_to_trip_margin(hits)
    assert cautious.tier == "CAUTIOUS"
    assert cautious.trip_margin == 10.0

    rich = family_profile(
        [e for e in store.entries()
         if e.behavior_stats["steps_survived"] >= 150
         and e.behavior_stats["forage_count"] / e.behavior_stats["steps_survived"] >= 0.1],
        family_digest=TABLE_DIGEST,
    )
    query = build_life_start_query(TABLE_DIGEST, summary, rich)
    hits = retrieve(store, query.family_digest, query.family_summary,
                    query.behavior_stats, k=3, query_tags=query.tags)
    bold = map_to_trip_margin(hits)
    assert bold.tier == "BOLD"
    assert bold.trip_margin == 2.5


def test_empty_profile_yields_no_query():
    assert build_life_start_query(TABLE_DIGEST, table_summary(),
                                  {"n_entries": 0, "mean": {}, "sd": {}}) is None


# -- store: append / verify / tamper detection (docs/35 §2.5, §5-4) -------------------------


def test_store_roundtrip_and_inverted_index(tmp_path):
    store_dir = tmp_path / "store"
    store = SemanticMemoryStore(store_dir)
    entries = []
    for index in range(3):
        steps = [(60.0, None, 0.0, True)] * (9 + index) + [(60.0, "food-0", 25.0, False)]
        log = write_episode(tmp_path / f"ep_{index}.jsonl", steps)
        entry = build_entry_from_episode_log(
            log,
            generation=1,
            family_id=TABLE_WORLD_FAMILY.family_id,
            family_digest=TABLE_DIGEST,
            family_summary=table_summary(),
            created_utc=FIXED_UTC,
        )
        entries.append(entry)
        assert store.append(entry, verify_source_log=True) == "appended"

    assert len(store) == 3
    assert store.verify() == []

    reloaded = SemanticMemoryStore(store_dir)
    assert reloaded.entries() == entries
    assert len(reloaded.manifest_lines()) == 3
    manifest_line = reloaded.manifest_lines()[0]
    assert manifest_line["memory_id"] == entries[0].memory_id
    assert manifest_line["generation"] == 1
    assert manifest_line["family_digest"] == TABLE_DIGEST

    index = reloaded.inverted_index()
    assert set(index) <= CONTROLLED_TAG_VOCABULARY
    for tag, ids in index.items():
        assert ids == sorted(ids)
        assert set(ids) <= set(reloaded.memory_ids())


def test_store_duplicate_id_is_idempotent_or_rejected(tmp_path):
    store_dir = tmp_path / "store"
    store = SemanticMemoryStore(store_dir)
    entry = make_entry()
    assert store.append(entry) == "appended"
    assert store.append(entry) == "skipped"
    # A REBUILT entry (fresh wall-clock created_utc, e.g. a re-run of the
    # import) is still the same content: skipped, not rejected.
    rebuilt = make_entry(source_log=entry.source_log, created_utc="2026-11-01T00:00:00+00:00")
    assert store.append(rebuilt) == "skipped"
    assert len(store) == 1

    twin = make_entry(source_log=entry.source_log, narrative="different narrative")
    assert twin.memory_id == entry.memory_id
    with pytest.raises(SemanticMemoryIntegrityError, match="different content"):
        store.append(twin)


def test_store_rejects_invalid_entries(tmp_path):
    store = SemanticMemoryStore(tmp_path / "store")

    downgraded = make_entry().to_dict()
    downgraded["llm_generated"] = False  # entry-level constant-true marker
    with pytest.raises(SemanticMemoryValidationError, match="llm_generated"):
        store.append(downgraded)

    outside = make_entry().to_dict()
    outside["tags"] = ["northeast-danger-dense"]  # LLM free keyword: v2, not v1
    with pytest.raises(SemanticMemoryValidationError, match="controlled vocabulary"):
        store.append(outside)

    unsorted = make_entry().to_dict()
    unsorted["tags"] = sorted(unsorted["tags"], reverse=True)
    with pytest.raises(SemanticMemoryValidationError, match="sorted"):
        store.append(unsorted)

    missing_key = make_entry().to_dict()
    del missing_key["family_summary"]["hazard_damage"]
    with pytest.raises(SemanticMemoryValidationError, match="hazard_damage"):
        store.append(missing_key)

    forged_id = make_entry().to_dict()
    forged_id["memory_id"] = "sem-g1-somewhere-00000000"
    with pytest.raises(SemanticMemoryValidationError, match="memory_id"):
        store.append(forged_id)

    assert len(store) == 0


def test_store_source_log_gate(tmp_path):
    log = write_episode(
        tmp_path / "gated.jsonl",
        [(60.0, None, 0.0, False)],
    )
    entry = build_entry_from_episode_log(
        log,
        generation=1,
        family_id=TABLE_WORLD_FAMILY.family_id,
        family_digest=TABLE_DIGEST,
        family_summary=table_summary(),
        created_utc=FIXED_UTC,
    )
    assert Path(entry.source_log).is_absolute()  # as_posix of the given path

    store = SemanticMemoryStore(tmp_path / "store")
    forged = make_entry(source_log=log.as_posix())  # sha is of the name, not bytes
    with pytest.raises(SemanticMemoryIntegrityError, match="hash mismatch"):
        store.append(forged, verify_source_log=True)
    missing = make_entry(source_log="results/nowhere/absent.jsonl")
    with pytest.raises(SemanticMemoryIntegrityError, match="not found"):
        store.append(missing, verify_source_log=True)
    # Without the gate the entry is accepted (the audit re-checks anyway).
    assert store.append(forged) == "appended"


def test_store_detects_entry_tampering(tmp_path):
    store_dir = tmp_path / "store"
    store = SemanticMemoryStore(store_dir)
    store.append(make_entry())
    store.append(make_entry(source_log="results/neval_mlp_v5/synth_1.jsonl"))

    def mutate(record):
        record["entry"]["narrative"] = "tampered"

    rewrite_store_line(store_dir, 0, mutate)
    with pytest.raises(SemanticMemoryIntegrityError, match="record_hash mismatch"):
        SemanticMemoryStore(store_dir)
    problems = SemanticMemoryStore(store_dir, verify_on_load=False).verify()
    assert any("record_hash mismatch" in problem for problem in problems)


def test_store_detects_manifest_tampering(tmp_path):
    store_dir = tmp_path / "store"
    store = SemanticMemoryStore(store_dir)
    store.append(make_entry())

    manifest_path = store_dir / "manifest.jsonl"
    line = json.loads(manifest_path.read_text(encoding="utf-8").splitlines()[0])
    line["entry_sha256"] = "0" * 64
    manifest_path.write_text(
        json.dumps(line, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8"
    )
    with pytest.raises(SemanticMemoryIntegrityError, match="entry_sha256 mismatch"):
        SemanticMemoryStore(store_dir)


def test_store_detects_deleted_line(tmp_path):
    store_dir = tmp_path / "store"
    store = SemanticMemoryStore(store_dir)
    store.append(make_entry())
    store.append(make_entry(source_log="results/neval_mlp_v5/synth_1.jsonl"))

    path = store_dir / "semantic_memory.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(lines[1:]) + "\n", encoding="utf-8")
    with pytest.raises(SemanticMemoryIntegrityError) as error:
        SemanticMemoryStore(store_dir)
    assert any("chain broken" in problem or "manifest has" in problem
               for problem in error.value.problems)


def test_audit_detects_sophisticated_stats_tampering(tmp_path):
    """docs/35 §5-4-ii: an attacker who rewrites behavior_stats AND rebuilds the
    hash chain AND refreshes the manifest still fails the audit — the source
    log recompute is the ground truth, hashes only make tampering detectable."""
    from scripts import sem_audit

    log = write_episode(
        tmp_path / "real.jsonl",
        [(60.0, None, 0.0, True)] * 9 + [(60.0, "food-0", 25.0, False)],
    )
    entry = build_entry_from_episode_log(
        log,
        generation=1,
        family_id=TABLE_WORLD_FAMILY.family_id,
        family_digest=TABLE_DIGEST,
        family_summary=table_summary(),
        narrative="该个体存活至第10步后死亡。期间进食1次，获得能量25.0。",
        created_utc=FIXED_UTC,
    )
    store_dir = tmp_path / "store"
    store = SemanticMemoryStore(store_dir)
    store.append(entry)

    path = store_dir / "semantic_memory.jsonl"
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    records[0]["entry"]["behavior_stats"]["steps_survived"] = 999

    previous_hash = "0" * 64
    for record in records:
        record["previous_hash"] = previous_hash
        record["record_hash"] = sha256_text(
            canonical_json({"entry": record["entry"], "previous_hash": previous_hash})
        )
        previous_hash = record["record_hash"]
    path.write_text(
        "\n".join(json.dumps(record, ensure_ascii=False, sort_keys=True) for record in records)
        + "\n",
        encoding="utf-8",
    )
    manifest_path = store_dir / "manifest.jsonl"
    manifest = [json.loads(line) for line in manifest_path.read_text(encoding="utf-8").splitlines()]
    manifest[0]["entry_sha256"] = sha256_text(canonical_json(records[0]["entry"]))
    manifest_path.write_text(
        "\n".join(json.dumps(line, ensure_ascii=False, sort_keys=True) for line in manifest)
        + "\n",
        encoding="utf-8",
    )

    # Store-level integrity is clean: the hashes were rebuilt consistently.
    assert SemanticMemoryStore(store_dir).verify() == []

    report = sem_audit.audit_store(store_dir, project_root=tmp_path)
    assert report["store_integrity"]["chain_and_manifest_valid"] is True
    entry_report = report["entries"][0]
    assert entry_report["behavior_stats_recompute_match"] is False
    assert entry_report["tags_match_mechanical_derivation"] is False
    assert entry_report["audited"] is False
    assert report["all_audited"] is False


def test_audit_narrative_numbers_are_disclosure_not_judgment(tmp_path):
    """docs/35 §5-1-iv: wrong narrative numbers are recorded but never flip
    the audited verdict — the narrative is display-only."""
    from scripts import sem_audit

    log = write_episode(
        tmp_path / "real.jsonl",
        [(60.0, None, 0.0, True)] * 9 + [(60.0, "food-0", 25.0, False)],
    )
    entry = build_entry_from_episode_log(
        log,
        generation=1,
        family_id=TABLE_WORLD_FAMILY.family_id,
        family_digest=TABLE_DIGEST,
        family_summary=table_summary(),
        narrative="编造：该个体存活至第999步，进食999次，获得能量999.0。",
        created_utc=FIXED_UTC,
    )
    store_dir = tmp_path / "store"
    store = SemanticMemoryStore(store_dir)
    store.append(entry)
    report = sem_audit.audit_store(store_dir, project_root=tmp_path)
    entry_report = report["entries"][0]
    assert entry_report["narrative_disclosure"]["steps_survived"] is False
    assert entry_report["narrative_disclosure_complete"] is False
    assert entry_report["audited"] is True
    assert report["all_audited"] is True


def test_audit_main_exit_codes(tmp_path):
    from scripts import sem_audit

    specs = [
        ("real_0.jsonl", 10, "该个体存活至第10步后死亡。期间进食1次，获得能量25.0。"),
        ("real_1.jsonl", 11, "该个体存活至第11步后死亡。期间进食1次，获得能量25.0。"),
    ]
    store_dir = tmp_path / "store"
    store = SemanticMemoryStore(store_dir)
    for name, n_steps, narrative in specs:
        log = write_episode(
            tmp_path / name,
            [(60.0, None, 0.0, True)] * (n_steps - 1) + [(60.0, "food-0", 25.0, False)],
        )
        entry = build_entry_from_episode_log(
            log,
            generation=1,
            family_id=TABLE_WORLD_FAMILY.family_id,
            family_digest=TABLE_DIGEST,
            family_summary=table_summary(),
            narrative=narrative,
            created_utc=FIXED_UTC,
        )
        store.append(entry)

    code = sem_audit.main(["--store", str(store_dir), "--project-root", str(tmp_path)])
    assert code == 0
    report = json.loads(
        (store_dir / "audit" / "audit_report.json").read_text(encoding="utf-8")
    )
    assert report["n_entries"] == 2
    assert report["all_audited"] is True

    # Tamper with the second entry -> audit fails with exit code 1.
    rewrite_store_line(store_dir, 1, lambda record: record["entry"].__setitem__(
        "narrative", record["entry"]["narrative"] + "!"
    ))
    code = sem_audit.main(["--store", str(store_dir), "--project-root", str(tmp_path)])
    assert code == 1


# -- end-to-end on the migrated gen-1 store ------------------------------------------------


@pytest.mark.skipif(not GEN1_STORE.exists(), reason="gen-1 store not migrated yet")
def test_gen1_store_audit_end_to_end():
    from scripts import sem_audit

    report = sem_audit.audit_store(GEN1_STORE)
    assert report["store_integrity"]["chain_and_manifest_valid"] is True
    assert report["n_entries"] == 8
    assert report["n_failed"] == 0
    assert report["all_audited"] is True
    for entry_report in report["entries"]:
        assert entry_report["source_log_sha256_match"] is True
        assert entry_report["source_log_chain_valid"] is True
        assert entry_report["behavior_stats_recompute_match"] is True
        assert entry_report["tags_match_mechanical_derivation"] is True
        assert entry_report["memory_id_matches_derivation"] is True
        assert entry_report["narrative_disclosure_complete"] is True


@pytest.mark.skipif(not GEN1_STORE.exists(), reason="gen-1 store not migrated yet")
def test_import_v0_is_idempotent_on_migrated_store():
    from scripts import import_semantic_v0

    before = SemanticMemoryStore(GEN1_STORE)
    ids_before = before.memory_ids()
    assert len(ids_before) == 8
    assert import_semantic_v0.main() == 0
    after = SemanticMemoryStore(GEN1_STORE)
    assert after.memory_ids() == ids_before


def test_import_script_targets_match_v0_products():
    products = sorted(V0_PRODUCTS.glob("*.memory.json"))
    assert len(products) == 8
    for product_path in products:
        product = json.loads(product_path.read_text(encoding="utf-8"))
        expected_id = derive_memory_id(
            1, product["source_log"], product["source_log_sha256"]
        )
        assert expected_id == f"sem-g1-{product_path.name.split('.')[0]}-{product['source_log_sha256'][:8]}"


# -- eval-side per-life injection (docs/35 §3.1/§3.4 Day 3 wiring) -----------------------


@pytest.mark.skipif(not GEN1_STORE.exists(), reason="gen-1 store not migrated yet")
def test_injector_life_start_rows_on_real_store():
    from viability_agi.semantic_memory import SemanticPriorInjector

    injector = SemanticPriorInjector(GEN1_STORE, k=3)
    row = injector.life_start("clean", 0, "table_world", TABLE_DIGEST, table_summary())
    assert row["condition"] == "clean" and row["seed"] == 0
    assert row["family_id"] == "table_world" and row["family_digest"] == TABLE_DIGEST
    assert row["k"] == 3 and row["profile_source"] == "family"
    assert row["memory_ids"] == [
        "sem-g1-clean_11-b978f177",
        "sem-g1-clean_12-ffa8cefb",
        "sem-g1-clean_0-055aa0e0",
    ]
    assert row["tier"] == "NEUTRAL" and row["trip_margin"] == 5.0
    assert row["fallback"] == "none"
    assert injector.lives == [row]
    # Two independent injectors agree bitwise (docs/35 §2.3 determinism contract).
    again = SemanticPriorInjector(GEN1_STORE, k=3).life_start(
        "clean", 0, "table_world", TABLE_DIGEST, table_summary()
    )
    assert again == row


def test_injector_cautious_tier_and_protocol_row_completeness(tmp_path):
    from viability_agi.semantic_memory import SemanticPriorInjector

    store = SemanticMemoryStore(tmp_path / "store")
    for index in range(3):
        store.append(
            make_entry(
                source_log=f"results/neval_mlp_v5/inj_{index}.jsonl",
                stats={"steps_survived": 30 + index, "forage_count": 0},
            )
        )
    injector = SemanticPriorInjector(tmp_path / "store", k=2)
    row = injector.life_start("clean", 7, "table_world", TABLE_DIGEST, table_summary())
    assert set(row) == {
        "condition", "seed", "family_id", "family_digest", "k",
        "profile_source", "memory_ids", "scores", "tier", "trip_margin", "fallback",
    }
    assert row["tier"] == "CAUTIOUS" and row["trip_margin"] == 10.0  # p_steps ~31 < 100
    assert len(row["memory_ids"]) == len(row["scores"]) == 2
    assert injector.lives == [row]
    injector.life_start("clean", 8, "table_world", TABLE_DIGEST, table_summary())
    assert len(injector.lives) == 2  # one protocol row per life


def test_injector_unseen_family_uses_global_profile_and_mismatch_path(tmp_path):
    """docs/35 §6.2: a family with no audited entries retrieves through the
    digest-mismatch path (F=0.5) on the global behavior profile."""
    from viability_agi.semantic_memory import SemanticPriorInjector
    from viability_agi.world_families import family_from_json

    store = SemanticMemoryStore(tmp_path / "store")
    for index in range(2):
        store.append(make_entry(source_log=f"results/neval_mlp_v5/seen_{index}.jsonl"))
    injector = SemanticPriorInjector(tmp_path / "store", k=2)

    s1 = family_from_json((PROJECT_ROOT / "configs" / "h2_families" / "s1.json").read_text(encoding="utf-8"))
    row = injector.life_start(
        "h2-pilot", 456_000, s1.family_id, family_digest(s1), family_summary_from_family(s1)
    )
    assert row["profile_source"] == "global"
    assert row["fallback"] == "digest-mismatch"
    assert len(row["memory_ids"]) == 2
    # The same unseen family queried twice hits the profile cache deterministically.
    row2 = injector.life_start(
        "h2-pilot", 456_001, s1.family_id, family_digest(s1), family_summary_from_family(s1)
    )
    assert row2["memory_ids"] == row["memory_ids"]


def test_injector_empty_store_falls_back_to_neutral(tmp_path):
    from viability_agi.semantic_memory import SemanticPriorInjector

    injector = SemanticPriorInjector(tmp_path / "never_appended")
    row = injector.life_start("clean", 0, "table_world", TABLE_DIGEST, table_summary())
    assert row["fallback"] == "empty-store"
    assert row["memory_ids"] == [] and row["scores"] == []
    assert row["tier"] == "NEUTRAL" and row["trip_margin"] == 5.0


def test_injector_protocol_rows_reflect_mocked_retrieval(tmp_path, monkeypatch):
    """The task's mock path: protocol rows mirror whatever retrieve returns."""
    import viability_agi.semantic_memory as sm
    from viability_agi.semantic_memory import RetrievalHit, SemanticPriorInjector

    store = SemanticMemoryStore(tmp_path / "store")
    entry = make_entry()
    store.append(entry)
    fake_hit = RetrievalHit(
        entry=entry, score=0.42,
        components={"family": 1.0, "world": 1.0, "stats": 1.0, "tag": 0.0},
    )
    monkeypatch.setattr(sm, "retrieve", lambda *args, **kwargs: [fake_hit])
    injector = SemanticPriorInjector(tmp_path / "store", k=3)
    row = injector.life_start("clean", 0, "table_world", TABLE_DIGEST, table_summary())
    assert row["memory_ids"] == [entry.memory_id]
    assert row["scores"] == [0.42]
    # map_to_trip_margin over the mocked hit: steps 100 at the NEUTRAL boundary.
    assert row["tier"] == "NEUTRAL"


def test_injector_rejects_bad_k_and_tampered_store(tmp_path):
    from viability_agi.semantic_memory import SemanticPriorInjector

    with pytest.raises(ValueError):
        SemanticPriorInjector(tmp_path / "empty", k=0)

    store_dir = tmp_path / "store"
    store = SemanticMemoryStore(store_dir)
    store.append(make_entry())
    rewrite_store_line(store_dir, 0, lambda record: record["entry"].__setitem__("narrative", "tampered"))
    with pytest.raises(SemanticMemoryIntegrityError):
        SemanticPriorInjector(store_dir, k=3)  # fail-closed at startup
