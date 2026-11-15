"""Is 930's D1-new == 0 reachable together with D2 >= baseline at ANY width cap?

The previous probe (results/chain_seal_fitcarve_rule_20261112.json) tried to soften 930's
carve rule by demanding an *observed* counterexample before carving. It changed nothing:
every one of the 20 / 21 carve-outs already has at least one fit-world step inside its
region that falsifies the edge being carved. So the coverage seal costs is not an
over-carve -- it is what "one counted event refutes a law" buys.

That leaves the real question, and it is arithmetic rather than empirical:

* keeping deletion-safety by carving gives up the queries the carved edge answered right
  (132 / 18 of them), so D2 falls;
* keeping coverage by *unioning* the two intervals never adds an error and never abstains,
  but the union of `[+0.00,+0.00]` with `[+2.00,+4.50]` is 4.5 wide, and the device caps
  every claim at `MAX_CLAIM_WIDTH = 2.5` -- the cap 927 introduced precisely to stop the
  chain from winning by saying nothing falsifiable.

So D1-new and D2 are joined at the width cap, and a binary pass/fail on both hides that.
This script walks the cap and reports the frontier: for each cap, conflict pairs whose
union fits under the cap are unioned (coverage kept), the rest are carved (coverage paid).
Reported per cap: correct / coverage / errors / total width / leave-one-out new errors.

Read-only on results/ and logs/. Writes one probe artifact.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from _chain_loo_recompute import steps_from  # noqa: E402
from _chain_seal_forecast import loo  # noqa: E402
from viability_agi.chain import CausalChain, predicates, score_chain  # noqa: E402
from viability_agi.chain.types import Effect  # noqa: E402

CAPS = (2.5, 4.5, 6.5, 8.5)  # 2.5 = the shipped MAX_CLAIM_WIDTH


def load(path: Path):
    payload = json.loads(path.read_text(encoding="utf-8"))
    validation = []
    for life in payload["lives"]:
        if life["role"] == "validation":
            validation.extend(step for _, step in steps_from(Path(life["log"])))
    return payload, validation


def union(a: Effect, b: Effect) -> Effect:
    return Effect(min(a.energy_lo, b.energy_lo), max(a.energy_hi, b.energy_hi),
                  min(a.integrity_lo, b.integrity_lo), max(a.integrity_hi, b.integrity_hi))


def width(e: Effect) -> float:
    return (e.energy_hi - e.energy_lo) + (e.integrity_hi - e.integrity_lo)


def resolve(payload: dict, cap: float) -> CausalChain:
    """Union compatible-enough conflicts under the cap, carve the rest."""
    chain = CausalChain.from_dict(payload["chain"])
    for _round in range(4):
        changed = False
        live = sorted(chain.active(), key=lambda c: c.id)
        for a in live:
            for b in live:
                if a.id == b.id or a.do is not b.do or not a.when or not b.when:
                    continue
                if b.then.contains(a.then) or a.subsumes(b):
                    continue
                if not predicates.consistent(tuple(a.when) + tuple(b.when)):
                    continue
                merged = union(b.then, a.then)
                if width(merged) <= cap:
                    if merged != b.then:
                        b.then = merged
                        changed = True
                elif not any(predicates.region_contains(a.when, existing)
                             for existing in b.exceptions):
                    b.exceptions = tuple(sorted(set(b.exceptions) | {a.when}))
                    changed = True
        if not changed:
            break
    return chain


def main():
    report = {"device_cap": "MAX_CLAIM_WIDTH = 2.5", "bands": {}}
    for path in sorted(ROOT.glob("results/chain_certify_*_v021_20261112.json")):
        payload, validation = load(path)
        rows = []
        for cap in CAPS:
            chain = resolve(payload, cap)
            score = score_chain(chain, validation)
            loo_block = loo(chain, validation)
            rows.append({
                "cap": cap,
                "correct": score.correct, "coverage": score.coverage, "errors": score.errors,
                "width": score.width,
                "loo_new_errors": loo_block["new_errors"],
                "loo_inherited": loo_block["inherited_errors"],
                "loo_abstained": loo_block["abstained"],
                "meets_930_D1_new": loo_block["new_errors"] == 0,
                "meets_930_D2": score.correct >= payload["D2"]["correct"],
            })
            print(f"=== {path.name} cap={cap}")
            print(f"    对 {score.correct}（阈值 {payload['D2']['correct']}）"
                  f" 覆盖 {score.coverage} 总宽 {score.width}"
                  f" 留一新错 {loo_block['new_errors']} 弃权 {loo_block['abstained']}"
                  f" -> D1-new {'过' if rows[-1]['meets_930_D1_new'] else '不过'}"
                  f" / D2 {'过' if rows[-1]['meets_930_D2'] else '不过'}")
        report["bands"][path.name] = {
            "printed_D2_threshold": payload["D2"]["correct"],
            "sweep": rows,
            "both_pass_at_any_cap": any(r["meets_930_D1_new"] and r["meets_930_D2"]
                                        for r in rows),
        }
        print(f"    -> 两判据同时可达的 cap: "
              f"{[r['cap'] for r in rows if r['meets_930_D1_new'] and r['meets_930_D2']]}")

    dest = ROOT / "results" / "chain_width_cap_frontier_20261112.json"
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("out:", dest)


if __name__ == "__main__":
    main()
