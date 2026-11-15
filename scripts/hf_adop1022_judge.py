"""docs/1022 C1 judge: fifth-band adoption gate, all threshold math in Fraction.

Reads results/hf_adop1022_band_r1.json (rows sorted by (cond,seed,arm)).

Gate (docs/1022 section 5, frozen before execution):
  C1 pass  <=>  Delta = sum_c (surv_v015 - surv_v014)/n_c > 0   (Fraction)
               AND paired bootstrap 95% CI lower bound > 0       (Fraction)
Bootstrap: B=10000, random.Random(20261112), paired per condition
(resample the per-seed paired difference vector within each condition),
percentile convention lo = sorted[int(round(0.025*(B-1)))],
hi = sorted[int(round(0.975*(B-1)))], 0-based.
McNemar exact two-sided: p = min(1, 2*sum_{k<=min(up,down)} C(up+down,k)/2^(up+down)),
self-checked against the docs/1019 archived triples (20,0)->1.91e-06,
(24,1)->1.55e-06, (25,2)->5.65e-06 (formula check only, no worlds rerun).

Writes results/hf_adop1022_verdict_r1.json.
Run: .venv/Scripts/python.exe scripts/hf_adop1022_judge.py
"""
import json, math, random
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
B = 10000
RNG_SEED = 20261112
MCNEMAR_SELFCHECK = {(20, 0): 1.91e-06, (24, 1): 1.55e-06, (25, 2): 5.65e-06}


def mcnemar_exact(up, down):
    n = up + down
    if n == 0:
        return Fraction(1)
    k = min(up, down)
    tail = sum(math.comb(n, i) for i in range(k + 1))
    p = Fraction(2 * tail, 2 ** n)
    return min(p, Fraction(1))


def frac_or_none(x):
    if x is None:
        return None
    if isinstance(x, Fraction):
        return f"{x.numerator}/{x.denominator}"
    return x


def main():
    band = json.loads((ROOT / "results/hf_adop1022_band_r1.json")
                      .read_text(encoding="utf-8"))
    rows = band["seed_rows"]

    surv = {}
    for r in rows:
        surv[(r["cond"], r["seed"], r["arm"])] = r["surv"]

    per_cond = {}
    sum15 = sum14 = Fraction(0)
    for c in CONDS:
        seeds = sorted({s for (cc, s, a) in surv if cc == c})
        n = len(seeds)
        s15 = sum(surv[(c, s, "v015")] for s in seeds)
        s14 = sum(surv[(c, s, "v014")] for s in seeds)
        up = sum(1 for s in seeds
                 if surv[(c, s, "v015")] > surv[(c, s, "v014")])
        down = sum(1 for s in seeds
                   if surv[(c, s, "v015")] < surv[(c, s, "v014")])
        r15, r14 = Fraction(s15, n), Fraction(s14, n)
        per_cond[c] = {"n": n, "surv_v015": s15, "surv_v014": s14,
                       "rate_v015": float(r15), "rate_v014": float(r14),
                       "rate_v015_fraction": frac_or_none(r15),
                       "rate_v014_fraction": frac_or_none(r14),
                       "delta": float(r15 - r14),
                       "delta_fraction": frac_or_none(r15 - r14),
                       "up": up, "down": down}
        sum15 += r15
        sum14 += r14
        if c == "p_body":
            p_mc = mcnemar_exact(up, down)

    delta = sum15 - sum14

    # paired bootstrap: resample per-seed paired differences within each cond
    diffs = {}
    for c in CONDS:
        seeds = sorted({s for (cc, s, a) in surv if cc == c})
        diffs[c] = [surv[(c, s, "v015")] - surv[(c, s, "v014")] for s in seeds]
    rng = random.Random(RNG_SEED)
    boots = []
    for _ in range(B):
        acc = Fraction(0)
        for c in CONDS:
            d = diffs[c]
            n = len(d)
            cnt = sum(d[rng.randrange(n)] for _ in range(n))
            acc += Fraction(cnt, n)
        boots.append(acc)
    boots.sort()
    lo_i = int(round(0.025 * (B - 1)))
    hi_i = int(round(0.975 * (B - 1)))
    lo, hi = boots[lo_i], boots[hi_i]

    # McNemar self-check against docs/1019 archived (up,down,p) triples
    sc = []
    for (u, d), want in MCNEMAR_SELFCHECK.items():
        got = float(mcnemar_exact(u, d))
        ok = abs(got - want) / want < 0.02
        sc.append({"up": u, "down": d, "got": got, "want": want, "ok": ok})
    selfcheck_pass = all(s["ok"] for s in sc)

    gate_delta = delta > 0
    gate_ci = lo > 0
    c1_pass = bool(gate_delta and gate_ci)

    out = {
        "band_artifact": "results/hf_adop1022_band_r1.json",
        "offset": band["offset"],
        "B": B, "rng_seed": RNG_SEED,
        "percentile_convention": "sorted[int(round(q*(B-1)))], 0-based",
        "per_cond": per_cond,
        "sum_v015": float(sum15), "sum_v015_fraction": frac_or_none(sum15),
        "sum_v014": float(sum14), "sum_v014_fraction": frac_or_none(sum14),
        "delta": float(delta), "delta_fraction": frac_or_none(delta),
        "gate_delta_gt0": bool(gate_delta),
        "ci95_low": float(lo), "ci95_low_fraction": frac_or_none(lo),
        "ci95_high": float(hi), "ci95_high_fraction": frac_or_none(hi),
        "gate_ci_low_gt0": bool(gate_ci),
        "mcnemar_p_body": {"up": per_cond["p_body"]["up"],
                           "down": per_cond["p_body"]["down"],
                           "p_float": float(p_mc),
                           "p_fraction": frac_or_none(p_mc)},
        "mcnemar_selfcheck": sc, "mcnemar_selfcheck_pass": selfcheck_pass,
        "c1_pass": c1_pass,
        "verdict_word": "c1_pass" if c1_pass else "c1_fail",
    }
    dst = ROOT / "results/hf_adop1022_verdict_r1.json"
    dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items()
                      if k not in ("per_cond", "mcnemar_selfcheck")}, indent=2))
    print("per_cond:")
    for c in CONDS:
        d = per_cond[c]
        print(f"  {c:20s} n={d['n']:3d} v014 {d['surv_v014']:3d} "
              f"v015 {d['surv_v015']:3d} delta {d['delta']:+.4f} "
              f"up/down {d['up']}/{d['down']}")
    print("Saved ->", dst)
    return 0 if c1_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
