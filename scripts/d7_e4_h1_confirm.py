"""docs/1545: E4 H1 free-hardening CONFIRM round -- three streams (frozen).

Streams (docs/1545 s2, preregistered before execution):
  S1 = V18 archive band 2210100 (ra2 subset, 2 families x 40 seeds;
       zero new band, offline re-score)
  S2 = V18 archive band 2212100 (same)
  S3 = new band 2371000, W1 per-resource world (r_i ~ U[0.6,1.6]), Q1 config
       (PM=8 | k3.0 | cap6 | global) online replay, 40 lives,
       seeds 2371100-2371139.  W2 flag (per_resource_radius_timevarying)
       stays OFF (prereg s1 ii: "W2 flag 关").

Confirm criterion (FROZEN, docs/1545 s1 iii / s3): per stream, each of the
4 H1 cells (h|0|128|exists, h|0|64|exists, h|ulp|128|exists, h|ulp|64|exists)
must have wrong_nt == 0 AND n_nt == the STREAM's anchor-cell n_nt, and the
stream anchor n_nt > 0.

Verdict tree (FROZEN, docs/1545 s3):
  E4C_G0_data_fail      stream data gate fail (missing fields / label-truth
                        mismatch > 0)
  E4C_G5_no_denominator any stream anchor cell n_nt == 0
  E4C_C1_confirmed      all three streams pass all 4 H1 cells
  E4C_C2_partial        1-2 streams fully pass, or some cells pass
  E4C_C3_not_confirmed  no stream / no cell passes
Order: G0 -> G5 -> C1 -> C2 -> C3.

REUSE (no criteria rewritten): certify_in / certify_miss / cell_verdict /
f_shape / sweep / direction_tests are imported VERBATIM from
scripts/d7_e4_shape_grid.py (docs/1543/1544 scorer, bit-reproduces docs/1450
anchor 10560/821/4/0/16/0/1219/9739).  S1/S2 use sg.sweep unmodified.

S3 DEVICE: verbatim copy of scripts/d7_e3_budget_grid.py run_life (docs/1498
mechanism; probe scale 40 lives x 300 steps; Q1 config) plus a READ-ONLY
capture layer for per-bite rows (prereg s2 iv explicitly allows a read-only
capture layer in scripts; NO src change).  d semantics on S3 rows (frozen by
prereg/task): true distance from the agent position at the bite step to THAT
eid's resource centre.  Field-check disclosure (see payload field_check):
V18's true_min_pre is the nearest-LIVE-resource distance
(inbox/glm_v18_device_v4.py true_min_live_dist), which coincides with the
per-eid centre distance exactly when the bitten eid is the nearest live
resource; S3 captures the per-eid centre distance as frozen.

geom label on S3: per-row authoritative r_i from env.current_radii()
(docs/1539 single source of truth); sg.sweep's geom branch takes a scalar
truth, so the S3 geom DIAGNOSTIC pass uses a disclosed harness copy of the
sweep loop whose ONLY change is the per-row truth lookup -- the criteria
functions (sg.certify_in / sg.certify_miss) are reused verbatim inside it.
gain label stays the primary verdict (docs/1545 s1 v).

scripts-layer confirm round: no src change, no current-criterion change,
no world default change, no default flag change.  Adoption is owner's call.
Band ledger: 2371000-2371999 verified empty (boundary grep over results/ and
docs/) before execution; usage 2371100-2371139 declared to the report; the
auto-state-agi.md ledger itself is updated by the coordinator, not here.
"""
from __future__ import annotations

import ctypes
import io
import json
import math
import random
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

# stdout keepalive dance: d7_e4_shape_grid (module level) and
# e_h7_2_three_arm.py (loaded lazily by e3._load_ta) EACH rebind
# sys.stdout = io.TextIOWrapper(sys.stdout.buffer, ...).  When a rebound
# wrapper loses its last reference it is GC'd and .close() KILLS the shared
# underlying buffer, breaking every later wrapper.  Hold a reference to every
# intermediate wrapper so none of them GC-closes the buffer, and finish with
# one final healthy wrapper over the same buffer.
_STDOUT_KEEPALIVE = [sys.stdout]
import d7_e3_budget_grid as e3  # device helpers + _load_ta (no wrap here)
_STDOUT_KEEPALIVE.append(sys.stdout)
_TA = e3._load_ta()             # force e_h7_2_three_arm's wrap NOW, in order
_STDOUT_KEEPALIVE.append(sys.stdout)
import d7_e4_shape_grid as sg   # criteria + sweep, reused VERBATIM (wraps)
_STDOUT_KEEPALIVE.append(sys.stdout)
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
_STDOUT_KEEPALIVE.append(sys.stdout)

OUT = ROOT / "results" / "d7_e4_h1_confirm_1545.json"
LIVES = ROOT / "inbox" / "glm_v18_lives_v4_20261115.json"

H1_CELLS = ["h|0|128|exists", "h|0|64|exists",
            "h|ulp|128|exists", "h|ulp|64|exists"]
COUNT_KEYS = ["n_all", "n_nt", "n_wrong_all", "n_wrong_nt", "n_miss",
              "n_miss_wrong", "n_abstain", "n_trivial", "n_full_tank_zero_gain"]

S3_BAND = 2371000
S3_SEEDS = list(range(2371100, 2371140))   # 40 lives, band+100+i convention
STEPS = 300
Q1_PM, Q1_K, Q1_CAP, Q1_MODE = 8, 3.0, 6, "global"   # incumbent Q1


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------
def counts_view(counts, with_cex=False):
    keys = list(COUNT_KEYS) + (["counterexamples_nontrivial"] if with_cex else [])
    return {k: counts[k] for k in keys}


def bitwise_snapshot(counts):
    """Per-cell counts without counterexample content (for drift compare)."""
    return {k: {kk: vv for kk, vv in c.items()
                if kk != "counterexamples_nontrivial"}
            for k, c in counts.items()}


def label_check_v18(records, truth):
    """Gain-vs-geom label consistency, semantics identical to sg.main data gate."""
    n_rows = 0
    mismatch = 0
    for rec in records:
        for fl in (rec.get("forage_log") or []):
            n_rows += 1
            d = fl.get("true_min_pre")
            if d is None:
                continue
            hit = float(fl.get("gain") or 0.0) > 0.0
            if hit != (float(d) <= truth):
                mismatch += 1
    return {"n_rows": n_rows, "mismatch": mismatch,
            "ok": n_rows > 0 and mismatch == 0}


# --------------------------------------------------------------------------
# S3 geom diagnostic harness -- disclosed copy of sg.sweep with ONE changed
# line (per-row truth).  Criteria functions reused verbatim.
# --------------------------------------------------------------------------
def geom_sweep_per_resource(records):
    """Copy of d7_e4_shape_grid.sweep for the S3 geom DIAGNOSTIC pass.

    Single semantic change (disclosed): geom truth is the per-row r_i of the
    bitten eid (authoritative env.current_radii), because the W1 world has
    per-resource radii and sg.sweep's geom label compares against a scalar.
    certify_in / certify_miss are sg's own functions, unmodified.
    """
    mval = dict(sg.MARGINS)
    specs = (["anchor"] +
             [f"{b}|{m}|{n}|{q}" for b in sg.BOUNDS for (m, _mv) in sg.MARGINS
              for n in sg.NPOLY for q in sg.QUANT])
    per_cell_counts = {s: {"n_all": 0, "n_nt": 0, "n_wrong_all": 0,
                           "n_wrong_nt": 0, "n_miss": 0, "n_miss_wrong": 0,
                           "n_abstain": 0, "n_trivial": 0,
                           "n_full_tank_zero_gain": 0}
                       for s in specs}
    for spec_id in specs:
        c = per_cell_counts[spec_id]
        f = sg.f_shape(None if spec_id == "anchor"
                       else int(spec_id.split("|")[2]))
        mname = "0" if spec_id == "anchor" else spec_id.split("|")[1]
        m = 0.0 if mname == "0" else mval[mname]
        b = "h" if spec_id == "anchor" else spec_id.split("|")[0]
        q = "exists" if spec_id == "anchor" else spec_id.split("|")[3]
        is_anchor = spec_id == "anchor"
        for rec in records:
            hits_by_e, miss_by_e = {}, {}
            for fl in sorted((rec.get("forage_log") or []),
                             key=lambda z: z.get("step", 0)):
                eid = fl.get("eid")
                p = (float(fl["x"]), float(fl["y"]))
                d = float(fl.get("true_min_pre") or 0.0)
                r_row = fl.get("r_i")
                if r_row is None:
                    raise ValueError("S3 geom row without r_i: eid=%r" % (eid,))
                # ---- THE one changed line (was: actual_hit = d <= truth) ----
                actual_hit = (d <= r_row)
                hl = hits_by_e.get(eid, [])
                ml = miss_by_e.get(eid, [])
                h = max((z[1] for z in hl), default=None)
                mu = min((z[1] for z in ml), default=None)
                if is_anchor:
                    fired, sep = sg.certify_in(p, hl, h, 0.0, 1.0, "exists")
                else:
                    wits, bound = (hl, h) if b == "h" else (ml, mu)
                    fired, sep = sg.certify_in(p, wits, bound, m, f, q)
                if fired:
                    c["n_all"] += 1
                    nt = sep is not None and sep > sg.SEP_TOL
                    if nt:
                        c["n_nt"] += 1
                    else:
                        c["n_trivial"] += 1
                    if not actual_hit:
                        c["n_wrong_all"] += 1
                        if nt:
                            c["n_wrong_nt"] += 1
                elif sg.certify_miss(p, ml, mu, m):
                    c["n_miss"] += 1
                    if actual_hit:
                        c["n_miss_wrong"] += 1
                else:
                    c["n_abstain"] += 1
                if actual_hit:
                    hits_by_e.setdefault(eid, []).append((p, d))
                else:
                    miss_by_e.setdefault(eid, []).append((p, d))
    return per_cell_counts


# --------------------------------------------------------------------------
# per-stream scoring (S1/S2 archive bands) and shared assembly
# --------------------------------------------------------------------------
def stream_mutations(counts_gain, drift_ok, extra=()):
    def n_nt_of(b, mname, n, q):
        return counts_gain[f"{b}|{mname}|{n}|{q}"]["n_nt"]
    v3 = all(n_nt_of("h", mm, sg.NPOLY[i], q) <= n_nt_of("h", mm, sg.NPOLY[i + 1], q)
             for mm in ("0", "cr", "2cr", "ulp") for q in sg.QUANT
             for i in range(len(sg.NPOLY) - 1))
    v4 = all(n_nt_of("h", "0", n, q) >= n_nt_of("h", "cr", n, q)
             >= n_nt_of("h", "2cr", n, q) for n in sg.NPOLY for q in sg.QUANT)
    v4b = all(n_nt_of("h", "ulp", n, q) <= n_nt_of("h", "0", n, q)
              for n in sg.NPOLY for q in sg.QUANT)
    v5 = all(n_nt_of("h", mm, n, "forall") <= n_nt_of("h", mm, n, "exists")
             for mm in ("0", "cr", "2cr", "ulp") for n in sg.NPOLY)
    v6 = all(counts_gain[k]["n_all"] == 0 for k in counts_gain
             if k.startswith("mu|"))
    v7 = len(counts_gain) == 81
    out = [{"id": "V3_npoly_monotone", "pass": v3},
           {"id": "V4_margin_monotone", "pass": v4 and v4b},
           {"id": "V5_quantifier_subset", "pass": v5},
           {"id": "V6_mu_structural_zero", "pass": v6},
           {"id": "V7_grid_size_81", "pass": v7},
           {"id": "V8_zero_drift_second_pass", "pass": drift_ok}]
    out.extend(extra)
    return out


def assemble_stream(tag, counts_gain, counts_geom, first_rows, drift_ok,
                    data_ok, extra_mutations=()):
    a = counts_gain["anchor"]
    anchor_counts = counts_view(a)
    cells = []
    for k in H1_CELLS:
        c = counts_gain[k]
        cells.append({"cell": k, "n_nt": c["n_nt"], "wrong_nt": c["n_wrong_nt"],
                      "wrong_all": c["n_wrong_all"], "n_miss": c["n_miss"],
                      "n_trivial": c["n_trivial"],
                      "pass": c["n_wrong_nt"] == 0 and c["n_nt"] == a["n_nt"]})
    stream_pass = bool(a["n_nt"] > 0 and all(x["pass"] for x in cells))
    per_cell = []
    for spec_id, c in counts_gain.items():
        is_mu = spec_id.startswith("mu|")
        v = sg.cell_verdict(c["n_all"], c["n_nt"], c["n_wrong_nt"], is_mu, True)
        per_cell.append({"cell": spec_id, "verdict": v,
                         "counts": counts_view(c, with_cex=True),
                         "geom_counts": counts_view(counts_geom[spec_id])})
    geom_same = bitwise_snapshot(counts_gain) == bitwise_snapshot(counts_geom)
    return {
        "stream": tag,
        "data_ok": data_ok,
        "anchor_counts": anchor_counts,
        "anchor_n_nt": a["n_nt"],
        "h1_cells": cells,
        "stream_pass": stream_pass,
        "per_cell": per_cell,
        "geom_gain_counts_identical": geom_same,
        "no_leak_first_row": first_rows.get("anchor"),
        "zero_drift_ok": drift_ok,
        "mutations": stream_mutations(counts_gain, drift_ok, extra_mutations),
    }


def score_archive_band(tag, records, truth):
    """S1/S2: V18 band subset, sg.sweep used verbatim (gain primary, geom diag)."""
    lc = label_check_v18(records, truth)
    counts_gain, first_rows = sg.sweep("gain", records, truth, True, True, True)
    counts_geom, _ = sg.sweep("geom", records, truth, True, True, True)
    counts_gain2, _ = sg.sweep("gain", records, truth, True, True, True)
    snap1, snap2 = bitwise_snapshot(counts_gain), bitwise_snapshot(counts_gain2)
    drift_cells = [k for k in snap1 if snap1[k] != snap2[k]]
    st = assemble_stream(tag, counts_gain, counts_geom, first_rows,
                         drift_ok=not drift_cells, data_ok=lc["ok"])
    st["kind"] = "archive_replay"
    st["band"] = records[0]["band"]
    st["n_lives"] = len(records)
    st["n_forage_rows"] = lc["n_rows"]
    st["label_truth_mismatch"] = lc["mismatch"]
    st["zero_drift_mismatch_cells"] = drift_cells
    st["families"] = sorted({r["family"] for r in records})
    return st, counts_gain


# --------------------------------------------------------------------------
# S3 device: verbatim copy of d7_e3_budget_grid.run_life (docs/1498 mechanism)
# + read-only per-bite capture layer.  Device lines unchanged except the
# capture block (marked) and the returned extra keys.
# --------------------------------------------------------------------------
def run_life_s3(job):
    band, seed, steps, probe_max, k, cap, mode = job
    ta = e3._load_ta()
    import dataclasses
    from viability_agi.environment import ViabilityEnv, Action, ActionType
    from viability_agi.world_families import WorldFamilyConfig, generate_world
    from curiosity_exploration import CuriosityAgent

    cfg = generate_world(WorldFamilyConfig(), seed)
    rng = random.Random(90000 + seed)
    nr = tuple(dataclasses.replace(r, interaction_radius=rng.uniform(0.6, 1.6))
               for r in cfg.resources)
    cfg = dataclasses.replace(cfg, resources=nr, per_resource_radius=True)
    r_map = {r.entity_id: float(r.interaction_radius) for r in cfg.resources}
    pos = {r.entity_id: (r.x, r.y) for r in cfg.resources}
    is_N = math.isinf(k)
    lo0, hi0 = ta.PRIOR

    agent = CuriosityAgent(cfg, plan=True, marginal_pricing=True,
                           frontier_pick="cells", harvest_first=True)
    env = ViabilityEnv(cfg)
    obs = env.reset()
    radii_auth = env.current_radii()   # docs/1539 authoritative (W1 static)
    lo_act, lo_know, hi = lo0, lo0, hi0
    br = {}
    H, Hv = {}, {}
    ev = []
    meals = fired = phit = pmiss = blocked = 0
    dp_hist = []
    cooldown = 0
    probe = None
    f_rows = []            # ---- docs/1545 read-only capture ----
    s3_mismatch = 0        # device-side label-truth check (unrounded values)
    steps_run = 0
    for t in range(steps):
        steps_run = t + 1
        if obs.visible_resources:
            tgt = min(obs.visible_resources,
                      key=lambda e: math.dist(obs.position, (e.x, e.y)))
            eid = tgt.entity_id
            d_obs = math.dist(obs.position, (tgt.x, tgt.y))
            hl = H.get(eid, [])
            h = Hv.get(eid)
            fact, sep = e3.cert_inputs(obs.position, (tgt.x, tgt.y), lo_act, hl, h)
            if sep > e3.SEP_TOL and (fact or d_obs <= lo_act):
                ev.append({"lo_know": lo_know, "hi": hi, "d_obs": d_obs,
                           "fact": fact,
                           "reachable": math.dist(obs.position, pos[eid])
                                        <= r_map[eid]})
        act = None
        is_probe_forage = False
        if not is_N:
            if probe is None and fired < probe_max and cooldown <= 0 \
                    and obs.visible_resources:
                d_near = min(math.dist(obs.position, (e.x, e.y))
                             for e in obs.visible_resources)
                wp, wm = e3.worst_case_costs(cfg, cap, d_near)
                if obs.energy >= k * (wp + wm):
                    if mode == "info":
                        tgt, dp = e3.pick_info_target(obs.visible_resources,
                                                      obs.position, br, ta.PRIOR)
                    elif mode == "hi":
                        tgt, dp = e3.pick_hi_target(obs.visible_resources,
                                                    obs.position, br, ta.PRIOR)
                    elif mode == "widest":
                        tgt, dp = e3.pick_widest_target(obs.visible_resources,
                                                        obs.position, br,
                                                        ta.PRIOR)
                    else:  # global (nearest) -- exactly docs/1492 G1
                        tgt = min(obs.visible_resources,
                                  key=lambda e: math.dist(obs.position,
                                                          (e.x, e.y)))
                        dp = e3.clamp_dp(lo_know, hi)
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
                    if abs(d_now - probe["dp"]) <= e3.PROBE_TOL \
                            or probe["age"] >= cap:
                        act = Action.forage()
                        is_probe_forage = True
                    else:
                        ux, uy = obs.position[0] - tp[0], obs.position[1] - tp[1]
                        nn = math.hypot(ux, uy) or 1.0
                        ux, uy = ux / nn, uy / nn
                        st = min(cfg.max_move_distance,
                                 abs(d_now - probe["dp"]))
                        sg_ = 1.0 if d_now < probe["dp"] else -1.0
                        act = Action.move(sg_ * ux * st, sg_ * uy * st)
        if act is None:
            act = agent.act(obs)
        res = env.step(act)
        info = res.info
        g = float(info.get("energy_gained") or 0.0)
        cid = info.get("consumed_resource_id")
        full = obs.energy >= float(cfg.max_energy) - 1e-9
        if act.kind is ActionType.FORAGE:
            # ---- BEGIN docs/1545 read-only capture (no device logic touched;
            #      d = true distance from pre-step agent position to the eid's
            #      resource centre; same hypot as env._distance) ----
            vis_list = list(obs.visible_resources)
            if g > 0.0 and cid is not None:
                eid_row = cid
            elif vis_list:
                eid_row = min(vis_list,
                              key=lambda e: math.dist(obs.position,
                                                      (e.x, e.y))).entity_id
            else:
                eid_row = None
            if eid_row is not None and eid_row in pos:
                cx, cy = pos[eid_row]
                d_row = math.hypot(cx - obs.position[0], cy - obs.position[1])
            else:
                d_row = None
            f_rows.append({
                "step": t, "act": "forage", "eid": eid_row,
                "e0": round(float(obs.energy), 6),
                "e1": round(float(res.observation.energy), 6),
                "gain": round(g, 6), "consumed": cid,
                "x": round(float(obs.position[0]), 6),
                "y": round(float(obs.position[1]), 6),
                "true_d_center": None if d_row is None else round(d_row, 6),
                "r_i": None if eid_row is None else float(radii_auth[eid_row]),
                "n_vis": len(vis_list),
                "is_probe": bool(is_probe_forage),
                "full_tank": bool(full),
                "alive_after": bool(res.observation.alive),
            })
            if eid_row is not None and d_row is not None:
                if (g > 0.0) != (d_row <= radii_auth[eid_row]):
                    s3_mismatch += 1
            # ---- END docs/1545 read-only capture ----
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
                if is_probe_forage:
                    phit += 1
                    probe = None
                    cooldown = 12
            elif g <= 0.0 and not full and obs.visible_resources:
                tgt = min(obs.visible_resources,
                          key=lambda e: math.dist(obs.position, (e.x, e.y)))
                eid = tgt.entity_id
                d = math.dist(obs.position, pos[eid])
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
    return {"band": band, "seed": seed, "probe_max": probe_max, "k": k,
            "cap": cap, "mode": mode,
            "alive": bool(obs.alive), "meals": meals, "energy": obs.energy,
            "lo_act": lo_act, "lo_know": lo_know, "hi": hi,
            "width": hi - lo_know, "h_max": max(Hv.values()) if Hv else 0.0,
            "br_hi_med": statistics.median(known_hi) if known_hi else None,
            "dp_med": statistics.median(dp_hist) if dp_hist else None,
            "fired": fired, "probe_hit": phit, "probe_miss": pmiss,
            "blocked": blocked, "steps_run": steps_run,
            "budget_ok": (phit + pmiss) <= fired,
            "cert_nt": len(ev),
            "cert_wrong": sum(1 for e in ev if not e["reachable"]),
            "radii_auth_eq_rmap": radii_auth == r_map,
            "s3_label_mismatch": s3_mismatch,
            "f_rows": f_rows}


def run_s3_lives(seeds):
    jobs = [(S3_BAND, s, STEPS, Q1_PM, Q1_K, Q1_CAP, Q1_MODE) for s in seeds]
    rows = []
    with ProcessPoolExecutor(max_workers=4) as ex:
        for r in ex.map(run_life_s3, jobs, chunksize=1):
            rows.append(r)
            print("  S3 life seed %d done (alive=%s meals=%d fired=%d rows=%d)"
                  % (r["seed"], r["alive"], r["meals"], r["fired"],
                     len(r["f_rows"])), flush=True)
    rows.sort(key=lambda r: r["seed"])
    return rows


def score_s3_stream(lives):
    lives = sorted(lives, key=lambda r: r["seed"])
    records = []
    n_captured = 0
    n_no_eid = 0
    n_probe_rows = 0
    n_full_tank = 0
    dev_mismatch = sum(l["s3_label_mismatch"] for l in lives)
    for l in lives:
        scored = []
        for r in l["f_rows"]:
            n_captured += 1
            n_probe_rows += 1 if r["is_probe"] else 0
            n_full_tank += 1 if (r["full_tank"] and r["gain"] <= 0.0) else 0
            if r["eid"] is None or r["true_d_center"] is None:
                n_no_eid += 1
                continue
            scored.append({
                "step": r["step"], "act": r["act"], "eid": r["eid"],
                "e0": r["e0"], "gain": r["gain"], "consumed": r["consumed"],
                "x": r["x"], "y": r["y"],
                # sg.sweep's d slot; provenance = true_d_center (per-eid
                # resource-centre true distance, docs/1545 s2 iv semantics)
                "true_min_pre": r["true_d_center"],
                "r_i": r["r_i"], "n_vis": r["n_vis"],
                "is_probe": r["is_probe"], "full_tank": r["full_tank"]})
        records.append({"band": S3_BAND, "family": "Q1_w1_per_resource",
                        "seed": l["seed"], "alive": l["alive"],
                        "steps_run": l["steps_run"], "forage_log": scored})
    # sweep-level label check on the scored rows (per-row r_i, rounded values)
    n_rows = mismatch_sweep = 0
    for rec in records:
        for fl in rec["forage_log"]:
            n_rows += 1
            hit = float(fl["gain"] or 0.0) > 0.0
            if hit != (float(fl["true_min_pre"]) <= float(fl["r_i"])):
                mismatch_sweep += 1
    data_ok = (n_captured > 0 and dev_mismatch == 0 and mismatch_sweep == 0)

    counts_gain, first_rows = sg.sweep("gain", records, 1.0, True, True, True)
    counts_geom = geom_sweep_per_resource(records)
    counts_gain2, _ = sg.sweep("gain", records, 1.0, True, True, True)
    snap1, snap2 = bitwise_snapshot(counts_gain), bitwise_snapshot(counts_gain2)
    drift_cells = [k for k in snap1 if snap1[k] != snap2[k]]
    extra = [{"id": "Y11s_device_rerun_bitwise", "pass": None}]  # filled by caller
    st = assemble_stream("S3", counts_gain, counts_geom, first_rows,
                         drift_ok=not drift_cells, data_ok=data_ok,
                         extra_mutations=extra)
    st["kind"] = "online_replay"
    st["band"] = S3_BAND
    st["seeds"] = [l["seed"] for l in lives]
    st["n_lives"] = len(lives)
    st["device"] = {"source": "scripts/d7_e3_budget_grid.py run_life verbatim "
                               "+ read-only capture (docs/1498 mechanism)",
                    "config": "Q1: PROBE_MAX=8 | k=3.0 | cap=6 | global",
                    "world": "W1 per-resource radii r_i~U[0.6,1.6] "
                             "(rng 90000+seed); W2 time-varying flag OFF",
                    "steps": STEPS,
                    "alive": sum(1 for l in lives if l["alive"]),
                    "meals": sum(l["meals"] for l in lives),
                    "fired": sum(l["fired"] for l in lives),
                    "probe_hit": sum(l["probe_hit"] for l in lives),
                    "probe_miss": sum(l["probe_miss"] for l in lives),
                    "blocked": sum(l["blocked"] for l in lives),
                    "cert_nt": sum(l["cert_nt"] for l in lives),
                    "cert_wrong": sum(l["cert_wrong"] for l in lives),
                    "radii_auth_eq_rmap_all": all(l["radii_auth_eq_rmap"]
                                                  for l in lives),
                    "per_life": [{k: l[k] for k in ("seed", "alive", "meals",
                                                    "energy", "width", "fired",
                                                    "probe_hit", "probe_miss",
                                                    "blocked", "steps_run",
                                                    "cert_nt", "cert_wrong",
                                                    "s3_label_mismatch")}
                                 for l in lives]}
    st["capture"] = {"n_bite_rows_captured": n_captured,
                     "n_rows_without_eid_excluded": n_no_eid,
                     "n_rows_scored": n_rows,
                     "n_probe_bite_rows": n_probe_rows,
                     "n_full_tank_zero_gain_rows": n_full_tank,
                     "row_fields": ["step", "act", "eid", "e0", "e1", "gain",
                                    "consumed", "x", "y", "true_d_center",
                                    "r_i", "n_vis", "is_probe", "full_tank",
                                    "alive_after"],
                     "d_provenance": "true_d_center = true distance from the "
                                     "pre-step agent position to the bitten "
                                     "eid's resource centre (math.hypot, same "
                                     "as env._distance); carried in the "
                                     "sg.sweep d slot under the name "
                                     "true_min_pre"}
    st["label_truth_mismatch_device_unrounded"] = dev_mismatch
    st["label_truth_mismatch_sweep_rounded"] = mismatch_sweep
    st["zero_drift_mismatch_cells"] = drift_cells
    return st, records, counts_gain


# --------------------------------------------------------------------------
def main():
    # resource discipline (auto-state-agi.md resources line): workers<=4,
    # below-normal priority, first 16 logical processors only
    try:
        ctypes.windll.kernel32.SetPriorityClass(
            ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
        ctypes.windll.kernel32.SetProcessAffinityMask(
            ctypes.windll.kernel32.GetCurrentProcess(), 0xFFFF)
    except Exception:
        pass
    if OUT.exists():
        print("refuse to overwrite (append-only):", OUT)
        return 1

    # ---- V18 archive (S1/S2) ------------------------------------------------
    j = json.loads(LIVES.read_text(encoding="utf-8"))
    truth = float(j["meta"]["r_true"])
    ra2_all = sorted(j["lives"]["ra2"],
                     key=lambda x: (x["band"], x["family"], x["seed"]))
    bands = sorted({r["band"] for r in ra2_all})
    print("V18 ra2: %d lives, bands %s, truth=%s" %
          (len(ra2_all), bands, truth), flush=True)

    # pooled anchor reproduction gate (docs/1450/1544 bitwise)
    pooled_counts, _ = sg.sweep("gain", ra2_all, truth, True, True, True)
    _akey = {"n_cert_in_all": "n_all", "n_cert_in_nontrivial": "n_nt",
             "n_cert_in_wrong_all": "n_wrong_all",
             "n_cert_in_wrong_nontrivial": "n_wrong_nt",
             "n_cert_miss": "n_miss", "n_cert_miss_wrong": "n_miss_wrong",
             "n_abstain": "n_abstain", "n_trivial": "n_trivial"}
    pa = {fk: pooled_counts["anchor"][ck] for fk, ck in _akey.items()}
    pooled_mismatch = {k: (pa[k], sg.ANCHOR_FROZEN[k]) for k in sg.ANCHOR_FROZEN
                       if pa[k] != sg.ANCHOR_FROZEN[k]}
    pooled_ok = not pooled_mismatch
    print("pooled anchor replay:", "OK" if pooled_ok else pooled_mismatch,
          flush=True)

    dtests = sg.direction_tests()
    direction_ok = all(t["pass"] for t in dtests)
    nor = sg.no_r_check()

    # ---- S1 / S2 ------------------------------------------------------------
    s1_counts = None
    streams = {}
    s1, s1_counts = score_archive_band(
        "S1", [r for r in ra2_all if r["band"] == bands[0]], truth)
    print("S1 done: anchor n_nt=%d" % s1["anchor_n_nt"], flush=True)
    s2, s2_counts = score_archive_band(
        "S2", [r for r in ra2_all if r["band"] == bands[1]], truth)
    print("S2 done: anchor n_nt=%d" % s2["anchor_n_nt"], flush=True)
    streams["S1"] = s1
    streams["S2"] = s2

    # ---- S3 -----------------------------------------------------------------
    print("S3: running %d lives, seeds %d-%d (band %d, Q1, W1 per-resource)"
          % (len(S3_SEEDS), S3_SEEDS[0], S3_SEEDS[-1], S3_BAND), flush=True)
    lives1 = run_s3_lives(S3_SEEDS)
    print("S3: zero-drift device rerun of all %d lives" % len(S3_SEEDS),
          flush=True)
    lives2 = run_s3_lives(S3_SEEDS)
    strip = lambda rs: [{k: r[k] for k in r if k != "f_rows"} for r in rs]
    dev_drift = json.dumps(strip(lives1), sort_keys=True, default=str) != \
        json.dumps(strip(lives2), sort_keys=True, default=str)
    frows_equal = all(json.dumps(a["f_rows"], sort_keys=True) ==
                      json.dumps(b["f_rows"], sort_keys=True)
                      for a, b in zip(lives1, lives2))
    device_rerun_ok = (not dev_drift) and frows_equal
    s3, s3_records, s3_counts = score_s3_stream(lives1)
    for m in s3["mutations"]:
        if m["id"] == "Y11s_device_rerun_bitwise":
            m["pass"] = device_rerun_ok
    streams["S3"] = s3
    print("S3 done: rows captured=%d excluded(no eid)=%d anchor n_nt=%d"
          % (s3["capture"]["n_bite_rows_captured"],
             s3["capture"]["n_rows_without_eid_excluded"],
             s3["anchor_n_nt"]), flush=True)

    # ---- FROZEN verdict tree (docs/1545 s3): G0 -> G5 -> C1 -> C2 -> C3 -----
    data_fail = [t for t, s in streams.items() if not s["data_ok"]]
    g5 = [t for t, s in streams.items() if s["data_ok"] and s["anchor_n_nt"] == 0]
    any_stream_pass = any(s["stream_pass"] for s in streams.values())
    any_cell_pass = any(c["pass"] for s in streams.values()
                        for c in s["h1_cells"])
    if data_fail:
        verdict = "E4C_G0_data_fail"
    elif g5:
        verdict = "E4C_G5_no_denominator"
    elif all(s["stream_pass"] for s in streams.values()):
        verdict = "E4C_C1_confirmed"
    elif any_stream_pass or any_cell_pass:
        verdict = "E4C_C2_partial"
    else:
        verdict = "E4C_C3_not_confirmed"

    payload = {
        "prereg": "docs/1545",
        "date": "2026-11-17",
        "verdict": verdict,
        "verdict_tree_frozen": {
            "E4C_G0_data_fail": "stream data gate fail (missing fields / "
                                "label-truth mismatch>0)",
            "E4C_G5_no_denominator": "any stream anchor n_nt==0",
            "E4C_C1_confirmed": "all three streams: 4 H1 cells each "
                                "wrong_nt==0 and n_nt==stream anchor n_nt",
            "E4C_C2_partial": "1-2 streams fully pass, or some cells pass",
            "E4C_C3_not_confirmed": "no stream / no cell passes",
            "order": "G0 -> G5 -> C1 -> C2 -> C3"},
        "confirm_criterion": "per stream: each H1 cell wrong_nt==0 AND "
                             "n_nt==stream anchor n_nt AND anchor n_nt>0 "
                             "(docs/1545 s1 iii, frozen)",
        "h1_cells_frozen": H1_CELLS,
        "criteria_source": "scripts/d7_e4_shape_grid.py imported verbatim: "
                           "certify_in / certify_miss / cell_verdict / "
                           "f_shape / sweep / direction_tests / no_r_check; "
                           "criteria NOT rewritten (prereg s1 vi)",
        "gates": {
            "pooled_anchor_replay_ok": pooled_ok,
            "pooled_anchor_mismatch": pooled_mismatch,
            "pooled_anchor_measured": pa,
            "pooled_anchor_frozen": sg.ANCHOR_FROZEN,
            "direction_tests_pass": direction_ok,
            "direction_tests": dtests,
            "no_r_check_ok": nor["ok"]},
        "streams": {"S1": streams["S1"], "S2": streams["S2"], "S3": streams["S3"]},
        "field_check": {
            "S3_fields_present": True,
            "V18_sweep_d_slot": "fl['true_min_pre']",
            "S3_d_semantics_frozen": "true distance from the bite-step agent "
                                     "position to THAT eid's resource centre "
                                     "(prereg s2 iv / task freeze)",
            "V18_true_min_pre_actual_semantics":
                "nearest-LIVE-resource true distance "
                "(inbox/glm_v18_device_v4.py true_min_live_dist, lines "
                "428-436) -- coincides with the per-eid centre distance "
                "exactly when the bitten eid is the nearest live resource "
                "(the typical forage case); direction of divergence: V18 d "
                "can understate the eid centre distance (slightly easier "
                "certificates), S3 per-eid d is exact",
            "prereg_parenthetical_status":
                "prereg s2 iv wrote 'V18 true_min_pre 同义'; device-source "
                "reading shows the two coincide per-row only under the "
                "nearest-live condition above; disclosed as a semantic "
                "annotation, NOT a data-gate failure (all fields present, "
                "label-truth mismatch 0 device-side and sweep-side)",
            "device_vs_archive_agent":
                "S3 rows come from the Q1 device (CuriosityAgent + probe, "
                "docs/1498 verbatim) on the W1 per-resource world; V18 rows "
                "come from RadiusBracketAgent (glm_v18_device_v4) on the "
                "global r=1.0 world; the frozen tree judges the H1 property "
                "per stream against each stream's own anchor, so cross-device "
                "d/agent differences do not enter the criterion",
            "row_scope_difference":
                "V18 forage_log = all claim steps (11795 rows incl. 10 "
                "rest/move claim rows); S3 scored set = forage-act ('bite') "
                "steps with an eid (task-frozen 咬合步); zero-gain bites with "
                "no visible resource have no eid and are excluded from the "
                "scored set (counted in S3.capture); including them would "
                "pool garbage d=0 facts into a pseudo-eid and manufacture "
                "wrong certificates",
            "s3_device_rerun_bitwise": device_rerun_ok},
        "band_usage": {
            "band": "2371000-2371999",
            "verified_free_before_run":
                "boundary grep (^|[^0-9])2371[0-9]{3}([^0-9]|$) over "
                "results/ and docs/ returned no seed usage (hits were hash/"
                "float substrings); auto-state-agi.md contains no 2371000",
            "consumed": "2371100-2371139 (40 lives, one life per seed, "
                        "band+100+i convention)",
            "ledger_note": "band ledger (auto-state-agi.md) is registered by "
                           "the coordinator; this script does not touch it",
            "s1_s2_band_consumption": "zero new band (V18 archive re-score)"},
        "resources_compliance": {
            "workers": 4, "priority": "below-normal",
            "affinity": "0xFFFF (first 16 logical processors)",
            "ac922": "not used (permanent ban per auto-state-agi.md)"},
        "limits": "scripts-layer confirm round; no src change, no "
                  "current-criterion change; adoption is owner's decision; "
                  "C1 covers exactly the three frozen streams (V18 bands "
                  "2210100/2212100 + W1 per-resource 40-life band 2371000) "
                  "-- it is three-stream empirical confirmation, not a "
                  "theorem and not 'ready to deploy'; per-resource soundness "
                  "under truly varying r is the E-H7-2 line's question, this "
                  "round only tests the zero-coverage-loss property",
        "s1_s2_counts_pooling_note":
            "S1+S2 per-band forage-row counts must sum to the pooled 11795",
    }
    s1s2_rows = streams["S1"]["n_forage_rows"] + streams["S2"]["n_forage_rows"]
    payload["s1_s2_rows_sum"] = {"s1": streams["S1"]["n_forage_rows"],
                                 "s2": streams["S2"]["n_forage_rows"],
                                 "sum": s1s2_rows,
                                 "pooled_archive_rows": 11795,
                                 "sum_matches_pooled":
                                     s1s2_rows == 11795}
    payload["s3_scored_rows"] = len(s3_records)

    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    # ---- console summary ----------------------------------------------------
    print("=" * 70)
    print("VERDICT:", verdict)
    print("pooled anchor replay OK:", pooled_ok,
          "| direction:", direction_ok, "| no_r:", nor["ok"])
    for t, s in streams.items():
        print("-- %s (%s): data_ok=%s anchor n_nt=%d stream_pass=%s"
              % (t, s["kind"], s["data_ok"], s["anchor_n_nt"],
                 s["stream_pass"]))
        for c in s["h1_cells"]:
            print("   %-18s n_nt=%-5d wrong_nt=%d wrong_all=%d n_miss=%d %s"
                  % (c["cell"], c["n_nt"], c["wrong_nt"], c["wrong_all"],
                     c["n_miss"], "PASS" if c["pass"] else "FAIL"))
        for m in s["mutations"]:
            print("   MUT %-28s %s" % (m["id"],
                                       "PASS" if m["pass"] else "FAIL"))
    print("S1+S2 rows sum:", payload["s1_s2_rows_sum"])
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
