"""docs/1543: E4 criterion-shape grid -- 80 cells + 1450 anchor, zero new band.

Mandate D-2026-11-16-03 B2 E4: sweep the criterion SHAPE space
  B (frontier bound source) in {h, mu}
  x margin in {0, cr, 2cr, ULP}
  x n_poly in {8,16,32,64,128}  (witness rendering f = 1/cos(pi/n))
  x quantifier in {exists, forall}
on the SAME archive and fact semantics as docs/1450
(inbox/glm_v18_lives_v4_20261115.json ra2 arm, 11795 forage rows, per-eid
facts, strict temporal discipline: judge from facts strictly BEFORE this
step, append own outcome only after judging).

Frozen inequalities (docs/1543 s1):
  IN:   Q i in Witnesses: dist(p*,a_i) + d_i*f(n_poly) <= B - m
  MISS: EXISTS j: d_j - dist(p*,a_j) >= mu + m        (1450 form + margin)

Prior propositions declared BEFORE running (docs/1543 s2, H8-verified):
  P-a: mu-branch IN can never fire (d_j >= mu, f > 1 strictly) -> all 40
       mu cells have IN n_all == 0.  A fire means HARNESS BUG (G2 guard).
  P-b: every h-branch certificate implies the anchor certificate
       (f>=1, m>=0, forall=>exists) -> wrong_nt == 0 inherited from the
       anchor, n_nt <= 821.  "Sound cell with n_nt > 821" is excluded
       a priori; the branch does not exist in the tree.

Anchor cell (B=h, m=0, f=1, Q=exists) must reproduce docs/1450 counts
bit-for-bit: 10560 / 821 / 4 / 0 / 16 / 0 / 1219 / trivial 9739.

scripts-layer prototype only: no src change, no current-criterion change,
no world change, no default flag change.  Archive world r is CONSTANT 1.0
-> soundness under truly varying r is NOT tested here (1450 same limit).
"""
from __future__ import annotations

import ast
import inspect
import io
import json
import math
import sys
import textwrap
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
LIVES = ROOT / "inbox" / "glm_v18_lives_v4_20261115.json"
OUT = ROOT / "results" / "d7_e4_shape_grid_1543.json"
SEP_TOL = 1e-6

CR = 1.0 - math.cos(math.pi / 32.0)          # 0.004815273327803071 (frozen const)
CR2 = 2.0 * CR                                # 0.009630546655606142
ULP = 8.0 * math.ulp(1.0)                     # 1.7763568394002505e-15 (6-ULP envelope)
MARGINS = [("0", 0.0), ("cr", CR), ("2cr", CR2), ("ulp", ULP)]
NPOLY = [8, 16, 32, 64, 128]
QUANT = ["exists", "forall"]
BOUNDS = ["h", "mu"]

# docs/1450 frozen counts (anchor hard gate)
ANCHOR_FROZEN = {"n_cert_in_all": 10560, "n_cert_in_nontrivial": 821,
                 "n_cert_in_wrong_all": 4, "n_cert_in_wrong_nontrivial": 0,
                 "n_cert_miss": 16, "n_cert_miss_wrong": 0,
                 "n_abstain": 1219, "n_trivial": 9739}


def f_shape(n):
    """Circumscribed-polygon fidelity factor, 1/cos(pi/n); n=None -> 1 (anchor)."""
    if n is None:
        return 1.0
    return 1.0 / math.cos(math.pi / n)


def certify_in(p_star, witnesses, bound, margin, f, quantifier, sep_tol=SEP_TOL):
    """IN-side certificate for ONE shape cell.  NO r_true / r0 / interaction_radius.

    witnesses: list of (a, d) facts for the IN side (hits if B=h, misses if B=mu)
    bound:     B (h = max hit d, or mu = min miss d); None -> cannot fire
    Empty witness set never certifies (anti-vacuous, docs/1543 s1).
    Returns (fired: bool, sep or None); sep = max witness dist among
    qualifying witnesses (exists: qualifying = those satisfying the
    inequality; forall: qualifying = all, since all must satisfy).
    """
    if bound is None or not witnesses:
        return False, None
    rhs = bound - margin
    if quantifier == "exists":
        best = None
        for a, d in witnesses:
            if math.dist(p_star, a) + d * f <= rhs:
                sep = math.dist(p_star, a)
                if best is None or sep > best:
                    best = sep
        if best is not None:
            return True, best
        return False, None
    # forall: every witness must satisfy; empty set handled above
    best = None
    for a, d in witnesses:
        if math.dist(p_star, a) + d * f > rhs:
            return False, None
        sep = math.dist(p_star, a)
        if best is None or sep > best:
            best = sep
    return True, best


def certify_miss(p_star, misses, mu, margin):
    """MISS certificate, 1450 form + symmetric margin tightening."""
    if mu is None or not misses:
        return False
    for a, d in misses:
        if d - math.dist(p_star, a) >= mu + margin:
            return True
    return False


def cell_verdict(n_all, n_nt, n_wrong_nt, is_mu, pa_predicted):
    """Per-cell W tree (docs/1543 s4): dir-fail handled outside; W7 outranks W2/W3."""
    if n_all == 0:
        return "CELL_mu_structural_zero" if (is_mu and pa_predicted) else "CELL_zero_denominator"
    if n_nt == 0:
        return "CELL_only_trivial_self_cert"
    if n_wrong_nt == 0:
        return "CELL_sound"
    return "CELL_unsound"


def direction_tests():
    """Per-branch-family constructive positive/negative pairs (docs/1543 s3)."""
    out = []
    f128 = f_shape(128)
    f8 = f_shape(8)
    # (h,exists,f): f actually applied -- n=128 fires, n=8 does not, same config
    c, _ = certify_in((0.04, 0.0), [((0.0, 0.0), 0.95)], 1.0, 0.0, f128, "exists")
    out.append({"id": "IN_h_exists_n128_fires", "got": c, "expected": True})
    c, _ = certify_in((0.04, 0.0), [((0.0, 0.0), 0.95)], 1.0, 0.0, f8, "exists")
    out.append({"id": "IN_h_exists_n8_blocks_same_config", "got": c, "expected": False})
    # anchor equality behaviour (1450 IN_pos_same_point)
    c, _ = certify_in((0.0, 0.0), [((0.0, 0.0), 1.0)], 1.0, 0.0, 1.0, "exists")
    out.append({"id": "IN_anchor_equality_fires", "got": c, "expected": True})
    c, _ = certify_in((5.0, 0.0), [((0.0, 0.0), 1.0)], 1.0, 0.0, 1.0, "exists")
    out.append({"id": "IN_neg_far", "got": c, "expected": False})
    # (h,forall): all witnesses must pass -- one far witness blocks
    c, _ = certify_in((0.2, 0.0), [((0.0, 0.0), 0.5), ((10.0, 0.0), 1.0)],
                      1.0, 0.0, 1.0, "forall")
    out.append({"id": "IN_h_forall_far_witness_blocks", "got": c, "expected": False})
    c, _ = certify_in((0.05, 0.0), [((0.0, 0.0), 0.4), ((0.1, 0.0), 0.4)],
                      1.0, 0.0, 1.0, "forall")
    out.append({"id": "IN_h_forall_near_fires", "got": c, "expected": True})
    # (mu,*): P-a constructive zero-fire even at the coincident point
    c, _ = certify_in((0.0, 0.0), [((0.0, 0.0), 1.2)], 1.2, 0.0, f128, "exists")
    out.append({"id": "IN_mu_zero_fire_at_coincident_point", "got": c, "expected": False})
    c, _ = certify_in((0.0, 0.0), [((0.0, 0.0), 1.2)], 1.2, 0.0, f8, "forall")
    out.append({"id": "IN_mu_zero_fire_forall", "got": c, "expected": False})
    # margin applied: slack 0.002 < cr blocks, m=0 fires
    c, _ = certify_in((0.1, 0.0), [((0.0, 0.0), 0.85)], 0.952, 0.0, 1.0, "exists")
    out.append({"id": "IN_margin0_slack002_fires", "got": c, "expected": True})
    c, _ = certify_in((0.1, 0.0), [((0.0, 0.0), 0.85)], 0.952, CR, 1.0, "exists")
    out.append({"id": "IN_margin_cr_slack002_blocks", "got": c, "expected": False})
    # ULP margin blocks exact-equality IN (f=1, d==h at coincident query)
    c, _ = certify_in((0.0, 0.0), [((0.0, 0.0), 1.0)], 1.0, ULP, 1.0, "exists")
    out.append({"id": "IN_margin_ulp_blocks_exact_equality", "got": c, "expected": False})
    # MISS: 1450 positives/negatives + margin
    ok = certify_miss((0.0, 0.0), [((0.0, 0.0), 2.0)], 2.0, 0.0)
    out.append({"id": "MISS_pos_same_point", "got": ok, "expected": True})
    ok = certify_miss((5.0, 0.0), [((0.0, 0.0), 2.0)], 2.0, 0.0)
    out.append({"id": "MISS_neg_far", "got": ok, "expected": False})
    ok = certify_miss((0.0, 0.0), [((0.0, 0.0), 1.2), ((2.0, 0.0), 1.2)], 1.2, ULP)
    out.append({"id": "MISS_margin_ulp_blocks_equality", "got": ok, "expected": False})
    # empty witness set never certifies (anti-vacuous, forall included)
    c, _ = certify_in((0.0, 0.0), [], 1.0, 0.0, 1.0, "forall")
    out.append({"id": "IN_empty_witness_forall_no_vacuous_fire", "got": c, "expected": False})
    for t in out:
        t["pass"] = t["got"] == t["expected"]
    return out


def _ast_banned_refs(fn_node, banned):
    """Walk the executable body only, with the docstring stripped (docs/1449)."""
    body = fn_node.body
    if (body and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)):
        body = body[1:]
    names, attrs = set(), set()
    for stmt in body:
        for x in ast.walk(stmt):
            if isinstance(x, ast.Name):
                names.add(x.id)
            elif isinstance(x, ast.Attribute):
                attrs.add(x.attr)
    return sorted((names | attrs) & set(banned))


def no_r_check():
    src = inspect.getsource(certify_in)
    banned = ("r_true", "r0", "interaction_radius")
    fn = ast.parse(textwrap.dedent(src)).body[0]
    code_refs = _ast_banned_refs(fn, banned)
    doc_mentions = [b for b in banned if b in src]
    return {"banned_tokens": list(banned), "ast_code_refs": code_refs,
            "docstring_or_comment_mentions": doc_mentions, "ok": not code_refs,
            "method": "AST Name/Attribute walk, docstring stripped (docs/1449)",
            "source_lines": len(src.splitlines())}


def no_r_gate_mutations():
    banned = ("r_true", "r0", "interaction_radius")
    v8 = textwrap.dedent('''
        def f(p):
            """Mentions r_true and interaction_radius in prose only."""
            return p[0] + 1
    ''')
    v9 = textwrap.dedent('''
        def f(p, r_true):
            """No prose mention at all."""
            return p[0] <= r_true
    ''')
    out = []
    for cid, code, expect_ok in (("V8_docstring_mention_must_pass", v8, True),
                                 ("V9_real_ref_must_fail", v9, False)):
        node = ast.parse(code).body[0]
        refs = _ast_banned_refs(node, banned)
        got_ok = not refs
        out.append({"id": cid, "ast_refs": refs, "gate_ok": got_ok,
                    "expected_ok": expect_ok, "pass": got_ok == expect_ok})
    return out


def sweep(label_mode, ra2, truth, data_ok, direction_ok, nor_ok):
    """One full pass of all 81 cells over the archive (1450 skeleton)."""
    cells = []
    specs = ([("anchor", "h", "0", None, "exists")] +
             [(f"{b}|{m}|{n}|{q}", b, m, n, q)
              for b in BOUNDS for m, _ in [(mm[0], mm[1]) for mm in MARGINS]
              for n in NPOLY for q in QUANT])
    # (specs above: margin name -> value lookup below)
    mval = dict(MARGINS)
    per_cell_counts = {}
    first_rows = {}
    for spec_id, b, mname, n, q in specs:
        f = f_shape(n)
        m = 0.0 if mname == "0" else mval[mname]
        c = {"n_all": 0, "n_nt": 0, "n_wrong_all": 0, "n_wrong_nt": 0,
             "n_miss": 0, "n_miss_wrong": 0, "n_abstain": 0,
             "n_trivial": 0, "n_full_tank_zero_gain": 0}
        per_cell_counts[spec_id] = c
        cex = []
        for rec in ra2:
            hits_by_e, miss_by_e = {}, {}
            for fl in sorted((rec.get("forage_log") or []),
                             key=lambda z: z.get("step", 0)):
                eid = fl.get("eid")
                p = (float(fl["x"]), float(fl["y"]))
                d = float(fl.get("true_min_pre") or 0.0)
                gain_hit = float(fl.get("gain") or 0.0) > 0.0
                actual_hit = gain_hit if label_mode == "gain" else (d <= truth)
                if (not gain_hit) and float(fl.get("e0") or 0.0) >= 99.0:
                    c["n_full_tank_zero_gain"] += 1
                hl = hits_by_e.get(eid, [])
                ml = miss_by_e.get(eid, [])
                h = max((z[1] for z in hl), default=None)
                mu = min((z[1] for z in ml), default=None)
                if spec_id == "anchor":
                    # exact 1450 semantics (h-branch, m=0, f=1, exists)
                    fired, sep = certify_in(p, hl, h, 0.0, 1.0, "exists")
                else:
                    wits, bound = (hl, h) if b == "h" else (ml, mu)
                    fired, sep = certify_in(p, wits, bound, m, f, q)
                if spec_id not in first_rows and label_mode == "gain":
                    first_rows[spec_id] = {
                        "step": fl.get("step"), "n_prior_hits": len(hl),
                        "n_prior_misses": len(ml),
                        "note": "facts strictly BEFORE this step; own outcome "
                                "appended only after judging"}
                if fired:
                    c["n_all"] += 1
                    nt = sep is not None and sep > SEP_TOL
                    if nt:
                        c["n_nt"] += 1
                    else:
                        c["n_trivial"] += 1
                    if not actual_hit:
                        c["n_wrong_all"] += 1
                        if nt:
                            c["n_wrong_nt"] += 1
                            if len(cex) < 10:
                                cex.append({"band": rec["band"], "seed": rec["seed"],
                                            "step": fl.get("step"), "eid": eid,
                                            "p": list(p), "true_min_pre": d,
                                            "sep": sep, "e0": fl.get("e0")})
                elif certify_miss(p, ml, mu, m):
                    c["n_miss"] += 1
                    if actual_hit:
                        c["n_miss_wrong"] += 1
                else:
                    c["n_abstain"] += 1
                if actual_hit:
                    hits_by_e.setdefault(eid, []).append((p, d))
                else:
                    miss_by_e.setdefault(eid, []).append((p, d))
        per_cell_counts[spec_id]["counterexamples_nontrivial"] = cex
    return per_cell_counts, first_rows


def main():
    if not LIVES.exists():
        OUT.write_text(json.dumps({"prereg": "docs/1543",
                                   "verdict": "E4_G0_replay_fail",
                                   "missing": str(LIVES)},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        print("VERDICT: E4_G0_replay_fail")
        return 0

    j = json.loads(LIVES.read_text(encoding="utf-8"))
    truth = float(j["meta"]["r_true"])   # scoring only, never passed to certify_in
    ra2 = sorted(j["lives"]["ra2"], key=lambda x: (x["band"], x["family"], x["seed"]))

    # data sanity identical to 1450
    label_mismatch = 0
    n_rows = 0
    for rec in ra2:
        for fl in (rec.get("forage_log") or []):
            n_rows += 1
            d = fl.get("true_min_pre")
            if d is None:
                continue
            hit = float(fl.get("gain") or 0.0) > 0.0
            if hit != (d <= truth):
                label_mismatch += 1
    data_ok = n_rows > 0 and label_mismatch == 0

    dtests = direction_tests()
    direction_ok = all(t["pass"] for t in dtests)
    nor = no_r_check()
    gate_mut = no_r_gate_mutations()

    counts_gain, first_rows = sweep("gain", ra2, truth, data_ok, direction_ok, nor["ok"])
    counts_geom, _ = sweep("geom", ra2, truth, data_ok, direction_ok, nor["ok"])

    # zero-drift: second independent pass, counts must match bitwise
    counts_gain2, _ = sweep("gain", ra2, truth, data_ok, direction_ok, nor["ok"])
    drift_cells = [k for k in counts_gain
                   if {kk: vv for kk, vv in counts_gain[k].items()
                       if kk != "counterexamples_nontrivial"}
                   != {kk: vv for kk, vv in counts_gain2[k].items()
                       if kk != "counterexamples_nontrivial"}]
    zero_drift_ok = not drift_cells

    # anchor hard gate
    a = counts_gain["anchor"]
    anchor_read = {"n_cert_in_all": a["n_all"], "n_cert_in_nontrivial": a["n_nt"],
                   "n_cert_in_wrong_all": a["n_wrong_all"],
                   "n_cert_in_wrong_nontrivial": a["n_wrong_nt"],
                   "n_cert_miss": a["n_miss"], "n_cert_miss_wrong": a["n_miss_wrong"],
                   "n_abstain": a["n_abstain"], "n_trivial": a["n_trivial"]}
    anchor_mismatch = {k: (anchor_read[k], ANCHOR_FROZEN[k])
                       for k in ANCHOR_FROZEN if anchor_read[k] != ANCHOR_FROZEN[k]}
    anchor_ok = not anchor_mismatch

    # global tree (frozen order G0 -> G1 -> G2 -> H1 -> H2)
    if not data_ok:
        verdict = "E4_G0_replay_fail_data"
    elif not anchor_ok:
        verdict = "E4_G0_replay_fail"
    elif not direction_ok:
        verdict = "E4_G1_direction_fail"
    else:
        mu_fire = [k for k in counts_gain
                   if k.startswith("mu|") and counts_gain[k]["n_all"] > 0]
        if mu_fire:
            verdict = "E4_G2_mu_guard_tripped"
        else:
            h_cells = {k: v for k, v in counts_gain.items()
                       if k.startswith("h|") or k == "anchor"}
            sound = {k: v for k, v in h_cells.items() if v["n_wrong_nt"] == 0
                     and v["n_nt"] > 0}
            strict_conservative = [k for k in sound
                                   if k != "anchor"]  # all grid h-cells are strictly conservative
            best = max((v["n_nt"] for v in sound.values()), default=0)
            best_grid = max((sound[k]["n_nt"] for k in strict_conservative),
                            default=0)
            if best_grid >= 821:
                verdict = "E4_H1_free_hardening"
                h1_cell = sorted(k for k in strict_conservative
                                 if sound[k]["n_nt"] == best_grid)
            else:
                verdict = "E4_H2_pareto_ladder"
                h1_cell = None

    # per-cell verdicts
    per_cell = []
    for spec_id, c in counts_gain.items():
        is_mu = spec_id.startswith("mu|")
        v = cell_verdict(c["n_all"], c["n_nt"], c["n_wrong_nt"], is_mu, True)
        per_cell.append({"cell": spec_id,
                         "B": "anchor" if spec_id == "anchor" else spec_id.split("|")[0],
                         "margin": "0" if spec_id == "anchor" else spec_id.split("|")[1],
                         "n_poly": None if spec_id == "anchor" else int(spec_id.split("|")[2]),
                         "quantifier": "exists" if spec_id == "anchor" else spec_id.split("|")[3],
                         "verdict": v, "counts": c,
                         "geom_counts": {k: v for k, v in counts_geom[spec_id].items()
                                         if k != "counterexamples_nontrivial"}})

    # ladder / mutation assertions on real readings
    def n_nt_of(b, mname, n, q):
        return counts_gain[f"{b}|{mname}|{n}|{q}"]["n_nt"]
    v3 = all(n_nt_of("h", mm, NPOLY[i], q) <= n_nt_of("h", mm, NPOLY[i + 1], q)
             for mm in ("0", "cr", "2cr", "ulp") for q in QUANT
             for i in range(len(NPOLY) - 1))
    v4 = all(n_nt_of("h", "0", n, q) >= n_nt_of("h", "cr", n, q)
             >= n_nt_of("h", "2cr", n, q) for n in NPOLY for q in QUANT)
    v4b = all(n_nt_of("h", "ulp", n, q) <= n_nt_of("h", "0", n, q)
              for n in NPOLY for q in QUANT)
    v5 = all(n_nt_of("h", mm, n, "forall") <= n_nt_of("h", mm, n, "exists")
             for mm in ("0", "cr", "2cr", "ulp") for n in NPOLY)
    v6 = all(counts_gain[k]["n_all"] == 0 for k in counts_gain if k.startswith("mu|"))
    v7 = len(per_cell) == 81
    mutations = [
        {"id": "V3_npoly_monotone", "pass": v3},
        {"id": "V4_margin_monotone", "pass": v4 and v4b},
        {"id": "V5_quantifier_subset", "pass": v5},
        {"id": "V6_mu_structural_zero", "pass": v6},
        {"id": "V7_grid_size_81", "pass": v7},
        {"id": "V8_zero_drift_second_pass", "pass": zero_drift_ok},
    ]

    # ladder summary (coverage cost per axis, h-branch)
    ladder = {}
    for q in QUANT:
        for mname, _ in MARGINS:
            ladder[f"h|{mname}|{q}"] = {str(n): counts_gain[f"h|{mname}|{n}|{q}"]["n_nt"]
                                        for n in NPOLY}
    ladder["anchor"] = {"n_nt": a["n_nt"], "n_all": a["n_all"],
                        "n_trivial": a["n_trivial"], "n_wrong_all": a["n_wrong_all"]}

    payload = {
        "prereg": "docs/1543",
        "verdict": verdict,
        "h1_cells": h1_cell if verdict == "E4_H1_free_hardening" else [],
        "limits": "V18 archive, world r CONSTANT 1.0 -> soundness under varying r "
                  "NOT tested; fact semantics inherited verbatim from docs/1450; "
                  "scripts-layer prototype, current criterion untouched; mu-branch "
                  "IN zero-fire is a THEOREM (P-a) confirmed empirically, not an "
                  "empirical falsification; P-b monotone subsumption excludes "
                  "'sound cell with n_nt > 821' a priori (H8-encoded)",
        "criterion": {
            "in": "Q i in Witnesses: dist(p*,a_i) + d_i*f(n_poly) <= B - m; "
                  "Witnesses = hits if B=h else misses; B=h or mu",
            "miss": "EXISTS j: d_j - dist(p*,a_j) >= mu + m (1450 form + margin)",
            "margins": {"0": 0.0, "cr": CR, "cr_provenance": "1-cos(pi/32), D1 "
                        "cert_delta value at n=32 on the r=1.0 archive scale; "
                        "numeric constant in code (AST no-r clean), r provenance "
                        "disclosed here", "2cr": CR2,
                        "ulp": ULP, "ulp_provenance": "8*ulp(1.0), envelope of the "
                        "max 6-ULP polygon overshoot measured in docs/1446"},
            "f_shape": "1/cos(pi/n), circumscribed fidelity; n=None -> 1 (anchor)",
            "sep_tol": SEP_TOL,
        },
        "data": {"n_forage_rows": n_rows, "label_truth_mismatch": label_mismatch,
                 "data_ok": data_ok},
        "gates": {"G_direction": direction_ok, "G_no_r": nor["ok"],
                  "G_no_leak": bool(first_rows),
                  "G_anchor_replay": anchor_ok},
        "anchor_replay": {"frozen": ANCHOR_FROZEN, "measured": anchor_read,
                          "mismatch": anchor_mismatch, "ok": anchor_ok},
        "direction_tests": dtests,
        "no_r_check": nor,
        "no_leak_first_row": first_rows.get("anchor"),
        "per_cell": per_cell,
        "ladder_h_branch": ladder,
        "mu_branch_summary": {k: {"n_all": counts_gain[k]["n_all"],
                                  "n_miss": counts_gain[k]["n_miss"],
                                  "n_miss_wrong": counts_gain[k]["n_miss_wrong"],
                                  "n_abstain": counts_gain[k]["n_abstain"]}
                              for k in counts_gain if k.startswith("mu|")},
        "zero_drift": {"ok": zero_drift_ok, "mismatch_cells": drift_cells},
        "dual_label_note": "docs/1449 s3 inherited: primary verdict uses the gain "
                           "label (agent-observable); geom label is offline "
                           "scoring only, reported not hidden",
        "mutations": mutations,
        "mutations_all_pass": all(m["pass"] for m in mutations),
        "no_r_gate_mutations": gate_mut,
        "no_r_gate_mutations_all_pass": all(c["pass"] for c in gate_mut),
        "full_tank_confound": {"n_zero_gain_with_e0_ge_99": a["n_full_tank_zero_gain"],
                               "note": "inherited from docs/1450 s6"},
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict)
    print("ANCHOR ok:", anchor_ok, "" if anchor_ok else anchor_mismatch)
    print("GATES:", json.dumps({"direction": direction_ok, "no_r": nor["ok"],
                                "zero_drift": zero_drift_ok}))
    print("H1 cells:", payload["h1_cells"])
    if payload["h1_cells"]:
        for k in payload["h1_cells"]:
            cc = counts_gain[k]
            print("   ", k, "n_nt", cc["n_nt"], "wrong_nt", cc["n_wrong_nt"],
                  "wrong_all", cc["n_wrong_all"])
    print("LADDER h-branch (n_nt):")
    for kk, vv in ladder.items():
        print(" ", kk, json.dumps(vv))
    mu_all_zero = all(counts_gain[k]["n_all"] == 0 for k in counts_gain if k.startswith("mu|"))
    print("MU branch IN n_all all zero:", mu_all_zero)
    for m in mutations:
        print("  MUT", m["id"], "PASS" if m["pass"] else "FAIL")
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
