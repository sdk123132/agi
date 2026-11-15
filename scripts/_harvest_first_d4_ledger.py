"""docs/1019 D4 descriptive ledger: does the p_body story transfer to loose worlds?

For p_resource_layout and p_body survivors on all three bands, decompose the
change in end energy into (intake change) + (travel saving), using each world's
OWN costs read from perturbed_world (never assumed). Also reports the death-side
distribution, because a mean-margin story cannot explain a survival gain when
the mean margin does not rise.

Descriptive only. D4's verdict is decided by docs/1019 §3.2, not by this file.

Run: .venv/Scripts/python.exe scripts/_harvest_first_d4_ledger.py
"""
import sys, json, statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from viability_agi.perturbations import perturbed_world, SEED_BANDS

OFFS = (0, 3700000, 3800000)
CONDS = ("p_resource_layout", "p_body")
CAND, BASE = "harvest_first", "v014"
T = 300.0


def main():
    costs = {}
    for c in CONDS:
        cfg = perturbed_world(c, SEED_BANDS[c][0])
        costs[c] = (cfg.passive_energy_cost, cfg.move_energy_cost,
                    cfg.initial_energy)
    out = {"costs": {c: dict(passive=p, move=m, init=i)
                     for c, (p, m, i) in costs.items()}, "bands": {}}
    for off in OFFS:
        d = json.loads((ROOT / f"results/harvest_first_confirm_off{off}.json")
                       .read_text(encoding="utf-8"))
        rows = d["per_life"]
        band = {}
        for c in CONDS:
            p, m, ini = costs[c]
            cell = {}
            for a in (BASE, CAND):
                x = d["conds"][c][a]
                rs = [r for r in rows if r["cond"] == c and r["arm"] == a]
                sv = [r for r in rs if r["surv"] == 1]
                dd = [r for r in rs if r["surv"] == 0]
                cell[a] = {
                    "surv": x["surv"], "n_survivors": len(sv),
                    "survivor_moves": x["survivor_mean_moves_total"],
                    "survivor_explore": x["survivor_mean_moves_explore"],
                    "survivor_gained": x["survivor_mean_gained"],
                    "survivor_endE": x["survivor_mean_end_energy"],
                    "ledger_check": ini + x["survivor_mean_gained"]
                                    - (p * T + m * x["survivor_mean_moves_total"])
                                    - x["survivor_mean_end_energy"],
                    "deaths": len(dd),
                    "death_step_mean": statistics.fmean([r["death_step"] for r in dd]) if dd else None,
                    "death_step_median": statistics.median([r["death_step"] for r in dd]) if dd else None,
                    "death_gained_mean": statistics.fmean([r["gained"] for r in dd]) if dd else None,
                    "death_moves_mean": statistics.fmean([r["moves_total"] for r in dd]) if dd else None,
                    "death_explore_mean": statistics.fmean([r["moves_explore"] for r in dd]) if dd else None,
                    "death_cov_mean": statistics.fmean([r["coverage_end"] for r in dd]) if dd else None,
                }
            b, h = cell[BASE], cell[CAND]
            d_gained = h["survivor_gained"] - b["survivor_gained"]
            d_moves = h["survivor_moves"] - b["survivor_moves"]
            cell["trade"] = {
                "delta_intake": d_gained,
                "delta_moves": d_moves,
                "travel_saving_energy": -d_moves * m,
                "net_energy": d_gained - d_moves * m,
                "delta_endE": h["survivor_endE"] - b["survivor_endE"],
                "delta_surv": h["surv"] - b["surv"],
            }
            band[c] = cell
            t = cell["trade"]
            print(f"off{off:<8d} {c:18s} surv {b['surv']:2d}->{h['surv']:2d} "
                  f"| survivor intake {b['survivor_gained']:7.2f}->"
                  f"{h['survivor_gained']:7.2f} ({t['delta_intake']:+7.2f}) "
                  f"moves {b['survivor_moves']:6.2f}->{h['survivor_moves']:6.2f} "
                  f"| travel saved {t['travel_saving_energy']:+7.2f} "
                  f"net {t['net_energy']:+6.2f} endE {t['delta_endE']:+6.2f} "
                  f"| ledger {b['ledger_check']:+.4f}/{h['ledger_check']:+.4f}")
            print(f"    deaths {b['deaths']:2d}->{h['deaths']:2d} "
                  f"death_step mean {b['death_step_mean']:.1f}->"
                  f"{h['death_step_mean']:.1f} median "
                  f"{b['death_step_median']:.1f}->{h['death_step_median']:.1f} "
                  f"| dead-life intake {b['death_gained_mean']:.1f}->"
                  f"{h['death_gained_mean']:.1f} moves "
                  f"{b['death_moves_mean']:.1f}->{h['death_moves_mean']:.1f} "
                  f"explore {b['death_explore_mean']:.1f}->"
                  f"{h['death_explore_mean']:.1f} cov "
                  f"{b['death_cov_mean']:.3f}->{h['death_cov_mean']:.3f}")
        out["bands"][str(off)] = band
    dst = ROOT / "results/harvest_first_1019_d4_ledger.json"
    dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("Saved ->", dst)


if __name__ == "__main__":
    main()