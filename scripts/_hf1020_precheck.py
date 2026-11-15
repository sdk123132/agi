"""Pre-check for docs/1020 (feasibility triple), computed ONLY from already-stored
docs/1019 artifacts -- no new worlds are run here.

Question it sizes: on loose worlds harvest_first raises survival while the
survivor mean end-energy does not rise. Is that a COMPOSITION effect (the newly
saved lives are marginal and drag the mean down) or a genuine per-life failure?

The 2x2 paired partition is exact algebra, not a statistic:
  hf_survivor_mean = (n11*mean11_hf + n01*mean01_hf) / (n11 + n01)
so the "both survive" stratum isolates the per-life change from the composition
change. Also reports SDs (resolution) and floor cells.

Run: .venv/Scripts/python.exe scripts/_hf1020_precheck.py
"""
import json, math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BANDS = (0, 3700000, 3800000)
CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
ARMS = ("v014", "harvest_first")


def load(off):
    d = json.load(open(ROOT / f"results/harvest_first_confirm_off{off}.json",
                       encoding="utf-8"))
    tab = {}
    for r in d["per_life"]:
        if r["arm"] in ARMS:
            tab[(r["cond"], r["seed"], r["arm"])] = r
    return tab


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def sd(xs):
    if len(xs) < 2:
        return float("nan")
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def main():
    out = {}
    for off in BANDS:
        tab = load(off)
        per = {}
        for c in CONDS:
            seeds = sorted({k[1] for k in tab if k[0] == c})
            both, only_a, only_b, neither = [], [], [], []
            for s in seeds:
                a, b = tab[(c, s, "v014")], tab[(c, s, "harvest_first")]
                if a["surv"] and b["surv"]:
                    both.append((a, b))
                elif a["surv"]:
                    only_a.append((a, b))
                elif b["surv"]:
                    only_b.append((a, b))
                else:
                    neither.append((a, b))
            ea11 = [a["end_energy"] for a, b in both]
            eb11 = [b["end_energy"] for a, b in both]
            d11 = [y - x for x, y in zip(ea11, eb11)]
            e01 = [b["end_energy"] for a, b in only_b]
            e10 = [a["end_energy"] for a, b in only_a]
            # exact reconstruction check of the survivor mean
            na, nb = len(both) + len(only_a), len(both) + len(only_b)
            rec_a = (sum(ea11) + sum(e10)) / na if na else float("nan")
            rec_b = (sum(eb11) + sum(e01)) / nb if nb else float("nan")
            all_a = [a["end_energy"] for a, b in both + only_a]
            all_b = [b["end_energy"] for a, b in both + only_b]
            per[c] = {
                "n": len(seeds),
                "n11": len(both), "n10_v014_only": len(only_a),
                "n01_hf_only": len(only_b), "n00": len(neither),
                "both_mean_v014": mean(ea11), "both_mean_hf": mean(eb11),
                "both_paired_delta": mean(d11), "both_delta_sd": sd(d11),
                "both_delta_up": sum(1 for x in d11 if x > 0),
                "both_delta_down": sum(1 for x in d11 if x < 0),
                "hf_only_mean_endE": mean(e01), "hf_only_sd": sd(e01),
                "v014_only_mean_endE": mean(e10),
                "survivor_mean_v014": mean(all_a), "survivor_mean_hf": mean(all_b),
                "survivor_mean_delta": mean(all_b) - mean(all_a),
                "reconstruct_v014": rec_a, "reconstruct_hf": rec_b,
                "reconstruct_ok": (na == 0 or abs(rec_a - mean(all_a)) < 1e-9)
                                  and (nb == 0 or abs(rec_b - mean(all_b)) < 1e-9),
                "both_intake_v014": mean([a["gained"] for a, b in both]),
                "both_intake_hf": mean([b["gained"] for a, b in both]),
                "both_moves_v014": mean([a["moves_total"] for a, b in both]),
                "both_moves_hf": mean([b["moves_total"] for a, b in both]),
                "both_bites_v014": mean([a["bites"] for a, b in both]),
                "both_bites_hf": mean([b["bites"] for a, b in both]),
                "hf_only_moves": mean([b["moves_total"] for a, b in only_b]),
                "hf_only_intake": mean([b["gained"] for a, b in only_b]),
                "hf_only_deathstep_v014": mean([a["death_step"] for a, b in only_b]),
            }
        out[str(off)] = per

    print("=== docs/1020 pre-check: survivor composition partition (stored data) ===")
    for c in CONDS:
        print(f"\n-- {c}")
        print(f"{'band':>9} {'n11':>4} {'n10':>4} {'n01':>4} "
              f"{'both_dE':>9} {'sd':>7} {'up/dn':>7} "
              f"{'hfonlyE':>8} {'surv_dE':>9} {'ok':>4}")
        for off in BANDS:
            p = out[str(off)][c]
            print(f"{off:>9} {p['n11']:>4} {p['n10_v014_only']:>4} "
                  f"{p['n01_hf_only']:>4} {p['both_paired_delta']:>9.3f} "
                  f"{p['both_delta_sd']:>7.2f} "
                  f"{str(p['both_delta_up'])+'/'+str(p['both_delta_down']):>7} "
                  f"{p['hf_only_mean_endE']:>8.2f} "
                  f"{p['survivor_mean_delta']:>9.3f} "
                  f"{str(p['reconstruct_ok']):>4}")
    dst = ROOT / "results/hf1020_precheck.json"
    dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("\nSaved ->", dst)


if __name__ == "__main__":
    main()