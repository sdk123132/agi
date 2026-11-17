"""docs/1379: D5 offline gate -- how much of the rhythm gain needs oracle knowledge?

H5's +43/800 is an I1' CONSTRUCTIVE upper bound measured on a U1 belief-injection
footing (docs/1341 §5). The rhythm component (+24 = U2 - U1) therefore already
enjoyed full knowledge of resource positions. Asking whether it clears the
+1.5/80 deployment gate with that number would let oracle knowledge masquerade
as deployable gain.

This probe asks an offline-answerable question instead: how strongly does the
rhythm gain depend on R3 firing (which requires a known full tank)? If the gain
is concentrated in the R3-fired stratum, the deployable remainder is small and
the band need not be spent.

CAVEAT baked into the output: the R3 split is OBSERVATIONAL, not randomised.
R3 firing correlates with life quality, so the stratum difference is NOT a
causal effect and the extrapolation is an optimistic bound only.

Zero new band, zero new world, inbox read-only.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INBOX = ROOT / "inbox"
OUT = ROOT / "results" / "d5_offline_gate_1379_rerun.json"
GATE_PER_80 = 1.5
N_TOTAL = 800
GATE_SCALED = GATE_PER_80 / 80.0 * N_TOTAL   # +15 over 800 lives


def load(name):
    j = json.loads((INBOX / name).read_text(encoding="utf-8"))
    meta = j.get("_meta", {})
    rows = {k: v for k, v in j.items() if k.isdigit()}
    return rows, meta


def paired(base, arm, seeds):
    clo = [s for s in seeds if arm[s]["surv"] == 1 and base[s]["surv"] == 0]
    reg = [s for s in seeds if arm[s]["surv"] == 0 and base[s]["surv"] == 1]
    return {"n": len(seeds), "closures": len(clo), "regressions": len(reg),
            "net": len(clo) - len(reg),
            "base_surv": sum(base[s]["surv"] for s in seeds),
            "arm_surv": sum(arm[s]["surv"] for s in seeds)}


def main():
    base, mb = load("glm_h5_base_20261114.json")
    u1, m1 = load("glm_h5_u1_20261114.json")
    u2, m2 = load("glm_h5_u2_20261114.json")

    if not (len(base) == len(u1) == len(u2) == N_TOTAL):
        print("G5_device_error: life counts", len(base), len(u1), len(u2))
        return 1
    if not (set(base) == set(u1) == set(u2)):
        print("G5_device_error: seed sets not paired")
        return 1

    seeds = sorted(base, key=lambda s: int(s))   # deterministic reduction

    # field availability (verdict G4 branch)
    has_r3 = all("h5" in u2[s] and "r3_fires" in u2[s]["h5"] for s in seeds)

    overall_u1 = paired(base, u1, seeds)
    overall_u2 = paired(base, u2, seeds)

    # cross-check against H5's own analyse product
    ana = json.loads((INBOX / "glm_h5_analyze_20261114.json").read_text(encoding="utf-8"))
    pub1, pub2 = ana["u1_vs_base"], ana["u2_vs_base"]
    match_u1 = (overall_u1["closures"] == pub1["closures"]
                and overall_u1["regressions"] == pub1["regressions"]
                and overall_u1["net"] == pub1["net"])
    match_u2 = (overall_u2["closures"] == pub2["closures"]
                and overall_u2["regressions"] == pub2["regressions"]
                and overall_u2["net"] == pub2["net"])

    strata = None
    upper = None
    per_band = {}
    if has_r3:
        zero = [s for s in seeds if u2[s]["h5"]["r3_fires"] == 0]
        fired = [s for s in seeds if u2[s]["h5"]["r3_fires"] > 0]
        strata = {"r3_never_fired": paired(base, u2, zero),
                  "r3_fired": paired(base, u2, fired)}
        if zero:
            # optimistic linear extrapolation of the no-R3 stratum to 800 lives
            rate = strata["r3_never_fired"]["net"] / len(zero)
            upper = rate * N_TOTAL
        # per-band stability of the overall u2 net (observational, 6 bands)
        for b in sorted({u2[s]["band"] for s in seeds}):
            bs = [s for s in seeds if u2[s]["band"] == b]
            per_band[b] = paired(base, u2, bs)

    if not (match_u1 and match_u2):
        verdict = "G3_h5_numbers_refuted"
    elif not has_r3:
        verdict = "G4_field_missing"
    elif upper is None:
        verdict = "G5_device_error"
    elif upper < GATE_SCALED:
        verdict = "G1_gate_fails_upper_bound"
    else:
        verdict = "G2_gate_passes_needs_band"

    res = {
        "docs": "1379", "date": "2026-11-15",
        "n_lives": N_TOTAL, "gate_per_80": GATE_PER_80, "gate_scaled_800": GATE_SCALED,
        "overall_u1_vs_base": overall_u1, "overall_u2_vs_base": overall_u2,
        "h5_published": {"u1": {k: pub1[k] for k in ("closures", "regressions", "net")},
                         "u2": {k: pub2[k] for k in ("closures", "regressions", "net")}},
        "match_h5_u1": match_u1, "match_h5_u2": match_u2,
        "r3_field_available": has_r3,
        "r3_strata": strata,
        "deployable_optimistic_upper_bound_800": upper,
        "per_band_u2_net": per_band,
        "verdict": verdict,
        "caveats": [
            "R3 split is OBSERVATIONAL, not randomised: firing correlates with life quality, "
            "so the stratum difference is NOT a causal effect.",
            "Linear extrapolation assumes the no-R3 stratum's difficulty matches the whole set; "
            "it does not (selection effect).",
            "R1 may also fail to fire without known targets, so even the no-R3 stratum "
            "overstates the deployable remainder.",
            "No de-injected arm was run this round: NO deployable gain has been measured.",
            "800 lives span 6 bands; this is not a two-independent-band replication.",
        ],
        "scope": "offline upper-bound diagnostic only; decides whether to spend a band, "
                 "does NOT establish or refute the rhythm mechanism",
    }
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict)
    print("u1 net", overall_u1["net"], "match", match_u1,
          "| u2 net", overall_u2["net"], "match", match_u2)
    if strata:
        for k, v in strata.items():
            print(f"  {k:16s} n={v['n']:4d} clo={v['closures']:3d} reg={v['regressions']:3d} net={v['net']:+d}")
    print("optimistic deployable upper bound /800:", upper, "vs gate", GATE_SCALED)
    return 0


if __name__ == "__main__":
    sys.exit(main())