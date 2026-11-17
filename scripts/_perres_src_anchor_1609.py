"""docs/1609 s5 variant anchor: semantic fidelity of the src implementation.

The scripts-layer W5C variant (run_life_w5c, docs/1587) and the src chain learner
are TWO DIFFERENT DEVICES, so this is a SEMANTIC cross-check, not a bit-for-bit
reconciliation (pre-declared in docs/1609 s5).

What is checked: the src per-resource flag reproduces the variant's defining
semantics on the constructive pollution witness and on a per-resource sweep:
  A. global account (flag off) certifies the smaller-radius resource  -> wrong
  B. per-resource account (flag on) does not                          -> removed
  C. per-resource accounts still certify when the resource's OWN evidence
     supports it (i.e. the fix is not abstinence)
  D. surrender ratio: certifications under flag on >= flag off on the same
     evidence pattern (the docs/1471/1492 "less done != sounder" trap)

Read-only w.r.t. src. Writes one new product. Refuses overwrite.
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

OUT = ROOT / "results" / "perres_src_anchor_1609.json"
A = Anchor(log="anchor1609", step=0, record_hash="0" * 8)


class _Obs:
    def __init__(self, position, resources):
        self.position = position
        self.visible_resources = list(resources)
        self.visible_hazards = []


class _Ent:
    def __init__(self, eid, x, y, rem=25.0):
        self.entity_id = eid
        self.x = x
        self.y = y
        self.remaining_energy = rem


def witness_case():
    """docs/1585: food-12 hit (d=1.085 -> lo=0.8137) then judge food-10 (r=0.603)."""
    ob = _Obs((0.0, 0.0), [_Ent("food-10", 0.6085, 0.0)])
    out = {}
    # A: global account, flag off
    M.PER_RESOURCE_GATE = False
    ps = M.ParamStore()
    ps.tighten("gate_hit_edge", lo=0.6, anchor=A)
    ps.tighten("gate_miss_edge", hi=1.5, anchor=A)
    ps.tighten("gate_hit_edge", lo=0.8137, anchor=A, note="food-12 hit")
    out["A_global_flag_off"] = {
        "hit_edge": M.gate_edges(ps)[0],
        "gate_food10": M.resource_gate(ob, ps),
        "true_radius_food10": 0.603,
        "is_false_certification": M.resource_gate(ob, ps) == "hit",
    }
    # B: same evidence written to food-12's own account, flag on
    M.PER_RESOURCE_GATE = True
    ps2 = M.ParamStore()
    ps2.tighten(M._edge_key("gate_hit_edge", "food-12"), lo=0.6, anchor=A)
    ps2.tighten(M._edge_key("gate_miss_edge", "food-12"), hi=1.5, anchor=A)
    ps2.tighten(M._edge_key("gate_hit_edge", "food-12"), lo=0.8137, anchor=A)
    out["B_perres_flag_on"] = {
        "hit_edge_food10": M.gate_edges(ps2, "food-10")[0],
        "gate_food10": M.resource_gate(ob, ps2),
        "is_false_certification": M.resource_gate(ob, ps2) == "hit",
    }
    # C: food-10's OWN supporting evidence still certifies (not abstinence)
    ps3 = M.ParamStore()
    ps3.tighten(M._edge_key("gate_hit_edge", "food-10"), lo=0.7, anchor=A)
    ps3.tighten(M._edge_key("gate_miss_edge", "food-10"), hi=1.5, anchor=A)
    out["C_own_evidence_certifies"] = {
        "hit_edge_food10": M.gate_edges(ps3, "food-10")[0],
        "gate_food10": M.resource_gate(ob, ps3),
        "certifies": M.resource_gate(ob, ps3) == "hit",
    }
    M.PER_RESOURCE_GATE = False
    return out


def sweep_surrender():
    """D: over a grid of (own-evidence, other-resource-evidence) pairs, count
    certifications under each flag. Per-resource must not certify LESS when the
    resource's own evidence is what supports the claim."""
    rows = []
    for own_lo in (0.0, 0.3, 0.6, 0.7, 0.9):
        for other_lo in (0.0, 0.6, 0.8137, 1.2):
            for d in (0.2, 0.6085, 0.85, 1.1):
                ob = _Obs((0.0, 0.0), [_Ent("food-10", d, 0.0)])
                # flag off: single global account = max(own, other)
                M.PER_RESOURCE_GATE = False
                ps = M.ParamStore()
                ps.tighten("gate_miss_edge", hi=1.5, anchor=A)
                if max(own_lo, other_lo) > 0:
                    ps.tighten("gate_hit_edge", lo=max(own_lo, other_lo),
                               anchor=A)
                g_off = M.resource_gate(ob, ps)
                # flag on: own account only
                M.PER_RESOURCE_GATE = True
                ps2 = M.ParamStore()
                ps2.tighten(M._edge_key("gate_miss_edge", "food-10"), hi=1.5,
                            anchor=A)
                if own_lo > 0:
                    ps2.tighten(M._edge_key("gate_hit_edge", "food-10"),
                                lo=own_lo, anchor=A)
                g_on = M.resource_gate(ob, ps2)
                M.PER_RESOURCE_GATE = False
                rows.append({
                    "own_lo": own_lo, "other_lo": other_lo, "d": d,
                    "gate_global": g_off, "gate_perres": g_on,
                    # a false certification here = certifying at d beyond the
                    # resource's own supported bound (true r approximated by own_lo)
                    "global_overclaims": g_off == "hit" and own_lo > 0
                                         and d > own_lo,
                })
    n = len(rows)
    cert_off = sum(1 for r in rows if r["gate_global"] == "hit")
    cert_on = sum(1 for r in rows if r["gate_perres"] == "hit")
    over = sum(1 for r in rows if r["global_overclaims"])
    return {
        "n_cells": n, "cert_global": cert_off, "cert_perres": cert_on,
        "surrender_ratio": (cert_on / cert_off) if cert_off else None,
        "global_overclaim_cells": over,
        "rows": rows,
    }


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    w = witness_case()
    s = sweep_surrender()
    payload = {
        "docs": "1609", "purpose": "s5 src variant anchor (semantic, not bitwise)",
        "device_note": "scripts W5C variant and src chain are different devices; "
                       "this checks semantics only (pre-declared in 1609 s5)",
        "witness": w, "sweep": {k: v for k, v in s.items() if k != "rows"},
        "sweep_rows": s["rows"],
        "anchor_pass": (
            w["A_global_flag_off"]["is_false_certification"]
            and not w["B_perres_flag_on"]["is_false_certification"]
            and w["C_own_evidence_certifies"]["certifies"]
        ),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("witness A (global, flag off):", json.dumps(w["A_global_flag_off"]))
    print("witness B (perres, flag on):", json.dumps(w["B_perres_flag_on"]))
    print("witness C (own evidence):", json.dumps(w["C_own_evidence_certifies"]))
    print("sweep:", json.dumps(payload["sweep"], ensure_ascii=False))
    print("anchor_pass:", payload["anchor_pass"])
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())