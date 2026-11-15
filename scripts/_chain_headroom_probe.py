"""docs/929 self-correction probe: was the 927 "proxy" edge depletion-bound or headroom-bound?

docs/928 §0.1 claimed the small-gain FORAGE edges were proxying resource depletion with
body energy. This measures BOTH candidate causes at the same support anchors:

    gained = min(forage_energy_gain, resource remaining, max_energy - energy_after_passive)

Whichever term is smallest is the binding cause. Read-only on results/ and logs/.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_ENERGY = 100.0
PASSIVE = 1.0
TARGETS = {2190000: ("C05", "C26", "C59"), 2191000: ("C06", "C18")}


def main():
    out = {}
    for band, cids in TARGETS.items():
        data = json.loads(
            (ROOT / "results" / f"chain_certify_{band}_20261112.json").read_text(encoding="utf-8")
        )
        logs = {Path(l["log"]).name: l["log"] for l in data["lives"]}
        cache: dict[str, dict[int, dict]] = {}

        def record(name, step):
            if name not in cache:
                cache[name] = {
                    r["step"]: r
                    for r in map(json.loads, Path(logs[name]).read_text(encoding="utf-8").splitlines())
                }
            return cache[name].get(step)

        edges = {}
        for claim in data["chain"]["claims"]:
            if claim["id"] not in cids:
                continue
            energies, remainings, binding = [], [], {"headroom": 0, "remaining": 0, "gain_cap": 0}
            for a in claim["support"]:
                rec = record(Path(a["log"]).name, a["step"])
                if rec is None:
                    continue
                payload = rec["payload"]
                obs = payload.get("observation") or payload.get("post") or {}
                energy = obs["energy"]
                energies.append(energy)
                headroom = MAX_ENERGY - max(0.0, energy - PASSIVE)
                visible = obs.get("visible_resources") or []
                remaining = None
                if visible:
                    pos = obs["position"]
                    near = min(visible, key=lambda e: (e["x"] - pos[0]) ** 2 + (e["y"] - pos[1]) ** 2)
                    remaining = near.get("remaining_energy")
                    remainings.append(remaining)
                terms = {"headroom": headroom, "gain_cap": 25.0}
                if remaining is not None:
                    terms["remaining"] = remaining
                binding[min(terms, key=terms.get)] += 1
            if not energies:
                continue
            edges[claim["id"]] = {
                "when": claim["when"],
                "then": [claim["then"]["energy_lo"], claim["then"]["energy_hi"]],
                "n": len(energies),
                "energy_min": min(energies),
                "energy_median": statistics.median(energies),
                "energy_max": max(energies),
                "headroom_median": MAX_ENERGY - statistics.median(energies) + PASSIVE,
                "remaining_median": statistics.median(remainings) if remainings else None,
                "binding_cause_counts": binding,
            }
        out[str(band)] = edges

    dest = ROOT / "results" / "chain_headroom_probe_20261112.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    for band, edges in out.items():
        print(f"=== 927 band {band}")
        for cid, e in edges.items():
            print(f"  {cid:5s} {'/'.join(e['when']):28s} then {e['then']}  n={e['n']}")
            print(f"        energy min/med/max {e['energy_min']}/{e['energy_median']}/{e['energy_max']}"
                  f"  headroom_med {e['headroom_median']:.2f}  remaining_med {e['remaining_median']}")
            print(f"        binding cause: {e['binding_cause_counts']}")
    print("out:", dest)


if __name__ == "__main__":
    sys.exit(main())