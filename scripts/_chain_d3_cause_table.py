"""docs/928 D3 reads harder than the mechanism it was written to test.

D3 asks every small-gain FORAGE edge to carry a 「粮余*」 predicate. The tank arithmetic
in ``environment.py`` is

    gained = min(forage_energy_gain, resource_remaining, max_energy - energy)

so a gain below the 25 cap has *three* sufficient causes, and a fourth that is not in the
min at all: the forage step also pays energy and, inside a hazard, integrity. A chain that
found the cause through the headroom term (「油不低于80」) or through hazard cost is
refuted by D3 even though it named a true cause.

This probe does not re-run anything. It reads the certify artifacts' own `forage_edges`
table -- median nearest-resource remaining and median body energy over each edge's
support events -- and classifies each small-gain edge by which term of the min actually
binds, so D3's failures can be separated into "the chain picked the wrong cause" and
"the criterion has no term for this cause".

Read-only on results/. Writes one probe artifact.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.episode import make_world  # noqa: E402

GAIN_CAP = 25.0
SMALL_GAIN_HI = 20.0
BANDS = {
    "2190000_v021": "results/chain_certify_2190000_v021_20261112.json",
    "2191000_v021": "results/chain_certify_2191000_v021_20261112.json",
}


def config_constants():
    world = make_world(2190000)
    cfg = world.config if hasattr(world, "config") else world
    return {
        "max_energy": float(cfg.max_energy),
        "forage_energy_gain": float(cfg.forage_energy_gain),
        "hazard_damage": float(cfg.hazard_damage),
    }


def classify(block: dict, consts: dict, claimed_hi: float):
    """Which term of min(gain, remaining, max_energy - energy) binds on this edge?"""
    remaining = block["remaining_median"]
    energy = block["energy_median"]
    headroom = consts["max_energy"] - energy if energy is not None else None
    terms = {"gain_cap": consts["forage_energy_gain"]}
    if remaining is not None:
        terms["remaining"] = remaining
    if headroom is not None:
        terms["headroom"] = headroom
    binder = min(terms, key=lambda k: terms[k])
    predicted = terms[binder]
    has_hazard = any(p.startswith("险") for p in block["when"])
    reasons = {
        "headroom": binder == "headroom",
        "remaining": binder == "remaining",
        "hazard_cost": has_hazard and claimed_hi < 5.0,
    }
    named = {
        "粮余": any(p.startswith("粮余") for p in block["when"]),
        "油80": any(p.startswith("油不低于80") for p in block["when"]),
    }
    unexplained = predicted > SMALL_GAIN_HI and not reasons["hazard_cost"]
    return {
        "remaining_median": remaining,
        "energy_median": energy,
        "headroom_median": round(headroom, 2) if headroom is not None else None,
        "binding_term": binder,
        "term_value": round(predicted, 2),
        "claimed_hi": claimed_hi,
        "arithmetic_agrees": abs(predicted - claimed_hi) <= 3.0,
        "cause_hazard": reasons["hazard_cost"],
        "carries_粮余": named["粮余"],
        "carries_油80": named["油80"],
        "d3_would_pass": named["粮余"],
    }


def main():
    consts = config_constants()
    out = {"constants": consts, "bands": {}}
    for label, rel in BANDS.items():
        payload = json.loads((ROOT / rel).read_text(encoding="utf-8"))
        edges = payload["forage_edges"]
        rows = []
        for cid, block in edges.items():
            if not block["when"]:
                continue
            hi = block["then"]["energy_hi"]
            if hi >= SMALL_GAIN_HI:
                continue
            row = {"id": cid, "when": block["when"], "then": block["then"]}
            row.update(classify(block, consts, hi))
            row["net_cost"] = hi < 0.0
            row["d3_prime_pass"] = (
                hi < 0.0
                or any(p.startswith("粮余") for p in block["when"])
                or any(p.startswith("油不低于80") for p in block["when"])
            )
            rows.append(row)
        rows.sort(key=lambda r: r["id"])
        tank_rows = [r for r in rows if not r["net_cost"]]
        out["bands"][label] = {
            "small_gain_edges": rows,
            "n": len(rows),
            "n_net_cost": sum(1 for r in rows if r["net_cost"]),
            "n_failing_d3": sum(1 for r in rows if not r["d3_would_pass"]),
            "n_failing_by_headroom_cause": sum(
                1 for r in rows if not r["d3_would_pass"] and r["binding_term"] == "headroom"
            ),
            "n_failing_by_hazard_cost": sum(
                1 for r in rows if not r["d3_would_pass"] and r["cause_hazard"]
            ),
            "d3_prime": {
                "rule": "小数益（hi>=0）FORAGE 边须携带 min 三项之一：粮余*（余量）或 油不低于80（头箱上限）",
                "n_edges": len(tank_rows),
                "n_failing": sum(1 for r in tank_rows if not r["d3_prime_pass"]),
                "pass": all(r["d3_prime_pass"] for r in tank_rows),
                "arithmetic_matches": sum(1 for r in tank_rows if r["arithmetic_agrees"]),
            },
            "d3_printed_pass": payload["D3"]["pass"],
        }

    dest = ROOT / "results" / "chain_d3_cause_table_20261112.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("世界常数:", out["constants"])
    for label, block in out["bands"].items():
        d3p = block["d3_prime"]
        print(f"=== {label}  小数益 FORAGE 边 {block['n']} 条（纯代价 {block['n_net_cost']} 条）"
              f"｜D3 判不过 {block['n_failing_d3']} 条"
              f"（真因为头箱上限 {block['n_failing_by_headroom_cause']} 条，"
              f"真因为险代价 {block['n_failing_by_hazard_cost']} 条）"
              f"｜D3' 不过 {d3p['n_failing']}/{d3p['n_edges']} 条，"
              f"算术吻合 {d3p['arithmetic_matches']}/{d3p['n_edges']} 条 -> "
              f"{'过' if d3p['pass'] else '不过'}")
        for r in block["small_gain_edges"]:
            print(f"  {r['id']:5s} {'/'.join(r['when']):34s} 声称上限 {r['claimed_hi']:+6.2f} "
                  f"界项 {r['binding_term']:9s}={r['term_value']:6.2f} "
                  f"吻合 {int(r['arithmetic_agrees'])} 粮余 {int(r['carries_粮余'])} "
                  f"油80 {int(r['carries_油80'])} "
                  f"D3 {'过' if r['d3_would_pass'] else '不过'} "
                  f"D3' {'过' if r['d3_prime_pass'] else '不过'}")
    print("out:", dest)


if __name__ == "__main__":
    main()
