"""docs/820 contract tests: the block-vector rule must bite on new files, spare the frozen
legacy list, and reject a vector whose length disagrees with `blocks`."""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.block_vector_check import LEGACY, check  # noqa: E402


def write(tmp_path, name, payload):
    p = tmp_path / name
    p.write_text(json.dumps(payload), encoding="utf-8")
    return p


def summary(blocks, mean=0.01, positive=10):
    return {"mean": mean, "ci95": [0.0, 0.02], "mde": 0.005,
            "blocks_positive": positive, "blocks": blocks, "sign_p": 0.2}


def test_new_file_without_vector_is_violation(tmp_path):
    write(tmp_path, "new_run_20261121.json", {"gain": summary(24)})
    res = check(str(tmp_path))
    assert res["counts"]["violation"] == 1
    assert res["counts"]["legacy"] == 0


def test_new_file_with_matching_vector_passes(tmp_path):
    write(tmp_path, "new_run_20261121.json",
          {"gain": summary(24), "block_values": [0.001 * i for i in range(24)]})
    res = check(str(tmp_path))
    assert res["counts"]["ok"] == 1
    assert res["counts"]["violation"] == 0


def test_length_mismatch_is_violation(tmp_path):
    write(tmp_path, "new_run_20261121.json",
          {"gain": summary(24), "block_values": [0.001 * i for i in range(23)]})
    res = check(str(tmp_path))
    assert res["counts"]["violation"] == 1


def test_legacy_file_is_counted_separately(tmp_path):
    name = sorted(LEGACY)[0]
    write(tmp_path, name, {"gain": summary(24)})
    res = check(str(tmp_path))
    assert res["counts"]["legacy"] == 1
    assert res["counts"]["violation"] == 0


def test_nested_summary_is_found(tmp_path):
    write(tmp_path, "new_run_20261121.json", {"ladder": {"L24": summary(48)}})
    res = check(str(tmp_path))
    assert res["counts"]["violation"] == 1
    assert res["rows"][0]["path"] == "ladder/L24"


def test_median_only_report_is_violation(tmp_path):
    """docs/824: a median is the quantity that needs the vector most."""
    write(tmp_path, "new_run_20261121.json",
          {"gain": {"median": 0.004, "blocks": 24}})
    res = check(str(tmp_path))
    assert res["counts"]["violation"] == 1


def test_quantile_only_report_is_violation(tmp_path):
    write(tmp_path, "new_run_20261121.json",
          {"gain": {"p90": 0.02, "blocks": 24}})
    res = check(str(tmp_path))
    assert res["counts"]["violation"] == 1


def test_median_with_vector_passes(tmp_path):
    write(tmp_path, "new_run_20261121.json",
          {"gain": {"median": 0.004, "blocks": 24},
           "block_values": [0.001 * i for i in range(24)]})
    res = check(str(tmp_path))
    assert res["counts"]["ok"] == 1
    assert res["counts"]["violation"] == 0


def test_vector_inside_summary_dict_passes(tmp_path):
    """docs/820 says the vector must exist *in the file*; rsi_probe_*_20261121.json
    stores block_values inside the summary node itself, which the root-only lookup
    could not see."""
    write(tmp_path, "new_run_20261121.json",
          {"P1": dict(summary(25), block_values=[0.001 * i for i in range(25)])})
    res = check(str(tmp_path))
    assert res["counts"]["ok"] == 1
    assert res["counts"]["violation"] == 0


def test_vector_sibling_of_nested_summary_passes(tmp_path):
    write(tmp_path, "new_run_20261121.json",
          {"sec": {"R2": summary(25), "block_values": [0.001 * i for i in range(25)]}})
    res = check(str(tmp_path))
    assert res["counts"]["ok"] == 1
    assert res["counts"]["violation"] == 0


def test_nested_vector_wrong_length_is_violation(tmp_path):
    write(tmp_path, "new_run_20261121.json",
          {"sec": {"R2": dict(summary(25), block_values=[0.001 * i for i in range(24)])}})
    res = check(str(tmp_path))
    assert res["counts"]["violation"] == 1


def test_two_summaries_each_get_their_own_length(tmp_path):
    write(tmp_path, "new_run_20261121.json",
          {"a": dict(summary(24), block_values=[0.001 * i for i in range(24)]),
           "b": dict(summary(25), block_values=[0.001 * i for i in range(25)])})
    res = check(str(tmp_path))
    assert res["counts"]["ok"] == 2
    assert res["counts"]["violation"] == 0
