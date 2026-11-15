"""docs/1020 verdict: apply F1-F4 exactly as pre-registered. No new rules.

F1  principal stratification (offline, 3 stored docs/1019 bands)
F2  discovery-per-travel (2 path bands; only +3900000 is blind)
F3  prefix energy deficit on the rescued stratum (new band only)
F4  is bite packing an independent energy term? (2 path bands)

Run: .venv/Scripts/python.exe scripts/_hf1020_verdict.py
"""
import json, math, random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
B = 20000
RNG_SEED = 20261112
STORED_BANDS = (0, 3700000, 3800000)
PATH_BANDS = (0, 3900000)
CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
MIN_N11 = 20
A, Bm = "v014", "harvest_first"


def mean(xs):
    return sum(xs) / len(xs) if xs else None


def sd(xs):
    if len(xs) < 2:
        return None
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def boot_ci(pairs, seed=RNG_SEED, b=B):
    """pairs = [(arm_value, base_value)] per seed; resample seeds, keep pairing."""
    n = len(pairs)
    if n < 2:
        return {"point": mean([y - x for x, y in pairs]), "ci95": None,
                "P_le_0": None, "n": n}
    d = [y - x for x, y in pairs]
    rng = random.Random(seed)
    tots = []
    for _ in range(b):
        s = 0.0
        for _ in range(n):
            s += d[rng.randrange(n)]
        tots.append(s / n)
    tots.sort()
    lo = tots[int(0.025 * b)]
    hi = tots[min(b - 1, int(0.975 * b))]
    return {"point": mean(d), "ci95": [lo, hi],
            "P_le_0": sum(1 for t in tots if t <= 0) / b, "n": n,
            "sd": sd(d), "se": (sd(d) / math.sqrt(n)) if sd(d) else None}


def strata(rows, cond):
    """Exact principal strata: worlds are deterministic and both arms run on the
    same seed, so stratum membership is OBSERVED, not latent."""
    t = {(r["seed"], r["arm"]): r for r in rows if r["cond"] == cond}
    seeds = sorted({k[0] for k in t})
    g = {"11": [], "10": [], "01": [], "00": []}
    for s in seeds:
        a, b = t[(s, A)], t[(s, Bm)]
        g[f"{a['surv']}{b['surv']}"].append((a, b))
    return g


def f1():
    out = {}
    for off in STORED_BANDS:
        d = json.loads((ROOT / f"results/harvest_first_confirm_off{off}.json")
                       .read_text(encoding="utf-8"))
        rows = d["per_life"]
        per = {}
        for c in CONDS:
            g = strata(rows, c)
            n11, n10, n01 = len(g["11"]), len(g["10"]), len(g["01"])
            e11a = [a["end_energy"] for a, b in g["11"]]
            e11b = [b["end_energy"] for a, b in g["11"]]
            e10 = [a["end_energy"] for a, b in g["10"]]
            e01 = [b["end_energy"] for a, b in g["01"]]
            sa = e11a + e10
            sb = e11b + e01
            ci = boot_ci(list(zip(e11a, e11b))) if n11 >= 2 else None
            rec_a = (sum(e11a) + sum(e10)) / len(sa) if sa else None
            rec_b = (sum(e11b) + sum(e01)) / len(sb) if sb else None
            per[c] = {
                "n11": n11, "n10": n10, "n01": n01, "n00": len(g["00"]),
                "evaluable": n11 >= MIN_N11,
                "sace_endE": ci,
                "mean11_v014": mean(e11a), "mean11_hf": mean(e11b),
                "mean10_v014only": mean(e10), "mean01_hfonly": mean(e01),
                "crude_survivor_mean_v014": mean(sa),
                "crude_survivor_mean_hf": mean(sb),
                "crude_survivor_delta": (mean(sb) - mean(sa)) if sa and sb else None,
                "identity_residual_v014": abs(rec_a - mean(sa)) if sa else 0.0,
                "identity_residual_hf": abs(rec_b - mean(sb)) if sb else 0.0,
                "rescued_v014_deathstep": mean([a["death_step"] for a, b in g["01"]]),
            }
        out[str(off)] = per

    def verdict(c):
        ev = [out[str(o)][c] for o in STORED_BANDS if out[str(o)][c]["evaluable"]]
        if len(ev) < 2:
            return "not_evaluable_min_n11", ev
        inc = sum(1 for p in ev if p["sace_endE"]["ci95"]
                  and p["sace_endE"]["ci95"][0] <= 0 <= p["sace_endE"]["ci95"][1])
        exc = len(ev) - inc
        rescue = all(out[str(o)][c]["n01"] > out[str(o)][c]["n10"] for o in STORED_BANDS)
        if exc >= 2:
            v = "always_survivor_improvement_real"
        elif inc >= 2 and rescue:
            v = "rescue_dominates_truncation_by_death"
        else:
            v = "undecidable"
        return v, {"n_evaluable_bands": len(ev), "ci_includes_0": inc,
                   "ci_excludes_0": exc, "n01_gt_n10_all_bands": rescue}
    return {"bands": out,
            "p_resource_layout": verdict("p_resource_layout"),
            "p_dynamics": verdict("p_dynamics")}


def f2(path):
    out = {}
    for off in PATH_BANDS:
        d = path[off]
        per = {}
        for c in CONDS:
            a, b = d["conds"][c][A], d["conds"][c][Bm]
            ratio = b["disc_per_move"] / a["disc_per_move"] if a["disc_per_move"] else None
            loss = a["mean_discovered"] - b["mean_discovered"]
            red = a["mean_moves_total"] - b["mean_moves_total"]
            per[c] = {"dpm_v014": a["disc_per_move"], "dpm_hf": b["disc_per_move"],
                      "ratio": ratio, "disc_loss": loss, "moves_reduction": red,
                      "a_pass": ratio is not None and ratio >= 1.25,
                      "b_pass": loss <= 2.0, "c_pass": red >= 15.0,
                      "all_pass": (ratio is not None and ratio >= 1.25
                                   and loss <= 2.0 and red >= 15.0)}
        out[str(off)] = per
    pr = [out[str(o)]["p_resource_layout"]["all_pass"] for o in PATH_BANDS]
    return {"bands": out,
            "verdict": "redundant_exploration_travel" if all(pr) else "not_established",
            "blind_band_only": out["3900000"]["p_resource_layout"],
            "note": "registered-band half is a re-description; thresholds were set from stored data"}


def f3(path):
    d = path[3900000]
    rows = d["seed_rows"]
    out = {}
    for c in ("p_resource_layout", "p_dynamics", "p_body", "p_hazard", "p_vision"):
        g = strata(rows, c)
        resc = g["01"]
        used = [(a, b) for a, b in resc
                if a["e_at_150"] is not None and b["e_at_150"] is not None
                and a["e_at_150"] > 0 and b["e_at_150"] > 0]
        pairs = [(a["e_at_150"], b["e_at_150"]) for a, b in used]
        ci = boot_ci(pairs)
        pt = ci["point"]
        if pt is None:
            v = "no_evaluable_lives"
        elif pt >= 10.0 and ci["ci95"] and ci["ci95"][0] > 0:
            v = "prefix_deficit_explains_rescue"
        elif pt >= 10.0:
            v = "underpowered_not_refuted"
        else:
            v = "prefix_deficit_too_small"
        # within-arm control: does v014's own step-150 energy predict its own death?
        lost = [a["e_at_150"] for a, b in g["01"] + g["00"]
                if a["e_at_150"] is not None]
        kept = [a["e_at_150"] for a, b in g["11"] + g["10"]
                if a["e_at_150"] is not None]
        out[c] = {
            "n_rescued": len(resc), "n_used": len(used),
            "n_excluded": len(resc) - len(used),
            "delta_e150": ci, "verdict": v,
            "net_rate_150_v014": mean([a["net_rate_150"] for a, b in used]),
            "net_rate_150_hf": mean([b["net_rate_150"] for a, b in used]),
            "min_energy_all_v014": mean([a["min_energy_all"] for a, b in used]),
            "min_energy_all_hf": mean([b["min_energy_all"] for a, b in used]),
            "min_energy_late_v014": mean([a["min_energy_late"] for a, b in used
                                          if a["min_energy_late"] is not None]),
            "min_energy_late_hf": mean([b["min_energy_late"] for a, b in used
                                        if b["min_energy_late"] is not None]),
            "within_arm_v014_e150_lost": mean(lost),
            "within_arm_v014_e150_kept": mean(kept),
            "within_arm_gap": (mean(kept) - mean(lost)) if lost and kept else None,
            "v014_deathstep_rescued": mean([a["death_step"] for a, b in resc]),
        }
    return {"band": 3900000, "conds": out,
            "primary": out["p_resource_layout"]["verdict"],
            "note": "single-band mechanism measurement; no advantage claim (docs/1019 already replicated 3x)"}


def f4(path):
    out = {}
    for off in PATH_BANDS:
        rows = path[off]["seed_rows"]
        per = {}
        for c in CONDS:
            g = strata(rows, c)
            res, packs = [], []
            for a, b in g["11"]:
                lhs = b["end_energy"] - a["end_energy"]
                rhs = (b["gained"] - a["gained"]) - a["move_cost"] * (b["moves_total"] - a["moves_total"])
                res.append(abs(lhs - rhs))
                packs.append((a, b))
            intake_a = mean([a["gained"] for a, b in packs])
            intake_b = mean([b["gained"] for a, b in packs])
            end_a = mean([a["end_energy"] for a, b in packs])
            end_b = mean([b["end_energy"] for a, b in packs])
            per[c] = {
                "n11": len(packs),
                "max_residual": max(res) if res else None,
                "ledger_closes": bool(res) and max(res) <= 1e-6,
                "intake_v014": intake_a, "intake_hf": intake_b,
                "endE_v014": end_a, "endE_hf": end_b,
                "intake_lower": (intake_b < intake_a) if intake_a is not None else None,
                "endE_not_lower": (end_b >= end_a - 1e-9) if end_a is not None else None,
                "bites_v014": mean([a["bites"] for a, b in packs]),
                "bites_hf": mean([b["bites"] for a, b in packs]),
                "full_v014": mean([a["n_full"] for a, b in packs]),
                "full_hf": mean([b["n_full"] for a, b in packs]),
                "tank_v014": mean([a["n_tank_limited"] for a, b in packs]),
                "tank_hf": mean([b["n_tank_limited"] for a, b in packs]),
                "reslim_v014": mean([a["n_resource_limited"] for a, b in packs]),
                "reslim_hf": mean([b["n_resource_limited"] for a, b in packs]),
                "rearrange_bound_v014": mean([a["rearrange_bound"] for a, b in packs]),
                "rearrange_bound_hf": mean([b["rearrange_bound"] for a, b in packs]),
            }
        ok = all(p["ledger_closes"] for p in per.values() if p["n11"])
        pr = per["p_resource_layout"]
        if ok and pr["intake_lower"] and pr["endE_not_lower"]:
            v = "W2_not_an_independent_energy_term"
        elif not ok:
            v = "ledger_incomplete"
        else:
            v = "undecidable"
        out[str(off)] = {"conds": per, "all_ledgers_close": ok, "verdict": v}
    vs = [out[str(o)]["verdict"] for o in PATH_BANDS]
    return {"bands": out,
            "verdict": vs[0] if len(set(vs)) == 1 else "inconsistent_across_bands"}


def legs(path):
    out = {}
    for off in PATH_BANDS:
        rows = path[off]["seed_rows"]
        per = {}
        for c in ("p_resource_layout", "p_dynamics", "p_body"):
            for arm in (A, Bm):
                rs = [r for r in rows if r["cond"] == c and r["arm"] == arm]
                cels = {l: sum(r["cells_by_leg"][l] for r in rs) for l in
                        ("harvest", "explore", "other", "spawn")}
                dis = {l: sum(r["disc_by_leg"][l] for r in rs) for l in cels}
                mvs = {l: sum(r["moves_by_leg"][l] for r in rs) for l in cels}
                per[f"{c}|{arm}"] = {
                    "cells": cels, "disc": dis, "moves": mvs,
                    "disc_per_cell": {l: (dis[l] / cels[l] if cels[l] else None) for l in cels},
                    "disc_per_move": {l: (dis[l] / mvs[l] if mvs[l] else None)
                                      for l in ("harvest", "explore", "other")},
                }
        out[str(off)] = per
    return out


def r1_equivalence():
    """The r2 fix only re-buckets the spawn leg. Prove every criterion-relevant
    field is bit-identical between r1 and r2, so no verdict can have moved."""
    out = {}
    for off in PATH_BANDS:
        p1 = ROOT / f"results/hf1020_path_off{off}.json"
        if not p1.exists():
            out[str(off)] = "r1_absent"
            continue
        a = json.loads(p1.read_text(encoding="utf-8"))["seed_rows"]
        b = json.loads((ROOT / f"results/hf1020_path_r2_off{off}.json")
                       .read_text(encoding="utf-8"))["seed_rows"]
        ka = {(r["cond"], r["seed"], r["arm"]): r for r in a}
        kb = {(r["cond"], r["seed"], r["arm"]): r for r in b}
        skip = {"cells_by_leg", "disc_by_leg"}
        bad = []
        for k, ra in ka.items():
            rb = kb.get(k)
            if rb is None:
                bad.append(f"{k}|missing"); continue
            for f in ra:
                if f in skip:
                    continue
                if ra[f] != rb[f]:
                    bad.append(f"{k}|{f}")
        # leg totals must still agree even though the buckets moved
        for k, ra in ka.items():
            rb = kb[k]
            for f in skip:
                if sum(ra[f].values()) != sum(rb[f].values()):
                    bad.append(f"{k}|{f}_total")
        out[str(off)] = {"n_lives": len(ka), "n_diff": len(bad),
                         "diffs": bad[:20], "identical": not bad}
    return out


def main():
    path = {o: json.loads((ROOT / f"results/hf1020_path_r2_off{o}.json").read_text(encoding="utf-8"))
            for o in PATH_BANDS}
    res = {"F1": f1(), "F2": f2(path), "F3": f3(path), "F4": f4(path),
           "leg_attribution": legs(path),
           "r1_equivalence": r1_equivalence(),
           "F0": {str(o): path[o]["F0"] for o in PATH_BANDS},
           "sums": {str(o): path[o]["sums"] for o in PATH_BANDS}}

    print("=== F0 ===")
    for o in PATH_BANDS:
        f0 = path[o]["F0"]
        print(f" band {o}: F0c={f0['F0c']} F0d={f0['F0d']}")
        if "F0a" in f0:
            print(f"   F0a={f0['F0a']}")
            print(f"   F0b pass={f0['F0b']['pass']} mismatches={f0['F0b']['n_mismatched']}")
    print("\n=== F1 principal stratification (3 stored bands) ===")
    for c in ("p_resource_layout", "p_dynamics"):
        v, info = res["F1"][c]
        print(f" {c}: {v}  {info}")
        for o in STORED_BANDS:
            p = res["F1"]["bands"][str(o)][c]
            ci = p["sace_endE"]
            cis = f"[{ci['ci95'][0]:+.2f},{ci['ci95'][1]:+.2f}]" if ci and ci["ci95"] else "n/a"
            print(f"   {o:>8} n11={p['n11']:2d} n10={p['n10']:2d} n01={p['n01']:2d} "
                  f"SACE={ci['point'] if ci else None} CI={cis} "
                  f"crude={p['crude_survivor_delta']} eval={p['evaluable']}")
    print("\n=== F2 discovery per travel ===")
    print(" verdict:", res["F2"]["verdict"])
    for o in PATH_BANDS:
        for c in CONDS:
            p = res["F2"]["bands"][str(o)][c]
            print(f"   {o:>8} {c:20s} ratio={p['ratio']:.3f} loss={p['disc_loss']:+.2f} "
                  f"red={p['moves_reduction']:+.2f} a/b/c="
                  f"{int(p['a_pass'])}{int(p['b_pass'])}{int(p['c_pass'])}")
    print("\n=== F3 prefix deficit (band 3900000) ===")
    for c, p in res["F3"]["conds"].items():
        ci = p["delta_e150"]
        cis = f"[{ci['ci95'][0]:+.2f},{ci['ci95'][1]:+.2f}]" if ci["ci95"] else "n/a"
        print(f" {c:20s} {p['verdict']:32s} n={p['n_used']:3d}/{p['n_rescued']:3d} "
              f"d_e150={ci['point'] if ci['point'] is not None else float('nan'):+.2f} CI={cis}")
        print(f"    net_rate150 {p['net_rate_150_v014']:+.4f} -> {p['net_rate_150_hf']:+.4f} | "
              f"within-arm v014 e150 lost={p['within_arm_v014_e150_lost']} "
              f"kept={p['within_arm_v014_e150_kept']} gap={p['within_arm_gap']}")
    print("\n=== F4 W2 ledger ===")
    print(" verdict:", res["F4"]["verdict"])
    for o in PATH_BANDS:
        b = res["F4"]["bands"][str(o)]
        print(f" band {o}: all_close={b['all_ledgers_close']} verdict={b['verdict']}")
        for c in ("p_resource_layout", "p_body"):
            p = b["conds"][c]
            print(f"   {c:20s} n11={p['n11']:3d} maxres={p['max_residual']} "
                  f"intake {p['intake_v014']:.1f}->{p['intake_hf']:.1f} "
                  f"endE {p['endE_v014']:.2f}->{p['endE_hf']:.2f} "
                  f"bites {p['bites_v014']:.1f}->{p['bites_hf']:.1f} "
                  f"tank {p['tank_v014']:.1f}->{p['tank_hf']:.1f}")
    print("\n=== r1 vs r2 (spawn re-bucketing must be cosmetic) ===")
    print(json.dumps(res["r1_equivalence"], indent=1))
    dst = ROOT / "results/hf1020_verdict_r2.json"
    dst.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print("\nSaved ->", dst)


if __name__ == "__main__":
    main()