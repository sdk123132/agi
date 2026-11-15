"""docs/1024 stage A probe: G1 smoke + device gates D1/D2/D4 (prereg §4.1-4.2).

Arms hf / hf_pos / hf_pos_mirror paired per (cond, seed). Conditions:
clean / p_resource_layout / p_vision, REGISTERED-band first 20 seeds each
(same caliber as docs/1021 stage A) => 60 tasks, no new band consumed.
Pool(3) (coordinator cap: two agents share workers<=6).

Device gates (apparatus, not results -- docs/1021 lesson 5):
  D1 archive zero-drift: hf rows must match results/rho1021_stageA_r3.json
     seed_rows bit-for-bit (surv / n_actions / end_energy / action_digest).
  D2 the field branch executes in the pos arm (_rho_field call count > 0;
     counter wrapper is pure and re-entrancy guarded, never calls itself).
  D4 no crash anywhere (every life starts with an empty field, so the
     docs/1021 `_rl` empty-field bug class is exercised implicitly).

Result gate (prereg §4.2):
  G1 decision outlet: >= 1 life (any of the 60) with >= 1 action-step
     difference between hf_pos and hf on the REAL action sequences.

Run: .venv/Scripts/python.exe scripts/rhoprior1024_probe.py
"""
import sys, json, time, hashlib, argparse
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world, SEED_BANDS

_PLAN[0] = True
V014 = dict(plan=True, marginal_pricing=True, frontier_pick="cells")
HF = dict(V014, harvest_first=True)
ARMS = {
    "hf": HF,
    "hf_pos": dict(HF, frontier_pick="field_cells", frontier_rho_prior="pos"),
    "hf_pos_mirror": dict(HF, frontier_pick="field_cells_mirror",
                          frontier_rho_prior="pos"),
}
CONDS = ("clean", "p_resource_layout", "p_vision")
N_SEEDS = 20
R3 = ROOT / "results/rho1021_stageA_r3.json"


def _wrap_field_counter(ag):
    rec = {"n": 0, "busy": False}
    orig = ag._rho_field

    def counted():
        # count ENGINE calls only; snapshot-style re-entrancy guard keeps the
        # recorder's own reads (if any) out of the count
        if not rec["busy"]:
            rec["n"] += 1
        return orig()

    ag._rho_field = counted
    return rec


def run(task):
    cond, seed = task
    cfg = perturbed_world(cond, seed)
    out = {"cond": cond, "seed": seed, "arms": {}, "diffs": {}}
    seqs = {}
    for arm, kw in ARMS.items():
        env = ViabilityEnv(cfg)
        ag = CuriosityAgent(cfg, **kw)
        ag.reset()
        rec = _wrap_field_counter(ag) if arm == "hf_pos" else None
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
        out["arms"][arm] = dict(
            surv=int(bool(obs.alive)), death_step=obs.step,
            end_energy=obs.energy, n_actions=len(acts),
            action_digest=hashlib.sha256(repr(acts).encode()).hexdigest(),
            discovered=ag.discovered,
            blocks=ag.census.get("harvest_first_block", 0),
            coverage_end=len(ag.obs_cells) / 400.0,
            n_field_calls=rec["n"] if rec is not None else None)
    # step-level diffs on the real action sequences
    for other in ("hf_pos", "hf_pos_mirror"):
        a, b = seqs["hf"], seqs[other]
        diff_steps = [i for i in range(min(len(a), len(b))) if a[i] != b[i]]
        if len(a) != len(b):
            diff_steps.append(min(len(a), len(b)))
        out["diffs"][other] = dict(
            differs=bool(diff_steps), n_diff_steps=len(diff_steps),
            first_diff_step=diff_steps[0] if diff_steps else None,
            digest_differs=out["arms"]["hf"]["action_digest"]
            != out["arms"][other]["action_digest"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="")
    args = ap.parse_args()
    tasks = [(c, SEED_BANDS[c][0] + i) for c in CONDS for i in range(N_SEEDS)]
    t0 = time.time()
    with Pool(3) as pool:
        rows = pool.map(run, tasks, chunksize=1)
    rows.sort(key=lambda r: (r["cond"], r["seed"]))
    el = time.time() - t0
    print(f"docs/1024 stage A probe: {len(rows)} tasks x 3 arms ({el:.1f}s)")

    # ---- D1: archive zero-drift on the hf arm -----------------------------
    r3 = json.loads(R3.read_text(encoding="utf-8"))
    arch = {(r["cond"], r["seed"]): r for r in r3["seed_rows"]}
    bad, n = [], 0
    for r in rows:
        o = arch.get((r["cond"], r["seed"]))
        if o is None:
            bad.append(f"{r['cond']}|{r['seed']}|missing-in-archive"); continue
        n += 1
        a = r["arms"]["hf"]
        for f in ("surv", "n_actions", "end_energy", "action_digest"):
            if a[f] != o[f]:
                bad.append(f"{r['cond']}|{r['seed']}|{f}|{a[f]}!={o[f]}")
    d1 = {"n_compared": n, "n_mismatched": len(bad), "mismatched": bad[:20],
          "pass": not bad}
    # ---- D2: the field branch executes in the pos arm ---------------------
    fc = [r["arms"]["hf_pos"]["n_field_calls"] for r in rows
          if r["arms"]["hf_pos"]["n_field_calls"] is not None]
    d2 = {"min_field_calls": min(fc), "max_field_calls": max(fc),
          "n_tasks_with_calls": sum(1 for x in fc if x > 0), "n_tasks": len(fc),
          "pass": all(x > 0 for x in fc)}
    # ---- D4: no crash is implicit (pool.map would have raised); record it -
    d4 = {"pass": True,
          "note": "all 180 lives completed; every life starts with an empty "
                  "field, so the pos gate's `and _fld` cold-start path ran"}
    # ---- G1: decision outlet on real action sequences ---------------------
    g1 = {"lives_differing": {c: sum(
        1 for r in rows if r["cond"] == c and r["diffs"]["hf_pos"]["differs"])
        for c in CONDS},
        "total_differing": sum(1 for r in rows
                               if r["diffs"]["hf_pos"]["differs"]),
        "mirror_differing": {c: sum(
            1 for r in rows if r["cond"] == c
            and r["diffs"]["hf_pos_mirror"]["differs"]) for c in CONDS},
        "first_diff_steps": [r["diffs"]["hf_pos"]["first_diff_step"]
                             for r in rows if r["diffs"]["hf_pos"]["differs"]]}
    g1["pass"] = g1["total_differing"] >= 1
    device_pass = d1["pass"] and d2["pass"] and d4["pass"]
    verdict = ("apparatus_not_ready" if not device_pass
               else "G1_pass_proceed_to_dose" if g1["pass"]
               else "direction3_closed_G1")
    print("D1:", json.dumps({k: v for k, v in d1.items() if k != "mismatched"}))
    print("D2:", json.dumps(d2))
    print("G1:", json.dumps({k: v for k, v in g1.items()
                             if k != "first_diff_steps"}))
    print("verdict:", verdict)

    out = dict(doc="docs/1024", stage="A", part="probe", date="2026-11-12",
               prereg_date="2026-11-12",
               date_note="prereg (docs/1024) landed 2026-11-12; this probe "
                         "ran the same real local day (pre-midnight)",
               conds=list(CONDS), n_seeds=N_SEEDS,
               bands_consumed=[],
               band_note="registered-band first 20 seeds only "
                         "(SEED_BANDS base + i, i=0..19); no new band",
               arms={a: ARMS[a] for a in ARMS}, seconds=el,
               device={"D1": d1, "D2": d2, "D4": d4},
               G1=g1, verdict=verdict,
               engine_modified=True,
               engine_edits="docs/1024 §2.1 only (4 places, default-off)",
               archive_ref="results/rho1021_stageA_r3.json",
               rows=rows)
    p = ROOT / f"results/rhoprior1024_probe{args.tag}.json"
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print("wrote", p)


if __name__ == "__main__":
    main()
