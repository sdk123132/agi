"""Contract tests for docs/757: the identity warning must catch new files and spare history."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import axisA_identity_check as chk  # noqa: E402

CUTOFF = 2_000_000_000.0        # far future: everything written now is "new"
IDENT = {"arm": "nearest:0.20+h1.5", "control": "cells", "anchor": 20,
         "question_id": "Q1_adopted_rule_s8"}


def write(tmp_path: Path, name: str, payload: dict, mtime: float, ledger: bool = True) -> Path:
    """Write a stub result.  docs/781 made a ledger mandatory, so it is injected by default;
    the three tests that need its absence pass ledger=False."""
    data = dict(payload)
    if ledger and "seed_rows" not in data:
        data["seed_rows"] = {"blocks": 24, "seeds": 8}
    path = tmp_path / name
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.utime(path, (mtime, mtime))
    return path


def band(mean: float) -> dict:
    return {"band": 2090000, "mean": mean, "ci95": [mean - 0.02, mean + 0.02]}


def test_new_file_without_identity_is_flagged(tmp_path):
    p = write(tmp_path, "axisA_new.json",
              {"family": "sparse_8", "bands": [band(0.05), band(0.06)]}, 2_100_000_000.0)
    row = chk.check_file(str(p), CUTOFF)
    assert row["status"] == "violation"
    assert row["violations"] == 2 and row["deltas"] == 2


def test_file_level_comparison_passes(tmp_path):
    p = write(tmp_path, "axisA_new.json",
              {"family": "sparse_8", "comparison": IDENT, "bands": [band(0.05), band(0.06)]},
              2_100_000_000.0)
    row = chk.check_file(str(p), CUTOFF)
    assert row["status"] == "ok" and row["violations"] == 0


def test_node_level_comparison_passes(tmp_path):
    node = dict(band(0.05), comparison=IDENT)
    p = write(tmp_path, "axisA_new.json", {"family": "sparse_8", "bands": [node]},
              2_100_000_000.0)
    row = chk.check_file(str(p), CUTOFF)
    assert row["status"] == "ok" and row["with_identity"] == 1


def test_incomplete_comparison_is_not_identity(tmp_path):
    node = dict(band(0.05), comparison={"arm": "nearest", "control": "cells"})
    p = write(tmp_path, "axisA_new.json", {"family": "sparse_8", "bands": [node]},
              2_100_000_000.0)
    assert chk.check_file(str(p), CUTOFF)["violations"] == 1


def test_history_is_grandfathered(tmp_path):
    p = write(tmp_path, "axisA_old.json",
              {"family": "sparse_8", "bands": [band(0.05)]}, 1_900_000_000.0)
    row = chk.check_file(str(p), CUTOFF)
    assert row["status"] == "grandfathered" and row["violations"] == 0


def test_file_without_deltas_is_ignored(tmp_path):
    p = write(tmp_path, "axisA_table.json", {"table": {"k": 3, "pooled": 0.1}},
              2_100_000_000.0)
    assert chk.check_file(str(p), CUTOFF)["status"] == "no_deltas"


def test_warn_mode_never_fails_the_build():
    assert chk.exit_code(5, strict=False) == 0
    assert chk.exit_code(5, strict=True) == 1
    assert chk.exit_code(0, strict=True) == 0


def test_unknown_question_is_a_violation(tmp_path):
    bad = dict(IDENT, question_id="Q9_invented")
    p = write(tmp_path, "axisA_new.json",
              {"family": "sparse_8", "comparison": bad, "bands": [band(0.05)],
               "seed_rows": {"blocks": 24, "seeds": 8}},
              2_100_000_000.0)
    row = chk.check_file(str(p), CUTOFF, {"Q1_adopted_rule_s8"})
    assert row["violations"] == 1 and row["unknown_question"] == 1


def test_known_question_passes_with_vocabulary(tmp_path):
    p = write(tmp_path, "axisA_new.json",
              {"family": "sparse_8", "comparison": IDENT, "bands": [band(0.05)],
               "seed_rows": {"blocks": 24, "seeds": 8}},
              2_100_000_000.0)
    row = chk.check_file(str(p), CUTOFF, {"Q1_adopted_rule_s8"})
    assert row["violations"] == 0 and row["unknown_question"] == 0


def test_unknown_anchor_is_a_violation(tmp_path):
    bad = dict(IDENT, anchor=30)
    p = write(tmp_path, "axisA_new.json",
              {"family": "sparse_8", "comparison": bad, "bands": [band(0.05)],
               "seed_rows": {"blocks": 24, "seeds": 8}},
              2_100_000_000.0)
    row = chk.check_file(str(p), CUTOFF, {"Q1_adopted_rule_s8"}, {5, 10, 20})
    assert row["violations"] == 1 and row["bad_value"] == 1


def test_string_blocks_is_a_violation(tmp_path):
    bad = dict(IDENT, blocks="24")
    p = write(tmp_path, "axisA_new.json",
              {"family": "sparse_8", "comparison": bad, "bands": [band(0.05)],
               "seed_rows": {"blocks": 24, "seeds": 8}},
              2_100_000_000.0)
    row = chk.check_file(str(p), CUTOFF, {"Q1_adopted_rule_s8"}, {5, 10, 20})
    assert row["violations"] == 1 and row["bad_value"] == 1


def test_zero_blocks_is_a_violation(tmp_path):
    bad = dict(IDENT, blocks=0)
    p = write(tmp_path, "axisA_new.json",
              {"family": "sparse_8", "comparison": bad, "bands": [band(0.05)],
               "seed_rows": {"blocks": 24, "seeds": 8}},
              2_100_000_000.0)
    row = chk.check_file(str(p), CUTOFF, {"Q1_adopted_rule_s8"}, {5, 10, 20})
    assert row["violations"] == 1 and row["bad_value"] == 1


def test_valid_anchor_and_blocks_pass(tmp_path):
    good = dict(IDENT, blocks=24)
    p = write(tmp_path, "axisA_new.json",
              {"family": "sparse_8", "comparison": good, "bands": [band(0.05)],
               "seed_rows": {"blocks": 24, "seeds": 8}},
              2_100_000_000.0)
    row = chk.check_file(str(p), CUTOFF, {"Q1_adopted_rule_s8"}, {5, 10, 20})
    assert row["violations"] == 0 and row["bad_value"] == 0


def test_blocks_match_dict_seed_rows(tmp_path):
    good = dict(IDENT, blocks=24)
    p = write(tmp_path, "axisA_new.json",
              {"family": "sparse_8", "comparison": good, "bands": [band(0.05)],
               "seed_rows": {"blocks": 24, "seeds": 8}},
              2_100_000_000.0)
    row = chk.check_file(str(p), CUTOFF, {"Q1_adopted_rule_s8"}, {5, 10, 20})
    assert row["violations"] == 0 and row["blocks_mismatch"] == 0


def test_blocks_mismatch_is_a_violation(tmp_path):
    bad = dict(IDENT, blocks=12)
    p = write(tmp_path, "axisA_new.json",
              {"family": "sparse_8", "comparison": bad, "bands": [band(0.05)],
               "seed_rows": {"blocks": 24, "seeds": 8}},
              2_100_000_000.0)
    row = chk.check_file(str(p), CUTOFF, {"Q1_adopted_rule_s8"}, {5, 10, 20})
    assert row["violations"] == 1 and row["blocks_mismatch"] == 1


def test_blocks_without_seed_rows_are_unverifiable(tmp_path):
    good = dict(IDENT, blocks=24)
    p = write(tmp_path, "axisA_new.json",
              {"family": "sparse_8", "comparison": good, "bands": [band(0.05)]},
              2_100_000_000.0, ledger=False)
    row = chk.check_file(str(p), CUTOFF, {"Q1_adopted_rule_s8"}, {5, 10, 20})
    # blocks cannot be cross-checked, and since docs/781 the missing ledger itself is a violation
    assert row["blocks_unverifiable"] == 1 and row["blocks_mismatch"] == 0
    assert row["violations"] == 1 and row["missing_seed_rows"] == 1


def test_blocks_match_list_seed_rows(tmp_path):
    rows = [{"band": 2290000, "block": b, "seed": s}
            for b in range(8) for s in range(4)]
    good = dict(IDENT, blocks=8)
    p = write(tmp_path, "axisA_new.json",
              {"family": "sparse_8", "comparison": good, "bands": [band(0.05)],
               "seed_rows": rows}, 2_100_000_000.0)
    row = chk.check_file(str(p), CUTOFF, {"Q1_adopted_rule_s8"}, {5, 10, 20})
    assert row["violations"] == 0 and row["seed_blocks"] == 8


def test_missing_seed_rows_is_a_violation(tmp_path):
    p = write(tmp_path, "axisA_new.json",
              {"family": "sparse_8", "comparison": IDENT, "bands": [band(0.05)]},
              2_100_000_000.0, ledger=False)
    row = chk.check_file(str(p), CUTOFF, {"Q1_adopted_rule_s8"}, {5, 10, 20})
    # docs/781: the two rounds of warning are over, a missing ledger now fails the file
    assert row["missing_seed_rows"] == 1 and row["violations"] == 1


def test_seed_rows_present_is_not_flagged(tmp_path):
    p = write(tmp_path, "axisA_new.json",
              {"family": "sparse_8", "comparison": IDENT, "bands": [band(0.05)],
               "seed_rows": {"blocks": 24, "seeds": 8}},
              2_100_000_000.0)
    row = chk.check_file(str(p), CUTOFF, {"Q1_adopted_rule_s8"}, {5, 10, 20})
    assert row["missing_seed_rows"] == 0 and row["violations"] == 0


def test_history_without_seed_rows_is_exempt(tmp_path):
    p = write(tmp_path, "axisA_old.json",
              {"family": "sparse_8", "comparison": IDENT, "bands": [band(0.05)]},
              1_900_000_000.0, ledger=False)
    row = chk.check_file(str(p), CUTOFF, {"Q1_adopted_rule_s8"}, {5, 10, 20})
    assert row["missing_seed_rows"] == 0 and row["status"] == "grandfathered"


def test_seeds_match_ledger(tmp_path):
    good = dict(IDENT, seeds=8)
    p = write(tmp_path, "axisA_new.json",
              {"family": "sparse_8", "comparison": good, "bands": [band(0.05)],
               "seed_rows": {"blocks": 24, "seeds": 8}},
              2_100_000_000.0)
    row = chk.check_file(str(p), CUTOFF, {"Q1_adopted_rule_s8"}, {5, 10, 20})
    assert row["violations"] == 0 and row["seeds_mismatch"] == 0


def test_seeds_mismatch_is_a_violation(tmp_path):
    bad = dict(IDENT, seeds=12)
    p = write(tmp_path, "axisA_new.json",
              {"family": "sparse_8", "comparison": bad, "bands": [band(0.05)],
               "seed_rows": {"blocks": 24, "seeds": 8}},
              2_100_000_000.0)
    row = chk.check_file(str(p), CUTOFF, {"Q1_adopted_rule_s8"}, {5, 10, 20})
    assert row["violations"] == 1 and row["seeds_mismatch"] == 1


def test_seeds_without_ledger_count_are_unverifiable(tmp_path):
    good = dict(IDENT, seeds=8)
    p = write(tmp_path, "axisA_new.json",
              {"family": "sparse_8", "comparison": good, "bands": [band(0.05)],
               "seed_rows": {"blocks": 24}},
              2_100_000_000.0)
    row = chk.check_file(str(p), CUTOFF, {"Q1_adopted_rule_s8"}, {5, 10, 20})
    assert row["violations"] == 0 and row["seeds_unverifiable"] == 1


def test_list_seed_rows_catch_a_wrong_count(tmp_path):
    rows = [{"band": 2290000, "block": b, "seed": s}
            for b in range(8) for s in range(4)]
    bad = dict(IDENT, blocks=24)
    p = write(tmp_path, "axisA_new.json",
              {"family": "sparse_8", "comparison": bad, "bands": [band(0.05)],
               "seed_rows": rows}, 2_100_000_000.0)
    row = chk.check_file(str(p), CUTOFF, {"Q1_adopted_rule_s8"}, {5, 10, 20})
    assert row["violations"] == 1 and row["blocks_mismatch"] == 1


def test_cli_strict_fails_on_violation(tmp_path, monkeypatch):
    write(tmp_path, "axisA_new.json",
          {"family": "sparse_8", "bands": [band(0.05)]}, 2_100_000_000.0)
    monkeypatch.setattr(sys, "argv",
                        ["prog", "--root", str(tmp_path), "--strict", "--no-write"])
    assert chk.main() == 1


def test_cli_strict_passes_when_compliant(tmp_path, monkeypatch):
    write(tmp_path, "axisA_new.json",
          {"family": "sparse_8", "comparison": IDENT, "bands": [band(0.05)],
           "seed_rows": {"blocks": 24, "seeds": 8}},
          2_100_000_000.0)
    monkeypatch.setattr(sys, "argv",
                        ["prog", "--root", str(tmp_path), "--strict", "--no-write"])
    assert chk.main() == 0
