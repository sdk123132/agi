"""H1-v2 seven-condition profile attribution (docs/62 §7 formal result).

Explains the mechanical verdict by decomposing each arm's lives:
  * death cause: starvation (end energy ~0) vs damage (end integrity ~0) vs other;
  * energy economics: realized energy gained, forage-success steps, resources consumed;
  * end-state: mean end energy / integrity.

One pass over both arms' episode logs; stdlib only. Output:
results/h1v2gen_profile_attribution.json
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULTS = PROJECT_ROOT / "results"

CONDITIONS = {
    "clean": ("h1v2gen_aprime_clean", "h1v2gen_ctr_clean"),
    "p_resource_layout": ("h1v2gen_aprime_p_resource_layout", "h1v2gen_ctr_p_resource_layout"),
    "p_dynamics": ("h1v2gen_aprime_p_dynamics", "h1v2gen_ctr_p_dynamics"),
    "p_vision": ("h1v2gen_aprime_p_vision", "h1v2gen_ctr_p_vision"),
    "p_hazard": ("h1v2gen_aprime_p_hazard", "h1v2gen_ctr_p_hazard"),
    "p_body": ("h1v2gen_aprime_p_body", "h1v2gen_ctr_p_body"),
    "p_scarcity": ("h1v2gen_aprime_p_scarcity", "h1v2gen_ctr_p_scarcity"),
}


def life_metrics(path: Path) -> dict:
    prev_integrity = None
    steps = 0
    damage = 0
    energy_gained = 0.0
    forage_steps = 0
    resources = 0
    end_energy = 0.0
    end_integrity = 0.0
    alive = False
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            rec = json.loads(line)
            et = rec.get("event_type")
            obs = rec["payload"]["observation"]
            integrity = float(obs["integrity"])
            if et == "reset":
                prev_integrity = integrity
                continue
            if et != "step":
                continue
            steps += 1
            damage += int(integrity < prev_integrity)
            prev_integrity = integrity
            info = rec["payload"].get("info", {}) or {}
            gained = float(info.get("energy_gained", 0.0) or 0.0)
            energy_gained += gained
            if gained > 0:
                forage_steps += 1
            if info.get("consumed_resource_id") is not None:
                resources += 1
            end_energy = float(obs["energy"])
            end_integrity = integrity
            alive = bool(obs.get("alive", False))
    if steps == 0:
        return None
    if alive:
        cause = "survived"
    elif end_energy <= 1e-6:
        cause = "starvation"
    elif end_integrity <= 1e-6:
        cause = "damage"
    else:
        cause = "other"
    return {
        "steps": steps, "survived": alive, "damage_events": damage,
        "energy_gained": energy_gained, "forage_steps": forage_steps,
        "resources": resources, "end_energy": end_energy,
        "end_integrity": end_integrity, "cause": cause,
    }


def summarize(directory: Path, pattern: str) -> dict:
    lives = []
    for path in sorted(directory.glob(pattern)):
        m = life_metrics(path)
        if m:
            lives.append(m)
    n = len(lives)
    if n == 0:
        return {"n": 0}
    causes = {}
    for m in lives:
        causes[m["cause"]] = causes.get(m["cause"], 0) + 1
    return {
        "n": n,
        "survived": sum(1 for m in lives if m["survived"]),
        "survival_rate": sum(1 for m in lives if m["survived"]) / n,
        "mean_steps": statistics.fmean(m["steps"] for m in lives),
        "starvation": causes.get("starvation", 0),
        "damage_death": causes.get("damage", 0),
        "other_death": causes.get("other", 0),
        "mean_energy_gained": statistics.fmean(m["energy_gained"] for m in lives),
        "mean_forage_steps": statistics.fmean(m["forage_steps"] for m in lives),
        "mean_resources": statistics.fmean(m["resources"] for m in lives),
        "mean_damage_events": statistics.fmean(m["damage_events"] for m in lives),
        "mean_end_energy": statistics.fmean(m["end_energy"] for m in lives),
        "mean_end_integrity": statistics.fmean(m["end_integrity"] for m in lives),
    }


def main() -> int:
    out = {"what": "docs/62 seven-condition profile attribution (death cause + energy economics)",
           "conditions": {}}
    for cond, (a_dir, c_dir) in CONDITIONS.items():
        ap = summarize(RESULTS / a_dir, "target-*.jsonl")
        ct = summarize(RESULTS / c_dir, f"{cond}_*.jsonl")
        out["conditions"][cond] = {"a_prime": ap, "c_tr": ct}
        if ap["n"] == 0 or ct["n"] == 0:
            print(f"{cond}: missing logs (A'={ap['n']}, C-TR={ct['n']})")
            continue
        print(f"[{cond}] surv C-TR {ct['survival_rate']:.3f} vs A' {ap['survival_rate']:.3f} | "
              f"steps {ct['mean_steps']:.1f} vs {ap['mean_steps']:.1f} | "
              f"starve C-TR {ct['starvation']} A' {ap['starvation']} | "
              f"dmgdeath C-TR {ct['damage_death']} A' {ap['damage_death']} | "
              f"forage_steps {ct['mean_forage_steps']:.1f} vs {ap['mean_forage_steps']:.1f} | "
              f"egy_gain {ct['mean_energy_gained']:.1f} vs {ap['mean_energy_gained']:.1f}", flush=True)
    (RESULTS / "h1v2gen_profile_attribution.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote results/h1v2gen_profile_attribution.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
