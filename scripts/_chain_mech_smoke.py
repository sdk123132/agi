"""SMOKE TEST ONLY — debugging v0.4 on docs/930 logs. NOT a judgment run.

The pre-registered judgment runs on bands 2193000/2194000 (docs/948 §5). Nothing
here is a result; this only checks that the learner runs, grows forms, and reports
its unidentified parameters. Output is deliberately named _smoke.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import MechLearner, transitions_from_log  # noqa: E402
from viability_agi.chain.mechanism import holds, width  # noqa: E402

ART = ROOT / "results/chain_certify_2190000_v030_full_r2_20261112.json"


def main() -> None:
    started = time.time()
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    payload = json.loads(ART.read_text(encoding="utf-8"))
    learner = MechLearner()
    fit, val = [], []
    lives = payload["lives"]
    if limit:
        lives = [l for l in lives if l["role"] == "fit"][:limit] + \
                [l for l in lives if l["role"] != "fit"][:max(1, limit // 2)]
    for life in lives:
        ts = transitions_from_log(life["log"])
        (fit if life["role"] == "fit" else val).extend(ts)

    for t in fit:
        learner.observe_fit(t)
    for t in val:
        learner.observe_validation(t)
    print(f"fit {len(fit)} val {len(val)}  refutations {len(learner.refutations)}"
          f"  pending {len(learner._pending)}  ({time.time() - started:.1f}s)")
    print("--- before revise ---")
    print(learner.explain())

    entries = learner.revise()
    print(f"--- revise: {len(entries)} entries, accepts {learner.accepts}, "
          f"rollbacks {learner.rollbacks} ({time.time() - started:.1f}s)")
    print(learner.explain())

    errors, coverage, total, points = 0, 0, 0.0, 0
    per_action = {}
    for t in val:
        b = learner.predict(t.pre, t.action)
        if b is None:
            continue
        coverage += 1
        w = width(b)
        total += w
        points += (w <= 1e-9)
        ok = holds(b, t.post)
        errors += (not ok)
        k = t.action.kind.value
        d = per_action.setdefault(k, {"n": 0, "wrong": 0})
        d["n"] += 1
        d["wrong"] += (not ok)

    print("--- validation ---")
    print(json.dumps({"coverage": coverage, "correct": coverage - errors,
                      "errors": errors, "width_mean": round(total / max(1, coverage), 6),
                      "point_fraction": round(points / max(1, coverage), 6),
                      "per_action": per_action}, ensure_ascii=False))
    print("--- unidentified (D5) ---")
    print(json.dumps(learner.unidentified(), ensure_ascii=False, indent=1))
    print("--- journal (all) ---")
    for e in learner.journal:
        print(" ", e["kind"], e["target"], e["reason"])
    print(f"--- pending after revise: {len(learner._pending)}")
    fit_wrong = {}
    for t in fit:
        b = learner.predict(t.pre, t.action)
        if b is not None and not holds(b, t.post):
            k = t.action.kind.value
            fit_wrong[k] = fit_wrong.get(k, 0) + 1
    print("--- fit still wrong:", json.dumps(fit_wrong))

    out = ROOT / f"results/chain_mech_smoke{'_limit%d' % limit if limit else ''}_20261112.json"
    out.write_text(json.dumps({
        "note": "SMOKE ONLY on docs/930 band 2190000 logs; not a judgment run",
        "elapsed_s": round(time.time() - started, 2),
        "learner": learner.to_dict(),
        "validation": {"coverage": coverage, "correct": coverage - errors,
                       "errors": errors, "width_mean": round(total / max(1, coverage), 6),
                       "point_fraction": round(points / max(1, coverage), 6),
                       "per_action": per_action},
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", out.name)


if __name__ == "__main__":
    main()