"""docs/1021 stage A: does the dead spatial density field actually BIND?

Measurement only. curiosity_exploration.py and src/ are NOT modified. No new
flag, no new band: this runs on the FIRST 20 REGISTERED seeds of each of the 7
worlds (140 lives), arm = hf (v014 + harvest_first=True).

The reader `_rho_field()` (curiosity_exploration.py:822) has 0 call sites in
2226 .py files (docs/1021 §1.2). This probe calls it from OUTSIDE, on the
agent's own belief, and asks whether wiring it in would change a decision.
Dose is not effect: a positive dose carries NO survival claim (docs/1021 §3).

Instrument: `frontier_value_hook` returns EXACTLY the default formula
`new_cells * agent.rho_value()`, so the recorder pass must be bit-identical to
the plain pass (A1). The hook fires once per candidate, in candidate order,
because frontier_gate="off" skips nobody. Candidates are rebuilt externally
from the snapshot and matched on (new_cells, steps, d) (A5).

Checks (thresholds written in docs/1021 §3 before this file existed):
  A1 zero drift      survival vector AND action digest bit-identical
  A2 field binding   s_eff on the agent's own ents; independent lower bound
                     1 - min(_rho_field())/rho_hat; field coverage of frontier
  A3 where dose      argmax(new_cells * rho_local) != argmax(new_cells)
  A4 whether dose    field-weighted gross -> front_value -> life_front ->
                     prefer_chain flips
  A5 match sanity    unmatched rate < 0.01, ambiguous matches counted

FALLBACK: primary = gf (global rho_g). ff (field floor) is reported but is
NOT a rescue path -- docs/1021 §3 forbids switching fallback to make a gate
pass. Kill-switch is applied to gf only.

Run: .venv/Scripts/python.exe scripts/rho_field_probe_1021.py
"""
import sys, json, math, time, hashlib, statistics, argparse
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from scripts.curiosity_exploration import (
    CuriosityAgent, HORIZON, GRID_N, _PLAN, TOP_K_FRONTIER,
    KERNEL_SIGMA, FIELD_SHRINK, FIELD_RATIO_CAP)
from viability_agi.environment import ViabilityEnv, ActionType
from viability_agi.perturbations import perturbed_world, SEED_BANDS

_PLAN[0] = True
CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
HF = dict(plan=True, marginal_pricing=True, frontier_pick="cells",
          harvest_first=True)
N_SEEDS = 20
TARGET = "p_resource_layout"
# docs/1021 §3 kill-switch, verbatim
TH_SEFF = 0.05
TH_A3 = 0.05
TH_A4 = 0.01
TH_A5 = 0.01


def s_eff_external(snap):
    """Mirror _rho_field()'s discriminator on the agent's OWN belief.

    Index skip is exactly the engine's `b is not p` identity skip: pts holds
    freshly built tuples, one per ents entry.
    """
    n, pts, field = snap["discovered"], snap["pts"], snap["field"]
    if not field:
        return None, "empty_field"
    e_mean = statistics.fmean(field.values())
    if e_mean <= 1e-9:
        return None, "zero_evidence"
    s = 0.0
    if n >= 2:
        if len(pts) < 2:
            return None, "n_ge2_but_pts_lt2"
        d_nn = statistics.fmean(
            min(math.hypot(p[0] - b[0], p[1] - b[1])
                for k, b in enumerate(pts) if k != i)
            for i, p in enumerate(pts))
        d_exp = 0.5 * math.sqrt(400.0 / n)
        s = FIELD_SHRINK * min(1.0, max(0.0, d_exp / max(d_nn, 1e-9) - 1.0))
    s *= min(1.0, n / 6.0)
    return s, None


def snapshot(ag, energy, pos):
    """Everything the candidate loop reads, taken at hook time.

    Between :1590 (_harvest_chain) and :1657 (hook) the engine only READS, so
    re-calling the pure _harvest_chain / _rho_field / _alpha here is exact.
    """
    chain = ag._harvest_chain(pos, energy)
    return dict(
        frontier=list(ag.frontier), obs_cells=set(ag.obs_cells),
        sensor_r=ag.sensor_r, stride_plan=ag.stride_plan,
        top_k=ag.top_k_frontier, meal=ag.meal, step_cost=ag.step_cost,
        fhm=ag.frontier_horizon_mult, passive=float(ag.cfg.passive_energy_cost),
        move=float(ag.cfg.move_energy_cost),
        sweep_cutoff=ag.sweep_cutoff, n_resources=ag.n_resources,
        discovered=ag.discovered, rho_g=ag.rho_value(), rho_hat=ag.rho_hat(),
        field=dict(ag.field), fld=ag._rho_field(),
        pts=[(m["x"], m["y"]) for m in ag.ents.values()],
        alpha_f=ag._alpha("frontier"),
        chain_value=chain[0], chain_first=chain[1],
        chain_steps=chain[2], chain_end=chain[3],
        marginal_frontier=ag.marginal_frontier, price_scale=ag.price_scale,
        frontier_pick=ag.frontier_pick, frontier_gate=ag.frontier_gate,
        harvest_first=ag.harvest_first, plan=ag.plan,
        fv_w=ag.frontier_value_w, fv_v2=ag.frontier_value_v2,
        explore_reserve=ag.explore_reserve,
    )


def rebuild(snap, pos):
    """Rebuild the candidate list exactly as :1618-1637 does."""
    r = snap["sensor_r"]
    nearest = sorted(
        snap["frontier"],
        key=lambda c: math.hypot(c[0] + 0.5 - pos[0], c[1] + 0.5 - pos[1]),
    )[:snap["top_k"]]
    out = []
    for (i, j) in nearest:
        cx, cy = i + 0.5, j + 0.5
        d = math.hypot(cx - pos[0], cy - pos[1])
        steps = math.ceil(d / snap["stride_plan"])
        nc = sum(
            1 for ii in range(max(0, int(cx - r)), min(GRID_N - 1, int(cx + r)) + 1)
            for jj in range(max(0, int(cy - r)), min(GRID_N - 1, int(cy + r)) + 1)
            if (ii, jj) not in snap["obs_cells"]
            and math.hypot(ii + 0.5 - cx, jj + 0.5 - cy) <= r)
        out.append(dict(cell=(i, j), cx=cx, cy=cy, d=d, steps=steps, new_cells=nc))
    return out


def admit(cands, snap, energy, rho_local):
    """_cands at :1670-1672, with gross from rho_local instead of rho_value."""
    res = []
    for c in cands:
        if c["steps"] * snap["step_cost"] < energy - 0.5:
            gross = c["new_cells"] * rho_local(c["cell"]) * snap["meal"]
            fprice = (c["steps"] * snap["move"] * snap["price_scale"]
                      if snap["marginal_frontier"] else c["steps"] * snap["step_cost"])
            value = gross * snap["fhm"] - fprice
            res.append((value, c["steps"], c["new_cells"],
                        energy - c["steps"] * snap["step_cost"],
                        c["cx"], c["cy"], c["cell"]))
    return res


def pick(cands, snap):
    """Loop pass :1673-1674 then the frontier_pick override :1675-1712."""
    fv, ft = 0.0, None
    for c in cands:
        if c[0] > fv:
            fv, ft = c[0], (c[4], c[5])
    if snap["frontier_pick"] != "value" and cands:
        if snap["frontier_pick"] != "cells":
            raise RuntimeError("probe only supports frontier_pick='cells'")
        best = max(cands, key=lambda c: c[2])
        fv, ft = best[0], (best[4], best[5])
    return fv, ft


def pick_where_field(cands, snap, rho_local):
    """COUNTERFACTUAL where channel: rank on new_cells * rho_local.

    r1 bug (fixed before the authoritative run): the counterfactual used to go
    through pick(), which ranks on c[2]=new_cells for frontier_pick="cells".
    That made A3 identically 0 by construction -- a tautological criterion, the
    mirror image of docs/994 (there always-PASS, here always-FAIL, which would
    have closed a live lever on an apparatus bug).
    """
    if not cands:
        return None
    best = max(cands, key=lambda c: c[2] * rho_local(c[6]))
    return (best[4], best[5])


def plan_side(fv, ft, snap, pos, energy, t):
    """harvest_first :1757 then the plan comparison :1765-1788."""
    if snap["harvest_first"] and snap["chain_first"] is not None and ft is not None:
        ft, fv = None, 0.0
    front_eff = fv * snap["alpha_f"]
    passive = max(snap["passive"], 1e-9)
    cap = max(0, HORIZON - t)
    life_chain = snap["chain_steps"] + max(0.0, snap["chain_end"]) / passive
    life_front = -1.0
    if ft is not None:
        d = math.hypot(ft[0] - pos[0], ft[1] - pos[1])
        st = math.ceil(d / snap["stride_plan"])
        e_end = energy - st * snap["step_cost"] + front_eff
        life_front = st + max(0.0, e_end) / passive
    prefer = min(life_chain, cap) >= min(life_front, cap)
    return ft, prefer


def rho_local_fn(snap, mode):
    fld, rho_g = snap["fld"], snap["rho_g"]
    if not fld:
        return lambda cell: rho_g
    fb = rho_g if mode == "gf" else min(fld.values())
    return lambda cell: fld.get(cell, fb)


def make_recorder(ag):
    rec = {"cur": None, "steps": []}
    orig_act = ag.act

    def act_wrap(obs):
        cur = dict(t=obs.step, pos=obs.position, energy=obs.energy,
                   hook=[], snap=None)
        rec["cur"] = cur
        rec["steps"].append(cur)
        return orig_act(obs)

    ag.act = act_wrap

    def hook(new_cells, steps, d, agent, energy):
        cur = rec["cur"]
        cur["hook"].append((new_cells, steps, d))
        if cur["snap"] is None:
            cur["snap"] = snapshot(agent, energy, cur["pos"])
        return new_cells * agent.rho_value()

    ag.frontier_value_hook = hook
    return rec


def episode(cond, seed, record):
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **HF)
    ag.reset()
    obs = env.reset()
    rec = make_recorder(ag) if record else None

    acts = []
    m = dict(n_steps=0, n_hook_steps=0, n_hook_calls=0, n_rebuilt=0,
             n_unmatched=0, n_ambiguous=0, n_order_break=0,
             n_cand_steps=0, n_where=0, n_where_flip_gf=0, n_where_flip_ff=0,
             n_whether=0, n_whether_flip_gf=0, n_whether_flip_ff=0,
             n_target_moved=0, n_branch_check=0, n_branch_ok=0,
             n_seff=0, n_seff_anomaly=0, n_cov=0, n_lb=0,
             n_admitted=0, n_admitted_in_fld=0, n_steps_rho_varies=0)
    seff, seff_lb, cov = [], [], []
    seff_n = []

    for t in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        acts.append((a.kind.value, a.dx, a.dy))
        m["n_steps"] += 1
        branch = (ag.last_focus or {}).get("branch", "?")

        cur = rec["cur"] if rec is not None else None
        if cur is not None and cur["hook"]:
            snap, pos, energy = cur["snap"], cur["pos"], cur["energy"]
            m["n_hook_steps"] += 1
            m["n_hook_calls"] += len(cur["hook"])
            cands = rebuild(snap, pos)
            m["n_rebuilt"] += len(cands)
            # A5: ordered correspondence AND key equality
            keys = [(c["new_cells"], c["steps"], c["d"]) for c in cands]
            if len(keys) != len(cur["hook"]):
                m["n_unmatched"] += abs(len(keys) - len(cur["hook"]))
                m["n_order_break"] += 1
            else:
                seen = {}
                for k in keys:
                    seen[k] = seen.get(k, 0) + 1
                m["n_ambiguous"] += sum(v - 1 for v in seen.values() if v > 1)
                for k, h in zip(keys, cur["hook"]):
                    if k != h:
                        m["n_unmatched"] += 1
                        m["n_order_break"] += 1

            # A2: two independent estimates of the discriminator
            s, why = s_eff_external(snap)
            if s is None:
                if why == "n_ge2_but_pts_lt2":
                    m["n_seff_anomaly"] += 1
            else:
                seff.append(s); m["n_seff"] += 1
                seff_n.append((snap["discovered"], s))
            if snap["fld"] and snap["rho_hat"] > 0:
                seff_lb.append(1.0 - min(snap["fld"].values()) / snap["rho_hat"])
                m["n_lb"] += 1
            if snap["frontier"]:
                cov.append(sum(1 for c in snap["frontier"] if c in snap["fld"])
                           / len(snap["frontier"]))
                m["n_cov"] += 1

            base = admit(cands, snap, energy, lambda cell: snap["rho_g"])
            if base:
                m["n_cand_steps"] += 1
            b_fv, b_ft = pick(base, snap)
            b_ft2, b_prefer = plan_side(b_fv, b_ft, snap, pos, energy, cur["t"])
            if b_ft2 is not None:
                m["n_where"] += 1
                if snap["plan"]:
                    m["n_whether"] += 1
            for mode in ("gf", "ff"):
                rl = rho_local_fn(snap, mode)
                cf = admit(cands, snap, energy, rl)
                # whether channel: pick="cells" keeps the target, value moves
                c_fv, c_ft = pick(cf, snap)
                c_ft2, c_prefer = plan_side(c_fv, c_ft, snap, pos, energy, cur["t"])
                if c_ft2 != b_ft2:
                    m["n_target_moved"] += 1
                if snap["plan"] and b_ft2 is not None and c_prefer != b_prefer:
                    m["n_whether_flip_" + mode] += 1
                # where channel: the counterfactual ranking key
                w_ft = pick_where_field(cf, snap, rl)
                if b_ft2 is not None and w_ft != b_ft:
                    m["n_where_flip_" + mode] += 1
                if mode == "gf":
                    m["n_admitted"] += len(cf)
                    m["n_admitted_in_fld"] += sum(1 for c in cf if c[6] in snap["fld"])
                    if len({rl(c[6]) for c in cf}) > 1:
                        m["n_steps_rho_varies"] += 1

            # descriptive soundness: does the rebuilt decision explain the
            # branch the engine actually took? (not a gate)
            if branch in ("target_chain", "target_frontier"):
                m["n_branch_check"] += 1
                if branch == "target_chain":
                    ok = snap["chain_first"] is not None and b_prefer
                else:
                    ok = b_ft2 is not None and not (
                        snap["chain_first"] is not None and b_prefer)
                m["n_branch_ok"] += int(bool(ok))

        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation

    digest = hashlib.sha256(repr(acts).encode()).hexdigest()
    out = dict(cond=cond, seed=seed, surv=int(bool(obs.alive)),
               death_step=obs.step, end_energy=obs.energy,
               discovered=ag.discovered,
               coverage_end=len(ag.obs_cells) / (GRID_N * GRID_N),
               blocks=ag.census.get("harvest_first_block", 0),
               action_digest=digest, n_actions=len(acts))
    out.update(m)
    out["seff"] = seff
    out["seff_lb"] = seff_lb
    out["cov"] = cov
    out["seff_n"] = seff_n
    return out


def run(task):
    cond, seed = task
    plain = episode(cond, seed, False)
    rec = episode(cond, seed, True)
    a1 = (plain["surv"] == rec["surv"]
          and plain["death_step"] == rec["death_step"]
          and plain["action_digest"] == rec["action_digest"]
          and plain["n_actions"] == rec["n_actions"]
          and abs(plain["end_energy"] - rec["end_energy"]) < 1e-12)
    rec["a1_pass"] = int(a1)
    rec["plain_digest"] = plain["action_digest"]
    rec["plain_surv"] = plain["surv"]
    return rec


def med(v):
    return statistics.median(v) if v else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=N_SEEDS)
    ap.add_argument("--tag", default="", help="suffix for the output file (smoke runs)")
    args = ap.parse_args()
    tasks = [(c, SEED_BANDS[c][0] + i) for c in CONDS for i in range(args.seeds)]
    t0 = time.time()
    with Pool(6) as pool:
        rows = pool.map(run, tasks, chunksize=2)
    rows.sort(key=lambda r: (r["cond"], r["seed"]))
    el = time.time() - t0

    per_cond, pooled = {}, {}
    for c in CONDS:
        rs = [r for r in rows if r["cond"] == c]
        seff = [v for r in rs for v in r["seff"]]
        lb = [v for r in rs for v in r["seff_lb"]]
        cov = [v for r in rs for v in r["cov"]]
        agg = {k: sum(r[k] for r in rs) for k in (
            "n_steps", "n_hook_steps", "n_hook_calls", "n_rebuilt", "n_unmatched",
            "n_ambiguous", "n_order_break", "n_cand_steps", "n_where",
            "n_where_flip_gf", "n_where_flip_ff", "n_whether",
            "n_whether_flip_gf", "n_whether_flip_ff", "n_target_moved",
            "n_branch_check", "n_branch_ok", "n_seff", "n_seff_anomaly",
            "n_admitted", "n_admitted_in_fld", "n_steps_rho_varies")}
        agg["n_lives"] = len(rs)
        agg["surv"] = sum(r["surv"] for r in rs)
        agg["a1_pass"] = sum(r["a1_pass"] for r in rs)
        agg["seff_median"] = med(seff)
        agg["seff_mean"] = statistics.fmean(seff) if seff else None
        agg["seff_frac_gt_005"] = (sum(1 for v in seff if v > 0.05) / len(seff)
                                   if seff else None)
        agg["seff_lb_median"] = med(lb)
        agg["cov_median"] = med(cov)
        agg["cov_mean"] = statistics.fmean(cov) if cov else None
        agg["A3_gf"] = (agg["n_where_flip_gf"] / agg["n_where"]
                        if agg["n_where"] else None)
        agg["A3_ff"] = (agg["n_where_flip_ff"] / agg["n_where"]
                        if agg["n_where"] else None)
        agg["A4_gf"] = (agg["n_whether_flip_gf"] / agg["n_whether"]
                        if agg["n_whether"] else None)
        agg["A4_ff"] = (agg["n_whether_flip_ff"] / agg["n_whether"]
                        if agg["n_whether"] else None)
        agg["A5_unmatched_rate"] = (agg["n_unmatched"] / agg["n_hook_calls"]
                                    if agg["n_hook_calls"] else None)
        agg["branch_consistency"] = (agg["n_branch_ok"] / agg["n_branch_check"]
                                     if agg["n_branch_check"] else None)
        agg["admitted_in_fld_rate"] = (agg["n_admitted_in_fld"] / agg["n_admitted"]
                                       if agg["n_admitted"] else None)
        agg["rho_varies_rate"] = (agg["n_steps_rho_varies"] / agg["n_cand_steps"]
                                  if agg["n_cand_steps"] else None)
        # descriptive only: does s_eff fall as discoveries accumulate? Tests the
        # "few discoveries are always clumped along the path" explanation of why
        # the truth-side confinement (docs/1021 §2.3) fails on belief.
        buckets = (("0-1", 0, 1), ("2-5", 2, 5), ("6-11", 6, 11),
                   ("12-17", 12, 17), ("18-24", 18, 24), ("25+", 25, 10**9))
        pairs = [p for r in rs for p in r["seff_n"]]
        agg["seff_by_n"] = {
            name: {"n_steps": sum(1 for n, _ in pairs if lo <= n <= hi),
                   "seff_median": med([s for n, s in pairs if lo <= n <= hi])}
            for name, lo, hi in buckets}
        per_cond[c] = agg
        pooled.update({k: pooled.get(k, 0) + agg[k] for k in agg
                       if isinstance(agg[k], int)})
        print(f"  {c:20s} lives={agg['n_lives']:3d} surv={agg['surv']:3d} "
              f"A1={agg['a1_pass']:3d} s_eff_med={agg['seff_median']} "
              f"lb_med={agg['seff_lb_median']} cov={agg['cov_median']} "
              f"A3gf={agg['A3_gf']} A4gf={agg['A4_gf']} "
              f"A5={agg['A5_unmatched_rate']}")

    tg = per_cond[TARGET]
    a1_all = all(r["a1_pass"] for r in rows)
    a5_rate = (pooled["n_unmatched"] / pooled["n_hook_calls"]
               if pooled["n_hook_calls"] else None)
    a5_ok = a5_rate is not None and a5_rate < TH_A5
    gates = {
        "A1_zero_drift": bool(a1_all),
        "A2_seff_median_gt_0.05": bool(tg["seff_median"] is not None
                                       and tg["seff_median"] > TH_SEFF),
        "A2_two_estimates_same_direction": bool(
            tg["seff_median"] is not None and tg["seff_lb_median"] is not None
            and (tg["seff_median"] > TH_SEFF) == (tg["seff_lb_median"] > TH_SEFF)),
        "A2_coverage_gt_0": bool(tg["cov_median"] is not None
                                 and tg["cov_median"] > 0),
        "A3_where_dose_gf_ge_0.05": bool(tg["A3_gf"] is not None
                                         and tg["A3_gf"] >= TH_A3),
        "A4_whether_dose_gf_ge_0.01": bool(tg["A4_gf"] is not None
                                           and tg["A4_gf"] >= TH_A4),
        "A5_unmatched_lt_0.01": bool(a5_ok),
    }
    apparatus_ok = gates["A1_zero_drift"] and gates["A5_unmatched_lt_0.01"]
    binding_ok = (gates["A2_seff_median_gt_0.05"]
                  and gates["A2_two_estimates_same_direction"]
                  and gates["A2_coverage_gt_0"]
                  and gates["A3_where_dose_gf_ge_0.05"]
                  and gates["A4_whether_dose_gf_ge_0.01"])
    if not apparatus_ok:
        verdict = "apparatus_not_ready"
    elif not binding_ok:
        verdict = "field_does_not_bind"
    else:
        verdict = "field_binds_proceed_to_stage_B"

    out = dict(
        doc="docs/1021 stage A", date="2026-11-12", arm="hf", arm_config=HF,
        revision="r3",
        r1_disclosure=("r1 routed the where-channel counterfactual through pick(), "
                       "which ranks on new_cells under frontier_pick='cells' => A3 "
                       "was identically 0 by construction (tautological FAIL, the "
                       "mirror of docs/994). Fixed in r2 by pick_where_field(). "
                       "r1 smoke artifact kept, never cited. A4/A1/A5 were never "
                       "affected: the whether channel keeps the target and only "
                       "moves its value."),
        r3_disclosure=("r3 adds ONLY a descriptive (discovered, s_eff) pair list and "
                       "its buckets, to test why the truth-side confinement of "
                       "docs/1021 §2.3 fails on belief. All gates and counters are "
                       "verified bit-identical to r2 before r3 is cited."),
        n_seeds_per_cond=args.seeds, lives=len(rows), seconds=el,
        engine_modified=False, src_modified=False, new_flag=False,
        bands_consumed=[], seeds_used="registered band first 20 per cond",
        constants=dict(TOP_K_FRONTIER=TOP_K_FRONTIER, KERNEL_SIGMA=KERNEL_SIGMA,
                       FIELD_SHRINK=FIELD_SHRINK, FIELD_RATIO_CAP=FIELD_RATIO_CAP,
                       HORIZON=HORIZON, GRID_N=GRID_N),
        thresholds=dict(seff=TH_SEFF, A3=TH_A3, A4=TH_A4, A5=TH_A5),
        fallback_primary="gf",
        fallback_note="ff reported descriptively; switching fallback to pass is forbidden",
        per_cond=per_cond, pooled_ints=pooled, gates=gates, verdict=verdict,
        target_world=TARGET,
        dose_is_not_effect=True,
        seed_rows=[{k: v for k, v in r.items()
                    if k not in ("seff", "seff_lb", "cov", "seff_n")} for r in rows],
        seff_by_life={f"{r['cond']}:{r['seed']}": r["seff"] for r in rows},
    )
    p = ROOT / f"results/rho1021_stageA{args.tag}.json"
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\nlives={len(rows)}  {el:.1f}s  -> {p.name}")
    print("gates:")
    for k, v in gates.items():
        print(f"  {'PASS' if v else 'FAIL'}  {k}")
    print(f"VERDICT: {verdict}")
    print(f"target {TARGET}: s_eff_med={tg['seff_median']} "
          f"lb_med={tg['seff_lb_median']} cov_med={tg['cov_median']} "
          f"A3_gf={tg['A3_gf']} A3_ff={tg['A3_ff']} "
          f"A4_gf={tg['A4_gf']} A4_ff={tg['A4_ff']} "
          f"n_where={tg['n_where']} n_whether={tg['n_whether']}")
    print(f"soundness: unmatched={pooled['n_unmatched']}/{pooled['n_hook_calls']} "
          f"ambiguous={pooled['n_ambiguous']} "
          f"target_moved={pooled['n_target_moved']} "
          f"branch_consistency={pooled['n_branch_ok']}/{pooled['n_branch_check']} "
          f"seff_anomaly={pooled['n_seff_anomaly']}")
    print(f"reach: admitted_in_fld={pooled['n_admitted_in_fld']}/{pooled['n_admitted']} "
          f"rho_varies_steps={pooled['n_steps_rho_varies']}/{pooled['n_cand_steps']}")
    print(f"target reach: in_fld={tg['admitted_in_fld_rate']} "
          f"rho_varies={tg['rho_varies_rate']}")


if __name__ == "__main__":
    main()