"""docs/1609 L1 baseline capture: snapshot the DEFAULT-branch behaviour of
mechanism.gate_edges / resource_gate BEFORE any src edit.

The snapshot is the reference that contract lock L1 compares against after the
per-resource flag is added (flag off must be bit-identical).

Read-only w.r.t. src; writes one new baseline product. Refuses overwrite.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import mechanism as M
from viability_agi.chain.types import Anchor

OUT = ROOT / "results" / "perres_gate_baseline_1609.json"


class _Obs:
    """Minimal observation stand-in: mechanism only reads these fields."""

    def __init__(self, position, resources, hazards=()):
        self.position = position
        self.visible_resources = list(resources)
        self.visible_hazards = list(hazards)


class _Ent:
    def __init__(self, eid, x, y, rem=25.0):
        self.entity_id = eid
        self.x = x
        self.y = y
        self.remaining_energy = rem


def build_store(hit_lo=None, hit_hi=None, miss_lo=None, miss_hi=None):
    ps = M.ParamStore()
    a = Anchor(log="baseline", step=0, record_hash="0" * 8)
    if hit_lo is not None or hit_hi is not None:
        ps.tighten("gate_hit_edge", lo=hit_lo, hi=hit_hi, anchor=a,
                   note="baseline")
    if miss_lo is not None or miss_hi is not None:
        ps.tighten("gate_miss_edge", lo=miss_lo, hi=miss_hi, anchor=a,
                   note="baseline")
    return ps


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1

    cases = []
    # a grid of stores x observations, covering hit / miss / ambiguous
    stores = {
        "empty": build_store(),
        "hit0.6": build_store(hit_lo=0.6),
        "hit0.8137": build_store(hit_lo=0.8137),
        "miss1.2": build_store(miss_hi=1.2),
        "both": build_store(hit_lo=0.6, miss_hi=1.2),
        "polluted": build_store(hit_lo=0.8137, miss_hi=1.5),
    }
    obses = {
        "near_A": _Obs((0.0, 0.0), [_Ent("food-10", 0.6085, 0.0)]),
        "on_A": _Obs((0.0, 0.0), [_Ent("food-10", 0.30, 0.0)]),
        "far_A": _Obs((0.0, 0.0), [_Ent("food-10", 2.0, 0.0)]),
        "two": _Obs((0.0, 0.0), [_Ent("food-10", 0.6085, 0.0),
                                 _Ent("food-12", 0.20, 0.0)]),
        "none": _Obs((0.0, 0.0), []),
        "depleted": _Obs((0.0, 0.0), [_Ent("food-10", 0.3, 0.0, rem=0.0)]),
    }
    for sname, ps in stores.items():
        for oname, ob in obses.items():
            he, me = M.gate_edges(ps)
            gate = M.resource_gate(ob, ps)
            plaus = sorted(e.entity_id for e in M.plausible_resources(ob, ps))
            cases.append({
                "store": sname, "obs": oname,
                "hit_edge": he, "miss_edge": me,
                "gate": gate, "plausible": plaus,
                "store_dict": ps.to_dict(),
            })

    # the 1585 pollution witness: A's hit raises the global lower account,
    # which then certifies B whose true radius is smaller.
    ps = build_store(hit_lo=0.6, miss_hi=1.5)
    a = Anchor(log="witness", step=1, record_hash="1" * 8)
    ps.tighten("gate_hit_edge", lo=0.8137, anchor=a, note="food-12 hit")
    ob_b = _Obs((0.0, 0.0), [_Ent("food-10", 0.6085, 0.0)])
    witness = {
        "hit_edge_after_pollution": M.gate_edges(ps)[0],
        "gate_on_food10": M.resource_gate(ob_b, ps),
        "note": "global account polluted by food-12 hit; food-10 true r=0.603",
    }

    payload = {
        "docs": "1609", "purpose": "L1 default-branch baseline before src edit",
        "src_file": "src/viability_agi/chain/mechanism.py",
        "n_cases": len(cases), "cases": cases, "pollution_witness": witness,
        "flag_present_before_edit": hasattr(M, "PER_RESOURCE_GATE"),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("baseline cases:", len(cases))
    print("witness:", json.dumps(witness, ensure_ascii=False))
    print("flag_present_before_edit:", payload["flag_present_before_edit"])
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())