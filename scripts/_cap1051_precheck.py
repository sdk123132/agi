"""Read-only decomposition of the v0.16 capture-rate gap. worlds_run = 0.

Question: trigger captures only 39-73% of the scheduled-reset upper bound and
the sparse_8 capture declines 0.5604 -> 0.5064 -> 0.3856.  Where is the loss?

The gap is decomposed EXACTLY and ADDITIVELY over three disjoint life groups:
  G1 exposed & fired      (trigger had its chance and took it)
  G2 exposed & not fired  (missed detection)
  G3 not exposed          (died before the first switch; neither arm can act)

  gap = mean(reset - trigger) over all lives
      = sum_g  mean_g(reset - trigger) * n_g / n

Within G1 the residual is split by detection lag against the scheduled reset
step, so "late" is separated from "fired but did not help".

No world is run.  Only archived seed_rows are read.
"""
import json
import os
from fractions import Fraction

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BANDS = [
    ("band1_1039", "multitrig1039_main.json"),
    ("band2_blind1043", "blind1043_main.json"),
    ("band3_arb1045", "arb1045_main.json"),
]
FAMILIES = ["sparse_8", "sparse_short6"]
CARRY, TRIG, RESET = "v015_S", "v015t_S", "v015r_S"


def load(name):
    with open(os.path.join(ROOT, "results", name), encoding="utf-8") as fh:
        return json.load(fh)


def red(x):
    return str(Fraction(x).limit_denominator(10000))


def life_key(r):
    # `seed` is a within-segment index and COLLIDES across the two segments of
    # an affine band; global_s is the unique life identifier.
    return r.get("global_s", r["seed"])


def decompose(rows, fam, spp):
    idx = {}
    for r in rows:
        if r["family"] == fam:
            k = (r["cell"], life_key(r))
            if k in idx:
                raise SystemExit(f"DUPLICATE life key {k} in {fam}")
            idx[k] = r
    seeds = sorted({s for (c, s) in idx if c == CARRY})
    n = len(seeds)
    groups = {"G1_fired": [], "G2_missed": [], "G3_unexposed": []}
    lags, reset_steps = [], []
    fired_helped = fired_hurt = fired_tie = 0
    for s in seeds:
        c, t, r = idx[(CARRY, s)], idx[(TRIG, s)], idx[(RESET, s)]
        exposed = t["steps"] >= spp + 1
        fired = t["trig_fired_total"] > 0
        g = "G1_fired" if (exposed and fired) else (
            "G2_missed" if exposed else "G3_unexposed")
        groups[g].append((c, t, r))
        if g == "G1_fired":
            d = t["alive"] - c["alive"]
            fired_helped += d > 0
            fired_hurt += d < 0
            fired_tie += d == 0
            ff = t.get("first_fire_step")
            if ff is not None:
                # lag past the most recent scheduled switch at or before the fire
                sw = (ff // spp) * spp
                lags.append(ff - sw)
            for rs in r.get("resets") or []:
                if isinstance(rs, dict):
                    st = rs.get("step", rs.get("at"))
                    if st is not None:
                        reset_steps.append(st)
                elif isinstance(rs, (int, float)):
                    reset_steps.append(rs)

    def mean(xs):
        return sum(xs) / len(xs) if xs else 0.0

    d_trig = mean([t["alive"] - c["alive"] for c, t, r in
                   [x for g in groups.values() for x in g]])
    d_reset = mean([r["alive"] - c["alive"] for c, t, r in
                    [x for g in groups.values() for x in g]])
    gap = d_reset - d_trig
    out = {
        "n": n,
        "D_trig": round(d_trig, 6), "D_trig_fraction": red(d_trig),
        "D_reset": round(d_reset, 6), "D_reset_fraction": red(d_reset),
        # two readings, because the archived judge divides ALREADY-ROUNDED means
        "capture_raw": round(d_trig / d_reset, 4) if d_reset else None,
        "capture_judge_convention": (round(round(d_trig, 4) / round(d_reset, 4), 4)
                                     if d_reset else None),
        "capture": (round(round(d_trig, 4) / round(d_reset, 4), 4)
                    if d_reset else None),
        "gap": round(gap, 6),
        "groups": {},
        "fired_outcome": {"helped": fired_helped, "hurt": fired_hurt,
                          "tie": fired_tie},
    }
    for g, items in groups.items():
        if not items:
            out["groups"][g] = {"n": 0}
            continue
        gt = mean([t["alive"] - c["alive"] for c, t, r in items])
        gr = mean([r["alive"] - c["alive"] for c, t, r in items])
        contrib = (gr - gt) * len(items) / n
        out["groups"][g] = {
            "n": len(items), "share_of_n": round(len(items) / n, 4),
            "D_trig_within": round(gt, 6), "D_reset_within": round(gr, 6),
            "gap_contribution": round(contrib, 6),
            "gap_share": round(contrib / gap, 4) if gap else None,
        }
    if lags:
        sl = sorted(lags)
        out["first_fire_lag_past_switch"] = {
            "n": len(sl), "median": sl[len(sl) // 2],
            "mean": round(mean(sl), 4),
            "p90": sl[int(0.9 * (len(sl) - 1))], "max": sl[-1],
            "lag_le_5": sum(1 for x in sl if x <= 5),
            "lag_le_10": sum(1 for x in sl if x <= 10),
            "lag_gt_25": sum(1 for x in sl if x > 25),
        }
    if reset_steps:
        out["scheduled_reset_steps_seen"] = sorted(set(reset_steps))[:12]
    return out


JUDGEMENT = {
    "band1_1039": ("multitrig1039_judgement.json", "StageB",
                   "Q2_replication_readout", "capture_rate_trigger_over_reset"),
    "band2_blind1043": ("blind1043_judgement.json", "StageB_blind",
                        "Q2_replication_readout", "capture_rate_trigger_over_reset"),
    "band3_arb1045": ("arb1045_judgement.json", "StageB_third_band",
                      "Q2_replication_readout", "capture_rate_third_band"),
}


def crosscheck(bname, fam, d):
    """Recomputed values must hit the archived judgement bit-for-bit at 4dp."""
    jn, kt, kr, kc = JUDGEMENT[bname]
    j = load(jn)
    want_t = round(j[kt][fam]["mean"], 4)
    want_r = round(j[kr][fam]["mean"], 4)
    want_c = j[kc][fam]
    want_n = j[kt][fam]["n"]
    got = (round(d["D_trig"], 4), round(d["D_reset"], 4), d["capture"], d["n"])
    want = (want_t, want_r, want_c, want_n)
    ok = got == want
    return ok, {"got": got, "want": want}


def main():
    res = {"worlds_run": 0, "source": "archived seed_rows only",
           "delta_definition": "alive_arm_minus_alive_carry",
           "gap_definition": "D_reset_minus_D_trig, decomposed additively",
           "bands": {}}
    all_ok = True
    for bname, fname in BANDS:
        p = os.path.join(ROOT, "results", fname)
        if not os.path.exists(p):
            print("MISSING", fname)
            continue
        j = load(fname)
        rows = j.get("seed_rows")
        if not rows:
            print("NO seed_rows in", fname)
            continue
        spp = j["steps_per_phase"]
        res["bands"][bname] = {"steps_per_phase": spp, "families": {}}
        print("=" * 78)
        print(bname, " steps_per_phase", spp, " rows", len(rows))
        for fam in FAMILIES:
            d = decompose(rows, fam, spp)
            ok, cc = crosscheck(bname, fam, d)
            d["crosscheck_vs_archived_judgement"] = cc
            d["crosscheck_pass"] = ok
            all_ok = all_ok and ok
            res["bands"][bname]["families"][fam] = d
            print(f"  {fam}: n={d['n']} D_trig={d['D_trig']:+.4f} "
                  f"D_reset={d['D_reset']:+.4f} capture={d['capture']} "
                  f"gap={d['gap']:+.4f}  CROSSCHECK={'PASS' if ok else 'FAIL ' + str(cc)}")
            for g, v in d["groups"].items():
                if not v.get("n"):
                    print(f"     {g:14s} n=0")
                    continue
                print(f"     {g:14s} n={v['n']:4d} "
                      f"share={v['share_of_n']:.3f} "
                      f"trig={v['D_trig_within']:+.4f} "
                      f"reset={v['D_reset_within']:+.4f} "
                      f"gap_contrib={v['gap_contribution']:+.4f} "
                      f"({(v['gap_share'] or 0)*100:.1f}% of gap)")
            fo = d["fired_outcome"]
            print(f"     fired outcome: helped {fo['helped']} / hurt "
                  f"{fo['hurt']} / tie {fo['tie']}")
            if "first_fire_lag_past_switch" in d:
                lg = d["first_fire_lag_past_switch"]
                print(f"     lag: median {lg['median']} mean {lg['mean']} "
                      f"p90 {lg['p90']} max {lg['max']} | <=5 {lg['lag_le_5']} "
                      f"<=10 {lg['lag_le_10']} >25 {lg['lag_gt_25']}")
    res["crosscheck_all_pass"] = all_ok
    out = os.path.join(ROOT, "results", "cap1051_precheck.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    print("\nwrote", os.path.relpath(out, ROOT), "(worlds_run=0)")
    print("CROSSCHECK ALL:", "PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())