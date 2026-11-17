"""docs/1580 Part B: contract tests for ENERGY_ZERO_REFUSE (default OFF).

T1 default value; T2 flag-off bit-identical rescore of the docs/1562
band-2412000 stored grid (default-branch zero drift as a permanent
contract); T3 synthetic refusal case (refusal saves the life, bought=0);
T4 abundant-energy equivalence (refusal never misfires).
"""
import importlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))


def _fresh_paid():
    for m in list(sys.modules):
        if m == "d7_paid_resample" or m.startswith("d7_paid_resample."):
            del sys.modules[m]
    return importlib.import_module("d7_paid_resample")


def _row1562():
    paid = _fresh_paid()
    src = json.loads((ROOT / "results" / "d7_w5_sigma_axis_1562.json")
                     .read_text(encoding="utf-8"))
    rows = [{"seed": r["seed"], "opps": r["opps"],
             "energy_timeline": r["energy_timeline"], "passive": 0.5}
            for r in src["new_rows_full"] if r["band"] == 2412000]
    return paid, src, rows


def _rescore_rows(paid, rows):
    paid.SIGMA = 0.05
    assert paid.SIGMA == 0.05
    from d7_w4_nbuy_extension import rescore
    from d7_w4_passive_half import baseline_pooled
    base = baseline_pooled(rows)
    return rescore(rows, base["n_cert"])


def test_t1_default_flag_false():
    paid = _fresh_paid()
    assert paid.ENERGY_ZERO_REFUSE is False


def test_t2_flag_off_bit_identical_to_1562_grid():
    paid, src, rows = _row1562()
    assert paid.ENERGY_ZERO_REFUSE is False
    stored = src["per_band"]["2412000"]["grid"]
    grid = _rescore_rows(paid, rows)
    assert set(grid) == set(stored)
    for name, g in grid.items():
        o = stored[name]
        for kf in ("n_cert", "n_wrong", "alive", "bought_per_life"):
            assert g[kf] == o[kf], (name, kf, g[kf], o[kf])


def _synth_row(energy):
    return {"seed": 2412000, "passive": 0.5,
            "energy_timeline": [(s, energy) for s in range(300)],
            "opps": [{"step": 5, "eid": "food-1",
                      "apos": (0.0, 0.0), "tpos": (0.5, 0.0),
                      "d_obs": 0.5, "lo_act": 0.6, "fact": False,
                      "reachable": True, "energy_before": energy}]}


def test_t3_refusal_saves_life():
    paid = _fresh_paid()
    row = _synth_row(2.0)          # cost (8-1)*0.5 = 3.5 > 2.0 -> refuse
    paid.SIGMA = 0.2
    paid.ENERGY_ZERO_REFUSE = True
    on = paid.score_with_energy(row, 0.30, 8, 2.0)
    paid.ENERGY_ZERO_REFUSE = False
    off = paid.score_with_energy(row, 0.30, 8, 2.0)
    assert on["bought"] == 0
    assert off["bought"] == 7
    assert on["alive"] is True
    assert off["alive"] is False
    assert on["min_energy"] == pytest.approx(2.0)


def test_t4_abundant_energy_equivalence():
    paid = _fresh_paid()
    row = _synth_row(1000.0)
    paid.SIGMA = 0.2
    paid.ENERGY_ZERO_REFUSE = True
    on = paid.score_with_energy(row, 0.30, 8, 2.0)
    paid.ENERGY_ZERO_REFUSE = False
    off = paid.score_with_energy(row, 0.30, 8, 2.0)
    assert on["bought"] == off["bought"] == 7
    assert on["alive"] == off["alive"] is True
    assert on["min_energy"] == pytest.approx(off["min_energy"])
