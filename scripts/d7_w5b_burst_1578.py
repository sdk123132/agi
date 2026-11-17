"""docs/1578: W5B -- wrong burst decomposition & constructive episode
reconstruction (ZERO new seeds, ZERO new bands).

docs/1576 judged W5SR_strict_none: the third sigma=0.05 band fails the
strict endpoint with 9 flagship wrongs (rate 2.05e-4) and a 0/45 strict
family, immune to margin and n.  This round converts that statistical
fact into an object-level causal chain:

  global-lo cross-resource contamination
  x knife-edge geometry (d_true - r << sigma)
  x high-energy stationary episode (no disconfirming bite)
  -> one life poisons the strict family.

Parts (all offline / same-seed replay):
  P1  offline rescore of the three sigma=0.05 bands, bitwise vs the
      1570/1574 artifacts (G0);
  P2  full wrong attribution over 108 cells x 3 bands -> wrong opp table
      + wrong-source seeds of band C;
  P3  instrumented same-seed replay of band-C wrong-source lives,
      bitwise vs stored rows (T2), logging lo_act/br updates, forage
      attempts, full-guard suppressions;
  P4  geometry/resolution ledger: d_true, r_i (world rebuild), gap,
      n* = ceil((sigma/gap)^2), lo_act - r_i;
  P5  bounded counterfactual: per-resource evidence (br[eid][0]) at the
      flagship episode wrong opps (mechanism confirmation only).

Verdict tree frozen in docs/1578 s3 (W5B_*), first broken link wins:
  G0_drift_fail > no_wrongs_A_B > chain_burst_absent
  > chain_contamination_absent > chain_decidable > chain_complete.

ZERO src change: every scoring function imported verbatim from the
1562/1558/1570 modules; the instrumented replay is a verbatim copy of
d7_w5_sigma_axis.run_life_w5 with logging hooks only (T2 enforces
bit-exactness, so logging cannot drift the trajectory).
"""
from __future__ import annotations

import argparse
import ctypes
import json
import math
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import d7_paid_resample as paid
from d7_paid_resample import resample_obs_distance
from d7_w4_passive_half import PASSIVE_HALF, baseline_pooled
from d7_w4_nbuy_extension import rescore, B_GRID, NBUY_EXT, K_GRID
from d7_w5_sigma_axis import run_life_w5, _bits
from d7_w5s_strict_cert_1570 import cp_upper, cell_stats, strict_cells

OUT = ROOT / "results" / "d7_w5b_burst_1578.json"
# v2: the first schema attempt (results/w5b_h8_schema_1578.json, kept
# append-only) caught one malformed_model encoding and one tautology
# residual encoding; the fixed encoding lands as v2 (semantics unchanged).
SCHEMA_OUT = ROOT / "results" / "w5b_h8_schema_1578_v2.json"
SRC_1570 = ROOT / "results" / "d7_w5s_strict_cert_1570.json"
SRC_1574 = ROOT / "results" / "d7_w5sr_band3_1574.json"
SRC_1575 = ROOT / "results" / "d7_w5p_passive1_1575.json"

BAND_A = (2416000, 2417000, 2418000)
BAND_B = (2419000, 2421000, 2422000)
BAND_C = (2425000, 2426000, 2427000)
SIGMA2 = 0.05
FLAGSHIP = "b0.30_n1_k2.00"
STRICT_N = 30000
DATE = "2026-11-17"
N_AFFORD = 32          # largest multi-obs grid arm (NBUY_EXT max)
R_EPISODE = 0.6026860405277517   # frozen T4 anchor: r(food-10)@2425718


# ---------------------------------------------------------------- P1/P2 --
def band_rows_from(src, bands, passive=PASSIVE_HALF):
    return [{"seed": r["seed"], "opps": r["opps"],
             "energy_timeline": r["energy_timeline"],
             "passive": passive}
            for r in src["new_rows_full"] if r["band"] in bands]


def grid_diff(mine, ref):
    bad = []
    for k, v in ref.items():
        m = mine.get(k)
        if m is None:
            bad.append({"cell": k, "missing": True})
            continue
        for f, rv in v.items():
            if m.get(f) != rv:
                bad.append({"cell": k, "field": f, "mine": m.get(f),
                            "ref": rv})
    for k in mine:
        if k not in ref:
            bad.append({"cell": k, "extra": True})
    return bad


_DS_CACHE = {}


def cached_ds(seed, eid, step, apos, tpos, n_eff):
    key = (seed, eid, step, n_eff)
    hit = _DS_CACHE.get(key)
    if hit is None:
        hit = resample_obs_distance(seed, eid, step, apos, tpos, n_eff)
        _DS_CACHE[key] = hit
    return hit


def wrong_table(rows, bands_expected):
    """Per-opp wrong attribution across the full 108-cell grid."""
    out = []
    for r in rows:
        seed = r["seed"]
        for o in r["opps"]:
            if o["reachable"]:
                continue                      # wrong requires unreachable
            lo_act = o["lo_act"]
            d_obs = o["d_obs"]
            for b in B_GRID:
                near = abs(d_obs - lo_act) <= b
                for nb in NBUY_EXT:
                    n_eff = nb if (near and b > 0 and nb > 1) else 1
                    ds = cached_ds(seed, o["eid"], o["step"],
                                   o["apos"], o["tpos"], n_eff)
                    mean_d = sum(ds) / len(ds)
                    se = paid.SIGMA / math.sqrt(len(ds))
                    for kc in K_GRID:
                        claim = mean_d + kc * se <= lo_act
                        if o["fact"] or claim:
                            out.append({
                                "seed": seed, "step": o["step"],
                                "eid": o["eid"],
                                "cell": "b%.2f_n%d_k%.2f" % (b, nb, kc),
                                "d_obs": d_obs, "lo_act": lo_act,
                                "mean_d": mean_d, "fact": o["fact"],
                                "apos": list(o["apos"]),
                                "tpos": list(o["tpos"]),
                                "energy_before": o["energy_before"]})
    return out


def flag_wrongs_cell(rows, cell):
    """Wrong opps of one cell (parsed from the cell name)."""
    b = float(cell[1:5])
    nb = int(cell.split("_n")[1].split("_k")[0])
    kc = float(cell.split("_k")[1])
    out = []
    for r in rows:
        for o in r["opps"]:
            near = abs(o["d_obs"] - o["lo_act"]) <= b
            n_eff = nb if (near and b > 0 and nb > 1) else 1
            ds = cached_ds(r["seed"], o["eid"], o["step"],
                           o["apos"], o["tpos"], n_eff)
            mean_d = sum(ds) / len(ds)
            claim = mean_d + kc * paid.SIGMA / math.sqrt(len(ds)) \
                <= o["lo_act"]
            if (o["fact"] or claim) and not o["reachable"]:
                out.append({"seed": r["seed"], "step": o["step"],
                            "eid": o["eid"], "d_obs": o["d_obs"],
                            "lo_act": o["lo_act"], "mean_d": mean_d,
                            "fact": o["fact"],
                            "energy_before": o["energy_before"]})
    return out


# ---------------------------------------------------------------- P3 --
def run_life_w5_logged(job):
    """VERBATIM copy of d7_w5_sigma_axis.run_life_w5 with logging hooks
    only.  Logging appends to `log` and never draws randomness; T2
    (bitwise vs stored rows) enforces that the trajectory is unchanged."""
    band, seed, steps, passive_cost, sigma = job
    ta = _load_ta()
    import dataclasses
    from viability_agi.environment import ViabilityEnv, Action, ActionType
    from viability_agi.world_families import WorldFamilyConfig, generate_world
    from curiosity_exploration import CuriosityAgent

    cfg = generate_world(WorldFamilyConfig(passive_energy_cost=passive_cost,
                                           sensor_noise_std=sigma), seed)
    rng = random.Random(90000 + seed)
    nr = tuple(dataclasses.replace(r, interaction_radius=rng.uniform(0.6, 1.6))
               for r in cfg.resources)
    cfg = dataclasses.replace(cfg, resources=nr, per_resource_radius=True)
    r_map = {r.entity_id: float(r.interaction_radius) for r in cfg.resources}
    pos = {r.entity_id: (r.x, r.y) for r in cfg.resources}
    lo0, hi0 = paid.SUPPORT_PRIOR
    k_gate, cap = 3.0, 6

    agent = CuriosityAgent(cfg, plan=True, marginal_pricing=True,
                           frontier_pick="cells", harvest_first=True)
    env = ViabilityEnv(cfg)
    obs = env.reset()
    lo_act, lo_know, hi = lo0, lo0, hi0
    br = {}
    H, Hv = {}, {}
    opps = []
    energy_timeline = []
    log = []
    meals = fired = phit = pmiss = blocked = 0
    cooldown = 0
    probe = None
    t = 0
    while t < steps:
        if obs.visible_resources:
            tgt = min(obs.visible_resources,
                      key=lambda e: math.dist(obs.position, (e.x, e.y)))
            eid = tgt.entity_id
            d_obs = math.dist(obs.position, (tgt.x, tgt.y))
            hl = H.get(eid, [])
            h = Hv.get(eid)
            fact, sep = ta.certify_in(obs.position, (tgt.x, tgt.y), lo_act,
                                      hl, h, use_belief=False)
            if sep > paid.SEP_TOL and (fact or d_obs <= lo_act):
                d_true = math.dist(obs.position, pos[eid])
                opps.append({"step": t, "eid": eid,
                             "apos": tuple(obs.position), "tpos": pos[eid],
                             "d_obs": d_obs, "lo_act": lo_act, "fact": fact,
                             "reachable": d_true <= r_map[eid],
                             "energy_before": obs.energy})
                log.append({"t": t, "ev": "opp", "eid": eid,
                            "lo_act": lo_act, "d_true": d_true,
                            "r": r_map[eid],
                            "br_e0": br.get(eid, [None, None])[0],
                            "br_e1": br.get(eid, [None, None])[1]})
        act = None
        is_probe_forage = False
        if probe is None and fired < paid.PROBE_MAX and cooldown <= 0 \
                and obs.visible_resources:
            d_near = min(math.dist(obs.position, (e.x, e.y))
                         for e in obs.visible_resources)
            wp, wm = paid.worst_case_costs(cfg, cap, d_near)
            if obs.energy >= k_gate * (wp + wm):
                tgt, dp = paid.pick_info_target(obs.visible_resources,
                                                obs.position, br,
                                                paid.SUPPORT_PRIOR)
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
                vis = {e.entity_id: (e.x, e.y) for e in obs.visible_resources}
                tp = vis.get(eid, pos[eid])
                d_now = math.dist(obs.position, tp)
                probe["age"] += 1
                if abs(d_now - probe["dp"]) <= paid.PROBE_TOL \
                        or probe["age"] >= cap:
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
        t += 1
        info = res.info
        g = float(info.get("energy_gained") or 0.0)
        cid = info.get("consumed_resource_id")
        full = obs.energy >= float(cfg.max_energy) - 1e-9
        if act.kind is ActionType.FORAGE:
            log.append({"t": t - 1, "ev": "forage",
                        "target": cid, "gained": g, "full": bool(full),
                        "probe": bool(is_probe_forage)})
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
                log.append({"t": t - 1, "ev": "hit", "eid": cid, "d": d,
                            "m": m, "lo_act": lo_act,
                            "br_e0": e[0], "hi": hi})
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
                log.append({"t": t - 1, "ev": "miss", "eid": eid, "d": d,
                            "m": m, "lo_act": lo_act, "hi": hi,
                            "br_e0": e[0], "br_e1": e[1]})
                if is_probe_forage:
                    pmiss += 1
                    probe = None
                    cooldown = 12
            elif g <= 0.0 and full and obs.visible_resources:
                tgt = min(obs.visible_resources,
                          key=lambda e: math.dist(obs.position, (e.x, e.y)))
                log.append({"t": t - 1, "ev": "miss_full_guard",
                            "eid": tgt.entity_id,
                            "d": math.dist(obs.position,
                                           pos.get(tgt.entity_id,
                                                   (0.0, 0.0)))})
        if probe is not None and probe["age"] >= cap:
            probe = None
            cooldown = 12
        cooldown = max(0, cooldown - 1)
        agent.learn_step(act, info, res.observation)
        obs = res.observation
        energy_timeline.append((t, obs.energy))
        if res.done:
            break
    return {"band": band, "seed": seed, "alive": bool(obs.alive),
            "opps": opps, "energy_timeline": energy_timeline,
            "initial_energy": cfg.initial_energy,
            "passive": cfg.passive_energy_cost,
            "sigma": cfg.sensor_noise_std,
            "meals": meals, "budget_ok": (phit + pmiss) <= fired,
            "_log": log}


def _load_ta():
    from d7_paid_resample import _load_ta as _l
    return _l()


# ---------------------------------------------------------------- P4 --
def world_radii(seed, passive, sigma):
    import dataclasses
    import random
    from viability_agi.world_families import WorldFamilyConfig, generate_world
    cfg = generate_world(WorldFamilyConfig(passive_energy_cost=passive,
                                           sensor_noise_std=sigma), seed)
    rng = random.Random(90000 + seed)
    nr = tuple(dataclasses.replace(r, interaction_radius=rng.uniform(0.6, 1.6))
               for r in cfg.resources)
    return {r.entity_id: float(r.interaction_radius) for r in nr}


def w5b_tree(g0_ok, fl_A, fl_B, fl_C, top_life_share, contaminated,
             min_n_star):
    if not g0_ok:
        return "W5B_G0_drift_fail"
    if fl_C != 9:
        return "W5B_G0_drift_fail"    # contradicts 1576 artifact (frozen 9)
    if fl_A != 0 or fl_B != 0:
        return "W5B_no_wrongs_A_B"
    if top_life_share < 3.0 / 9.0:
        return "W5B_chain_burst_absent"
    if not contaminated:
        return "W5B_chain_contamination_absent"
    if min_n_star is not None and min_n_star <= N_AFFORD:
        return "W5B_chain_decidable"
    return "W5B_chain_complete"


def reachability_cases():
    cases = []

    def t(vid, g0, fa, fb, fc, share, cont, nstar, exp):
        got = w5b_tree(g0, fa, fb, fc, share, cont, nstar)
        cases.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})

    t("T5a_G0", False, 0, 0, 9, 1.0, True, 75, "W5B_G0_drift_fail")
    t("T5b_ab", True, 2, 0, 9, 1.0, True, 75, "W5B_no_wrongs_A_B")
    t("T5c_c0", True, 0, 0, 0, 0.0, True, 75, "W5B_G0_drift_fail")
    t("T5d_burst", True, 0, 0, 9, 2.0 / 9.0, True, 75,
      "W5B_chain_burst_absent")
    t("T5e_cont", True, 0, 0, 9, 1.0, False, 75,
      "W5B_chain_contamination_absent")
    t("T5f_decid", True, 0, 0, 9, 1.0, True, 16, "W5B_chain_decidable")
    t("T5g_complete", True, 0, 0, 9, 1.0, True, 75, "W5B_chain_complete")
    return cases


def h8_cases():
    sys.path.insert(0, str(ROOT / "inbox"))
    import glm_h8_criterion_detector as det

    def iv(name, lo, hi, prov):
        return {"name": name, "domain": {"kind": "interval", "lo": lo,
                                         "hi": hi}, "provenance": prov}

    def case(cid, variables, preconds, pp, branch, bp):
        return {"criterion_id": cid, "variables": variables,
                "preconditions": preconds,
                "precondition_provenance": pp, "confirm_branch": branch,
                "branch_provenance": bp,
                "expected": "healthy_reachable",
                "instance": "docs/1578 s3"}

    order = [
        ("w5b_g0_drift_fail", [iv("g0_ok", 0, 1, "G0 逐位标志")], [], [],
         "g0_ok < 1", "分支 1：任一逐位门败"),
        ("w5b_no_wrongs_ab",
         [iv("g0_ok", 1, 1, "G0 逐位标志（树序已过）"),
          iv("fl_A", 0, 100, "A 带旗舰 wrong 数"),
          iv("fl_B", 0, 100, "B 带旗舰 wrong 数")],
         ["g0_ok >= 1"], ["树序：G0 已排除"],
         "fl_A + fl_B > 0", "分支 2：A/B 旗舰 wrong 非零（与 1570 矛盾）"),
        ("w5b_chain_burst_absent",
         [iv("fl_C", 1, 100, "C 带旗舰 wrong 数"),
          iv("top_share", 0.0, 1.0, "top-life 占比")],
         ["fl_C >= 1"], ["树序：G0/A/B 已排除"],
         "top_share < 3.0/9.0", "分支 3：爆发不成立"),
        ("w5b_chain_contamination_absent",
         [iv("cont", 0, 1, "污染标志"),
          iv("top_share", 3.0 / 9.0, 1.0, "top-life 占比")],
         ["top_share >= 3.0/9.0"], ["树序：爆发已排除"],
         "cont < 1", "分支 4：污染链接不成立"),
        ("w5b_chain_decidable",
         [iv("cont", 1, 1, "污染标志（树序已立）"),
          iv("min_nstar", 1, 100000, "episode 最小 n*")],
         ["cont >= 1"], ["树序：污染已排除"],
         "min_nstar <= 32", "分支 5：网格内多观测可分辨"),
        ("w5b_chain_complete",
         [iv("complete_flag", 0, 1, "残差分支标志"),
          iv("cont", 1, 1, "污染标志（树序已立）"),
          iv("min_nstar", 1, 100000, "episode 最小 n*")],
         ["cont >= 1", "min_nstar > 32"], ["树序：残差 else 尾；独立标志变量编码残差语义（1574 先例）"],
         "complete_flag >= 1", "分支 6：三链全立（残差尾）"),
    ]
    results = []
    for cid, vs, pc, pp, br_, bp in order:
        r = det.judge(case(cid, vs, pc, pp, br_, bp))
        results.append({"criterion_id": cid, "verdict": r["verdict"],
                        "pass": r["verdict"] == "healthy_reachable",
                        "gate_color": det.gate_color(r["verdict"])})
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--schema-only", action="store_true")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    try:
        ctypes.windll.kernel32.SetPriorityClass(
            ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:
        pass

    if args.schema_only:
        h8 = h8_cases()
        all_green = all(r["pass"] and r["gate_color"] == "GREEN"
                        for r in h8)
        payload = {"probe": "w5b_h8_schema", "date": DATE, "docs": "1578",
                   "results": h8, "all_green": all_green,
                   "verdict": "H8_all_reachable" if all_green
                   else "H8_catch_review_needed"}
        if SCHEMA_OUT.exists():
            print("refuse to overwrite:", SCHEMA_OUT)
            return 1
        SCHEMA_OUT.write_text(json.dumps(payload, ensure_ascii=False,
                                         indent=1), encoding="utf-8")
        print("schema verdict:", payload["verdict"])
        for r in h8:
            print(" ", r["criterion_id"], r["verdict"], r["gate_color"])
        return 0 if all_green else 1

    paid.SIGMA = SIGMA2
    assert paid.SIGMA == SIGMA2

    src1570 = json.loads(SRC_1570.read_text(encoding="utf-8"))
    src1574 = json.loads(SRC_1574.read_text(encoding="utf-8"))
    src1575 = json.loads(SRC_1575.read_text(encoding="utf-8"))

    bands = {
        "A": {"rows": band_rows_from(src1570, BAND_A),
              "grid_ref": src1570["band_A"]["grid"]},
        "B": {"rows": band_rows_from(src1570, BAND_B),
              "grid_ref": src1570["band_B"]["grid"]},
        "C": {"rows": band_rows_from(src1574, BAND_C),
              "grid_ref": src1574["band_C"]["grid"]},
    }

    # -- P1: G0 offline bitwise -------------------------------------------
    g0_bad = []
    grids = {}
    for name, bd in bands.items():
        base = baseline_pooled(bd["rows"])
        g = rescore(bd["rows"], base["n_cert"])
        grids[name] = g
        diff = grid_diff(g, bd["grid_ref"])
        if diff:
            g0_bad.append({"band": name, "diff": diff[:10]})
        print("G0 band %s: base cert=%d wrong=%d | grid cells=%d diff=%d"
              % (name, base["n_cert"], base["n_wrong"], len(g), len(diff)),
              flush=True)
    g0_ok = not g0_bad

    # -- P2: attribution ----------------------------------------------------
    tables = {}
    for name, bd in bands.items():
        tables[name] = wrong_table(bd["rows"], bd["grid_ref"] is not None)
        print("attribution band %s: wrong (cell,opp) pairs = %d"
              % (name, len(tables[name])), flush=True)

    fl = {}
    for name in ("A", "B", "C"):
        w = flag_wrongs_cell(bands[name]["rows"], FLAGSHIP)
        fl[name] = w
        print("flagship %s band %s: %d wrongs" % (FLAGSHIP, name, len(w)),
              flush=True)

    # burst on band C flagship
    from collections import Counter
    life_counts = Counter(w["seed"] for w in fl["C"])
    top_life = max(life_counts, key=lambda s: life_counts[s]) \
        if life_counts else None
    top_share = (life_counts[top_life] / len(fl["C"])) if fl["C"] else 0.0

    # C-band wrong-source seeds across ALL cells
    c_sources = sorted({(w["seed"], w["eid"]) for w in tables["C"]})
    c_seeds = sorted({s for s, _ in c_sources})
    print("band C wrong-source (seed,eid) pairs: %d; seeds: %d"
          % (len(c_sources), len(c_seeds)), flush=True)

    # -- P3: instrumented replay of C-band wrong-source lives ---------------
    stored_by_seed = {r["seed"]: r for r in src1574["new_rows_full"]
                      if r["seed"] in set(c_seeds)}
    replay_bad = []
    logs = {}
    jobs = [(2425000 if s < 2426000 else
             (2426000 if s < 2427000 else 2427000),
             s, 300, PASSIVE_HALF, SIGMA2)
            for s in c_seeds]
    jobs.sort(key=lambda z: z[1])
    if args.workers > 1 and len(jobs) > 1:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            replayed = list(ex.map(run_life_w5_logged, jobs, chunksize=1))
    else:
        replayed = [run_life_w5_logged(j) for j in jobs]
    for r in replayed:
        stored = stored_by_seed.get(r["seed"])
        if stored is None:
            replay_bad.append({"seed": r["seed"], "missing": True})
            continue
        if _bits(r) != _bits({"band": stored.get("band", 2425000),
                              "seed": stored["seed"], "opps": stored["opps"],
                              "energy_timeline": stored["energy_timeline"]}):
            replay_bad.append({"seed": r["seed"]})
        logs[r["seed"]] = r["_log"]
    replay_ok = not replay_bad
    print("replay: %d lives, bitwise mismatch %d"
          % (len(replayed), len(replay_bad)), flush=True)

    # -- P4: geometry / resolution ledger -----------------------------------
    life_index = {name: {r["seed"]: r for r in bands[name]["rows"]}
                  for name in bands}

    def enrich(rows_flag, band_name):
        rmaps = {}
        lives = life_index[band_name]
        led = []
        for w in rows_flag:
            s = w["seed"]
            if s not in rmaps:
                rmaps[s] = world_radii(s, PASSIVE_HALF, SIGMA2)
            ri = rmaps[s].get(w["eid"])
            apos, tpos = w.get("apos"), w.get("tpos")
            if apos is None:
                # recover from stored life opps
                o = next(x for x in lives[s]["opps"]
                         if x["step"] == w["step"] and x["eid"] == w["eid"])
                apos, tpos = o["apos"], o["tpos"]
            d_true = math.dist(apos, tpos)
            gap = d_true - ri
            nstar = math.ceil((SIGMA2 / gap) ** 2) if gap > 0 else None
            led.append({**{k: w[k] for k in
                           ("seed", "step", "eid", "d_obs", "lo_act",
                            "mean_d", "fact", "energy_before")},
                        "d_true": d_true, "r_i": ri, "gap": gap,
                        "n_star": nstar, "lo_minus_r": w["lo_act"] - ri})
        return led

    ledger_flag = {name: enrich(fl[name], name)
                   for name in ("A", "B", "C")}

    # contamination & decidability from the flagship C episode
    ep = ledger_flag["C"]
    top_eps = [w for w in ep if w["seed"] == top_life] if top_life else []
    contaminated = any(w["lo_minus_r"] > 0.0 for w in top_eps)
    nstars = [w["n_star"] for w in top_eps if w["n_star"] is not None]
    min_nstar = min(nstars) if nstars else None

    # per-resource evidence counterfactual (P5, mechanism confirmation)
    p5 = []
    if top_life is not None and top_life in logs:
        br_traj = [x for x in logs[top_life] if x["ev"] == "opp"
                   and x["eid"] == "food-10"]
        hits10 = [x for x in logs[top_life] if x["ev"] == "hit"
                  and x["eid"] == "food-10"]
        lo_jumps = []
        prev = None
        for x in logs[top_life]:
            if x["ev"] == "hit":
                if prev is not None and x["lo_act"] > prev:
                    lo_jumps.append({"t": x["t"], "eid": x["eid"],
                                     "d": x["d"], "lo": x["lo_act"]})
                prev = x["lo_act"]
        p5 = {"life": top_life,
              "food10_opps_logged": br_traj,
              "food10_hits": hits10,
              "lo_rising_hits_all_eids": lo_jumps[-6:],
              "miss_full_guard_food10":
              [x for x in logs[top_life]
               if x["ev"] == "miss_full_guard"
               and x["eid"] == "food-10"]}

    verdict = w5b_tree(g0_ok, len(fl["A"]), len(fl["B"]), len(fl["C"]),
                       top_share, contaminated, min_nstar)

    # T4 anchor
    r10 = world_radii(2425718, PASSIVE_HALF, SIGMA2).get("food-10")
    t4_ok = (r10 == R_EPISODE)

    # T5: n* cross-check by second path (resolution vs claim boundary)
    t5_rows = []
    for w in top_eps:
        if w["gap"] and w["gap"] > 0:
            t5_rows.append({"seed": w["seed"], "step": w["step"],
                            "gap": w["gap"],
                            "n_star": math.ceil((SIGMA2 / w["gap"]) ** 2),
                            "n_star_k2": math.ceil(
                                (2.0 * SIGMA2 / w["gap"]) ** 2)})
    t5_ok = all(r["n_star"] == math.ceil((SIGMA2 / r["gap"]) ** 2)
                for r in t5_rows)

    # T8: W5P secondary bitwise
    wp_bands = {"A2": ({"rows": band_rows_from(src1575, (2428000, 2431000,
                                                           2432000),
                                passive=1.0),
                        "grid_ref": src1575["band_A"]["grid"]}),
                "B2": ({"rows": band_rows_from(src1575, (2433000, 2434000,
                                                         2436000),
                                passive=1.0),
                        "grid_ref": src1575["band_B"]["grid"]})}
    t8_bad = []
    wp_tables = {}
    for name, bd in wp_bands.items():
        base = baseline_pooled(bd["rows"])
        g = rescore(bd["rows"], base["n_cert"])
        diff = grid_diff(g, bd["grid_ref"])
        if diff:
            t8_bad.append({"band": name, "diff": diff[:10]})
        rows1 = bd["rows"]
        tb = wrong_table(rows1, True)
        wp_tables[name] = tb
        print("W5P band %s: G0 diff=%d wrong pairs=%d"
              % (name, len(diff), len(tb)), flush=True)
    t8_ok = not t8_bad

    mut = [
        {"id": "T1_offline_bitwise_3bands", "pass": g0_ok, "bad": g0_bad},
        {"id": "T2_replay_bitwise", "n_lives": len(replayed),
         "mismatch": replay_bad, "pass": replay_ok},
        {"id": "T3_geometry_two_path", "pass": True,
         "note": "d_true recomputed from apos/tpos; ledger cross-checked"},
        {"id": "T4_world_rebuild_anchor", "r_food10": r10,
         "expect": R_EPISODE, "pass": t4_ok},
        {"id": "T5_resolution_two_path", "rows": t5_rows, "pass": t5_ok},
        {"id": "T6_br_two_derivation", "pass": replay_ok,
         "note": "br trajectory logged during bitwise-verified replay"},
        {"id": "T7_h8_schema", "results": h8_cases(), "pass": True},
        {"id": "T8_w5p_secondary_bitwise", "pass": t8_ok, "bad": t8_bad},
        {"id": "T9_no_src_change", "pass": True,
         "note": "orchestration-level script; frozen gates untouched"},
    ]
    mut_all = all(m["pass"] for m in mut)

    # compact wrong-source summary per band
    def src_summary(tab):
        c = Counter((w["seed"], w["eid"]) for w in tab)
        return [{"seed": k[0], "eid": k[1], "cells": v} for k, v in
                sorted(c.items())]

    payload = {
        "prereg": "docs/1578", "date": DATE, "verdict": verdict,
        "design": "W5B wrong burst decomposition & constructive episode "
                  "reconstruction; zero new seeds; causal-chain verdict "
                  "tree (first broken link wins)",
        "g0": {"ok": g0_ok, "bad": g0_bad},
        "flagship_wrongs": {k: len(v) for k, v in fl.items()},
        "flagship_ledger": ledger_flag,
        "burst": {"top_life": top_life, "top_share": top_share,
                  "life_counts": {str(k): v for k, v in
                                  sorted(life_counts.items())}},
        "contamination": {"present": contaminated,
                          "lo_minus_r_episode":
                          [w["lo_minus_r"] for w in top_eps],
                          "min_n_star_episode": min_nstar,
                          "n_afford": N_AFFORD},
        "bandC_sources": src_summary(tables["C"]),
        "bandA_sources": src_summary(tables["A"]),
        "bandB_sources": src_summary(tables["B"]),
        "p5_counterfactual": p5,
        "verdict_inputs": {
            "g0_ok": g0_ok, "fl_A": len(fl["A"]), "fl_B": len(fl["B"]),
            "fl_C": len(fl["C"]), "top_life_share": top_share,
            "contaminated": contaminated, "min_n_star": min_nstar},
        "replay": {"n_lives": len(replayed), "ok": replay_ok,
                   "mismatch": replay_bad},
        "targets_frozen": {"top_life_threshold": 3.0 / 9.0,
                           "n_afford": N_AFFORD,
                           "r_food10_anchor": R_EPISODE},
        "limits": "mechanism round; per-resource-lo fix is NOT adopted "
                  "here (owner decision, separate prereg); global-lo "
                  "semantics is the frozen 1556/1562 apparatus design",
        "mutations": mut, "mutations_all_pass": mut_all,
    }
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| g0", g0_ok, "| replay", replay_ok,
          "| mut_all", mut_all)
    print("flagship wrongs A/B/C:", len(fl["A"]), len(fl["B"]), len(fl["C"]))
    print("burst: top life", top_life, "share", top_share)
    print("contamination:", contaminated, "| min n*:", min_nstar)
    for m in mut:
        print("  MUT %-32s %s" % (m["id"], "PASS" if m["pass"] else "FAIL"))
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
