"""Descriptive re-analysis of the docs/1014 two-band artifacts (no new worlds).

The aggregate means said "fewer moves, less intake, earlier death, yet more
survivors", which is only possible if the population is bimodal. This splits
every p_body life into survivors / deaths and prices each life with the world's
own arithmetic: burn = passive*T + (move-passive)*M, in = initial + gained.

Reads results/lanes_7world_off{0,3400000}.json only. No agent is run.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PASSIVE, MOVE, INIT = 1.5, 2.0, 50.0
ARMS = ("v014", "lanes", "lanes_nearest")


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def quant(xs, q):
    if not xs:
        return float("nan")
    s = sorted(xs)
    i = min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))
    return s[i]


out = {}
for off in (0, 3400000):
    d = json.load(open(ROOT / f"results/lanes_7world_off{off}.json", encoding="utf-8"))
    rows = [r for r in d["per_life"] if r["cond"] == "p_body"]
    per_arm = {}
    for a in ARMS:
        rs = [r for r in rows if r["arm"] == a]
        for r in rs:
            r["burn"] = PASSIVE * r["death_step"] + (MOVE - PASSIVE) * r["moves"]
            r["ein"] = INIT + r["gained"]
            r["margin"] = r["ein"] - r["burn"]
        sv = [r for r in rs if r["surv"]]
        dt = [r for r in rs if not r["surv"]]
        per_arm[a] = {
            "n": len(rs), "n_surv": len(sv),
            "survivors": {
                "moves": mean([r["moves"] for r in sv]),
                "gained": mean([r["gained"] for r in sv]),
                "margin": mean([r["margin"] for r in sv]),
                "coverage_end": mean([r["coverage_end"] for r in sv]),
                "discovered": mean([r["discovered"] for r in sv]),
            },
            "deaths": {
                "moves": mean([r["moves"] for r in dt]),
                "gained": mean([r["gained"] for r in dt]),
                "death_step": mean([r["death_step"] for r in dt]),
                "death_q10": quant([r["death_step"] for r in dt], 0.10),
                "death_q50": quant([r["death_step"] for r in dt], 0.50),
                "death_q90": quant([r["death_step"] for r in dt], 0.90),
                "coverage_end": mean([r["coverage_end"] for r in dt]),
                "discovered": mean([r["discovered"] for r in dt]),
                "n_moves_over_100": sum(1 for r in dt if r["moves"] > 100),
                "n_died_after_250": sum(1 for r in dt if r["death_step"] >= 250),
            },
            "all": {
                "n_moves_over_100": sum(1 for r in rs if r["moves"] > 100),
                "moves_q50": quant([r["moves"] for r in rs], 0.5),
                "gained_per_move": mean(
                    [r["gained"] / r["moves"] for r in rs if r["moves"]]
                ),
            },
        }
    out[str(off)] = per_arm

for off, per_arm in out.items():
    print(f"=== p_body offset {off} ===")
    for a in ARMS:
        r = per_arm[a]
        s, t, al = r["survivors"], r["deaths"], r["all"]
        print(f"{a:14s} surv {r['n_surv']:2d}/{r['n']}")
        print(f"   survivors: moves {s['moves']:.1f} gained {s['gained']:.1f} "
              f"margin {s['margin']:.1f} cov {s['coverage_end']:.3f} "
              f"disc {s['discovered']:.1f}")
        print(f"   deaths   : moves {t['moves']:.1f} gained {t['gained']:.1f} "
              f"T {t['death_step']:.1f} (q10 {t['death_q10']:.0f} "
              f"q50 {t['death_q50']:.0f} q90 {t['death_q90']:.0f}) "
              f"cov {t['coverage_end']:.3f} disc {t['discovered']:.1f}")
        print(f"   deaths over-budget moves {t['n_moves_over_100']}, "
              f"died>=250 {t['n_died_after_250']}; "
              f"all over-100 {al['n_moves_over_100']}, "
              f"moves_q50 {al['moves_q50']:.0f}, "
              f"gained/move {al['gained_per_move']:.2f}")
    print()

dst = ROOT / "results/pbody_survival_conditioned_1014.json"
dst.write_text(json.dumps({"source": "lanes_7world_off{0,3400000}.json",
                           "pricing": {"passive": PASSIVE, "move": MOVE,
                                       "initial": INIT},
                           "p_body": out}, indent=2), encoding="utf-8")
print("Saved ->", dst)