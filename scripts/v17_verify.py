"""1328: GLM V17 tour offline-gate independent verification (chain, offline per-life recompute).

Recompute surv totals + gate (ctour vs u2 closures/regressions/net) from per-life products
(800 seeds each). Compare vs analyze (meta.surv/gate/mechanism/residual). Read-only;
src/ untouched, zero new band, results/ append-only.
"""
from __future__ import annotations
import sys, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "v17_verify_20261115.json"
D = ROOT / "inbox"


def load(nm):
    j = json.loads((D / nm).read_text(encoding="utf-8"))
    return {k: v for k, v in j.items() if k.isdigit()}


def main():
    base = load("glm_v17_base_20261115.json")
    u2 = load("glm_v17_u2_20261115.json")
    ctour = load("glm_v17_ctour_20261115.json")
    chaos = load("glm_v17_chaos_20261115.json")
    ctourm0 = load("glm_v17_ctourm0_20261115.json")
    ana = json.loads((D / "glm_v17_analyze_20261115.json").read_text(encoding="utf-8"))
    seeds = sorted(base.keys(), key=int)
    assert len(seeds) == 800
    surv = {nm: sum(src[s]["surv"] for s in seeds)
            for nm, src in [("base", base), ("u2", u2), ("ctour", ctour),
                            ("chaos", chaos), ("ctourm0", ctourm0)]}
    # gate ctour vs u2
    closures = sum(1 for s in seeds if u2[s]["surv"] == 0 and ctour[s]["surv"] == 1)
    regress = sum(1 for s in seeds if u2[s]["surv"] == 1 and ctour[s]["surv"] == 0)
    net = surv["ctour"] - surv["u2"]
    g = ana["gate"]["ctour_vs_u2"]
    checks = {
        "surv_base": surv["base"] == ana["meta"]["surv"]["base"],
        "surv_u2": surv["u2"] == ana["meta"]["surv"]["u2"],
        "surv_ctour": surv["ctour"] == ana["meta"]["surv"]["ctour"],
        "surv_chaos": surv["chaos"] == ana["meta"]["surv"]["chaos"],
        "surv_ctourm0": surv["ctourm0"] == ana["meta"]["surv"]["ctourm0"],
        "gate_net": net == g["net"],
        "gate_closures": closures == g["closures"],
        "gate_regress": regress == g["regressions"],
        "boot_ci": ana["ctour_vs_u2_boot"]["net"] == net,
        "anchor_mism0": ana["meta"]["anchor_u2_field_mismatches"] == 0,
        "residual_R156_closed0": ana["residual"]["R156_closed_ctour"] == 0,
        "residual_R334_closed0": ana["residual"]["R334_closed_ctour"] == 0,
        "mech_passthrough": ana["mechanism_ctour"]["redirect_pass"] == 583,
        "mech_redirect17": ana["mechanism_ctour"]["lives_with_redirect"] == 17,
    }
    all_ok = all(checks.values())
    verdict = "V1_replicates" if all_ok else "V3_mismatch"
    out = {"probe": "v17_verify", "date": "2026-11-15", "docs": "1328/1329",
           "recomputed_surv": surv, "gate_ctour_vs_u2": {"net": net, "closures": closures, "regressions": regress},
           "checks": checks, "verdict": verdict,
           "note": "C-arm tour offline gate FAIL (net -2/800 vs U2, CI[-5,0]); tour near-zero behavior footprint "
                   "(583/630 pass-through, 17 lives redirected); tour construction layer closed; "
                   "death: same-family (order surface NN recovers 4 of 8 median overshoot, -7 vs BA) + "
                   "new constraint (commitment 3-gate binding no certification window, ledger peak med -12, "
                   "B-arm feeding rhythm compresses known-uneaten queue to median 5 meals); "
                   "merger suggestion: keep B-arm single (A=v0.15+rhythm commitment), C-arm removed; "
                   "I1' constructive upper bound footing NOT deployable; p_body 6 bands 800 consumed seeds"}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "all_ok", all_ok, flush=True)
    print("surv", surv, "gate", out["gate_ctour_vs_u2"], flush=True)
    bad = [k for k, v in checks.items() if not v]
    if bad:
        print("FAILED", bad, flush=True)
    print("wrote", OUT, flush=True)


if __name__ == "__main__":
    main()