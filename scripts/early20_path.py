"""C-TR+AG-path early20 protection quartet (docs/62 §4) vs C-TR and A'.

Mirrors analyze_h1v2gen.life_metrics_from_records exactly: first 20 step events,
truncated at death; forage_success = #steps with energy_gained>0; energy_gained =
sum; energy_spent = sum of energy decreases; damage_events = #integrity drops.
Reads only the first ~21 events per log, so it is fast. Runs on the AC922.
Writes results/h1v2genpath_early20.json.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULTS = PROJECT_ROOT / "results"
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))
from scripts.episodic_action_probe import paired_bootstrap_ci  # noqa: E402

CONDITIONS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
              "p_hazard", "p_body", "p_scarcity")
WINDOW = 20


def life(path: Path) -> dict:
    steps = 0
    prev_e = None
    prev_i = None
    gained = []
    spent = 0.0
    dmg = 0
    with path.open(encoding="utf-8") as h:
        for line in h:
            if not line.strip():
                continue
            r = json.loads(line)
            et = r.get("event_type")
            o = r["payload"]["observation"]
            e = float(o["energy"]); i = float(o["integrity"])
            if et == "reset":
                prev_e, prev_i = e, i
                continue
            if et != "step":
                continue
            steps += 1
            if steps <= WINDOW:
                gained.append(float((r["payload"].get("info") or {}).get("energy_gained", 0.0) or 0.0))
                if prev_e is not None and e < prev_e:
                    spent += prev_e - e
                if prev_i is not None and i < prev_i:
                    dmg += 1
            prev_e, prev_i = e, i
            if steps >= WINDOW:
                break
    return {"forage_success": sum(1 for g in gained if g > 0.0),
            "energy_gained": sum(gained), "energy_spent": spent,
            "damage_events": dmg, "window_steps": steps}


def load(directory: Path, c: str, target: bool) -> dict[int, dict]:
    pat = "target-*.jsonl" if target else f"{c}_*.jsonl"
    out = {}
    for p in sorted(directory.glob(pat)):
        try:
            seed = int(p.stem.split("-", 1)[1]) if target else int(p.stem.rsplit("_", 1)[1])
        except ValueError:
            continue
        out[seed] = life(p)
    return out


def cmp(base: dict, other: dict, key: str) -> dict:
    seeds = sorted(set(base) & set(other))
    d = [other[s][key] - base[s][key] for s in seeds]
    lo, hi = paired_bootstrap_ci(d)
    return {"mean": statistics.fmean(d) if d else 0.0, "ci95": [lo, hi], "n": len(seeds)}


def main() -> int:
    report = {"window": WINDOW, "conditions": {}}
    for c in CONDITIONS:
        p = load(RESULTS / f"h1v2genpath_{c}", c, False)
        ctr = load(RESULTS / f"h1v2gen_ctr_{c}", c, False)
        ap = load(RESULTS / f"h1v2gen_aprime_{c}", c, True)
        if not (p and ctr and ap):
            print(f"{c}: missing path={len(p)} ctr={len(ctr)} ap={len(ap)}")
            continue
        cells = {}
        for k in ("forage_success", "energy_gained", "energy_spent", "damage_events"):
            cells[k] = {"path_minus_c_tr": cmp(ctr, p, k), "path_minus_a_prime": cmp(ap, p, k),
                        "means": {a: statistics.fmean(m[k] for m in arm.values())
                                  for a, arm in (("path", p), ("c_tr", ctr), ("a_prime", ap))}}
        report["conditions"][c] = cells
        print(f"[{c}]", flush=True)
        for k, v in cells.items():
            a = v["path_minus_c_tr"]; b = v["path_minus_a_prime"]
            print(f"  {k:14s} means P/C/A {v['means']['path']:.2f}/{v['means']['c_tr']:.2f}/{v['means']['a_prime']:.2f} "
                  f"| P-C {a['mean']:+.2f}[{a['ci95'][0]:+.2f},{a['ci95'][1]:+.2f}] "
                  f"| P-A {b['mean']:+.2f}[{b['ci95'][0]:+.2f},{b['ci95'][1]:+.2f}]", flush=True)
    (RESULTS / "h1v2genpath_early20.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote results/h1v2genpath_early20.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
