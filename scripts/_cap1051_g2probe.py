"""Read-only characterisation of the G2 (exposed-but-never-fired) lives.
worlds_run = 0.  Tests the hypothesis that the dual signal is a FAILURE
detector rather than a CHANGE detector, so it misses lives whose foraging
success degrades from a high base without accumulating k misses.

Evidence used (all already archived per life):
  meals_per_phase   -> did intake actually drop after the switch?
  first_meal_step   -> early foraging competence
  energy_end        -> how close to the floor the carry arm ended
  death_step        -> when the carry arm died, vs the reset arm
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BANDS = [("band1_1039", "multitrig1039_main.json"),
         ("band2_blind1043", "blind1043_main.json"),
         ("band3_arb1045", "arb1045_main.json")]
FAMILIES = ["sparse_8", "sparse_short6"]
CARRY, TRIG, RESET = "v015_S", "v015t_S", "v015r_S"


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else float("nan")


def key(r):
    return r.get("global_s", r["seed"])


def run():
    out = {"worlds_run": 0, "bands": {}}
    for bname, fname in BANDS:
        j = json.load(open(os.path.join(ROOT, "results", fname),
                           encoding="utf-8"))
        rows, spp = j["seed_rows"], j["steps_per_phase"]
        out["bands"][bname] = {}
        print("=" * 76)
        print(bname)
        for fam in FAMILIES:
            idx = {(r["cell"], key(r)): r for r in rows if r["family"] == fam}
            seeds = sorted({s for (c, s) in idx if c == CARRY})
            G = {"G1_fired": [], "G2_missed": [], "G3_unexposed": []}
            for s in seeds:
                c, t, r = idx[(CARRY, s)], idx[(TRIG, s)], idx[(RESET, s)]
                exp = t["steps"] >= spp + 1
                fired = t["trig_fired_total"] > 0
                g = "G1_fired" if (exp and fired) else (
                    "G2_missed" if exp else "G3_unexposed")
                G[g].append((c, t, r))
            rec = {}
            for g, items in G.items():
                if not items:
                    continue
                mp_c = [c["meals_per_phase"] for c, t, r in items]
                mp_r = [r["meals_per_phase"] for c, t, r in items]
                # intake change across the FIRST switch, carry arm
                d12 = [m[1] - m[0] for m in mp_c if len(m) >= 2]
                d12r = [m[1] - m[0] for m in mp_r if len(m) >= 2]
                saved = [(c, t, r) for c, t, r in items
                         if r["alive"] > c["alive"]]
                rec[g] = {
                    "n": len(items),
                    "carry_meals_phase1": round(mean([m[0] for m in mp_c]), 4),
                    "carry_meals_phase2": round(mean([m[1] for m in mp_c]), 4),
                    "carry_meals_phase3": round(mean([m[2] for m in mp_c]), 4),
                    "carry_delta_p2_minus_p1": round(mean(d12), 4),
                    "reset_delta_p2_minus_p1": round(mean(d12r), 4),
                    "frac_carry_intake_dropped_after_switch": round(
                        sum(1 for x in d12 if x < 0) / len(d12), 4) if d12 else None,
                    "carry_first_meal_step": round(mean(
                        [c["first_meal_step"] for c, t, r in items]), 4),
                    "carry_energy_end": round(mean(
                        [c["energy_end"] for c, t, r in items]), 4),
                    "carry_alive": round(mean([c["alive"] for c, t, r in items]), 4),
                    "reset_alive": round(mean([r["alive"] for c, t, r in items]), 4),
                    "n_reset_saves": len(saved),
                }
                if saved:
                    rec[g]["saved_carry_death_step_median"] = sorted(
                        c["death_step"] for c, t, r in saved
                        if c["death_step"] is not None)[len(saved) // 2] if any(
                            c["death_step"] is not None for c, t, r in saved) else None
                    rec[g]["saved_carry_meals_phase2"] = round(mean(
                        [c["meals_per_phase"][1] for c, t, r in saved]), 4)
                    rec[g]["saved_reset_meals_phase2"] = round(mean(
                        [r["meals_per_phase"][1] for c, t, r in saved]), 4)
            out["bands"][bname][fam] = rec
            print(f"  {fam}")
            for g, v in rec.items():
                print(f"    {g:14s} n={v['n']:4d} carry meals/phase "
                      f"{v['carry_meals_phase1']:.2f}/{v['carry_meals_phase2']:.2f}/"
                      f"{v['carry_meals_phase3']:.2f}  d(p2-p1)="
                      f"{v['carry_delta_p2_minus_p1']:+.2f}  "
                      f"intake-dropped {v['frac_carry_intake_dropped_after_switch']}")
                print(f"       carry alive {v['carry_alive']:.4f} -> reset "
                      f"{v['reset_alive']:.4f}  saves {v['n_reset_saves']}  "
                      f"first_meal {v['carry_first_meal_step']:.2f}  "
                      f"E_end {v['carry_energy_end']:.2f}")
                if "saved_carry_meals_phase2" in v:
                    print(f"       SAVED subset: carry p2 meals "
                          f"{v['saved_carry_meals_phase2']:.2f} -> reset "
                          f"{v['saved_reset_meals_phase2']:.2f}  "
                          f"carry death median {v['saved_carry_death_step_median']}")
    p = os.path.join(ROOT, "results", "cap1051_g2probe.json")
    json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\nwrote", os.path.relpath(p, ROOT), "(worlds_run=0)")


if __name__ == "__main__":
    run()