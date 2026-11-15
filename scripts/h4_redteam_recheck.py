"""docs/1377: independent recheck of the RED team's H4 recompute (inbox data).

Four claims under test (RED report section 4):
  C1 move arm A ttl3 kill-true: 1283 / 1309 = 98.01%
  C2 move arm A fact-layer kill-true: 18 / 122 = 14.75%
  C3 forage fact-layer kill-true crosstab: 40 / 55 / 6 (prose 40/56/8 is an outlier)
  C4 row-level self-consistency: fact verdict and ttl3_keeps recomputed with 0 mismatch

Implementation is independent: no import of the RED script. Criterion text taken
from its published header; cross-checked against H4's own crosstab semantics.
Zero new band, zero new world, inbox read-only.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOVE = ROOT / "inbox" / "glm_h4_out_20261114" / "chain_move_rows_20261114.json"
FORAGE = ROOT / "inbox" / "glm_h4_out_20261114" / "chain_forage_rows_20261114.json"
OUT = ROOT / "results" / "h4_redteam_recheck_1377.json"
TOL = 1e-9
ARMS = ("A_ttl3eid", "B_eidonly", "C_hyb")


def in_interval_2d(r):
    return (r["lo"] - TOL <= r["d_energy"] <= r["hi"] + TOL
            and r["int_lo"] - TOL <= r["d_integrity"] <= r["int_hi"] + TOL)


def fact_recomputed(r, kind):
    fv = r.get("fact_value") or {}
    if kind == "move":
        d_pred = fv.get("d_e_pred")
    else:
        gs = fv.get("g_star")
        d_pred = (gs - 1.0) if gs is not None else None
    ip = fv.get("int_pred")
    if d_pred is None or ip is None:
        return None
    ok = (r["lo"] - TOL <= d_pred <= r["hi"] + TOL
          and r["int_lo"] - TOL <= ip <= r["int_hi"] + TOL)
    return "verified" if ok else "refuted"


def rates(rows, keep_fn, truth_fn):
    kept = [r for r in rows if keep_fn(r)]
    expired = [r for r in rows if not keep_fn(r)]
    kf = sum(1 for r in kept if not truth_fn(r))
    et = sum(1 for r in expired if truth_fn(r))
    return {"kept": len(kept), "expired": len(expired),
            "kept_false": kf, "expired_true": et,
            "kill_true_rate": round(et / len(expired), 4) if expired else None,
            "miss_rate_kept": round(kf / len(kept), 4) if kept else None}


def main():
    move = json.loads(MOVE.read_text(encoding="utf-8"))
    forage = json.loads(FORAGE.read_text(encoding="utf-8"))
    if len(move) != 48383 or len(forage) != 79518:
        print("V5_device_error: row counts", len(move), len(forage))
        return 1

    # deterministic reduction
    key = lambda r: (r["arm"], r["band"], r["seed"], r["step"], r["edge_id"])
    move.sort(key=key)
    forage.sort(key=key)

    # C4: row-level recomputation over all rows
    mism = {"fact_move": 0, "fact_forage": 0, "ttl3": 0, "in_interval": 0,
            "fact_uncomputable": 0}
    for kind, rows in (("move", move), ("forage", forage)):
        for r in rows:
            if r.get("age") is not None and "ttl3_keeps" in r:
                if (r["age"] < 3) != r["ttl3_keeps"]:
                    mism["ttl3"] += 1
            if in_interval_2d(r) != r["in_interval"]:
                mism["in_interval"] += 1
            fc = fact_recomputed(r, kind)
            if fc is None:
                mism["fact_uncomputable"] += 1
            elif fc != r["fact"]:
                mism["fact_move" if kind == "move" else "fact_forage"] += 1

    # C1/C2: move arm A
    ma = [r for r in move if r["arm"] == "A_ttl3eid"]
    t3 = rates(ma, lambda r: r["ttl3_keeps"], lambda r: r["in_interval"])
    fc_rates = rates(ma, lambda r: r["fact"] != "refuted", lambda r: r["in_interval"])
    refuted_total = sum(1 for r in ma if r["fact"] == "refuted")
    kill_true = sum(1 for r in ma if r["fact"] == "refuted" and r["in_interval"])

    # C3: forage fact-layer kill-true per arm
    forage_kill = {}
    for arm in ARMS:
        ar = [r for r in forage if r["arm"] == arm]
        rt = sum(1 for r in ar if r["fact"] == "refuted")
        kt = sum(1 for r in ar if r["fact"] == "refuted" and r["in_interval"])
        forage_kill[arm] = {"refuted_total": rt, "kill_true": kt}

    c1 = (t3["expired"] == 1309 and t3["expired_true"] == 1283)
    c2 = (refuted_total == 122 and kill_true == 18)
    c3 = ([forage_kill[a]["kill_true"] for a in ARMS] == [40, 55, 6])
    c4 = all(v == 0 for v in mism.values())

    if not c4 and (mism["fact_move"] + mism["fact_forage"]) > 0:
        verdict = "V4_field_mismatch"
    elif not c1 or not c2:
        verdict = "V2_headline_refuted"
    elif not c3:
        verdict = "V3_crosstab_refuted"
    elif c1 and c2 and c3 and c4:
        verdict = "V1_all_confirmed"
    else:
        verdict = "V5_device_error"

    res = {
        "docs": "1377", "date": "2026-11-15",
        "n_rows": {"move": len(move), "forage": len(forage)},
        "C1_move_A_ttl3": t3,
        "C1_expected": {"expired": 1309, "expired_true": 1283}, "C1_match": c1,
        "C2_move_A_fact": {"refuted_total": refuted_total, "kill_true": kill_true,
                           "kill_rate": round(kill_true / refuted_total, 4) if refuted_total else None},
        "C2_expected": {"refuted_total": 122, "kill_true": 18}, "C2_match": c2,
        "C3_forage_fact_kill_true": forage_kill,
        "C3_expected": [40, 55, 6], "C3_match": c3,
        "C4_mismatches": mism, "C4_match": c4,
        "verdict": verdict,
        "scope": "RED section 4 only (C1-C4); H4 device design not re-audited",
    }
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict)
    print("C1", t3["expired_true"], "/", t3["expired"], "match", c1,
          "| C2", kill_true, "/", refuted_total, "match", c2)
    print("C3", [forage_kill[a]["kill_true"] for a in ARMS], "match", c3,
          "| C4 mismatches", mism)
    return 0


if __name__ == "__main__":
    sys.exit(main())