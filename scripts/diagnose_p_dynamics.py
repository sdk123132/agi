"""p_dynamics confirmed-failure diagnosis (docs/62 §7 formal: C-TR 65 surv vs A' 115).

Mines the existing p_dynamics logs (both arms, 1100 seeds) for the energy/forage
mechanism behind C-TR's earlier starvation. Stdlib only. Prints a summary and
writes results/h1v2gen_p_dynamics_diagnosis.json.
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULTS = PROJECT_ROOT / "results"
COND = "p_dynamics"


def life(path: Path) -> dict:
    prev_integ = None
    steps = 0
    alive = False
    forage_attempts = 0
    forage_success = 0
    move_steps = 0
    energy_gained = 0.0
    first_success = None
    min_energy = None
    end_energy = 0.0
    end_integ = 0.0
    with path.open(encoding="utf-8") as h:
        for line in h:
            if not line.strip():
                continue
            r = json.loads(line)
            et = r.get("event_type")
            obs = r["payload"]["observation"]
            integ = float(obs["integrity"])
            if et == "reset":
                prev_integ = integ
                min_energy = float(obs["energy"])
                continue
            if et != "step":
                continue
            steps += 1
            kind = (r["payload"].get("action") or {}).get("kind")
            info = r["payload"].get("info") or {}
            if kind == "forage":
                forage_attempts += 1
                if info.get("consumed_resource_id") is not None:
                    forage_success += 1
                    if first_success is None:
                        first_success = steps
                    energy_gained += float(info.get("energy_gained", 0.0) or 0.0)
            elif kind == "move":
                move_steps += 1
            e = float(obs["energy"])
            min_energy = e if min_energy is None else min(min_energy, e)
            end_energy = e
            end_integ = integ
            alive = bool(obs.get("alive", False))
    if alive:
        cause = "survived"
    elif end_energy <= 1e-6:
        cause = "starvation"
    elif end_integ <= 1e-6:
        cause = "damage"
    else:
        cause = "other"
    return {
        "steps": steps, "survived": alive, "cause": cause,
        "forage_attempts": forage_attempts, "forage_success": forage_success,
        "move_steps": move_steps, "energy_gained": energy_gained,
        "first_success": first_success, "min_energy": min_energy,
        "end_energy": end_energy,
    }


def index(directory: Path, pattern: str, seedf) -> dict[int, dict]:
    out = {}
    for p in sorted(directory.glob(pattern)):
        out[seedf(p)] = life(p)
    return out


def agg(lives: list[dict]) -> dict:
    n = len(lives)
    causes = {}
    for m in lives:
        causes[m["cause"]] = causes.get(m["cause"], 0) + 1
    attempts = sum(m["forage_attempts"] for m in lives)
    success = sum(m["forage_success"] for m in lives)
    return {
        "n": n,
        "survival_rate": sum(1 for m in lives if m["survived"]) / n,
        "mean_steps": statistics.fmean(m["steps"] for m in lives),
        "causes": causes,
        "forage_attempts": attempts,
        "forage_success": success,
        "forage_success_rate": (success / attempts) if attempts else 0.0,
        "mean_energy_gained": statistics.fmean(m["energy_gained"] for m in lives),
        "mean_first_success": statistics.fmean(
            [m["first_success"] for m in lives if m["first_success"] is not None]) if any(
            m["first_success"] is not None for m in lives) else None,
        "mean_move_steps": statistics.fmean(m["move_steps"] for m in lives),
    }


def main() -> int:
    a = index(RESULTS / f"h1v2gen_aprime_{COND}", "target-*.jsonl", lambda p: int(p.stem.split("-", 1)[1]))
    c = index(RESULTS / f"h1v2gen_ctr_{COND}", f"{COND}_*.jsonl", lambda p: int(p.stem.rsplit("_", 1)[1]))
    seeds = sorted(set(a) & set(c))
    report = {"condition": COND, "n_pairs": len(seeds),
              "c_tr": agg([c[s] for s in seeds]), "a_prime": agg([a[s] for s in seeds])}

    # paired survival combos
    combos = {}
    for s in seeds:
        key = f"ctr_{'surv' if c[s]['survived'] else 'die'}_ap_{'surv' if a[s]['survived'] else 'die'}"
        combos[key] = combos.get(key, 0) + 1
    report["survival_combos"] = combos

    # the smoking gun: seeds where A' survived but C-TR died
    only_ctr_died = [s for s in seeds if a[s]["survived"] and not c[s]["survived"]]
    report["ctr_only_deaths_n"] = len(only_ctr_died)
    if only_ctr_died:
        def ar(lives):
            att = sum(m["forage_attempts"] for m in lives)
            suc = sum(m["forage_success"] for m in lives)
            return {
                "mean_steps": statistics.fmean(m["steps"] for m in lives),
                "forage_success_rate": (suc / att) if att else 0.0,
                "mean_energy_gained": statistics.fmean(m["energy_gained"] for m in lives),
                "mean_forage_success": statistics.fmean(m["forage_success"] for m in lives),
                "mean_move_steps": statistics.fmean(m["move_steps"] for m in lives),
                "mean_min_energy": statistics.fmean(m["min_energy"] for m in lives),
                "causes": {k: sum(1 for m in lives if m["cause"] == k) for k in set(m["cause"] for m in lives)},
            }
        report["ctr_only_deaths"] = {
            "c_tr": ar([c[s] for s in only_ctr_died]),
            "a_prime": ar([a[s] for s in only_ctr_died]),
        }

    print("=== p_dynamics aggregate (n=%d) ===" % len(seeds))
    for arm in ("c_tr", "a_prime"):
        v = report[arm]
        print(f"{arm:8s} surv={v['survival_rate']:.3f} steps={v['mean_steps']:.1f} "
              f"forage_succ={v['forage_success_rate']:.3f} egy={v['mean_energy_gained']:.1f} "
              f"move={v['mean_move_steps']:.1f} causes={v['causes']}")
    print("survival combos:", combos)
    print(f"=== seeds where A' survived but C-TR died: {len(only_ctr_died)} ===")
    if only_ctr_died:
        d = report["ctr_only_deaths"]
        print(" C-TR :", {k: round(x, 3) if isinstance(x, float) else x for k, x in d["c_tr"].items()})
        print(" A'   :", {k: round(x, 3) if isinstance(x, float) else x for k, x in d["a_prime"].items()})
    (RESULTS / "h1v2gen_p_dynamics_diagnosis.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote results/h1v2gen_p_dynamics_diagnosis.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
