"""Preflight part 3: is the neural carrier actually inside the decision loop?

E1/E2/E3 compare three arms that differ ONLY in the carrier. If the hook were not
wired into CuriosityAgent, all three arms would be the same agent and the judgment
would be vacuous no matter what the numbers say. Constant checks (docs/185) and
world checks (docs/186) cannot see this; only wiring can.

Method: run one episode per arm on a throwaway world (`source` kind, seed 1 - NOT a
registered band) with a spy carrier that counts how often the agent asks it for a
value and how often it is trained. Assertions:

  hook_called        > 0   the agent consults the carrier at least once
  trained_when_learn > 0   the learning arms actually update the carrier
  trained_when_null == 0   the `null` arm (lr=0) must not be trained at all

No registered band is touched, no result file of the judgment is produced.

usage: python scripts/preflight_wiring.py [--out results/preflight_wiring_....json]
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402
import l2real_neural_transfer as R  # noqa: E402


class SpyCarrier:
    """Same surface as NeuralCarrier, but records usage instead of learning."""

    def __init__(self) -> None:
        self.predict_calls = 0
        self.train_calls = 0
        self.last_x = None

    def predict(self, x) -> float:
        self.predict_calls += 1
        self.last_x = np.asarray(x, dtype=float)
        return float(np.tanh(self.last_x[0] - 0.5))

    def train_step(self, x, y, w) -> None:
        self.train_calls += 1


def main() -> int:
    t0 = time.time()
    checks: list[dict] = []
    cfg = transfer_world("source", 1)   # throwaway world; not one of the registered bands

    def run(learn: bool) -> dict:
        spy = SpyCarrier()
        out = R.run_life(spy, cfg, learn=learn)
        return {"predict_calls": spy.predict_calls, "train_calls": spy.train_calls,
                "feature_dim": 0 if spy.last_x is None else int(spy.last_x.size),
                "returned": out}

    learn_arm = run(True)
    null_arm = run(False)

    def check(name: str, ok: bool, detail) -> None:
        checks.append({"name": name, "pass": bool(ok), "detail": detail})

    check("hook_called_learn_arm", learn_arm["predict_calls"] > 0,
          {"predict_calls": learn_arm["predict_calls"]})
    check("hook_called_null_arm", null_arm["predict_calls"] > 0,
          {"predict_calls": null_arm["predict_calls"]})
    check("trained_when_learn", learn_arm["train_calls"] > 0,
          {"train_calls": learn_arm["train_calls"]})
    check("not_trained_when_null", null_arm["train_calls"] == 0,
          {"train_calls": null_arm["train_calls"]})
    check("feature_dim_matches_carrier_input", learn_arm["feature_dim"] == 12,
          {"feature_dim": learn_arm["feature_dim"]})
    check("life_returns_expected_keys",
          set(learn_arm["returned"]) == {"steps", "meals_first50", "meals_total"},
          sorted(learn_arm["returned"]))

    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "target": "docs/180 carrier wiring",
        "world": {"kind": "source", "seed": 1, "note": "throwaway, not a registered band"},
        "arms": {"learn": learn_arm, "null": null_arm},
        "all_pass": all(c["pass"] for c in checks),
        "checks": checks,
        "elapsed_seconds": round(time.time() - t0, 1),
    }
    out = ROOT / "results" / "preflight_wiring_20261107.json"
    if "--out" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--out") + 1])
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    for c in checks:
        print(("PASS " if c["pass"] else "FAIL ") + c["name"], "->",
              json.dumps(c["detail"], ensure_ascii=False)[:180])
    print("ALL_PASS" if payload["all_pass"] else "NOT_ALL_PASS", f"({len(checks)} checks)")
    print("wrote", out)
    return 0 if payload["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
