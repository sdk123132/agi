"""Read-only independent recompute for docs/1010 closed_no_headroom re-judgement.

Verifies W8 (inbox/glm_audit_closed_evidence_20261114.md) key numbers directly
from product JSON, NOT from report prose. Zero writes, zero experiments.
"""
import io
import json
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]


def load(rel):
    p = ROOT / rel
    if not p.exists():
        print("MISSING:", rel)
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def dig(d, *keys):
    cur = d
    for k in keys:
        if cur is None:
            return None
        if isinstance(k, int):
            cur = cur[k] if isinstance(cur, list) and len(cur) > k else None
        else:
            cur = cur.get(k) if isinstance(cur, dict) else None
    return cur


print("=== C16: docs/1010 pilot r4 (band 2200100) ===")
pilot = load("results/chain_invariant_pilot_r4_2200100_20261112.json")
if pilot:
    summ = pilot.get("summary", {})
    print("summary keys:", list(summ.keys()))
    for arm in ["A", "oracle", "B", "C", "D"]:
        a = summ.get(arm, {})
        sr = a.get("survival_rate") if isinstance(a, dict) else a
        print(f"  {arm}.survival_rate = {sr}")
    sg = pilot.get("soundness_gate", {})
    print("  soundness_gate.mutation_all_failed =", sg.get("mutation_all_failed"))
    muts = sg.get("mutations", {})
    if isinstance(muts, dict):
        for mk, mv in muts.items():
            if isinstance(mv, dict):
                print(f"  mutation {mk}: violations={mv.get('violations', mv.get('n_violations'))} pass={mv.get('pass')}")
            else:
                print(f"  mutation {mk}: {mv}")
    # IN channel disability
    for key in ["n_cert_in", "total_in", "cert_in"]:
        if key in pilot:
            print(f"  pilot.{key} =", pilot[key])

print("\n=== D4: docs/1012 plan_gap (oracle dominated?) ===")
for rel in ["results/pbody_fullinfo_diag.json", "results/pbody_fullinfo_diag_off3300000.json"]:
    d = load(rel)
    if not d:
        continue
    conds = d.get("conds", {})
    pb = conds.get("p_body", {})
    print(rel)
    for k in ["normal", "fullinfo", "oracle", "info_gap", "plan_gap"]:
        print(f"  p_body.{k} = {pb.get(k)}")

print("\n=== C14 layer3: docs/1006 anchor precheck (r-free vs r-pinned) ===")
pre = load("results/chain_invariant_anchor_precheck_20261112.json")
if pre:
    agg = pre.get("aggregate", {})
    for k in ["total_decidable_r_free", "total_decidable_r_pinned", "rate_r_free",
              "rate_r_pinned", "total_in_r_free", "total_in_r_pinned",
              "total_out_r_pinned", "total_empty_feasible_r_pinned"]:
        print(f"  {k} = {agg.get(k)}")

print("\n=== done (read-only) ===")