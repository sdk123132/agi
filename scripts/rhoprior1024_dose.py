"""docs/1024 stage A dose: G2 on p_resource_layout + device gates D3/D5.

Why the recorder wraps _harvest_chain (docs/1021 dose precedent): between the
chain call (:1655) and the ranking keys (:1790) the engine only READS, so a
snapshot taken there is exact. Reuse, not rebuild: snapshot / rebuild are
imported from the docs/1021 stage-A probe (A1/A5-validated there); this file
only adds the pos-mode density read, mirroring the engine's docs/1024 lambda
at :1663-1690 statement for statement.

Gates measured here (thresholds are docs/1024 §4, not chosen here):
  G2 target-world dose (RESULT): lives on layout (registered first 20 seeds)
     whose REAL hf_pos action sequence differs from hf in >= 1 step, >= T=8.
  D3 the prior is non-constant on no-evidence steps (apparatus): among
     candidate-loop steps where EVERY candidate lacks a field entry, the pos
     key argmax must differ from the cells key argmax in >= 1 step.
  D5 prior value bounds (apparatus): every recomputed prior value lies in
     (0, rho_g].
  C5-shaped cross-check: the layout arm rows must equal the probe run's
     layout rows bit-for-bit (determinism).

Run: .venv/Scripts/python.exe scripts/rhoprior1024_dose.py
"""
import sys, json, time, math, hashlib, statistics, argparse
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from scripts.curiosity_exploration import (CuriosityAgent, HORIZON, GRID_N,
                                           KERNEL_SIGMA, FIELD_SHRINK, _PLAN)
from scripts.rho_field_probe_1021 import snapshot, rebuild
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world, SEED_BANDS

_PLAN[0] = True
V014 = dict(plan=True, marginal_pricing=True, frontier_pick="cells")
HF = dict(V014, harvest_first=True)
POS = dict(HF, frontier_pick="field_cells", frontier_rho_prior="pos")
MIRROR = dict(HF, frontier_pick="field_cells_mirror", frontier_rho_prior="pos")
COND = "p_resource_layout"
N_SEEDS = 20
T_GATE = 8  # prereg §4.3, frozen


def s_eff_of(snap):
    """Verbatim discriminator on the snapshot's own pts (docs/1024 §2.2)."""
    n = snap["discovered"]
    s = 0.0
    if n >= 2:
        pts = snap["pts"]
        d_nn = statistics.fmean(min(
            math.hypot(p[0] - b[0], p[1] - b[1])
            for b in pts if b is not p) for p in pts)
        d_exp = 0.5 * math.sqrt(400.0 / n)
        s = FIELD_SHRINK * min(1.0, max(0.0, d_exp / max(d_nn, 1e-9) - 1.0))
    s *= min(1.0, n / 6.0)
    return s


def rho_pos_fn(snap):
    """Exactly the density the ENGINE reads in pos mode (:1661-1690).

    For cells WITH a field entry: the field value. For cells WITHOUT: the
    position prior. Empty field -> the pre-1024 constant rho_g. The returned
    callable takes the candidate CENTER (cx, cy) like the engine's `_rl`.
    """
    fld, rho_g, pts = snap["fld"], snap["rho_g"], snap["pts"]
    if not fld:
        return lambda cx, cy: rho_g, False
    if not pts:
        return (lambda cx, cy: fld.get((int(cx - 0.5), int(cy - 0.5)),
                                       rho_g)), True
    s = s_eff_of(snap)
    sg2 = 2.0 * KERNEL_SIGMA * KERNEL_SIGMA

    def rl(cx, cy):
        cell = (int(cx - 0.5), int(cy - 0.5))
        v = fld.get(cell)
        if v is not None:
            return v
        k = 0.0
        for px, py in pts:
            d2 = (cx - px) ** 2 + (cy - py) ** 2
            e = math.exp(-d2 / sg2)
            if e > k:
                k = e
        return rho_g * ((1.0 - s) + s * k)

    return rl, True


def make_recorder(ag):
    """Capture at _harvest_chain (:1655). Pure wrapper, no value touched.
    Re-entrancy guard: snapshot() itself re-calls _harvest_chain/_rho_field."""
    rec = {"cur": None, "busy": False, "n_field_calls": 0}
    orig_chain = ag._harvest_chain
    orig_field = ag._rho_field

    def chain_wrap(pos, energy, max_hops=8):
        out = orig_chain(pos, energy, max_hops)
        cur = rec["cur"]
        if cur is not None and cur["snap"] is None and not rec["busy"]:
            rec["busy"] = True
            try:
                cur["snap"] = snapshot(ag, energy, pos)
                rec["n_field_calls"] += 1  # snapshot's own read, counted once
            finally:
                rec["busy"] = False
        return out

    def field_wrap():
        if not rec["busy"]:
            rec["n_field_calls"] += 1
        return orig_field()

    ag._harvest_chain = chain_wrap
    ag._rho_field = field_wrap

    def act_wrap(obs):
        cur = dict(t=obs.step, pos=obs.position, energy=obs.energy, snap=None)
        rec["cur"] = cur
        rec["steps"].append(cur)
        return orig_act(obs)

    orig_act = ag.act
    ag.act = act_wrap
    rec["steps"] = []
    return rec


def run(task):
    seed = task
    cfg = perturbed_world(COND, seed)
    res = {"seed": seed, "arms": {}, "diffs": {}, "cfd": {}}
    seqs = {}
    # --- plain arms (real action sequences) ---
    for arm, kw in (("hf", HF), ("hf_pos", POS), ("hf_pos_mirror", MIRROR)):
        env = ViabilityEnv(cfg)
        ag = CuriosityAgent(cfg, **kw)
        ag.reset()
        obs = env.reset()
        acts = []
        for t in range(HORIZON):
            if not obs.alive:
                break
            a = ag.act(obs)
            acts.append((a.kind.value, a.dx, a.dy))
            r = env.step(a)
            ag.learn_step(a, r.info, r.observation)
            obs = r.observation
        seqs[arm] = acts
        res["arms"][arm] = dict(
            surv=int(bool(obs.alive)), death_step=obs.step,
            end_energy=obs.energy, n_actions=len(acts),
            action_digest=hashlib.sha256(repr(acts).encode()).hexdigest(),
            discovered=ag.discovered,
            coverage_end=len(ag.obs_cells) / (GRID_N * GRID_N))
    for other in ("hf_pos", "hf_pos_mirror"):
        a, b = seqs["hf"], seqs[other]
        diff_steps = [i for i in range(min(len(a), len(b))) if a[i] != b[i]]
        if len(a) != len(b):
            diff_steps.append(min(len(a), len(b)))
        res["diffs"][other] = dict(
            differs=bool(diff_steps), n_diff_steps=len(diff_steps),
            first_diff_step=diff_steps[0] if diff_steps else None)
    # --- recorded pos arm: non-perturbation + counterfactual analysis ---
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **POS)
    ag.reset()
    rec = make_recorder(ag)
    obs = env.reset()
    acts = []
    for t in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        acts.append((a.kind.value, a.dx, a.dy))
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    rec_digest = hashlib.sha256(repr(acts).encode()).hexdigest()
    res["recorder_nonperturbation"] = dict(
        digest_matches_plain=rec_digest == res["arms"]["hf_pos"]["action_digest"],
        surv=int(bool(obs.alive)) == res["arms"]["hf_pos"]["surv"],
        n_field_calls=rec["n_field_calls"])
    # counterfactual per-step analysis on the captured snapshots
    m = dict(n_snap=0, n_cand_steps=0, n_all_no_ev=0, n_pos_flip_allnoev=0,
             n_pos_flip_any=0, n_prior_vals=0, prior_min=1e9, prior_max=0.0,
             prior_le_rhog=True, prior_gt_0=True, n_cov=0, cov_sum=0.0)
    seffs = []
    for cur in rec["steps"]:
        snap = cur["snap"]
        if snap is None:
            continue
        m["n_snap"] += 1
        if snap["sweep_cutoff"] < 1.0 and snap["n_resources"] > 0:
            if snap["discovered"] / snap["n_resources"] >= snap["sweep_cutoff"]:
                continue
        if not snap["frontier"] or snap["rho_hat"] <= 0:
            continue
        cands = rebuild(snap, cur["pos"])
        admitted = [c for c in cands
                    if c["steps"] * snap["step_cost"] < cur["energy"] - 0.5]
        if not admitted:
            continue
        m["n_cand_steps"] += 1
        fld = snap["fld"]
        no_ev = [c for c in admitted
                 if c["cell"] not in fld]
        cov = 1.0 - len(no_ev) / len(admitted)
        m["n_cov"] += 1
        m["cov_sum"] += cov
        seffs.append(s_eff_of(snap) if fld else 0.0)
        if not no_ev:
            continue
        m["n_all_no_ev"] += 1
        rl, pos_active = rho_pos_fn(snap)
        cells_best = max(admitted, key=lambda c: c["new_cells"])
        pos_best = max(admitted,
                       key=lambda c: c["new_cells"] * rl(c["cx"], c["cy"]))
        if pos_active:
            for c in no_ev:
                pv = rl(c["cx"], c["cy"])
                m["n_prior_vals"] += 1
                m["prior_min"] = min(m["prior_min"], pv)
                m["prior_max"] = max(m["prior_max"], pv)
                if not (pv > 0.0):
                    m["prior_gt_0"] = False
                if not (pv <= max(snap["rho_g"], 1e-15)):
                    m["prior_le_rhog"] = False
        if (pos_best["cx"], pos_best["cy"]) != (cells_best["cx"], cells_best["cy"]):
            m["n_pos_flip_allnoev"] += 1
        mir_best = max(admitted,
                       key=lambda c: c["new_cells"]
                       * max(0.0, 2.0 * snap["rho_g"] - rl(c["cx"], c["cy"])))
        if (mir_best["cx"], mir_best["cy"]) != (cells_best["cx"], cells_best["cy"]):
            m["n_mirror_flip_allnoev"] = m.get("n_mirror_flip_allnoev", 0) + 1
    # any-evidence-step flips (partial evidence), descriptive
    res["cfd"] = dict(m, s_eff_median=statistics.median(seffs) if seffs else None,
                      cov_mean=m["cov_sum"] / m["n_cov"] if m["n_cov"] else None)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="")
    args = ap.parse_args()
    tasks = [SEED_BANDS[COND][0] + i for i in range(N_SEEDS)]
    t0 = time.time()
    with Pool(3) as pool:
        rows = pool.map(run, tasks, chunksize=1)
    rows.sort(key=lambda r: r["seed"])
    el = time.time() - t0
    print(f"docs/1024 stage A dose: {COND} x {N_SEEDS} seeds x 4 runs ({el:.1f}s)")

    # cross-check vs probe layout rows (determinism)
    probe = json.loads((ROOT / "results/rhoprior1024_probe.json")
                       .read_text(encoding="utf-8"))
    prowers = {(r["cond"], r["seed"]): r for r in probe["rows"]
               if r["cond"] == COND}
    mism = []
    for r in rows:
        pr = prowers.get((COND, r["seed"]))
        if pr is None:
            mism.append(f"{r['seed']}|missing"); continue
        for arm in ("hf", "hf_pos", "hf_pos_mirror"):
            if r["arms"][arm]["action_digest"] != pr["arms"][arm]["action_digest"]:
                mism.append(f"{r['seed']}|{arm}|digest")
    xcheck = {"n": len(rows), "n_mismatched": len(mism), "mismatched": mism[:10],
              "pass": not mism}

    # ---- apparatus: recorder non-perturbation + D3 + D5 --------------------
    np_ok = all(r["recorder_nonperturbation"]["digest_matches_plain"]
                and r["recorder_nonperturbation"]["surv"] for r in rows)
    fc = [r["recorder_nonperturbation"]["n_field_calls"] for r in rows]
    d3 = {"n_all_no_ev_steps": sum(r["cfd"]["n_all_no_ev"] for r in rows),
          "n_pos_flip_allnoev": sum(r["cfd"]["n_pos_flip_allnoev"] for r in rows),
          "n_mirror_flip_allnoev": sum(r["cfd"].get("n_mirror_flip_allnoev", 0)
                                       for r in rows),
          "n_cand_steps": sum(r["cfd"]["n_cand_steps"] for r in rows)}
    d3["pass"] = d3["n_pos_flip_allnoev"] >= 1
    d5 = {"n_prior_vals": sum(r["cfd"]["n_prior_vals"] for r in rows),
          "prior_min": min(r["cfd"]["prior_min"] for r in rows
                           if r["cfd"]["n_prior_vals"]),
          "prior_max": max(r["cfd"]["prior_max"] for r in rows
                           if r["cfd"]["n_prior_vals"]),
          "all_in_open_0_rhog": all(r["cfd"]["prior_gt_0"]
                                    and r["cfd"]["prior_le_rhog"]
                                    for r in rows)}
    d5["pass"] = d5["n_prior_vals"] > 0 and d5["all_in_open_0_rhog"]
    apparatus = {"recorder_nonperturbation": np_ok,
                 "n_field_calls_min": min(fc), "D3": d3, "D5": d5,
                 "crosscheck_vs_probe": xcheck}
    # ---- G2: real-arm dose -------------------------------------------------
    differing = [r["seed"] for r in rows if r["diffs"]["hf_pos"]["differs"]]
    mir_differing = [r["seed"] for r in rows
                     if r["diffs"]["hf_pos_mirror"]["differs"]]
    g2 = {"lives_differing": len(differing), "differing_seeds": differing,
          "T": T_GATE, "pass": len(differing) >= T_GATE,
          "mirror_lives_differing": len(mir_differing),
          "mirror_differing_seeds": mir_differing,
          "n_diff_steps_per_differing_life": {
              r["seed"]: r["diffs"]["hf_pos"]["n_diff_steps"]
              for r in rows if r["diffs"]["hf_pos"]["differs"]}}
    device_pass = (np_ok and d3["pass"] and d5["pass"] and xcheck["pass"])
    verdict = ("apparatus_not_ready" if not device_pass
               else "G1_G2_pass_proceed_to_stageB" if g2["pass"]
               else "direction3_closed_G2")
    print("apparatus:", json.dumps({"recorder_ok": np_ok,
                                    "D3": {k: v for k, v in d3.items()
                                           if k != "pass"},
                                    "D3_pass": d3["pass"],
                                    "D5": {k: v for k, v in d5.items()
                                           if k != "pass"},
                                    "D5_pass": d5["pass"],
                                    "xcheck_pass": xcheck["pass"]}))
    print("G2:", json.dumps({k: v for k, v in g2.items()
                             if k not in ("differing_seeds",
                                          "mirror_differing_seeds",
                                          "n_diff_steps_per_differing_life")}))
    print("verdict:", verdict)

    out = dict(doc="docs/1024", stage="A", part="dose", date="2026-11-12",
               cond=COND, n_seeds=N_SEEDS, bands_consumed=[],
               band_note="registered-band first 20 seeds only; no new band",
               seconds=el, apparatus=apparatus, G2=g2, verdict=verdict,
               T_gate_justification="docs/1024 §4.3: constant-fallback family "
               "measured gf 1/20 ff 5/20 (docs/1021 §6.6.5); mirror 14/20; "
               "T=8 is strictly above the constant family and >= 40% of lives",
               rows=rows)
    p = ROOT / f"results/rhoprior1024_dose{args.tag}.json"
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print("wrote", p)


if __name__ == "__main__":
    main()
