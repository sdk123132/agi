"""docs/1018 §7 statistics: exact paired tests + bootstrap CI on the band sum.

Outside-referee statistics only; the verdict is decided by the pre-registered
gates, not by these numbers. McNemar exact (two-sided) on the paired survival
flips, and a paired bootstrap over seeds (resampled independently per condition,
arm pairing preserved) for the 7-world sum delta.

Run: .venv/Scripts/python.exe scripts/_harvest_first_stats.py
"""
import sys, json, math, random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
CAND, BASE, MIRROR = "harvest_first", "v014", "explore_first"


def mcnemar_exact(up, down):
    n = up + down
    if n == 0:
        return 1.0
    k = min(up, down)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2.0 ** n)
    return min(1.0, 2.0 * tail)


def main():
    out = {}
    for off in (0, 3700000):
        d = json.loads((ROOT / f"results/harvest_first_7world_off{off}.json")
                       .read_text(encoding="utf-8"))
        rows = d["per_life"]
        tab = {}
        for c in CONDS:
            rs = [r for r in rows if r["cond"] == c]
            for a, b, tag in ((CAND, BASE, "hf_vs_v014"),
                              (CAND, MIRROR, "hf_vs_ef")):
                va = {r["seed"]: r["surv"] for r in rs if r["arm"] == a}
                vb = {r["seed"]: r["surv"] for r in rs if r["arm"] == b}
                up = sum(1 for s in va if va[s] > vb[s])
                dn = sum(1 for s in va if va[s] < vb[s])
                tab[f"{c}|{tag}"] = {"up": up, "down": dn,
                                     "p_exact": mcnemar_exact(up, dn)}
        # paired bootstrap on the sum of rates
        seeds = {c: sorted({r["seed"] for r in rows if r["cond"] == c})
                 for c in CONDS}
        surv = {(r["cond"], r["seed"], r["arm"]): r["surv"] for r in rows}
        rng = random.Random(20261112)
        B = 20000
        deltas = []
        for _ in range(B):
            s = 0.0
            for c in CONDS:
                ss = seeds[c]
                pick = [ss[rng.randrange(len(ss))] for _ in ss]
                s += (sum(surv[(c, x, CAND)] for x in pick)
                      - sum(surv[(c, x, BASE)] for x in pick)) / len(ss)
            deltas.append(s)
        deltas.sort()
        lo, hi = deltas[int(0.025 * B)], deltas[int(0.975 * B)]
        point = d["sums"][CAND] - d["sums"][BASE]
        out[str(off)] = {"sum_delta": point, "boot_ci95": [lo, hi],
                         "boot_frac_le_zero": sum(1 for x in deltas if x <= 0) / B,
                         "tests": tab}
        print(f"== offset {off} == sum delta {point:+.4f} "
              f"bootstrap95 [{lo:+.4f}, {hi:+.4f}] "
              f"P(delta<=0)={out[str(off)]['boot_frac_le_zero']:.5f}")
        for c in CONDS:
            t = tab[f"{c}|hf_vs_v014"]
            m = tab[f"{c}|hf_vs_ef"]
            print(f"  {c:20s} vs v014 up{t['up']:3d} down{t['down']:3d} "
                  f"p={t['p_exact']:.3g}   vs ef up{m['up']:3d} "
                  f"down{m['down']:3d} p={m['p_exact']:.3g}")
    dst = ROOT / "results/harvest_first_1018_stats.json"
    dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("Saved ->", dst)


if __name__ == "__main__":
    main()