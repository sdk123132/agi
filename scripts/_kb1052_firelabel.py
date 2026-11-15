"""Correction supplement for docs/1052 (hard rule 4: the original artifacts are
NOT modified; this is a NEW file).

DEFECT: KBTriggerAgent inherits _trig_fire from the frozen TriggerAgent, which
writes  b_satisfied = (window_contra_events >= TRIG_K)  with TRIG_K == 3, never
self.k_b.  So for kb1/kb2 the ledger's b_satisfied flag under-reports B-driven
fires, and some fires carry NEITHER flag.  kb1052_main.json / kb1052_judgement.json
were produced with the flag-based fire_split and their drift-side "B-driven"
DESCRIPTIVE counts are wrong for kb1/kb2.

NOT AFFECTED: Q1/Q2 (quiet cells fired zero times in total, so B-driven is 0 under
any flag semantics), the primary endpoint (paired alive, never reads flags), the
verdict, C0 bit-exactness, zero-drift.

NO NEW WORLDS: the raw window counts are already archived, so the correct
classification is recomputed offline (worlds_run = 0).

SELF-PROOF: at k_b=3 the corrected rule must equal the frozen flag exactly.
"""
from __future__ import annotations

import io
import json
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, "results", "kb1052_main.json")
QUIET = os.path.join(ROOT, "results", "kb1052_quiet.json")
STATIC = os.path.join(ROOT, "results", "kb1052_static.json")
OUT = os.path.join(ROOT, "results", "kb1052_firelabel.json")


def classify(tr, k_b):
    b = sum(1 for t in tr if t["window_contra_events"] >= k_b)
    a = sum(1 for t in tr if t["window_miss_events"] >= 3
            and t["window_contra_events"] < k_b)
    return b, a


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    m = json.load(open(MAIN, encoding="utf-8"))
    q = json.load(open(QUIET, encoding="utf-8"))
    st = json.load(open(STATIC, encoding="utf-8"))

    # ---- self-proof at k_b == 3 ---------------------------------------------
    proof = {"n_fires_checked": 0, "mismatch": 0, "examples": []}
    for r in m["seed_rows"]:
        if r["arm"] != "kb3":
            continue
        for t in r["triggers"]:
            proof["n_fires_checked"] += 1
            flag_b = bool(t["b_satisfied"])
            corr_b = t["window_contra_events"] >= 3
            if flag_b != corr_b:
                proof["mismatch"] += 1
                if len(proof["examples"]) < 5:
                    proof["examples"].append({"cell": r["cell"], "step": t["step"]})
    proof["pass"] = proof["mismatch"] == 0
    print(f"self-proof at k_b=3: {proof['n_fires_checked']} fires, "
          f"mismatch {proof['mismatch']} -> {'PASS' if proof['pass'] else 'RED'}")

    # ---- corrected per-cell counts ------------------------------------------
    corrected, flagbased = {}, {}
    for r in m["seed_rows"]:
        key = f"{r['cell']}|{r['family']}"
        kb = {"kb1": 1, "kb2": 2, "kb3": 3}.get(r["arm"])
        c = corrected.setdefault(key, {"n_lives": 0, "n_fires": 0, "n_b_driven_fires": 0,
                                       "n_a_only_fires": 0, "n_b_driven_lives": 0,
                                       "n_any_fire_lives": 0, "n_neither_flag_fires": 0})
        f = flagbased.setdefault(key, {"n_b_driven_lives": 0, "n_b_driven_fires": 0})
        c["n_lives"] += 1
        tr = r.get("triggers") or []
        c["n_fires"] += len(tr)
        c["n_any_fire_lives"] += int(len(tr) > 0)
        c["n_neither_flag_fires"] += sum(
            1 for t in tr if not t["a_satisfied"] and not t["b_satisfied"])
        if kb is None:
            continue
        b, a = classify(tr, kb)
        c["n_b_driven_fires"] += b
        c["n_a_only_fires"] += a
        c["n_b_driven_lives"] += int(b > 0)
        f["n_b_driven_fires"] += sum(1 for t in tr if t["b_satisfied"])
        f["n_b_driven_lives"] += int(any(t["b_satisfied"] for t in tr))

    # ---- re-verify the HARD gates from raw counts ---------------------------
    gates = {}
    for src, cells in ((q["seed_rows"], ("kb1_T", "kb2_T", "kb3_T")),
                       (st["seed_rows"], ("kb1_T",))):
        for r in src:
            if r["cell"] not in cells:
                continue
            kb = {"kb1": 1, "kb2": 2, "kb3": 3}[r["arm"]]
            key = f"{r['cell']}|{r['family']}"
            g = gates.setdefault(key, {"n_lives": 0, "n_fires": 0, "n_b_driven_fires": 0,
                                       "n_b_driven_lives": 0})
            g["n_lives"] += 1
            tr = r.get("triggers") or []
            b, _ = classify(tr, kb)
            g["n_fires"] += len(tr)
            g["n_b_driven_fires"] += b
            g["n_b_driven_lives"] += int(b > 0)
    q1 = all(g["n_b_driven_lives"] == 0 for k, g in gates.items() if "_T|" in k)
    q2 = all(g["n_fires"] <= 18 for k, g in gates.items() if k.startswith(("kb1_T", "kb2_T", "kb3_T"))
             and g["n_lives"] == 1500)
    q4 = all(g["n_b_driven_lives"] == 0 for k, g in gates.items()
             if g["n_lives"] == 200)

    out = {"doc": "docs/1052 correction supplement: B-driven fire labelling",
           "worlds_run": 0,
           "defect": ("inherited _trig_fire writes b_satisfied against TRIG_K=3, not "
                      "self.k_b; kb1/kb2 B-driven counts were under-reported in "
                      "kb1052_main.json and kb1052_judgement.json"),
           "hard_rule_4": "original artifacts left byte-unchanged; this is a new file",
           "unaffected": ["Q1", "Q2", "Q4", "primary endpoint ΔΔ", "verdict",
                          "C0a/C0b bit-exactness", "zero-drift", "leak check"],
           "affected": ["drift-side descriptive B-driven counts for kb1/kb2"],
           "self_proof_kb3": proof,
           "corrected_counts": corrected, "superseded_flag_counts": flagbased,
           "gate_reverification": {"detail": gates, "Q1_b_driven_zero": q1,
                                   "Q2_quiet_budget": q2, "Q4_static": q4},
           "sources": [os.path.relpath(p, ROOT) for p in (MAIN, QUIET, STATIC)]}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("\n--- corrected vs superseded (drift cells) ---")
    for k in sorted(corrected):
        if "_S|" not in k or not k.startswith("kb"):
            continue
        c, f = corrected[k], flagbased[k]
        print(f"  {k:24s} fires {c['n_fires']:5d}  B-driven lives "
              f"{f['n_b_driven_lives']:4d} -> {c['n_b_driven_lives']:4d}  "
              f"B-driven fires {f['n_b_driven_fires']:5d} -> {c['n_b_driven_fires']:5d}  "
              f"neither-flag {c['n_neither_flag_fires']:5d}")
    print(f"\ngate re-verification: Q1 {q1} | Q2 {q2} | Q4 {q4}")
    print("wrote", os.path.relpath(OUT, ROOT))
    return 0 if (proof["pass"] and q1 and q2 and q4) else 1


if __name__ == "__main__":
    raise SystemExit(main())