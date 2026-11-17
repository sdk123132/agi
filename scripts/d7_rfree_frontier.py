"""docs/1447 + docs/1448: an r-free frontier criterion, tested on real archive data.

Why: docs/1446 proved the CURRENT IN criterion is structurally unreachable --
the inscribed polygon's vertices sit exactly on radius r, so max_dist(p) <= r
has zero mathematical margin and floating point pushes it to 1.0000000000000009.
n_poly 8..256 all abstain, even standing on the bite point.

docs/1311 (b+ layer, V1 verified) says certification can avoid referencing r at
all.  This implements that IDEA on the repository's real archived forage stream.

IMPORTANT HONESTY NOTE (docs/1448 s2): this is NOT a literal translation of
1311's criterion.  1311 quantifies over resource placements q; the archive logs
only AGENT positions, not resource coordinates.  So this is a sound-by-
construction instance built from triangle inequalities on agent positions:

  hit fact (a_i, d_i):  r >= d_i          -> h(t) = max_i d_i   (proven lower bound)
  miss fact (a_j, d_j): r <  d_j          -> mu(t) = min_j d_j  (proven upper bound)

  certified-IN(p*,t)   iff EXISTS i: dist(p*,a_i) + d_i <= h(t)
  certified-MISS(p*,t) iff EXISTS j: d_j - dist(p*,a_j) >= mu(t)

Neither h nor mu uses config r or r_true.  r_true appears ONLY in scoring.

TRIVIAL SELF-CERTIFICATION IS SEPARATED (docs/1448 s3): when p* == a_i the
condition holds by equality, which is exactly the 486 trivial self-certifications
docs/1370 measured.  Reporting n_cert_in_all > 0 as "solved" would be passing off
trivial self-certification as informative certification.  The PRIMARY denominator
is n_cert_in_nontrivial (contributing hit point farther than sep_tol=1e-6, the
tolerance already used by the current criterion at line 219 -- not invented here).

Limits: archive world r is CONSTANT 1.0; this does NOT test soundness under a
truly varying r.  Zero new band/world/life.  No src change, no change to the
current criterion, no world upgrade, no default flag change.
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
OUT = ROOT / "results" / "d7_rfree_frontier_1449.json"
SEP_TOL = 1e-6


def certify(p_star, hits, misses, h, mu, sep_tol=SEP_TOL):
    """r-free frontier certification.  NO r_true / r0 / interaction_radius here.

    hits:   list of (a_i, d_i) proven lower-bound facts
    misses: list of (a_j, d_j) proven upper-bound facts
    h:      max hit distance (proven lower bound on the radius)
    mu:     min miss distance (proven upper bound on the radius)
    Returns (claim, contributing_distance or None).
    """
    best = None
    if h is not None:
        for a, d in hits:
            if math.dist(p_star, a) + d <= h:
                sep = math.dist(p_star, a)
                if best is None or sep > best:
                    best = sep
        if best is not None:
            return "in", best
    if mu is not None:
        for a, d in misses:
            if d - math.dist(p_star, a) >= mu:
                return "miss", math.dist(p_star, a)
    return "abstain", None


def judge_verdict(data_ok, direction_ok, no_r, n_all, n_nontrivial, n_wrong):
    """Frozen tree, docs/1448 s4.  W7 (only trivial) outranks W2/W3 so a pile of
    self-certifications can never be reported as a solved denominator."""
    if not data_ok:
        return "W6_data_fail"
    if not direction_ok:
        return "W5_direction_fail"
    if not no_r:
        return "W4_r_leak"
    if n_all == 0:
        return "W1_still_zero_denominator"
    if n_nontrivial == 0:
        return "W7_only_trivial_self_cert"
    if n_wrong == 0:
        return "W2_measurable_and_sound"
    return "W3_measurable_but_unsound"


def mutations():
    cases = [
        {"id": "V1_data_first", "data": False, "dir": True, "nor": True,
         "all": 5, "nt": 5, "wrong": 0, "expected": "W6_data_fail"},
        {"id": "V2_direction", "data": True, "dir": False, "nor": True,
         "all": 5, "nt": 5, "wrong": 0, "expected": "W5_direction_fail"},
        {"id": "V3_r_leak", "data": True, "dir": True, "nor": False,
         "all": 5, "nt": 5, "wrong": 0, "expected": "W4_r_leak"},
        {"id": "V4_zero_all", "data": True, "dir": True, "nor": True,
         "all": 0, "nt": 0, "wrong": 0,
         "expected": "W1_still_zero_denominator"},
        {"id": "V5_only_trivial_must_not_be_W2", "data": True, "dir": True,
         "nor": True, "all": 486, "nt": 0, "wrong": 0,
         "expected": "W7_only_trivial_self_cert"},
        {"id": "V6_sound", "data": True, "dir": True, "nor": True,
         "all": 10, "nt": 4, "wrong": 0, "expected": "W2_measurable_and_sound"},
        {"id": "V7_unsound", "data": True, "dir": True, "nor": True,
         "all": 10, "nt": 4, "wrong": 2,
         "expected": "W3_measurable_but_unsound"},
    ]
    for c in cases:
        c["got"] = judge_verdict(c["data"], c["dir"], c["nor"], c["all"],
                                 c["nt"], c["wrong"])
        c["pass"] = c["got"] == c["expected"]
    return cases


def direction_tests():
    """G-direction: constructive positive/negative pairs for both inequalities."""
    out = []
    # IN positive: hit at a=(0,0) d=1.0 -> h=1.0; query at a itself -> 0+1<=1 IN
    c, sep = certify((0.0, 0.0), [((0.0, 0.0), 1.0)], [], 1.0, None)
    out.append({"id": "IN_pos_same_point", "got": c, "expected": "in"})
    # IN positive nontrivial: two hits, h=1.0 from a far one; query near the
    # other hit so dist+d <= h with dist>0
    hits = [((0.0, 0.0), 0.5), ((10.0, 0.0), 1.0)]
    c, sep = certify((0.2, 0.0), hits, [], 1.0, None)
    out.append({"id": "IN_pos_nontrivial", "got": c, "expected": "in",
                "sep": sep, "nontrivial": (sep is not None and sep > SEP_TOL)})
    # IN negative: query far from every hit -> dist+d > h -> must NOT be in
    c, _ = certify((5.0, 0.0), [((0.0, 0.0), 1.0)], [], 1.0, None)
    out.append({"id": "IN_neg_far", "got": c, "expected_not": "in"})
    # MISS positive: miss at a=(0,0) d=2.0 -> mu=2.0; query at a -> 2-0>=2 MISS
    c, _ = certify((0.0, 0.0), [], [((0.0, 0.0), 2.0)], None, 2.0)
    out.append({"id": "MISS_pos_same_point", "got": c, "expected": "miss"})
    # MISS negative: query far from the miss point -> d-dist < mu -> not miss
    c, _ = certify((5.0, 0.0), [], [((0.0, 0.0), 2.0)], None, 2.0)
    out.append({"id": "MISS_neg_far", "got": c, "expected_not": "miss"})
    for t in out:
        if "expected" in t:
            t["pass"] = t["got"] == t["expected"]
        else:
            t["pass"] = t["got"] != t["expected_not"]
    return out


def _ast_banned_refs(fn_node, banned):
    """Walk the executable body only, with the docstring stripped."""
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
    """G-no-r, docs/1449 s1: AST-level, docstring stripped.

    The first version used a raw substring test and flagged the docstring's own
    sentence "NO r_true / r0 / interaction_radius here" as a leak -- a FALSE red.
    AST inspection is strictly stronger: it looks only at executed code.
    Raw substring hits are still reported, but as documentary mentions only.
    """
    src = inspect.getsource(certify)
    banned = ("r_true", "r0", "interaction_radius")
    fn = ast.parse(textwrap.dedent(src)).body[0]
    code_refs = _ast_banned_refs(fn, banned)
    doc_mentions = [b for b in banned if b in src]
    return {"banned_tokens": list(banned),
            "ast_code_refs": code_refs,
            "docstring_or_comment_mentions": doc_mentions,
            "ok": not code_refs,
            "method": "AST Name/Attribute walk, docstring stripped (docs/1449)",
            "source_lines": len(src.splitlines())}


def no_r_gate_mutations():
    """docs/1449 V8/V9: the gate must neither false-positive nor miss a leak."""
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


def main():
    if not LIVES.exists():
        OUT.write_text(json.dumps({"prereg": "docs/1447+1448",
                                   "verdict": "W6_data_fail",
                                   "missing": str(LIVES)},
                                  ensure_ascii=False, indent=1),
                       encoding="utf-8")
        print("VERDICT: W6_data_fail")
        return 0

    j = json.loads(LIVES.read_text(encoding="utf-8"))
    truth = float(j["meta"]["r_true"])   # SCORING ONLY, never passed to certify
    ra2 = sorted(j["lives"]["ra2"],
                 key=lambda x: (x["band"], x["family"], x["seed"]))

    # data sanity: gain label must agree with truth
    label_mismatch = 0
    n_rows = 0
    for rec in ra2:
        for f in (rec.get("forage_log") or []):
            n_rows += 1
            d = f.get("true_min_pre")
            if d is None:
                continue
            hit = float(f.get("gain") or 0.0) > 0.0
            if hit != (d <= truth):
                label_mismatch += 1
    data_ok = n_rows > 0 and label_mismatch == 0

    dtests = direction_tests()
    direction_ok = all(t["pass"] for t in dtests)
    nor = no_r_check()

    def sweep(label_mode):
        """label_mode 'gain' = agent-observable; 'geom' = offline scoring only."""
        c = {"n_all": 0, "n_nt": 0, "n_wrong_all": 0, "n_wrong_nt": 0,
             "n_miss": 0, "n_miss_wrong": 0, "n_abstain": 0,
             "n_trivial": 0, "n_full_tank_zero_gain": 0}
        first = None
        cex = []
        for rec in ra2:
            hits_by_e, miss_by_e = {}, {}
            for f in sorted((rec.get("forage_log") or []),
                            key=lambda z: z.get("step", 0)):
                eid = f.get("eid")
                p = (float(f["x"]), float(f["y"]))
                d = float(f.get("true_min_pre") or 0.0)
                gain_hit = float(f.get("gain") or 0.0) > 0.0
                if label_mode == "gain":
                    actual_hit = gain_hit
                else:
                    actual_hit = d <= truth
                if (not gain_hit) and float(f.get("e0") or 0.0) >= 99.0:
                    c["n_full_tank_zero_gain"] += 1
                hl = hits_by_e.get(eid, [])
                ml = miss_by_e.get(eid, [])
                h = max((z[1] for z in hl), default=None)
                mu = min((z[1] for z in ml), default=None)
                claim, sep = certify(p, hl, ml, h, mu)
                if first is None:
                    first = {"step": f.get("step"), "n_prior_hits": len(hl),
                             "n_prior_misses": len(ml),
                             "note": "facts strictly BEFORE this step; own "
                                     "outcome appended only after judging"}
                if claim == "in":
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
                                cex.append({"band": rec["band"],
                                            "seed": rec["seed"],
                                            "step": f.get("step"), "eid": eid,
                                            "p": list(p), "true_min_pre": d,
                                            "sep": sep,
                                            "e0": f.get("e0")})
                elif claim == "miss":
                    c["n_miss"] += 1
                    if actual_hit:
                        c["n_miss_wrong"] += 1
                else:
                    c["n_abstain"] += 1
                if actual_hit:
                    hits_by_e.setdefault(eid, []).append((p, d))
                else:
                    miss_by_e.setdefault(eid, []).append((p, d))
        v = judge_verdict(data_ok, direction_ok, nor["ok"], c["n_all"],
                          c["n_nt"], c["n_wrong_nt"])
        return {"label_mode": label_mode, "verdict": v, "counts": c,
                "no_leak_first_row": first, "counterexamples_nontrivial": cex}

    run_gain = sweep("gain")
    run_geom = sweep("geom")
    # docs/1449 s3: primary verdict uses the AGENT-OBSERVABLE label (gain).
    verdict = run_gain["verdict"]
    n_all = run_gain["counts"]["n_all"]
    n_nt = run_gain["counts"]["n_nt"]
    n_wrong_nt = run_gain["counts"]["n_wrong_nt"]
    n_wrong_all = run_gain["counts"]["n_wrong_all"]
    n_miss = run_gain["counts"]["n_miss"]
    n_miss_wrong = run_gain["counts"]["n_miss_wrong"]
    n_abstain = run_gain["counts"]["n_abstain"]
    first_leak_check = run_gain["no_leak_first_row"]
    counterexamples = run_gain["counterexamples_nontrivial"]
    per_life = []
    gate_mut = no_r_gate_mutations()
    mut = mutations()
    payload = {
        "prereg": "docs/1447 + docs/1448 (quantifier corrected; trivial "
                  "self-certification separated)",
        "verdict": verdict,
        "limits": "archive world r CONSTANT 1.0 -> does NOT test soundness under "
                  "varying r; this is a sound-by-construction INSTANCE of the "
                  "b+ idea on agent positions, NOT a literal translation of "
                  "1311's criterion (archive lacks resource coordinates); "
                  "primary denominator is NONTRIVIAL IN only; zero new "
                  "band/world/life; current criterion untouched",
        "criterion": {
            "in": "EXISTS hit i: dist(p*,a_i) + d_i <= h(t), h = max hit d",
            "miss": "EXISTS miss j: d_j - dist(p*,a_j) >= mu(t), mu = min miss d",
            "sep_tol": SEP_TOL,
            "sep_tol_provenance": "same 1e-6 already used by the current "
                                  "criterion (certified_curiosity_agent.py "
                                  "line 219); not invented here",
        },
        "data": {"n_forage_rows": n_rows, "label_truth_mismatch": label_mismatch,
                 "data_ok": data_ok},
        "gates": {"G_direction": direction_ok, "G_no_r": nor["ok"],
                  "G_no_leak": first_leak_check is not None},
        "direction_tests": dtests,
        "no_r_check": nor,
        "no_leak_first_row": first_leak_check,
        "counts": {"n_cert_in_all": n_all, "n_cert_in_nontrivial": n_nt,
                   "n_cert_in_wrong_all": n_wrong_all,
                   "n_cert_in_wrong_nontrivial": n_wrong_nt,
                   "n_cert_miss": n_miss, "n_cert_miss_wrong": n_miss_wrong,
                   "n_abstain": n_abstain},
        "counterexamples_nontrivial": counterexamples,
        "per_life": per_life,
        "dual_label_runs": {"primary_agent_observable": run_gain,
                            "diagnostic_geometry_only": run_geom},
        "dual_label_note": "docs/1449 s2/s3: primary verdict uses gain (what the "
                           "agent can observe). The geom label uses r_true and "
                           "is an OFFLINE SCORING device only -- it is NOT "
                           "claimable as an online-reproducible agent criterion. "
                           "Both verdicts are reported; neither is hidden.",
        "full_tank_confound": {
            "n_zero_gain_with_e0_ge_99": run_gain["counts"][
                "n_full_tank_zero_gain"],
            "note": "gain = min(gain, remaining, max_energy - energy); near-full "
                    "tank can zero the gain independently of geometry. The four "
                    "first-version IN-wrong rows all have e0=99 AND "
                    "true_min_pre > r, so full-tank and true-miss COINCIDE -- "
                    "this round does NOT claim they were mislabelled.",
        },
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
        "no_r_gate_mutations": gate_mut,
        "no_r_gate_mutations_all_pass": all(c["pass"] for c in gate_mut),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT (primary, gain label):", verdict)
    print("VERDICT (diagnostic, geom label):", run_geom["verdict"])
    print("GATES:", json.dumps(payload["gates"], ensure_ascii=False))
    print("COUNTS gain:", json.dumps(run_gain["counts"], ensure_ascii=False))
    print("COUNTS geom:", json.dumps(run_geom["counts"], ensure_ascii=False))
    print("data rows", n_rows, "label mismatch", label_mismatch)
    print("no_r:", json.dumps(nor, ensure_ascii=False))
    for t in dtests:
        print(f"  DIR {t['id']:26s} got={t['got']:8s} "
              f"{'PASS' if t['pass'] else 'FAIL'}")
    for c in mut:
        print(f"  MUT {c['id']:34s} -> {c['got']:30s} "
              f"{'PASS' if c['pass'] else 'FAIL'}")
    for c in gate_mut:
        print(f"  GATEMUT {c['id']:32s} ok={c['gate_ok']} "
              f"{'PASS' if c['pass'] else 'FAIL'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())