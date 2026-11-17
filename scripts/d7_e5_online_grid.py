"""docs/1550: E5-online -- bracket-reopen triggers in the ONLINE W2 world.

docs/1530 closed reopen triggers in the ARCHIVE-replay device ("interventions
do not persist => zero freedom") and named the online device the only way
out.  The W2 world (docs/1539-1542, confirmed K1) makes brackets stale at
every regime redraw, so triggers finally have real work.  Frozen 9-arm grid:
N-w / Q1-w / P1-w anchors + 6 reopen arms ({CF, TTL, DD} x {prior, notch})
on band 2381000, 40 lives/arm, 300 steps.

Mechanism: verbatim copy of scripts/d7_w2_prototype.py run_life (docs/1539)
with reopen hooks.  Copy fidelity is PROVEN by the in-script gate: the three
anchor arms (trigger="none") on band 2351000 seeds 2351100-1139 (world w)
must reproduce d7_w2_prototype_1539.json summarize dicts bit-for-bit
(same W2 flags, same seeds -> the prototype rows are deterministic).
Zero drift is proven by a second full pass (bitwise).

Triggers (frozen, docs/1550 s2; ALL agent-observable):
  CF   certified-IN broken: forage miss on eid AND cert_inputs(...)[0]
       (fact certificate on THAT eid, computed from PRE-OUTCOME facts at
       the miss-branch point -- same step, same position, outcome not yet
       appended) is True
  TTL  probe-forage decision on eid with bracket age > 40 steps ->
       reopen BEFORE the outcome is read (probe forages are the device's
       own engagement decisions; non-probe forages have no per-eid
       decision point -- disclosed implementation note)
  DD   2 consecutive misses on the same eid with d_obs <= lo_i
       (pre-outcome lo bracket), no certificate required
  prior = br[eid] <- [lo0, hi0];  notch = lo-1.375, hi+1.375 clamp [0,6]
Frozen precedence: CF outranks DD at the same outcome; a CF fire resets
the DD counter.  Reopens are PER-EID only (global lo/hi/lo_act untouched).

scripts-layer only: no src change, no mother-script change, no new world
device (W2 flags used exactly as confirmed in docs/1541).
"""
from __future__ import annotations

import ast
import ctypes
import inspect
import json
import math
import random
import statistics
import sys
import textwrap
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

OUT = ROOT / "results" / "d7_e5_online_grid_1550_v2.json"
PROTOTYPE_OUT = ROOT / "results" / "d7_w2_prototype_1539.json"

BAND = 2381000
ANCHOR_BAND = 2351000          # copy-fidelity gate band (already registered)
LIVES = 40
STEPS = 300
TTL_STEPS = 40
NOTCH = 1.375                  # (hi0 - lo0) / 4, frozen

import d7_w2_prototype as proto  # noqa: E402

REGIME_STEPS = proto.REGIME_STEPS   # 100, identical to docs/1541
LO0, HI0 = proto._load_ta().PRIOR if False else (None, None)  # set lazily


# --- reopen machinery (AST truth-leak gate target) ---------------------------

def reopen_bracket(br, eid, amp, lo0, hi0):
    """Frozen amplitude; PER-EID only.  prior -> [lo0,hi0]; notch +-1.375."""
    e = br.setdefault(eid, [lo0, hi0])
    if amp == "prior":
        br[eid] = [lo0, hi0]
    else:  # notch
        br[eid] = [max(0.0, e[0] - NOTCH), min(hi0, e[1] + NOTCH)]


def maybe_reopen(trigger, amp, eid, t, last_upd, consec, probe_fact,
                 br, lo0, hi0, counts):
    """ALL trigger decisions funnel through here (AST truth-leak gate target).

    Inputs are agent-observable only: t (step), last_upd (own bookkeeping),
    consec (own counter), probe_fact (own certificate), br (own brackets).
    Returns True if a reopen fired.
    """
    if trigger == "TTL":
        if eid in last_upd and (t - last_upd[eid]) > TTL_STEPS:
            reopen_bracket(br, eid, amp, lo0, hi0)
            last_upd[eid] = t
            counts["fire_TTL"] += 1
            return True
        return False
    if trigger == "CF":
        if probe_fact:
            reopen_bracket(br, eid, amp, lo0, hi0)
            last_upd[eid] = t
            counts["fire_CF"] += 1
            consec[eid] = 0
            return True
        return False
    if trigger == "DD":
        if consec.get(eid, 0) >= 2:
            reopen_bracket(br, eid, amp, lo0, hi0)
            last_upd[eid] = t
            counts["fire_DD"] += 1
            consec[eid] = 0
            return True
        return False
    return False


def ttl_due(last_upd, eid, t):
    return eid in last_upd and (t - last_upd[eid]) > TTL_STEPS


def dd_step(consec, eid, inside, cf_fired):
    """Update the DD counter; returns True if the DD threshold is reached."""
    if cf_fired:
        consec[eid] = 0
        return False
    consec[eid] = consec.get(eid, 0) + 1 if inside else 0
    return consec.get(eid, 0) >= 2


def ast_no_truth(fn, banned=("r_true", "r_map", "current_radii", "truth")):
    src = inspect.getsource(fn)
    node = ast.parse(textwrap.dedent(src)).body[0]
    body = node.body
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
    refs = sorted((names | attrs) & set(banned))
    doc_mentions = [b for b in banned if b in src]
    return {"banned_tokens": list(banned), "ast_code_refs": refs,
            "docstring_or_comment_mentions": doc_mentions, "ok": not refs}


def no_truth_gate_mutations():
    banned = ("r_true", "r_map", "current_radii", "truth")
    v_pass = textwrap.dedent('''
        def f(br, eid, amp):
            """Mentions r_map and current_radii in prose only."""
            return br[eid]
    ''')
    v_fail = textwrap.dedent('''
        def f(br, eid, amp, r_map):
            """No prose mention at all."""
            return br[eid][0] <= r_map[eid]
    ''')
    out = []
    for cid, code, expect_ok in (("V2a_docstring_mention_must_pass", v_pass, True),
                                 ("V2b_real_ref_must_fail", v_fail, False)):
        node = ast.parse(code).body[0]
        names, attrs = set(), set()
        for stmt in node.body:
            for x in ast.walk(stmt):
                if isinstance(x, ast.Name):
                    names.add(x.id)
                elif isinstance(x, ast.Attribute):
                    attrs.add(x.attr)
        got_ok = not ((names | attrs) & set(banned))
        out.append({"id": cid, "ok": got_ok, "expected_ok": expect_ok,
                    "pass": got_ok == expect_ok})
    return out


# --- run_life: verbatim prototype copy + reopen hooks ------------------------

def run_life(job):
    (arm, band, seed, steps, k, cap, pm, mode, trigger, amp) = job
    ta = proto._load_ta()
    import dataclasses
    from viability_agi.environment import ViabilityEnv, Action, ActionType
    from viability_agi.world_families import WorldFamilyConfig, generate_world
    from curiosity_exploration import CuriosityAgent

    cfg = generate_world(WorldFamilyConfig(), seed)
    rng = random.Random(90000 + seed)
    nr = tuple(dataclasses.replace(r, interaction_radius=rng.uniform(0.6, 1.6))
               for r in cfg.resources)
    cfg = dataclasses.replace(cfg, resources=nr, per_resource_radius=True)
    cfg = dataclasses.replace(
        cfg, per_resource_radius_timevarying=True,
        radius_regime_steps=REGIME_STEPS,
        radius_regime_seed=seed,
        radius_regime_domain=proto.DOMAIN)
    pos = {r.entity_id: (r.x, r.y) for r in cfg.resources}
    is_N = math.isinf(k)
    lo0, hi0 = ta.PRIOR

    agent = CuriosityAgent(cfg, plan=True, marginal_pricing=True,
                           frontier_pick="cells", harvest_first=True)
    env = ViabilityEnv(cfg)
    obs = env.reset()
    lo_act, lo_know, hi = lo0, lo0, hi0
    br = {}
    H, Hv = {}, {}
    ev = []
    meals = fired = phit = pmiss = blocked = 0
    dp_hist = []
    cooldown = 0
    probe = None
    last_upd = {}
    consec = {}
    counts = {"fire_CF": 0, "fire_TTL": 0, "fire_DD": 0}
    for t in range(steps):
        if obs.visible_resources:
            tgt = min(obs.visible_resources,
                      key=lambda e: math.dist(obs.position, (e.x, e.y)))
            eid = tgt.entity_id
            d_obs = math.dist(obs.position, (tgt.x, tgt.y))
            hl = H.get(eid, [])
            h = Hv.get(eid)
            fact, sep = proto.cert_inputs(obs.position, (tgt.x, tgt.y),
                                          lo_act, hl, h)
            if sep > proto.SEP_TOL and (fact or d_obs <= lo_act):
                r_now = env.current_radii().get(eid)
                ev.append({"t": t,
                           "phase": "early" if (t % REGIME_STEPS) < 20 else "late",
                           "lo_know": lo_know, "hi": hi, "d_obs": d_obs,
                           "fact": fact,
                           "reachable": (r_now is not None
                                         and math.dist(obs.position, pos[eid])
                                         <= r_now)})
        act = None
        is_probe_forage = False
        if not is_N:
            if probe is None and fired < pm and cooldown <= 0 \
                    and obs.visible_resources:
                d_near = min(math.dist(obs.position, (e.x, e.y))
                             for e in obs.visible_resources)
                wp, wm = proto.worst_case_costs(cfg, cap, d_near)
                if obs.energy >= k * (wp + wm):
                    if mode == "hi":
                        tgt, dp = proto.pick_hi_target(obs.visible_resources,
                                                       obs.position, br,
                                                       ta.PRIOR)
                    else:  # global (incumbent Q1)
                        tgt = min(obs.visible_resources,
                                  key=lambda e: math.dist(obs.position,
                                                          (e.x, e.y)))
                        dp = proto.clamp_dp(lo_know, hi)
                    dp_hist.append(dp)
                    probe = {"eid": tgt.entity_id, "dp": dp, "age": 0}
                    fired += 1
                else:
                    blocked += 1
                    cooldown = 12
            if probe is not None:
                eid = probe["eid"]
                if eid not in pos:
                    probe = None
                else:
                    vis = {e.entity_id: (e.x, e.y)
                           for e in obs.visible_resources}
                    tp = vis.get(eid, pos[eid])
                    d_now = math.dist(obs.position, tp)
                    probe["age"] += 1
                    if abs(d_now - probe["dp"]) <= proto.PROBE_TOL \
                            or probe["age"] >= cap:
                        # TTL fires at the forage DECISION, before the outcome
                        if trigger == "TTL" and ttl_due(last_upd, eid, t):
                            maybe_reopen("TTL", amp, eid, t, last_upd, consec,
                                         None, br, lo0, hi0, counts)
                        act = Action.forage()
                        is_probe_forage = True
                    else:
                        ux, uy = obs.position[0] - tp[0], obs.position[1] - tp[1]
                        nn = math.hypot(ux, uy) or 1.0
                        ux, uy = ux / nn, uy / nn
                        st = min(cfg.max_move_distance,
                                 abs(d_now - probe["dp"]))
                        sg = 1.0 if d_now < probe["dp"] else -1.0
                        act = Action.move(sg * ux * st, sg * uy * st)
        if act is None:
            act = agent.act(obs)
        res = env.step(act)
        info = res.info
        g = float(info.get("energy_gained") or 0.0)
        cid = info.get("consumed_resource_id")
        full = obs.energy >= float(cfg.max_energy) - 1e-9
        if act.kind is ActionType.FORAGE:
            if g > 0.0 and cid in pos:
                d = math.dist(obs.position, pos[cid])
                m = ta.MARGIN_REL * d
                if d > hi:
                    hi = d + m
                if not is_probe_forage:
                    lo_act = max(lo_act, d - m)
                lo_know = max(lo_know, d - m)
                e = br.setdefault(cid, [lo0, hi0])
                e[0] = max(e[0], d - m)
                H.setdefault(cid, []).append((obs.position, d))
                Hv[cid] = max(Hv.get(cid, 0.0), d)
                meals += 1
                last_upd[cid] = t
                consec[cid] = 0
                if is_probe_forage:
                    phit += 1
                    probe = None
                    cooldown = 12
            elif g <= 0.0 and not full and obs.visible_resources:
                tgt = min(obs.visible_resources,
                          key=lambda e: math.dist(obs.position, (e.x, e.y)))
                eid = tgt.entity_id
                d = math.dist(obs.position, pos[eid])
                lo_pre = br.get(eid, [lo0, hi0])[0]
                fact_pre = False
                if trigger == "CF" and eid in pos:
                    # decision-time certificate from PRE-OUTCOME facts
                    fact_pre = proto.cert_inputs(obs.position, (tgt.x, tgt.y),
                                                 lo_act, H.get(eid, []),
                                                 Hv.get(eid))[0]
                cf_fired = False
                if trigger == "CF":
                    cf_fired = maybe_reopen("CF", amp, eid, t, last_upd,
                                            consec, fact_pre, br, lo0, hi0,
                                            counts)
                inside = d <= lo_pre
                dd_hit = dd_step(consec, eid, inside, cf_fired)
                if trigger == "DD" and dd_hit:
                    maybe_reopen("DD", amp, eid, t, last_upd, consec,
                                 None, br, lo0, hi0, counts)
                m = ta.MARGIN_REL * d
                if d < lo_know:
                    lo_know = max(0.0, d - m)
                if d < lo_act:
                    lo_act = max(0.0, d - m)
                hi = min(hi, d + m)
                e = br.setdefault(eid, [lo0, hi0])
                e[1] = min(e[1], d + m)
                if d < e[0]:
                    e[0] = max(0.0, d - m)
                last_upd[eid] = t
                if is_probe_forage:
                    pmiss += 1
                    probe = None
                    cooldown = 12
        if probe is not None and probe["age"] >= cap:
            probe = None
            cooldown = 12
        cooldown = max(0, cooldown - 1)
        agent.learn_step(act, info, res.observation)
        obs = res.observation
        if res.done:
            break
    known_hi = [v[1] for v in br.values()]
    return {"arm": arm, "band": band, "seed": seed,
            "alive": bool(obs.alive), "meals": meals, "energy": obs.energy,
            "lo_know": lo_know, "hi": hi, "width": hi - lo_know,
            "dp_med": statistics.median(dp_hist) if dp_hist else None,
            "fired": fired, "probe_hit": phit, "probe_miss": pmiss,
            "blocked": blocked,
            "budget_ok": (phit + pmiss) <= fired,
            "fire_CF": counts["fire_CF"], "fire_TTL": counts["fire_TTL"],
            "fire_DD": counts["fire_DD"],
            "events": ev}


# --- arms / judge / mutations / main -----------------------------------------

ANCHOR_ARMS = [("N-w", float("inf"), 10, 0, "none"),
               ("P1-w", 5.0, 2, 2, "hi"),
               ("Q1-w", 3.0, 6, 8, "global")]   # incumbent, == prototype "P2"
REOPEN_ARMS = [
    ("Q1w+CF-prior", 3.0, 6, 8, "global", "CF", "prior"),
    ("Q1w+CF-notch", 3.0, 6, 8, "global", "CF", "notch"),
    ("Q1w+TTL-prior", 3.0, 6, 8, "global", "TTL", "prior"),
    ("Q1w+TTL-notch", 3.0, 6, 8, "global", "TTL", "notch"),
    ("Q1w+DD-prior", 3.0, 6, 8, "global", "DD", "prior"),
    ("Q1w+DD-notch", 3.0, 6, 8, "global", "DD", "notch"),
]
ALL_ARMS = ([(n, k, c, p, m, "none", "-") for (n, k, c, p, m) in ANCHOR_ARMS]
            + REOPEN_ARMS)
REOPEN_NAMES = {a[0] for a in REOPEN_ARMS}


def summarize(rows):
    ev = [e for r in rows for e in r["events"]]
    wrong = sum(1 for e in ev if not e["reachable"])
    early = [e for e in ev if e["phase"] == "early"]
    late = [e for e in ev if e["phase"] == "late"]

    def rate(sub):
        return (sum(1 for e in sub if not e["reachable"]) / len(sub)) \
            if sub else None

    return {"n_lives": len(rows),
            "alive": sum(1 for r in rows if r["alive"]),
            "meals": sum(r["meals"] for r in rows),
            "width_median": statistics.median([r["width"] for r in rows]),
            "cert_nt": len(ev), "cert_wrong": wrong,
            "cert_rate": (wrong / len(ev)) if ev else None,
            "unsound_early": rate(early), "unsound_late": rate(late),
            "n_early": len(early), "n_late": len(late),
            "fired": sum(r["fired"] for r in rows),
            "probe_hit": sum(r["probe_hit"] for r in rows),
            "probe_miss": sum(r["probe_miss"] for r in rows),
            "blocked": sum(r["blocked"] for r in rows),
            "budget_invariant_all_ok": all(r["budget_ok"] for r in rows),
            "fire_CF": sum(r["fire_CF"] for r in rows),
            "fire_TTL": sum(r["fire_TTL"] for r in rows),
            "fire_DD": sum(r["fire_DD"] for r in rows)}


def judge(drift_ok, ast_ok, per_arm):
    """Frozen tree docs/1550 s3: G0 -> G5 -> H1 -> H2 (H3 side-verdict)."""
    if not (drift_ok and ast_ok):
        return "E5O_G0_fail", False
    fire_total = sum(per_arm[a]["fire_CF"] + per_arm[a]["fire_TTL"]
                     + per_arm[a]["fire_DD"] for a in REOPEN_NAMES)
    if fire_total == 0:
        return "E5O_G5_no_fire", False
    n = per_arm["N-w"]
    q1 = per_arm["Q1-w"]
    h1_arms = []
    hurts = False
    for a in sorted(REOPEN_NAMES):
        s = per_arm[a]
        g1 = (s["cert_rate"] is not None and n["cert_rate"] is not None
              and s["cert_rate"] <= n["cert_rate"]
              and s["width_median"] <= n["width_median"]
              and s["alive"] >= 0.9 * n["alive"])
        noninf = s["alive"] >= q1["alive"] - 1
        if g1 and s["width_median"] < q1["width_median"] and noninf:
            h1_arms.append(a)
        if s["alive"] < 0.9 * q1["alive"]:
            hurts = True
    if h1_arms:
        return "E5O_H1_reopen_wins", hurts
    return "E5O_H2_no_value", hurts


def mutations(per_arm, drift_ok, ast_report):
    """8 frozen assertions, docs/1550 s5."""
    cases = []
    cases.append({"id": "V1_zero_drift_second_pass", "pass": drift_ok})
    gate_ok = ast_report["ok"] and all(c["pass"] for c in no_truth_gate_mutations())
    cases.append({"id": "V2_ast_no_truth_triggers", "pass": gate_ok})
    cases.append({"id": "V3_notch_arithmetic",
                  "pass": abs(NOTCH - (6.0 - 0.5) / 4.0) < 1e-12})
    # V4 TTL age synthetic: age 41 fires, age 40 does not
    lu, br, co, ct = {}, {}, {}, {"fire_TTL": 0}
    f41 = maybe_reopen("TTL", "notch", "e1", 51, {**lu, "e1": 10}, co, None,
                       br, 0.5, 6.0, ct)
    f40 = maybe_reopen("TTL", "notch", "e2", 50, {**lu, "e2": 10}, co, None,
                       br, 0.5, 6.0, ct)
    cases.append({"id": "V4_ttl_age_boundary",
                  "pass": f41 and not f40})
    # V5 DD consecutive synthetic: two inside-misses fire, outside resets
    co2 = {}
    d1 = dd_step(co2, "e", True, False)
    d2 = dd_step(co2, "e", True, False)
    d3 = dd_step(co2, "e", False, False)
    d4 = dd_step(co2, "e", True, False)
    cases.append({"id": "V5_dd_consecutive_boundary",
                  "pass": (not d1) and d2 and (not d3) and (not d4)})
    # V6 CF decision-time snapshot: the certificate is computed from
    # PRE-OUTCOME facts -- after env.step (outcome known) but BEFORE the
    # miss branch mutates the bracket (source-order assertion; first-run
    # FAIL was a checker anchor bug: it referenced "H.setdefault(eid,...)"
    # which does not exist in the miss branch -- disclosed, readings unchanged)
    src = inspect.getsource(run_life)
    i_step = src.index("res = env.step(act)")
    i_fact = src.index("fact_pre = proto.cert_inputs")
    i_br = src.index("e = br.setdefault(eid, [lo0, hi0])")
    cases.append({"id": "V6_cf_snapshot_before_outcome_append",
                  "pass": i_step < i_fact < i_br})
    cases.append({"id": "V7_budget_invariant_all_arms",
                  "pass": all(per_arm[a]["budget_invariant_all_ok"]
                              for a in per_arm)})
    cases.append({"id": "V8_grid_size_9", "pass": len(per_arm) == 9})
    return cases


def _row_key(r):
    return json.dumps({k: v for k, v in r.items() if k != "events"},
                      sort_keys=True)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    try:
        ctypes.windll.kernel32.SetPriorityClass(
            ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:
        pass

    # ---- copy-fidelity gate: anchor arms on band 2351000 vs prototype ------
    fidelity_jobs = []
    for (name, k, c, p, m) in ANCHOR_ARMS:
        for i in range(LIVES):
            fidelity_jobs.append((name, ANCHOR_BAND, ANCHOR_BAND + 100 + i,
                                  STEPS, k, c, p, m, "none", "-"))
    fidelity_jobs.sort(key=lambda z: (z[1], z[0], z[2]))
    fid_rows = [run_life(j) for j in fidelity_jobs]
    fid = {}
    for (name, k, c, p, m) in ANCHOR_ARMS:
        fid[name] = summarize([r for r in fid_rows if r["arm"] == name])
    proto_payload = json.loads(PROTOTYPE_OUT.read_text(encoding="utf-8"))
    fidelity_checks = {}
    for name, ref_key in (("N-w", "N|w"), ("P1-w", "P1|w"), ("Q1-w", "P2|w")):
        ref = proto_payload["arms"][ref_key]
        keys = ("n_lives", "alive", "meals", "cert_nt", "cert_wrong", "fired",
                "probe_hit", "probe_miss", "blocked")
        same = all(fid[name][kk] == ref[kk] for kk in keys) \
            and abs(fid[name]["width_median"] - ref["width_median"]) < 1e-12 \
            and abs((fid[name]["cert_rate"] or 0.0)
                    - (ref["cert_rate"] or 0.0)) < 1e-12
        fidelity_checks[name] = {"ok": same,
                                 "mine": {kk: fid[name][kk] for kk in keys},
                                 "ref": {kk: ref[kk] for kk in keys}}
    fidelity_ok = all(v["ok"] for v in fidelity_checks.values())

    # ---- 9-arm grid on band 2381000 (W2 world) ------------------------------
    jobs = []
    for (name, k, c, p, m, trig, amp) in ALL_ARMS:
        for i in range(LIVES):
            jobs.append((name, BAND, BAND + 100 + i, STEPS, k, c, p, m,
                         trig, amp))
    jobs.sort(key=lambda z: (z[0], z[2]))

    rows = []
    with ProcessPoolExecutor(max_workers=8) as ex:
        for r in ex.map(run_life, jobs, chunksize=2):
            rows.append(r)
    rows2 = []
    with ProcessPoolExecutor(max_workers=8) as ex:
        for r in ex.map(run_life, jobs, chunksize=2):
            rows2.append(r)
    drift_mismatch = [j[0] for j, r, r2 in zip(jobs, rows, rows2)
                      if _row_key(r) != _row_key(r2)]
    drift_ok = fidelity_ok and not drift_mismatch

    per_arm = {}
    for (name, *_rest) in ALL_ARMS:
        per_arm[name] = summarize([r for r in rows if r["arm"] == name])

    ast_report = ast_no_truth(maybe_reopen)
    verdict, hurts = judge(drift_ok, ast_report["ok"], per_arm)

    mut = mutations(per_arm, drift_ok, ast_report)
    payload = {
        "prereg": "docs/1550",
        "date": "2026-11-17",
        "verdict": verdict, "h3_hurts_flag": hurts,
        "design": "9 arms (3 anchors + 6 reopen = {CF,TTL,DD}x{prior,notch}) "
                  "x 40 lives, W2 world regime=100, band 2381000; triggers "
                  "agent-observable; CF ties to the miss-branch eid with "
                  "pre-outcome facts; TTL at probe-forage decisions only "
                  "(implementation note); per-eid reopen only",
        "copy_fidelity_gate": {"ok": fidelity_ok, "checks": fidelity_checks},
        "zero_drift": {"ok": not drift_mismatch,
                       "mismatch_arms": sorted(set(drift_mismatch))},
        "no_truth_check": ast_report,
        "no_truth_gate_mutations": no_truth_gate_mutations(),
        "arms": {a: per_arm[a] for a in sorted(per_arm)},
        "g1_vs_Nw": {a: {"pass": (per_arm[a]["cert_rate"] is not None
                                  and per_arm["N-w"]["cert_rate"] is not None
                                  and per_arm[a]["cert_rate"]
                                  <= per_arm["N-w"]["cert_rate"]
                                  and per_arm[a]["width_median"]
                                  <= per_arm["N-w"]["width_median"]
                                  and per_arm[a]["alive"]
                                  >= 0.9 * per_arm["N-w"]["alive"])}
                     for a in sorted(REOPEN_NAMES)},
        "mutations": mut, "mutations_all_pass": all(m["pass"] for m in mut),
        "rows": [{kk: v for kk, v in r.items() if kk != "events"}
                 for r in sorted(rows, key=lambda r: (r["arm"], r["seed"]))],
    }
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict, "| h3_hurts", hurts,
          "| fidelity_ok", fidelity_ok, "| drift_ok", drift_ok)
    for a in sorted(per_arm):
        s = per_arm[a]
        print("  %-14s alive %2d width %7.4f rate %s fires C/T/D %d/%d/%d"
              % (a, s["alive"], s["width_median"],
                 ("%.4f" % s["cert_rate"]) if s["cert_rate"] is not None
                 else "None",
                 s["fire_CF"], s["fire_TTL"], s["fire_DD"]))
    for m in mut:
        print("  MUT", m["id"], "PASS" if m["pass"] else "FAIL")
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
