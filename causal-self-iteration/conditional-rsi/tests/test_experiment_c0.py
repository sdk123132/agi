import json

from conditional_receiver.experiment_c0 import build_result, write_result


def test_c0_result_matches_frozen_predictions():
    payload = build_result()
    assert payload["predictions"] == {
        "P1_negative_transfer_channel": True,
        "P2_naive_errors": True,
        "P3_old_errors": True,
        "P4_receiver_correct": True,
        "P5_probe_counts": True,
    }
    assert payload["core_pass"] is True
    assert payload["verdict"] == "C0_CORE_PASS_AWAITING_DOUBLE_RUN"
    assert payload["worlds"]["affine_world"]["RECEIVER"]["mae"] == 0.0
    assert payload["worlds"]["quadratic_world"]["RECEIVER"]["mae"] == 0.0


def test_write_result_refuses_overwrite(tmp_path):
    path = tmp_path / "result.json"
    payload = build_result()
    write_result(path, payload)
    first = path.read_bytes()
    assert json.loads(first)["experiment"] == "C0"
    try:
        write_result(path, payload)
    except FileExistsError:
        pass
    else:
        raise AssertionError("overwrite was not refused")
    assert path.read_bytes() == first