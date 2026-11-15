"""1304: GLM attack2 H5 independent verification (chain, offline from per-life surv).

Recompute U-ladder (base/u1/u2/u3) surv totals, net vs base, closures (base-dead->arm-alive),
regressions (base-alive->arm-dead) from per-life products (800 seeds each). Compare vs analyze.
Read-only; src/ untouched, zero new band, results/ append-only.
"""
from __future__ import annotations
import sys, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "h5_verify_20261115.json"
D = ROOT / "inbox"


def load(nm):
    j = json.loads((D / nm).read_text(encoding="utf-8"))
    return {k: v for k, v in j.items() if k.isdigit()}


def main():
    base = load("glm_h5_base_20261114.json")
    u1 = load("glm_h5_u1_20261114.json")
    u2 = load("glm_h5_u2_20261114.json")
    u3 = load("glm_h5_u3_20261114.json")
    ana = json.loads((D / "glm_h5_analyze_20261114.json").read_text(encoding="utf-8"))
    seeds = sorted(base.keys(), key=int)
    assert len(seeds) == 800
    surv = {"base": sum(base[s]["surv"] for s in seeds),
            "u1": sum(u1[s]["surv"] for s in seeds),
            "u2": sum(u2[s]["surv"] for s in seeds),
            "u3": sum(u3[s]["surv"] for s in seeds)}
    tiers = {}
    for arm, src in [("u1", u1), ("u2", u2), ("u3", u3)]:
        closures = sum(1 for s in seeds if base[s]["surv"] == 0 and src[s]["surv"] == 1)
        regress = sum(1 for s in seeds if base[s]["surv"] == 1 and src[s]["surv"] == 0)
        net = surv[arm] - surv["base"]
        tiers[arm] = {"surv": surv[arm], "net": net, "closures": closures, "regressions": regress}
    # compare vs analyze
    hl = ana["headline"]
    checks = {
        "base_surv": surv["base"] == hl["base"]["surv"],
        "u1_surv": surv["u1"] == hl["u1"]["surv"],
        "u2_surv": surv["u2"] == hl["u2"]["surv"],
        "u3_surv": surv["u3"] == hl["u3"]["surv"],
        "u1_net": tiers["u1"]["net"] == ana["u1_vs_base"]["net"],
        "u1_closures": tiers["u1"]["closures"] == ana["u1_vs_base"]["closures"],
        "u1_regress": tiers["u1"]["regressions"] == ana["u1_vs_base"]["regressions"],
        "u2_net": tiers["u2"]["net"] == ana["u2_vs_base"]["net"],
        "u2_closures": tiers["u2"]["closures"] == ana["u2_vs_base"]["closures"],
        "u2_regress": tiers["u2"]["regressions"] == ana["u2_vs_base"]["regressions"],
        "u3_net": tiers["u3"]["net"] == ana["u3_vs_base"]["net"],
        "u3_closures": tiers["u3"]["closures"] == ana["u3_vs_base"]["closures"],
        "u3_regress": tiers["u3"]["regressions"] == ana["u3_vs_base"]["regressions"],
    }
    all_ok = all(checks.values())
    verdict = "V1_replicates" if all_ok else "V3_mismatch"
    # corridor negative component (u3 vs u2)
    corridor_comp = surv["u3"] - surv["u2"]
    out = {"probe": "h5_verify", "date": "2026-11-15", "docs": "1304/1305",
           "recomputed_surv": surv, "tiers": tiers,
           "corridor_component_u3_minus_u2": corridor_comp,
           "checks": checks, "verdict": verdict,
           "note": "H5 constructive upper bound (I1' idealized, NOT deployable prediction); "
                   "U1 +19 (info early barely pays), U2 +43 (rhythm commitment main channel), "
                   "U3 corridor component -58 vs U2 (corridor negative => remove from merger); "
                   "deployable prior +1.7-2.9/80 straddles +2/80 gate; 95 regressions even at ceiling "
                   "=> zero-regression gate fails even constructive ceiling (owner item); "
                   "800 consumed seeds + this generator + constructive bound only"}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "all_ok", all_ok, flush=True)
    print("surv", surv, flush=True)
    for a in ["u1", "u2", "u3"]:
        print(a, tiers[a], flush=True)
    print("corridor_component_u3_minus_u2", corridor_comp, flush=True)
    bad = [k for k, v in checks.items() if not v]
    if bad:
        print("FAILED", bad, flush=True)
    print("wrote", OUT, flush=True)


if __name__ == "__main__":
    main()