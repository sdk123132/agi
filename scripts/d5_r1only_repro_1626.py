"""docs/1626 -- D5 R1only adoption replication on TWO NEW independent bands.

Bands L 6600000-6600079 / M 6650000-6650079 (three-checked free; the original
candidates 6200000/6300000 were found occupied by docs/1238/1239 and abandoned).

Arms: A = base (both mechanisms off == v0.15, verified by 1621 gate1),
      B = R1only (R1 batch-bite on, R3 off), de-injected.
Frozen gate: net >= +1.5/80 on BOTH bands, no band < -1.5/80.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "inbox"))

from scripts.curiosity_exploration import HORIZON  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

import importlib.util
spec = importlib.util.spec_from_file_location(
    "sw", str(ROOT / "scripts" / "d5_sweep_1621.py"))
sw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sw)

OUT = ROOT / "results" / "d5_r1only_repro_1626.json"
BANDS = {"L": list(range(6600000, 6600080)),
         "M": list(range(6650000, 6650080))}
GATE = 1.5

assert HORIZON == 300


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    t0 = time.time()
    data = {}
    for b, seeds in BANDS.items():
        base_rows = [sw.run_one(s, 25, False, False) for s in seeds]
        r1_rows = [sw.run_one(s, 25, True, False) for s in seeds]
        base_rows.sort(key=lambda r: r["seed"])
        r1_rows.sort(key=lambda r: r["seed"])
        data[b] = {"base": base_rows, "R1only": r1_rows}
        bb = {r["seed"]: r for r in base_rows}
        vv = {r["seed"]: r for r in r1_rows}
        g = sum(1 for s in seeds if vv[s]["surv"] and not bb[s]["surv"])
        l = sum(1 for s in seeds if bb[s]["surv"] and not vv[s]["surv"])
        print(f"band{b} base_alive={sum(r['surv'] for r in base_rows)} "
              f"R1_alive={sum(r['surv'] for r in r1_rows)} "
              f"gained={g} lost={l} net={g-l:+d} "
              f"per80={(g-l)*80.0/len(seeds):+.2f} [{time.time()-t0:.0f}s]",
              flush=True)

    stats = {}
    for b in BANDS:
        bb = {r["seed"]: r for r in data[b]["base"]}
        vv = {r["seed"]: r for r in data[b]["R1only"]}
        seeds = sorted(bb)
        g = sum(1 for s in seeds if vv[s]["surv"] and not bb[s]["surv"])
        l = sum(1 for s in seeds if bb[s]["surv"] and not vv[s]["surv"])
        stats[b] = {"n": len(seeds), "gained": g, "lost": l, "net": g - l,
                    "net_per_80": (g - l) * 80.0 / len(seeds),
                    "base_alive": sum(bb[s]["surv"] for s in seeds),
                    "r1_alive": sum(vv[s]["surv"] for s in seeds),
                    "r1_blocks": sum(vv[s]["r1_blocks"] for s in seeds)}

    pass_b = [b for b in BANDS if stats[b]["net_per_80"] >= GATE]
    neg_b = [b for b in BANDS if stats[b]["net_per_80"] < -GATE]
    if len(pass_b) == 2 and not neg_b:
        verdict = "S1_repro_two_bands"
    elif len(pass_b) == 1:
        verdict = "S1_repro_one_band"
    else:
        verdict = "S1_repro_fail"

    payload = {
        "docs": "1626", "prereg": "docs/1626",
        "authorization": "D-2026-11-17-03 item 1",
        "bands": {k: [v[0], v[-1]] for k, v in BANDS.items()},
        "gate_per_80_frozen": GATE, "stats": stats,
        "pass_bands": pass_b, "neg_bands": neg_b, "verdict": verdict,
        "elapsed_s": round(time.time() - t0, 1), "rows": data,
        "limits": "two NEW independent bands (hard rule 3); de-injected R1only; "
                  "adoption form is default-off optional component, NOT a switch "
                  "of the v0.16 main-line baseline; margin of 1623 (+1.70) over "
                  "gate (1.5) is below the 1-life resolution (1.25/80) => this "
                  "replication was pre-declared high-risk",
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())