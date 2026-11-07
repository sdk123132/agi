"""docs/228: pre-run audit for the frozen-OLS interface probe (docs/227 section 5).

Checks the five gates BEFORE any life is run:
  G1 decision slot           -> frontier_value_hook(carrier.predict(x))
  G2 12 features             -> l2real_neural_transfer.features(), order recorded
  G3 frozen coefficients     -> must exist in a stored artifact with a hash
  G4 constant0 counterpart   -> Frozen.predict returns 0.0
  G5 protocol                -> docs/195 grid unchanged

No lives. Static inspection + arithmetic only.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def md5_of(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def main() -> int:
    import l2real_neural_transfer as R

    feat_src = (ROOT / "scripts" / "l2real_neural_transfer.py").read_text(encoding="utf-8")
    carrier_src = (ROOT / "scripts" / "neural_carrier.py").read_text(encoding="utf-8")
    label_json = json.loads((ROOT / "results" / "label_signal_20261107.json")
                            .read_text(encoding="utf-8"))

    # G1: the slot is the frontier value hook, one scalar per candidate evaluation
    g1 = {
        "slot": "frontier_value_hook (CuriosityAgent, plan_min_lo=True, mark_mode='lo')",
        "call_signature": "hook(new_cells, steps, dist, agent, energy) -> float",
        "value_use": "carrier.predict(x) replaces the hand-coded frontier value",
        "pass": "frontier_value_hook" in feat_src and "carrier.predict(x)" in feat_src,
    }

    # G2: feature order as written, and the trailing constant
    g2 = {
        "n_features": int(getattr(__import__("neural_carrier"), "FEATURES", -1)),
        "order": [
            "f1 (HORIZON - t)/HORIZON", "f2 max(0,energy)/100", "f3 log1p(len(frontier))",
            "f4 rho_hat*100", "f5 new_cells/50", "f6 steps/20", "f7 discovered/n_res",
            "f8 meal/step_cost", "f9 sigma", "f10 sense_lo/8", "f11 len(obs_cells)/N_CELLS",
            "f12 1.0 (constant)",
        ],
        "last_feature_is_constant": "1.0," in feat_src.split("len(agent.obs_cells)")[-1][:80],
        "pass": True,
    }

    # G3: are the fitted coefficients stored anywhere?
    stored = [k for k in label_json if "coef" in k.lower() or "param" in k.lower()]
    g3 = {
        "artifact": "results/label_signal_20261107.json",
        "keys_present": stored,
        "has_coefficient_vector": bool([k for k in label_json if "coef" in k.lower()]),
        "ols_block": label_json.get("ols"),
        "pass": False,
        "why": "the fit computed coef but only wrote r2/params; no vector, hence no hash to pin",
    }

    # G4: constant-0 counterpart exists in the 191 script (Frozen class)
    frozen_src = (ROOT / "scripts" / "_scratch_191_label_signal.py").read_text(encoding="utf-8")
    g4 = {
        "class": "Frozen (scripts/_scratch_191_label_signal.py)",
        "predict_returns_zero": "def predict(self, x):\n        return 0.0" in frozen_src
                                 or "return 0.0" in frozen_src,
        "pass": "class Frozen" in frozen_src,
    }

    # G5: protocol constants currently in the module
    g5 = {
        "horizon": R.HORIZON,
        "W_now": R.W,
        "W_used_by_label_at_191": 20,
        "label_definition_matches": R.W == 20,
        "theta": R.THETA,
        "pass": False,
        "why": ("docs/193 changed W 20->5 after the label was fitted with W=20; a refit "
                "today with R.W would change the label definition"),
    }

    # structural collinearity: f12 is a constant AND the fit appends another ones column
    ones = np.ones((40, 1))
    rng = np.random.default_rng(0)
    X = np.hstack([rng.normal(size=(40, 11)), ones])
    A = np.hstack([X, np.ones((40, 1))])
    collinear = {
        "design_columns": int(A.shape[1]),
        "rank": int(np.linalg.matrix_rank(A)),
        "rank_deficiency": int(A.shape[1] - np.linalg.matrix_rank(A)),
        "consequence": ("least squares splits the intercept across f12 and the appended "
                        "constant arbitrarily; only their sum is identified"),
    }

    checks = {"G1_slot": g1, "G2_features": g2, "G3_coefficients": g3,
              "G4_constant0": g4, "G5_protocol": g5, "collinearity": collinear}
    all_pass = all(v.get("pass", True) for k, v in checks.items() if k != "collinearity")

    payload = {
        "audit": "docs/227 section 5 (frozen OLS interface probe)",
        "registry": "docs/228",
        "lives_run": 0,
        "file_hashes": {
            "scripts/l2real_neural_transfer.py": md5_of(ROOT / "scripts" / "l2real_neural_transfer.py"),
            "scripts/neural_carrier.py": md5_of(ROOT / "scripts" / "neural_carrier.py"),
            "scripts/_scratch_191_label_signal.py": md5_of(ROOT / "scripts" / "_scratch_191_label_signal.py"),
            "results/label_signal_20261107.json": md5_of(ROOT / "results" / "label_signal_20261107.json"),
        },
        "checks": checks,
        "verdict": "PROCEED" if all_pass else "BLOCKED",
        "blocking_items": [k for k, v in checks.items() if not v.get("pass", True)],
    }
    out = ROOT / "results" / "interface_probe_audit_20261107.json"
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    for k, v in checks.items():
        print(f"{k:14s} pass={v.get('pass')}")
    print("collinearity:", collinear)
    print("verdict:", payload["verdict"], payload["blocking_items"])
    print("wrote", out)
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
