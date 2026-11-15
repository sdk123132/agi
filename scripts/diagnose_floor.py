"""Floor-condition diagnosis (docs/74 §2): p_vision / p_body / p_scarcity.

Characterizes why survival is ~0 for BOTH arms (and path): death cause, energy
intake, forage success, spatial coverage, movement. Analysis-only.
Runs on the AC922; writes results/h1v2genfloor_diagnosis.json.
"""

from __future__ import annotations

import json
import math
import statistics
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULTS = PROJECT_ROOT / "results"
CONDITIONS = ("p_vision", "p_body", "p_scarcity")


def life(path: Path) -> dict:
    steps = 0
    alive = False
    att = succ = 0
    gained = 0.0
    move = 0
    positions = set()
    min_e = None
    end_e = 0.0
    end_i = 0.0
    with path.open(encoding="utf-8") as h:
        for line in h:
            if not line.strip():
                continue
            r = json.loads(line)
            et = r.get("event_type")
            if et == "reset":
                o = r["payload"]["observation"]
                min_e = float(o["energy"]); end_i = float(o["integrity"])
                continue
            if et != "step":
                continue
            steps += 1
            o = r["payload"]["observation"]
            pos = o["position"]
            positions.add((round(float(pos[0]), 1), round(float(pos[1]), 1)))
            a = r["payload"].get("action") or {}
            info = r["payload"].get("info") or {}
            if a.get("kind") == "move":
                move += 1
            elif a.get("kind") == "forage":
                att += 1
                if info.get("consumed_resource_id") is not None:
                    succ += 1
                    gained += float(info.get("energy_gained", 0.0) or 0.0)
            e = float(o["energy"])
            min_e = e if min_e is None else min(min_e, e)
            end_e = e; end_i = float(o["integrity"]); alive = bool(o.get("alive", False))
    if alive:
        cause = "survived"
    elif end_e <= 1e-6:
        cause = "starvation"
    elif end_i <= 1e-6:
        cause = "damage"
    else:
        cause = "other"
    return {"steps": steps, "survived": alive, "cause": cause, "att": att, "succ": succ,
            "energy": gained, "move": move, "cov": len(positions), "min_e": min_e}


def idx(directory: Path, pattern: str, ex) -> list[dict]:
    out = []
    for p in sorted(directory.glob(pattern)):
        if ex(p) is not None:
            out.append(life(p))
    return out


def agg(lives: list[dict]) -> dict:
    if not lives:
        return {"n": 0}
    att = sum(m["att"] for m in lives)
    suc = sum(m["succ"] for m in lives)
    return {
        "n": len(lives),
        "surv": sum(1 for m in lives if m["survived"]) / len(lives),
        "steps": statistics.fmean(m["steps"] for m in lives),
        "starv": sum(1 for m in lives if m["cause"] == "starvation"),
        "dmg": sum(1 for m in lives if m["cause"] == "damage"),
        "other": sum(1 for m in lives if m["cause"] == "other"),
        "energy": statistics.fmean(m["energy"] for m in lives),
        "succ_rate": (suc / att) if att else 0.0,
        "cov": statistics.fmean(m["cov"] for m in lives),
        "move": statistics.fmean(m["move"] for m in lives),
        "min_e": statistics.fmean(m["min_e"] for m in lives if m["min_e"] is not None),
    }


def main() -> int:
    report = {"conditions": {}}
    for c in CONDITIONS:
        arms = {
            "a_prime": agg(idx(RESULTS / f"h1v2gen_aprime_{c}", "target-*.jsonl", lambda p: 1)),
            "c_tr": agg(idx(RESULTS / f"h1v2gen_ctr_{c}", f"{c}_*.jsonl", lambda p: 1)),
            "path": agg(idx(RESULTS / f"h1v2genpath_{c}", f"{c}_*.jsonl", lambda p: 1)),
        }
        report["conditions"][c] = arms
        print(f"=== {c} ===")
        for name, v in arms.items():
            if v["n"] == 0:
                print(f"  {name:8s} missing"); continue
            print(f"  {name:8s} surv={v['surv']:.3f} steps={v['steps']:.1f} "
                  f"starv/dmg/oth={v['starv']}/{v['dmg']}/{v['other']} energy={v['energy']:.1f} "
                  f"succ={v['succ_rate']:.3f} cov={v['cov']:.0f} move={v['move']:.0f} minE={v['min_e']:.1f}", flush=True)
    (RESULTS / "h1v2genfloor_diagnosis.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote results/h1v2genfloor_diagnosis.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
