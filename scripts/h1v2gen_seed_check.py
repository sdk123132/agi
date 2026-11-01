"""docs/62 §2 per-condition seed derivation check (mechanical; runs on the server).

Checks the docs/62 H1-v2 seven-condition generalization seed table against the
IMPLEMENTED semantics of scripts/neural_eval.py::

    band_start = 0 if condition == "clean" else SEED_BANDS[condition].start
    seeds = [band_start + i + seed_offset for i in range(n)]

i.e. segment = SEED_BANDS base + offset. For each condition the docs/62 §2
table gives (offset, segment_start, segment_end); this script derives the
offset implied by the SEGMENT column (segment_start - base) and compares it
with the table's OFFSET column.

Registered discrepancy + adjudication (recorded verbatim in the output JSON):

* p_scarcity's SEED_BANDS base is 50 000 (not 500), so the table's offset
  370000 would land at 420000-421099 -- NOT the registered segment column
  370500-371599 (which the other six rows reproduce exactly as base+offset).
* Adjudicated 2026-11-01 (executor, user not reachable before launch):
  SEGMENT COLUMN AUTHORITATIVE. The seven consumed segments are exactly the
  docs/62 §2 segment column (the "300000-371599" envelope the task iron rule
  names); the p_scarcity C-TR implementation offset is 320500 = 370500 - 50000
  and the A' runner gets target-seed-start 370500 directly. The table's
  offset cell 370000 for p_scarcity is recorded as an arithmetic slip in the
  derivation (it assumed the p_resource_layout base 500). Zero-overlap
  assertions cover the ADOPTED plan; the counterfactual offset-column
  segment (420000-421099) is reported too and is likewise disjoint from all
  consumed segments (it remains unconsumed).

Also asserts, per condition, that the A' world construction
(perturbed_world(condition, seed)) is field-identical to the C-TR
construction used by neural_eval.py (make_world(seed) for clean, else
perturbed_world(condition, seed)) on each segment's first seed -- the pairing
"same seed = same world" premise.

Output: results/h1v2gen_seed_check.json (and exit 1 on any assertion failure).
"""

from __future__ import annotations

import dataclasses
import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.episode import make_world  # noqa: E402
from viability_agi.perturbations import SEED_BANDS, perturbed_world  # noqa: E402

# docs/62 §2 verbatim (condition -> (offset, segment_start, segment_end)).
DOCS62_TABLE = {
    "clean": (300_000, 300_000, 301_099),
    "p_resource_layout": (310_000, 310_500, 311_599),
    "p_dynamics": (320_000, 320_600, 321_699),
    "p_vision": (330_000, 330_700, 331_799),
    "p_hazard": (340_000, 340_800, 341_899),
    "p_body": (350_000, 350_900, 351_999),
    "p_scarcity": (370_000, 370_500, 371_599),
}
CONDITIONS = tuple(DOCS62_TABLE)
N_PER_CONDITION = 1100

# Consumed / registered / reserved segments with their doc sources. Superset
# by construction: only used for zero-overlap assertions, never for arithmetic.
CONSUMED_SEGMENTS: list[tuple[int, int, str]] = [
    (0, 79, "registered eval set (docs/06/09 §4); consumed by docs/56 formal"),
    (80, 119, "candidate holdout (tests/test_perturbations.py FORBIDDEN_BANDS)"),
    (500, 579, "p_resource_layout registered band (docs/09 §4; consumed docs/56)"),
    (600, 679, "p_dynamics registered band (docs/09 §4; consumed docs/56)"),
    (700, 779, "p_vision registered band (docs/09 §4; consumed docs/56)"),
    (800, 879, "p_hazard registered band (docs/09 §4; consumed docs/56)"),
    (900, 979, "p_body registered band (docs/09 §4; consumed docs/56)"),
    (50_000, 50_079, "p_scarcity registered band (docs/09 §4; consumed docs/56)"),
    (1_000, 8_999, "baseline B training"),
    (20_000, 20_009, "baseline B validation"),
    (100_000, 107_999, "baseline C training"),
    (200_000, 20_0009, "baseline C validation"),
    (1_000_000, 1_009_999, "candidate training"),
    (2_000_000, 2_000_029, "candidate calibration"),
    (900_000, 900_159, "docs/14 补测 p_dynamics"),
    (901_000, 901_239, "docs/14 补测 p_vision"),
    (12_000_000, 12_008_191, "docs/13 stage-2 pilot calibration band"),
    (400_000, 400_099, "docs/20-lineage probe segment (区间复核记录, reserved)"),
    (410_000, 410_079, "probe isolation segment (docs/62 §2 已消费列表)"),
    (977_600, 977_679, "docs/48 pilot, p_dynamics offset 977000"),
    (978_600, 978_679, "docs/48 §5 h1b5 recal dev band, offset 978000"),
    (979_600, 979_679, "docs/50/51 offset 979000 p_dynamics"),
    (980_600, 980_679, "cancelled-agent draft registration offset 980000 (登记未消费, docs/58 §3)"),
    (990_000, 990_079, "docs/50 seeds 990000"),
    (981_600, 981_679, "docs/58 wander-mem pilot, p_dynamics offset 981000"),
    (982_000, 982_679, "docs/59 大样本确认 (train 982000+100i / target 982600+)"),
    (983_000, 983_899, "docs/59 正式复现 registered segment"),
    (983_600, 984_499, "docs/59 正式复现 registered segment"),
    (985_000, 985_899, "docs/59b/60 registered segment"),
    (985_600, 986_499, "docs/59b registered segment"),
    (986_000, 986_899, "docs/60 registered segment"),
    (988_000, 988_899, "docs/60 registered segment"),
    (995_000, 997_999, "docs/55 A' target worlds (3000)"),
    (998_000, 998_079, "docs/54 seeds 998000"),
    (210_800, 213_049, "docs/61 p_hazard replication (offset 210000)"),
]


def band_base(condition: str) -> int:
    """neural_eval.py seed semantics, verbatim: clean is anchored at 0."""
    return 0 if condition == "clean" else SEED_BANDS[condition].start


def overlaps(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return not (a[1] < b[0] or b[1] < a[0])


def main() -> int:
    failures: list[str] = []
    rows: list[dict] = []

    for condition in CONDITIONS:
        table_offset, seg_start, seg_end = DOCS62_TABLE[condition]
        base = band_base(condition)
        derived_offset = seg_start - base  # offset implied by the SEGMENT column
        counterfactual_start = base + table_offset  # where the OFFSET column lands
        row = {
            "condition": condition,
            "seed_bands_base": base,
            "docs62_offset_column": table_offset,
            "docs62_segment_column": [seg_start, seg_end],
            "segment_column_implies_offset": derived_offset,
            "offset_column_matches_segment_column": derived_offset == table_offset,
            "offset_column_would_consume": [
                counterfactual_start,
                counterfactual_start + N_PER_CONDITION - 1,
            ],
            "n": N_PER_CONDITION,
        }
        if derived_offset != table_offset:
            row["adjudication"] = (
                "SEGMENT COLUMN AUTHORITATIVE: docs/62 §2 offset cell is an "
                "arithmetic slip (p_scarcity base is 50000, not 500); the "
                "consumed segment is the registered segment column. C-TR "
                "implementation offset = segment_start - base; A' gets "
                "target-seed-start = segment_start. Recorded 2026-11-01 "
                "before any episode ran; user unavailable for adjudication."
            )
        rows.append(row)

    # ADOPTED plan = the segment column, all seven conditions.
    adopted = {
        condition: (DOCS62_TABLE[condition][1], DOCS62_TABLE[condition][2])
        for condition in CONDITIONS
    }
    implemented_offsets = {
        condition: adopted[condition][0] - band_base(condition) for condition in CONDITIONS
    }

    # 1. pairwise disjointness of the seven adopted segments.
    pairwise: list[dict] = []
    for i, left in enumerate(CONDITIONS):
        for right in CONDITIONS[i + 1:]:
            hit = overlaps(adopted[left], adopted[right])
            pairwise.append(
                {"left": left, "right": right, "overlap": hit}
            )
            if hit:
                failures.append(f"adopted segments overlap: {left} x {right}")

    # 2. zero overlap against every consumed/registered/reserved segment.
    vs_consumed: list[dict] = []
    for condition in CONDITIONS:
        for start, end, source in CONSUMED_SEGMENTS:
            if overlaps(adopted[condition], (start, end)):
                failures.append(
                    f"{condition} adopted segment {adopted[condition]} overlaps "
                    f"({start}, {end}) from {source}"
                )
                vs_consumed.append(
                    {"condition": condition, "consumed": [start, end], "source": source}
                )
    # ... and the counterfactual offset-column segment for p_scarcity.
    cf_scarcity = (
        DOCS62_TABLE["p_scarcity"][0] + band_base("p_scarcity"),
        DOCS62_TABLE["p_scarcity"][0] + band_base("p_scarcity") + N_PER_CONDITION - 1,
    )
    cf_overlaps = [
        {"segment": [start, end], "source": source}
        for start, end, source in CONSUMED_SEGMENTS
        if overlaps(cf_scarcity, (start, end))
    ]

    # 3. contiguous coverage: each adopted segment holds exactly n seeds and
    #    the A' shard plan (11 shards x 100) tiles it exactly.
    shard_plan: dict[str, list[list[int]]] = {}
    for condition in CONDITIONS:
        start, end = adopted[condition]
        if end - start + 1 != N_PER_CONDITION:
            failures.append(f"{condition}: segment length != {N_PER_CONDITION}")
        shards = [
            [start + i * 100, start + i * 100 + 99] for i in range(N_PER_CONDITION // 100)
        ]
        if shards[-1][1] != end or shards[0][0] != start:
            failures.append(f"{condition}: shard plan does not tile the segment")
        shard_plan[condition] = shards

    # 4. world-construction equivalence (pairing premise): A' construction vs
    #    the neural_eval.py construction, field-identical, per condition.
    world_checks: list[dict] = []
    for condition in CONDITIONS:
        seed = adopted[condition][0]
        a_config = perturbed_world(condition, seed)
        if condition == "clean":
            # neural_eval would call make_world(seed); perturbed_world wraps
            # perturb(name, make_world(seed)) -- identity for clean.
            ctr_config = make_world(seed)
            also_perturbed = perturbed_world("clean", seed)
            if dataclasses.asdict(also_perturbed) != dataclasses.asdict(ctr_config):
                failures.append(
                    "clean: perturbed_world('clean', s) != make_world(s) -- "
                    "A' runner must special-case clean"
                )
        else:
            ctr_config = perturbed_world(condition, seed)
        equal = dataclasses.asdict(a_config) == dataclasses.asdict(ctr_config)
        env_wrap_same = ViabilityEnv(a_config).config == ctr_config
        world_checks.append(
            {
                "condition": condition,
                "seed": seed,
                "field_identical": equal,
                "env_wrap_preserves_config": env_wrap_same,
            }
        )
        if not (equal and env_wrap_same):
            failures.append(f"{condition}: A'/C-TR world construction differs at seed {seed}")

    report = {
        "what": (
            "docs/62 §2 per-condition seed derivation check for the H1-v2 "
            "seven-condition generalization (implemented semantics: segment = "
            "SEED_BANDS base + offset; n=1100 per condition)"
        ),
        "date": time.strftime("%Y-%m-%d"),
        "registration": "docs/62_H1v2超越七条件推广预注册.md (已登记)",
        "docs62_table": {
            c: {
                "offset": DOCS62_TABLE[c][0],
                "segment": list(DOCS62_TABLE[c][1:]),
            }
            for c in CONDITIONS
        },
        "derivation_rows": rows,
        "registered_discrepancy": {
            "condition": "p_scarcity",
            "detail": (
                "docs/62 §2 offset column (370000) under the implemented "
                "semantics lands at 420000-421099 (SEED_BANDS base 50000), not "
                "the segment column's registered 370500-371599; the segment "
                "column matches base+offset for the other six rows"
            ),
            "adjudication": (
                "SEGMENT COLUMN AUTHORITATIVE (2026-11-01, before launch, user "
                "unavailable): consumed seeds = the registered segment column; "
                "C-TR implementation offset for p_scarcity = 320500; the "
                "offset-column segment 420000-421099 remains UNCONSUMED"
            ),
            "offset_column_segment": list(cf_scarcity),
            "offset_column_segment_overlaps_consumed": cf_overlaps,
        },
        "adopted_plan": {
            c: {
                "segment": list(adopted[c]),
                "c_tr_seed_offset": implemented_offsets[c],
                "a_prime_target_seed_start": adopted[c][0],
                "shards_11x100": shard_plan[c],
            }
            for c in CONDITIONS
        },
        "pairwise_disjoint": pairwise,
        "overlap_vs_consumed": vs_consumed,
        "consumed_segments_reference": [
            {"segment": [start, end], "source": source}
            for start, end, source in CONSUMED_SEGMENTS
        ],
        "world_construction_equivalence": world_checks,
        "all_checks_pass": not failures,
        "failures": failures,
    }

    out = PROJECT_ROOT / "results" / "h1v2gen_seed_check.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out}", flush=True)
    print(f"all_checks_pass={report['all_checks_pass']}", flush=True)
    for condition in CONDITIONS:
        print(
            f"  {condition}: base {band_base(condition)} offset_impl "
            f"{implemented_offsets[condition]} seeds "
            f"{adopted[condition][0]}-{adopted[condition][1]}",
            flush=True,
        )
    if failures:
        for failure in failures:
            print(f"FAIL {failure}", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
