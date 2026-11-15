"""docs/1021 stage B, dose recheck (C5) + binding recheck (C8) on the LIVE arms.

Why this file exists separately from rho_field_probe_1021.py:
  The stage-A recorder captured state through `frontier_value_hook`. In the
  engine that hook sits in an elif ABOVE the `else` that reads the density
  (curiosity_exploration.py:1664 vs :1667), so installing it would BYPASS
  frontier_rho_field entirely and measure a dead knob. This recorder instead
  wraps `_harvest_chain` (:1598), which is pure, is called exactly once per act,
  and sits above the candidate loop with only reads in between -- the same
  capture point, with no effect on any value.

Reuse, not rebuild: snapshot / rebuild / admit / plan_side / s_eff_external /
rho_local_fn are imported from the stage-A probe (A1-validated there).

Gates measured here (thresholds are docs/1021 §4.3, not chosen here):
  D1 non-perturbation: recorded vs plain run bit-identical per arm (A1 shape).
  D2 the field branch executes (apparatus). Whether an arm has an EFFECT is a
     RESULT, not an apparatus gate -- a genuine no-op must not be able to
     declare "apparatus_not_ready".
  D3 mirror fidelity: chain wrapper exact + rebuilt decision explains branch.
  D4 the structural proof that front_value has no decision exit under
     plan=True + harvest_first=True, checked three ways against the engine's
     own harvest_first_block census (not against the mirror's own output).
  C5 A3 recheck on the measured arm's own trajectory (state held fixed).
  C8 s_eff median / field coverage on the measured arm (A2 shape).

Run: .venv/Scripts/python.exe scripts/rho1021_dose.py --seeds 20
"""
import sys, json, time, math, hashlib, argparse, statistics
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, GRID_N, _PLAN
from scripts.rho_field_probe_1021 import (snapshot, rebuild, admit, plan_side,
                                          s_eff_external, rho_local_fn)
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world, SEED_BANDS

_PLAN[0] = True
V014 = dict(plan=True, marginal_pricing=True, frontier_pick="cells")
HF = dict(V014, harvest_first=True)
# docs/1021 §4.2, verbatim. whether arms change the density read; where arms
# change the ranking key. Never spliced (channel separation rule, §4.3).
ARMS = {
    "hf": HF,
    "hf_val_gf": dict(HF, frontier_rho_field=True, rho_field_fallback="gf"),
    "hf_val_ff": dict(HF, frontier_rho_field=True, rho_field_fallback="ff"),
    "hf_cells_gf": dict(HF, frontier_pick="field_cells", rho_field_fallback="gf"),
    "hf_cells_ff": dict(HF, frontier_pick="field_cells", rho_field_fallback="ff"),
    "hf_mirror": dict(HF, frontier_pick="field_cells_mirror", rho_field_fallback="gf"),
}
CONDS = ("p_resource_layout", "p_vision")
N_SEEDS = 20


def arm_rho_local(snap, arm):
    """Exactly the density the ENGINE reads for this arm at :1667."""
    if ARMS[arm].get("frontier_rho_field"):
        mode = ARMS[arm]["rho_field_fallback"]
        return rho_local_fn(snap, mode)
    return lambda cell: snap["rho_g"]


def arm_pick(cands, snap, arm):
    """Exactly the ranking key the ENGINE uses for this arm at :1690-1697."""
    if not cands:
        return 0.0, None
    key = ARMS[arm]["frontier_pick"]
    if key == "cells":
        best = max(cands, key=lambda c: c[2])
    elif key == "field_cells":
        rl = arm_rho_local(snap, arm)
        best = max(cands, key=lambda c: c[2] * rl(c[6]))
    elif key == "field_cells_mirror":
        rl = arm_rho_local(snap, arm)
        rg = snap["rho_g"]
        best = max(cands, key=lambda c: c[2] * max(0.0, 2.0 * rg - rl(c[6])))
    else:
        raise RuntimeError("unsupported key " + key)
    return best[0], (best[4], best[5])


def where_cf(cands, snap, mode):
    """Counterfactual where-target: cells key vs field key, state held fixed."""
    if not cands:
        return None, None
    base = max(cands, key=lambda c: c[2])
    rl = rho_local_fn(snap, mode)
    fld = max(cands, key=lambda c: c[2] * rl(c[6]))
    return (base[4], base[5]), (fld[4], fld[5])


def make_recorder(ag):
    """Capture at _harvest_chain (:1598). Pure wrapper, no value is touched.

    snapshot() itself re-calls _harvest_chain and _rho_field (both pure), so a
    re-entrancy guard is required: without it the wrapper recurses, and the
    field-call counter would count the recorder instead of the engine.
    """
    rec = {"cur": None, "n_field_calls": 0, "busy": False}
    orig_chain = ag._harvest_chain
    orig_field = ag._rho_field

    def chain_wrap(pos, energy, max_hops=8):
        out = orig_chain(pos, energy, max_hops)
        cur = rec["cur"]
        if cur is not None and cur["snap"] is None and not rec["busy"]:
            rec["busy"] = True
            try:
                cur["snap"] = snapshot(ag, energy, pos)
                cur["chain_out"] = out
            finally:
                rec["busy"] = False
        return out

    def field_wrap():
        if not rec["busy"]:
            rec["n_field_calls"] += 1
        return orig_field()

    ag._harvest_chain = chain_wrap
    ag._rho_field = field_wrap
    return rec


def episode(cond, seed, arm, record):
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **ARMS[arm])
    ag.reset()
    obs = env.reset()
    rec = make_recorder(ag) if record else None

    acts = []
    m = dict(n_steps=0, n_snap=0, n_cand_steps=0, n_where=0, n_whether=0,
             n_where_flip_gf=0, n_where_flip_ff=0,
             n_whether_flip_gf=0, n_whether_flip_ff=0,
             n_branch_check=0, n_branch_ok=0, n_chain_mismatch=0,
             n_seff=0, n_seff_anomaly=0, n_cov=0, n_lb=0,
             n_prefer_true=0, n_chain_first=0, n_front_target=0,
             n_both_pre=0, n_both_post=0, n_chain_and_not_prefer=0,
             n_sweep_blocked=0,
             n_admitted=0, n_admitted_in_fld=0, n_steps_rho_varies=0)
    seff, seff_lb, cov, seff_n = [], [], [], []

    for t in range(HORIZON):
        if not obs.alive:
            break
        cur = dict(t=obs.step, pos=obs.position, energy=obs.energy,
                   snap=None, chain_out=None)
        if rec is not None:
            rec["cur"] = cur
        a = ag.act(obs)
        acts.append((a.kind.value, a.dx, a.dy))
        m["n_steps"] += 1
        branch = (ag.last_focus or {}).get("branch", "?")

        if rec is not None and cur["snap"] is not None:
            snap, pos, energy = cur["snap"], cur["pos"], cur["energy"]
            m["n_snap"] += 1
            # the wrapper must return the chain the engine actually used
            if cur["chain_out"] != (snap["chain_value"], snap["chain_first"],
                                    snap["chain_steps"], snap["chain_end"]):
                m["n_chain_mismatch"] += 1
            cands = rebuild(snap, pos)
            # The engine skips the whole candidate loop when the v0.11 sweep
            # cutoff trips (:1617). rebuild() does not know that, so apply it
            # here or the mirror invents targets the engine never had.
            sweep_ok = (snap["sweep_cutoff"] >= 1.0 or snap["n_resources"] <= 0
                        or (snap["discovered"] / snap["n_resources"])
                        < snap["sweep_cutoff"])
            if not sweep_ok:
                m["n_sweep_blocked"] += 1
                cands = []
            rl = arm_rho_local(snap, arm)
            c = admit(cands, snap, energy, rl)
            if c:
                m["n_cand_steps"] += 1
            fv, ft = arm_pick(c, snap, arm)
            ft2, prefer = plan_side(fv, ft, snap, pos, energy, cur["t"])
            if ft2 is not None:
                m["n_where"] += 1
                if snap["plan"]:
                    m["n_whether"] += 1

            # C5: A3 recomputed on THIS arm's own trajectory, state held fixed.
            # The whether counterfactual is ALWAYS field(mode) vs GLOBAL, never
            # vs the arm's own density -- comparing an arm to itself is the r1
            # tautology again (it made A4_gf identically 0 for hf_val_gf).
            glob = admit(cands, snap, energy, lambda cell: snap["rho_g"])
            g_fv, g_ft = arm_pick(glob, snap, arm)
            _, g_prefer = plan_side(g_fv, g_ft, snap, pos, energy, cur["t"])
            for mode in ("gf", "ff"):
                b_ft, w_ft = where_cf(c, snap, mode)
                if ft2 is not None and b_ft is not None and w_ft != b_ft:
                    m["n_where_flip_" + mode] += 1
                cf = admit(cands, snap, energy, rho_local_fn(snap, mode))
                c_fv, c_ft = arm_pick(cf, snap, arm)
                _, c_prefer = plan_side(c_fv, c_ft, snap, pos, energy, cur["t"])
                if snap["plan"] and ft2 is not None and c_prefer != g_prefer:
                    m["n_whether_flip_" + mode] += 1
                if mode == "gf":
                    m["n_prefer_true"] += int(bool(prefer))
                    m["n_chain_first"] += int(snap["chain_first"] is not None)
                    m["n_front_target"] += int(ft2 is not None)
                    # PRE-block: the non-tautological count. ft is the target
                    # before plan_side applies harvest_first, so this asks the
                    # engine's own question and is cross-checked against
                    # census["harvest_first_block"] below.
                    m["n_both_pre"] += int(snap["chain_first"] is not None
                                           and ft is not None)
                    m["n_both_post"] += int(snap["chain_first"] is not None
                                            and ft2 is not None)
                    m["n_chain_and_not_prefer"] += int(
                        snap["chain_first"] is not None and not prefer)

            m["n_admitted"] += len(c)
            m["n_admitted_in_fld"] += sum(1 for x in c if x[6] in snap["fld"])
            if len({rl(x[6]) for x in c}) > 1:
                m["n_steps_rho_varies"] += 1

            # C8 / A2 shape, on the measured arm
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
                cov.append(sum(1 for x in snap["frontier"] if x in snap["fld"])
                           / len(snap["frontier"]))
                m["n_cov"] += 1

            # D3: does the rebuilt decision explain the engine's branch?
            if branch in ("target_chain", "target_frontier"):
                m["n_branch_check"] += 1
                if branch == "target_chain":
                    ok = snap["chain_first"] is not None and prefer
                else:
                    ok = ft2 is not None and not (
                        snap["chain_first"] is not None and prefer)
                m["n_branch_ok"] += int(bool(ok))

        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation

    out = dict(cond=cond, seed=seed, arm=arm, surv=int(bool(obs.alive)),
               death_step=obs.step, end_energy=obs.energy,
               discovered=ag.discovered,
               coverage_end=len(ag.obs_cells) / (GRID_N * GRID_N),
               blocks=ag.census.get("harvest_first_block", 0),
               action_digest=hashlib.sha256(repr(acts).encode()).hexdigest(),
               n_actions=len(acts),
               n_field_calls=(rec["n_field_calls"] if rec else 0))
    out.update(m)
    out["seff"] = seff
    out["seff_lb"] = seff_lb
    out["cov"] = cov
    out["seff_n"] = seff_n
    return out


def run(task):
    cond, seed, arm = task
    plain = episode(cond, seed, arm, False)
    rec = episode(cond, seed, arm, True)
    rec["d1_pass"] = int(
        plain["surv"] == rec["surv"]
        and plain["death_step"] == rec["death_step"]
        and plain["action_digest"] == rec["action_digest"]
        and plain["n_actions"] == rec["n_actions"]
        and abs(plain["end_energy"] - rec["end_energy"]) < 1e-12)
    rec["plain_digest"] = plain["action_digest"]
    rec["plain_surv"] = plain["surv"]
    return rec


def med(v):
    return statistics.median(v) if v else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=N_SEEDS)
    ap.add_argument("--tag", default="")
    args = ap.parse_args()
    tasks = [(c, SEED_BANDS[c][0] + i, a)
             for c in CONDS for a in ARMS for i in range(args.seeds)]
    t0 = time.time()
    with Pool(6) as pool:
        rows = pool.map(run, tasks, chunksize=2)
    rows.sort(key=lambda r: (r["cond"], r["seed"], r["arm"]))
    el = time.time() - t0

    per, pooled = {}, {}
    ints = ("n_steps", "n_snap", "n_cand_steps", "n_where", "n_whether",
            "n_where_flip_gf", "n_where_flip_ff", "n_whether_flip_gf",
            "n_whether_flip_ff", "n_branch_check", "n_branch_ok",
            "n_chain_mismatch", "n_seff", "n_seff_anomaly", "n_admitted",
            "n_admitted_in_fld", "n_steps_rho_varies", "n_field_calls",
            "n_prefer_true", "n_chain_first", "n_front_target",
            "n_both_pre", "n_both_post", "n_chain_and_not_prefer",
            "n_sweep_blocked", "blocks", "d1_pass")
    for c in CONDS:
        per[c] = {}
        for a in ARMS:
            rs = [r for r in rows if r["cond"] == c and r["arm"] == a]
            d = {k: sum(r[k] for r in rs) for k in ints}
            d["n_lives"] = len(rs)
            d["surv"] = sum(r["surv"] for r in rs)
            d["rate"] = d["surv"] / len(rs)
            d["seff_med"] = med([v for r in rs for v in r["seff"]])
            d["lb_med"] = med([v for r in rs for v in r["seff_lb"]])
            d["cov_med"] = med([v for r in rs for v in r["cov"]])
            d["A3_gf"] = d["n_where_flip_gf"] / d["n_where"] if d["n_where"] else None
            d["A3_ff"] = d["n_where_flip_ff"] / d["n_where"] if d["n_where"] else None
            d["A4_gf"] = (d["n_whether_flip_gf"] / d["n_whether"]
                          if d["n_whether"] else None)
            d["A4_ff"] = (d["n_whether_flip_ff"] / d["n_whether"]
                          if d["n_whether"] else None)
            d["branch_consistency"] = (d["n_branch_ok"] / d["n_branch_check"]
                                       if d["n_branch_check"] else None)
            d["rho_varies"] = (d["n_steps_rho_varies"] / d["n_cand_steps"]
                               if d["n_cand_steps"] else None)
            d["in_fld"] = (d["n_admitted_in_fld"] / d["n_admitted"]
                           if d["n_admitted"] else None)
            # D2: does this arm actually differ from hf on the same seeds?
            base = {(r["cond"], r["seed"]): r for r in rows
                    if r["cond"] == c and r["arm"] == "hf"}
            d["n_lives_differing_from_hf"] = sum(
                1 for r in rs if r["action_digest"] != base[(r["cond"], r["seed"])]["action_digest"])
            per[c][a] = d
            print(f"  {c:18s} {a:14s} surv {d['surv']:2d}/{d['n_lives']:2d} "
                  f"field_calls {d['n_field_calls']:6d} "
                  f"diff_hf {d['n_lives_differing_from_hf']:2d} "
                  f"A3gf {d['A3_gf'] if d['A3_gf'] is None else round(d['A3_gf'],4)} "
                  f"seff {d['seff_med'] if d['seff_med'] is None else round(d['seff_med'],4)} "
                  f"d1 {d['d1_pass']}/{d['n_lives']}")
    for k in ints:
        pooled[k] = sum(r[k] for r in rows)
    pooled["n_lives"] = len(rows)

    # Apparatus gates. Whether an arm has an EFFECT is a result, not an
    # apparatus gate -- conflating the two would let a genuine no-op declare
    # "apparatus_not_ready" (the r1 lesson in reverse).
    gates = {
        "D1_non_perturbation": pooled["d1_pass"] == len(rows),
        "D2_field_branch_executes": all(
            per[c][a]["n_field_calls"] > 0 for c in CONDS for a in ARMS
            if a != "hf"),
        "D3_chain_wrapper_exact": pooled["n_chain_mismatch"] == 0,
        "D3_branch_consistency": (pooled["n_branch_ok"] / pooled["n_branch_check"]
                                  if pooled["n_branch_check"] else None),
        "C8_seff_anomaly_zero": pooled["n_seff_anomaly"] == 0,
        # Empirical half of the structural proof below. Three independent
        # readings, none of which is true by construction of the mirror:
        #   n_both_pre == engine census harvest_first_block (mirror vs engine)
        #   n_both_post == 0 (harvest_first really nulls the target)
        #   n_chain_and_not_prefer == 0 (with front_value=0, life_front=-1, so
        #     prefer_chain is unconditionally True whenever a chain exists)
        "D4_block_census_matches_mirror": pooled["n_both_pre"] == pooled["blocks"],
        "D4_no_step_carries_both_after_block": pooled["n_both_post"] == 0,
        "D4_prefer_chain_constant_when_chain_exists":
            pooled["n_chain_and_not_prefer"] == 0,
    }
    val_arms = ("hf_val_gf", "hf_val_ff")
    identity = {a: all(per[c][a]["n_lives_differing_from_hf"] == 0 for c in CONDS)
                for a in val_arms}
    results = {
        "whether_arms_bit_identical_to_hf": identity,
        "whether_channel_structurally_dead_under_harvest_first":
            all(identity.values())
            and gates["D4_block_census_matches_mirror"]
            and gates["D4_no_step_carries_both_after_block"]
            and gates["D4_prefer_chain_constant_when_chain_exists"],
        "where_arms_differing_lives": {
            a: {c: per[c][a]["n_lives_differing_from_hf"] for c in CONDS}
            for a in ARMS if a not in val_arms and a != "hf"},
    }
    apparatus_ok = all(v is True for k, v in gates.items()
                       if k != "D3_branch_consistency")
    verdict = ("dose_alive_proceed_to_stage_B" if apparatus_ok
               else "apparatus_not_ready")
    print(f"\ndocs/1021 dose  lives={len(rows)}  {el:.2f}s  verdict={verdict}")
    for k, v in gates.items():
        print(f"  {k}: {v}")
    for k, v in results.items():
        print(f"  {k}: {v}")

    out = dict(doc="docs/1021", stage="B_dose_C5_C8", date="2026-11-12",
               revision="v1", seeds_per_cell=args.seeds, conds=list(CONDS),
               arms={a: ARMS[a] for a in ARMS}, elapsed_s=el,
               capture_point="_harvest_chain (:1598), NOT frontier_value_hook",
               hook_bypass_disclosure=(
                   "frontier_value_hook sits in an elif above the density read; "
                   "installing it on a frontier_rho_field arm would bypass the "
                   "flag and measure a dead knob. The stage-A recorder therefore "
                   "cannot be reused on the field arms."),
               gates=gates, results=results, verdict=verdict,
               structural_proof=(
                   "front_value consumers: :1790 front_eff -> :1810 e_end -> "
                   ":1811 life_front -> :1812 prefer_chain -> :1892 take_chain "
                   "-> :1894 (needs chain_first not None). harvest_first :1781 "
                   "sets front_target=None and front_value=0 whenever "
                   "chain_first is not None, so at :1894 either chain_first is "
                   "None (branch cannot fire) or life_front=-1 and "
                   "prefer_chain is unconditionally True. Other consumers: "
                   "plan_hook (None), the chain_eff>=front_eff fallback "
                   "(unreachable when plan=True), and _open_segment logging -> "
                   "cal['frontier'] -> _alpha('frontier') -> front_eff, the "
                   "same dead path. Therefore frontier_rho_field cannot change "
                   "any action under plan=True + harvest_first=True. "
                   "Falsifiable: any hf_val_* life differing from hf refutes it."),
               per_cond=per, pooled_ints=pooled,
               bands_consumed=[], engine_modified=True,
               engine_edits="docs/1021 §4.1 only: frontier_rho_field, "
                            "rho_field_fallback, field_cells, field_cells_mirror",
               seed_rows=[{k: r[k] for k in
                           ("cond", "seed", "arm", "surv", "death_step", "end_energy",
                            "discovered", "coverage_end", "action_digest", "n_actions",
                            "n_field_calls", "d1_pass", "plain_digest", "n_where",
                            "n_where_flip_gf", "n_where_flip_ff", "n_whether",
                            "n_whether_flip_gf", "n_whether_flip_ff", "n_branch_check",
                            "n_branch_ok", "n_chain_mismatch", "n_seff_anomaly",
                            "n_prefer_true", "n_chain_first", "n_front_target",
                            "n_both_pre", "n_both_post", "n_chain_and_not_prefer",
                            "n_sweep_blocked", "blocks")}
                          for r in rows],
               seff_by_life=[{"cond": r["cond"], "seed": r["seed"], "arm": r["arm"],
                              "seff": r["seff"], "seff_n": r["seff_n"],
                              "cov": r["cov"]} for r in rows])
    p = ROOT / f"results/rho1021_dose{args.tag}.json"
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print("wrote", p)


if __name__ == "__main__":
    main()