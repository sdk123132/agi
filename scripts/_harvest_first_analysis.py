"""docs/1018 §7 analysis: gates, per-world flips, p_body ledger, bite structure.

Three parts, all measurement only (no candidate, no criterion change):
  P1 determinism: re-run every registered-band life and compare to the stored
     per_life rows bit-for-bit (hard rule 5). Artifacts are append-only, so this
     recomputes in memory instead of overwriting results/.
  P2 per-world paired deltas and flips on both bands, plus the survivor-
     conditioned energy ledger with the CORRECTED burn (docs/1015 §6.5):
     burn = passive*T + move*M  (environment.py:169 charges passive every step,
     :179 subtracts move_energy_cost ADDITIONALLY).
  P3 bite structure on p_body: tank headroom at bite, full-bite share, nibble
     moves. Descriptive -- docs/1018 C4 already settled the attribution.

Run: .venv/Scripts/python.exe scripts/_harvest_first_analysis.py
"""
import sys, json, math, time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from scripts.harvest_first_7world import (ARMS, CONDS, CAND, BASE, MIRROR, run,
                                          agg, flips, SEED_BANDS)
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, GRID_N, _PLAN
from viability_agi.environment import ViabilityEnv, ActionType
from viability_agi.perturbations import perturbed_world

_PLAN[0] = True
PASSIVE, MOVE, INIT, CAP, MEAL = 1.5, 2.0, 50.0, 100.0, 25.0


def bite_run(task):
    cond, seed, arm = task
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **ARMS.get(arm, {}))
    ag.reset(); obs = env.reset()
    bites, nibble, mv_h, mv_e = [], 0, 0, 0
    HARV = ("target_chain", "gamble_entity", "move_full")
    for _ in range(HORIZON):
        if not obs.alive:
            break
        e_before = obs.energy
        a = ag.act(obs)
        br = (ag.last_focus or {}).get("branch", "?")
        if a.kind is ActionType.MOVE:
            if br in HARV:
                mv_h += 1
                if e_before > CAP - MEAL:
                    nibble += 1
            else:
                mv_e += 1
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
        g = r.info.get("energy_gained", 0.0) or 0.0
        if g > 0:
            bites.append((e_before, g))
    n = len(bites)
    return dict(cond=cond, seed=seed, arm=arm, surv=int(bool(obs.alive)),
                death_step=obs.step, end_energy=obs.energy,
                moves_harvest=mv_h, moves_explore=mv_e,
                moves_total=mv_h + mv_e, n_bites=n,
                gained=sum(g for _, g in bites),
                full_bites=sum(1 for _, g in bites if g >= MEAL - 1e-3),
                mean_e_before=(sum(e for e, _ in bites) / n) if n else 0.0,
                mean_gain_per_bite=(sum(g for _, g in bites) / n) if n else 0.0,
                nibble_moves=nibble,
                coverage_end=len(ag.obs_cells) / (GRID_N * GRID_N))


def main():
    t0 = time.time()
    bands = {}
    for off in (0, 3700000):
        p = ROOT / f"results/harvest_first_7world_off{off}.json"
        bands[off] = json.loads(p.read_text(encoding="utf-8"))

    # ---- P1 determinism on the registered band -----------------------------
    stored = {(r["cond"], r["seed"], r["arm"]): r
              for r in bands[0]["per_life"]}
    arms0 = bands[0]["arms"]
    tasks = [(c, s, a) for a in arms0 for c in CONDS for s in SEED_BANDS[c]]
    with Pool(6) as pool:
        again = pool.map(run, tasks, chunksize=4)
    mism = [r for r in again if r != stored[(r["cond"], r["seed"], r["arm"])]]
    print(f"P1 determinism: {len(again)} lives re-run, mismatches={len(mism)} "
          f"({time.time()-t0:.1f}s)")

    # ---- P2 per-world deltas / flips / ledger ------------------------------
    out = {"P1_mismatches": len(mism), "P1_lives": len(again), "bands": {}}
    for off, d in bands.items():
        rows = d["per_life"]
        tab = {}
        print(f"\n== band offset {off} ==  sum v014={d['sums'][BASE]:.4f} "
              f"harvest_first={d['sums'][CAND]:.4f} "
              f"explore_first={d['sums'][MIRROR]:.4f}")
        print(f"{'cond':20s}{'v014':>8s}{'hf':>8s}{'delta':>9s}"
              f"{'up':>5s}{'down':>5s}{'ef':>8s}")
        for c in CONDS:
            rs = [r for r in rows if r["cond"] == c]
            a = agg(rs, [BASE, CAND, MIRROR])
            up, down = flips(rows, c, CAND, BASE)
            delta = a[CAND]["rate"] - a[BASE]["rate"]
            tab[c] = {"v014": a[BASE]["rate"], "harvest_first": a[CAND]["rate"],
                      "explore_first": a[MIRROR]["rate"], "delta": delta,
                      "up": up, "down": down}
            print(f"{c:20s}{a[BASE]['rate']:>8.3f}{a[CAND]['rate']:>8.3f}"
                  f"{delta:>+9.4f}{up:>5d}{down:>5d}{a[MIRROR]['rate']:>8.3f}")
        # survivor-conditioned ledger on p_body
        led = {}
        for arm in (BASE, CAND):
            sv = [r for r in rows if r["cond"] == "p_body" and r["arm"] == arm
                  and r["surv"] == 1]
            if not sv:
                led[arm] = {"n": 0}
                continue
            n = len(sv)
            mm = sum(r["moves_total"] for r in sv) / n
            gg = sum(r["gained"] for r in sv) / n
            tt = sum(r["death_step"] for r in sv) / n
            burn = PASSIVE * tt + MOVE * mm
            led[arm] = {"n": n, "mean_moves": mm, "mean_gained": gg,
                        "mean_T": tt, "mean_burn": burn,
                        "implied_end_energy": INIT + gg - burn,
                        "mean_coverage": sum(r["coverage_end"] for r in sv) / n}
        print("  p_body survivor ledger (burn = 1.5*T + 2.0*M):")
        for arm, v in led.items():
            print(f"    {arm:14s} {json.dumps(v)}")
        out["bands"][str(off)] = {"per_cond": tab, "p_body_survivor_ledger": led,
                                  "sums": d["sums"], "checks": d["checks"]}

    # ---- P3 bite structure on p_body, both bands ---------------------------
    btasks = [(("p_body"), s + off, a) for off in (0, 3700000)
              for a in (BASE, CAND) for s in SEED_BANDS["p_body"]]
    with Pool(6) as pool:
        brows = pool.map(bite_run, btasks, chunksize=4)
    brows.sort(key=lambda r: (r["seed"], r["arm"]))
    out["P3_bites"] = {}
    print("\n== P3 p_body bite structure (descriptive) ==")
    for off in (0, 3700000):
        for arm in (BASE, CAND):
            rs = [r for r in brows if r["arm"] == arm
                  and r["seed"] >= off and r["seed"] < off + 100000]
            n = len(rs)
            d = {k: sum(r[k] for r in rs) / n for k in
                 ("n_bites", "full_bites", "gained", "mean_e_before",
                  "mean_gain_per_bite", "nibble_moves", "moves_harvest",
                  "moves_explore", "moves_total", "end_energy", "coverage_end")}
            d["surv"] = sum(r["surv"] for r in rs)
            d["full_share"] = d["full_bites"] / d["n_bites"] if d["n_bites"] else 0
            d["nibble_share_of_harvest"] = (d["nibble_moves"] / d["moves_harvest"]
                                            if d["moves_harvest"] else 0)
            out["P3_bites"][f"off{off}_{arm}"] = d
            print(f"  off{off} {arm:14s} surv {d['surv']:2d} "
                  f"bites {d['n_bites']:6.2f} full {d['full_bites']:5.2f} "
                  f"({d['full_share']:.3f}) e_before {d['mean_e_before']:6.2f} "
                  f"g/bite {d['mean_gain_per_bite']:5.2f} "
                  f"nibble {d['nibble_moves']:6.2f} "
                  f"({d['nibble_share_of_harvest']:.3f}) "
                  f"endE {d['end_energy']:6.2f}")
    dst = ROOT / "results/harvest_first_1018_analysis.json"
    dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\nSaved -> {dst}  ({time.time()-t0:.1f}s total)")


if __name__ == "__main__":
    main()