"""docs/250: correct docs/244's free-gap table (AL45/48/50 were missing) and verify
the two candidate bands for the combo_mp mainline registration.

docs/244 claimed 973080-974999 was free; AL45 case A/B actually consumed
974000-974079, 974300-974379, 974500-974539, 974700-974739. This rebuilds the
merged ledge with those segments and re-checks the candidates.

output: results/band_ledger_merged_v2_20261107.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from _scratch_244_band_ledger import EXTRA, load, merge  # noqa: E402

AL45_SEGMENTS = [
    (974000, 974079, "AL45 case A band A1 (combo_mp, 80 seeds)"),
    (974300, 974379, "AL45 case A band A2 (combo_mp, 80 seeds)"),
    (974500, 974539, "AL45 case B band B1 (gateoff, 40 seeds)"),
    (974700, 974739, "AL45 case B band B2 (gateoff, 40 seeds)"),
    (973100, 973179, "docs/201 uv5 candidate segment (avoided by AL45)"),
]

CANDIDATES = [(973200, 973279), (973280, 973359)]


def main() -> int:
    segs = []
    al20 = load("algo_lab/results/uv4/al20_seed_audit.json")
    for s in al20["consumed_segments"]:
        segs.append((int(s["start"]), int(s["end"]), "AL20 base ledger"))
    al30 = load("algo_lab/results/al30/al30_seed_audit.json")
    for s in al30["post_ledger_segments"]:
        segs.append((int(s["start"]), int(s["end"]), "AL30 post ledger"))
    segs.extend(EXTRA)
    segs.extend(AL45_SEGMENTS)

    reg = load("results/band_registry_20261107_v2.json")["declared_bands"]
    for b in sorted(int(k) for k in reg):
        if 900000 <= b <= 999999:
            segs.append((b, b + 499, f"registry base {b} (+499)"))

    merged = merge(segs)

    gaps = []
    prev = 899999
    for lo, hi, _ in merged:
        if hi < 900000 or lo > 999999:
            continue
        if lo - prev - 1 >= 80:
            gaps.append({"start": prev + 1, "end": lo - 1, "size": lo - prev - 1})
        prev = max(prev, hi)
    if prev < 999999:
        gaps.append({"start": prev + 1, "end": 999999, "size": 999999 - prev})

    checks = {}
    for lo, hi in CANDIDATES:
        hit = [(a, b, s) for a, b, s in merged if not (b < lo or a > hi)]
        checks[f"{lo}-{hi}"] = {"free": not hit,
                                "overlaps": [{"start": a, "end": b, "why": s[:80]}
                                             for a, b, s in hit]}

    old_free = {"973080-974999": "claimed free by docs/244"}
    payload = {
        "purpose": "correct docs/244 after AL45/48/50 segments were found",
        "registry": "docs/250",
        "correction": ("docs/244 reported 973080-974999 as free; AL45 consumed "
                       "974000-974079, 974300-974379, 974500-974539, 974700-974739"),
        "old_claim": old_free,
        "merged_segments": len(merged),
        "free_gaps_900k_999k_min80": gaps,
        "candidates": checks,
        "note": "no band is registered by this file",
    }
    out = ROOT / "results" / "band_ledger_merged_v2_20261107.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print("merged", len(merged))
    print("gaps near 973-975:",
          [(g["start"], g["end"], g["size"]) for g in gaps
           if 972000 <= g["start"] <= 976000][:8])
    for k, v in checks.items():
        print(k, "FREE" if v["free"] else "OCCUPIED", v["overlaps"][:2])
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
