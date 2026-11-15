"""docs/1019 verdict: apply D1-D6 across the three bands.

Reads results/harvest_first_confirm_off{0,3700000,3800000}.json (produced by
scripts/harvest_first_confirm.py) and applies the criteria exactly as registered
in docs/1019 §3. No criterion is changed here.

Run: .venv/Scripts/python.exe scripts/_harvest_first_confirm_verdict.py
"""
import sys, json, math, random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
OFFS = (0, 3700000, 3800000)
CAND, BASE = "harvest_first", "v014"
B, RNG_SEED = 20000, 20261112


def mcnemar_exact(up, down):
    n = up + down
    if n == 0:
        return 1.0
    k = min(up, down)
    return min(1.0, 2.0 * sum(math.comb(n, i) for i in range(k + 1)) / 2.0 ** n)


def boot_ci(pairs, rng):
    """pairs: list of (arm_value, base_value) per seed; returns CI of mean diff."""
    n = len(pairs)
    ds = []
    for _ in range(B):
        s = 0.0
        for _ in range(n):
            a, b = pairs[rng.randrange(n)]
            s += a - b
        ds.append(s / n)
    ds.sort()
    return ds[int(0.025 * B)], ds[int(0.975 * B)], sum(1 for x in ds if x <= 0) / B


def main():
    data = {}
    for off in OFFS:
        data[off] = json.loads(
            (ROOT / f"results/harvest_first_confirm_off{off}.json")
            .read_text(encoding="utf-8"))
    out = {"bands": {}}

    # ---- D5 / D6 apparatus gates ------------------------------------------
    d6 = all(data[o]["D6_identity"] for o in OFFS)
    d5 = {}
    for o in (0, 3700000):
        d5[str(o)] = data[o]["D5_drift"]
    d5_ok = all(v["survival_vectors_identical"] for v in d5.values())
    d5_ok = d5_ok and d5["0"]["v014_sum_matches_3.5625"] \
        and d5["0"]["v011_sum_matches_3.0125"]
    print(f"D6 identity placebo (1680 pairs): {'PASS' if d6 else 'FAIL'}")
    print(f"D5 zero drift: {'PASS' if d5_ok else 'FAIL'}  {json.dumps(d5)}")
    out["D6_identity"] = d6
    out["D5_drift"] = d5
    out["D5_pass"] = bool(d5_ok)

    # ---- three-band per-world table ---------------------------------------
    print(f"\n{'cond':20s}" + "".join(f"{'off'+str(o):>26s}" for o in OFFS))
    tab = {}
    for c in CONDS:
        cells = []
        tab[c] = {}
        for o in OFFS:
            d = data[o]["conds"][c]
            delta = d[CAND]["rate"] - d[BASE]["rate"]
            rows = data[o]["per_life"]
            va = {r["seed"]: r["surv"] for r in rows
                  if r["cond"] == c and r["arm"] == CAND}
            vb = {r["seed"]: r["surv"] for r in rows
                  if r["cond"] == c and r["arm"] == BASE}
            up = sum(1 for s in va if va[s] > vb[s])
            dn = sum(1 for s in va if va[s] < vb[s])
            tab[c][str(o)] = {"v014": d[BASE]["rate"], "hf": d[CAND]["rate"],
                              "delta": delta, "up": up, "down": dn,
                              "p_exact": mcnemar_exact(up, dn)}
            cells.append(f"{d[BASE]['rate']:.3f}->{d[CAND]['rate']:.3f}"
                         f"({delta:+.4f},{up}/{dn})")
        print(f"{c:20s}" + "".join(f"{x:>26s}" for x in cells))
    sums = {str(o): {a: data[o]["sums"][a] for a in data[o]["sums"]} for o in OFFS}
    print(f"{'SUM':20s}" + "".join(
        f"{data[o]['sums'][BASE]:.4f}->{data[o]['sums'][CAND]:.4f}"
        f"({data[o]['sums'][CAND]-data[o]['sums'][BASE]:+.4f})".rjust(26)
        for o in OFFS))
    out["per_cond"] = tab
    out["sums"] = sums

    # ---- D1 third-band confirmation ---------------------------------------
    o = 3800000
    d = data[o]["conds"]["p_body"]
    t = tab["p_body"][str(o)]
    s_delta = data[o]["sums"][CAND] - data[o]["sums"][BASE]
    d1 = {"sum_delta": s_delta, "sum_ge_baseline": s_delta >= 0,
          "p_body_hf": d[CAND]["surv"], "p_body_v014": d[BASE]["surv"],
          "p_body_gain": d[CAND]["surv"] > d[BASE]["surv"],
          "up": t["up"], "down": t["down"], "up_gt_down": t["up"] > t["down"]}
    d1["D1_pass"] = d1["sum_ge_baseline"] and d1["p_body_gain"] and d1["up_gt_down"]
    print(f"\nD1 third band (+3800000): {json.dumps(d1)}")
    out["D1"] = d1

    # ---- D2 sign-flip adjudication ----------------------------------------
    d2 = {}
    for c in ("p_hazard", "p_dynamics"):
        ds = [tab[c][str(o)]["delta"] for o in OFFS]
        pos = sum(1 for x in ds if x >= 0.050)
        neg = sum(1 for x in ds if x <= -0.050)
        if pos >= 2:
            v = "positive_established"
        elif neg >= 2:
            v = "negative_established"
        else:
            v = "undecidable_per_world"
        d2[c] = {"deltas": ds, "verdict": v}
    print(f"D2 sign flips: {json.dumps(d2)}")
    out["D2"] = d2

    # ---- D3 same-band headroom with paired CI ------------------------------
    rng = random.Random(RNG_SEED)
    d3 = {}
    for o in OFFS:
        rows = [r for r in data[o]["per_life"] if r["cond"] == "p_body"]
        hf = {r["seed"]: r["surv"] for r in rows if r["arm"] == CAND}
        seeds = sorted(hf)
        e = {}
        for arm in ("fullinfo", "oracle"):
            va = {r["seed"]: r["surv"] for r in rows if r["arm"] == arm}
            pairs = [(va[s], hf[s]) for s in seeds]
            lo, hi, ple = boot_ci(pairs, rng)
            up = sum(1 for a, b in pairs if a > b)
            dn = sum(1 for a, b in pairs if a < b)
            point = sum(a - b for a, b in pairs) / len(pairs)
            if lo > 0 and point >= 0.050:
                v = "headroom_remains"
            elif point <= 0:
                v = "information_gap_closed_on_this_band"
            else:
                v = "no_headroom_left_on_p_body"
            e[arm] = {"surv": sum(va.values()), "gap_left": point,
                      "ci95": [lo, hi], "P_gap_le_0": ple,
                      "up_for_arm": up, "down_for_arm": dn,
                      "p_exact": mcnemar_exact(up, dn), "verdict": v}
        d3[str(o)] = e
        print(f"D3 off{o}: " + json.dumps(e))
    out["D3"] = d3

    # ---- D4 loose-world attribution across bands ---------------------------
    d4 = {str(o): data[o]["D4_p_resource_layout"] for o in OFFS}
    vs = [v["verdict"] for v in d4.values()]
    d4["consistent"] = len(set(vs)) == 1
    print(f"D4 p_resource_layout: {json.dumps(d4)}")
    out["D4"] = d4

    # ---- sum-delta bootstrap per band --------------------------------------
    rng2 = random.Random(RNG_SEED)
    sb = {}
    for o in OFFS:
        rows = data[o]["per_life"]
        per = []
        for c in CONDS:
            rs = [r for r in rows if r["cond"] == c]
            va = {r["seed"]: r["surv"] for r in rs if r["arm"] == CAND}
            vb = {r["seed"]: r["surv"] for r in rs if r["arm"] == BASE}
            per.append([(va[s], vb[s]) for s in sorted(va)])
        deltas = []
        for _ in range(B):
            s = 0.0
            for pairs in per:
                n = len(pairs)
                tot = 0
                for _ in range(n):
                    a, b = pairs[rng2.randrange(n)]
                    tot += a - b
                s += tot / n
            deltas.append(s)
        deltas.sort()
        sb[str(o)] = {"point": data[o]["sums"][CAND] - data[o]["sums"][BASE],
                      "ci95": [deltas[int(0.025 * B)], deltas[int(0.975 * B)]],
                      "P_le_0": sum(1 for x in deltas if x <= 0) / B}
    print("sum-delta bootstrap: " + json.dumps(sb))
    out["sum_bootstrap"] = sb

    out["verdict"] = ("confirmed_three_bands" if (d6 and d5_ok and d1["D1_pass"])
                      else "apparatus_or_confirmation_failed")
    print("\nVERDICT:", out["verdict"])
    dst = ROOT / "results/harvest_first_1019_verdict.json"
    dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("Saved ->", dst)


if __name__ == "__main__":
    main()