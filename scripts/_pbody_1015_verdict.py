"""docs/1015 verdict computation + correction of the docs/1014 §7.7 burn formula.

Two jobs, both offline (reads existing artifacts, runs no worlds):

1. Apply the pre-registered complete-partition verdict (docs/1015 §3.2) to the
   move attribution of both bands, and the W1/W2/W3 waste thresholds (§3.3).
2. Re-do the survival-conditioned split with the CORRECT cost model. The engine
   charges passive every step AND move on top (environment.py:169,179), so a
   move step costs passive+move = 3.5 in p_body, not 2.0. docs/1014 §7.7 used
   1.5*T + 0.5*M, which understates burn; its margin column is superseded here.
   The moves / gained / coverage columns of §7.7 are direct measurements and
   are unaffected.

Run: .venv/Scripts/python.exe scripts/_pbody_1015_verdict.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PASSIVE, MOVE, INIT = 1.5, 2.0, 50.0
ARMS = ("v014", "lanes", "lanes_nearest")
OFFS = (0, 3400000)


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def verdict(dh, de):
    """docs/1015 §3.2: complete partition, exactly one branch always fires."""
    L, other = ("explore", abs(dh)) if abs(de) >= abs(dh) else ("harvest", abs(de))
    mag = max(abs(dh), abs(de))
    if mag >= 6.0 and mag >= 2.0 * other:
        return ("V1_explore_localized" if L == "explore"
                else "V2_harvest_localized")
    return "V3_not_localized"


attr = {off: json.load(open(ROOT / f"results/pbody_move_attribution_off{off}.json",
                            encoding="utf-8")) for off in OFFS}
lanes = {off: json.load(open(ROOT / f"results/lanes_7world_off{off}.json",
                             encoding="utf-8")) for off in OFFS}

print("=== A1 cross-script move-count agreement (registered band) ===")
a1 = True
for a in ARMS:
    got = attr[0]["arms"][a]["mean_moves_total"]
    want = lanes[0]["conds"]["p_body"][a]["mean_moves"]
    ok = abs(got - want) <= 0.001
    a1 &= ok
    print(f"  {a:14s} attribution {got:.4f} vs docs/1014 {want:.4f}  "
          f"{'OK' if ok else 'MISMATCH'}")
print("  A1:", "PASS" if a1 else "FAIL")

print("=== A2 unattributed steps / A3 explore leg non-zero ===")
a2 = True
for off in OFFS:
    for a in ARMS:
        sb = attr[off]["arms"][a]["steps_by_branch"]
        tot = sum(sb.values())
        unk = sum(v for k, v in sb.items() if k.startswith("?|"))
        frac = unk / tot if tot else 0.0
        a2 &= frac <= 0.01
        print(f"  off{off} {a:14s} unknown {frac:.5f}  "
              f"explore_moves {attr[off]['arms'][a]['mean_moves_explore']:.3f}")
print("  A2:", "PASS" if a2 else "FAIL")
a3 = all(attr[off]["arms"]["v014"]["mean_moves_explore"] > 5 for off in OFFS)
print("  A3:", "PASS" if a3 else "FAIL")

print("=== §3.2 localization verdict ===")
verd = {}
for a in ("lanes", "lanes_nearest"):
    per = {}
    for off in OFFS:
        b = attr[off]["arms"]["v014"]
        v = attr[off]["arms"][a]
        dh = v["mean_moves_harvest"] - b["mean_moves_harvest"]
        de = v["mean_moves_explore"] - b["mean_moves_explore"]
        per[off] = {"delta_harvest": dh, "delta_explore": de,
                    "verdict": verdict(dh, de)}
        print(f"  {a:14s} off{off:<8d} dH {dh:+.3f} dE {de:+.3f} -> {per[off]['verdict']}")
    same = per[OFFS[0]]["verdict"] == per[OFFS[1]]["verdict"]
    per["cross_band"] = "consistent" if same else "band_dependent_directional_only"
    print(f"  {a:14s} cross-band: {per['cross_band']}")
    verd[a] = per

print("=== §3.3 harvest-leg waste thresholds (v014) ===")
w = {}
for off in OFFS:
    b = attr[off]["arms"]["v014"]
    bpr, rev, nib = (b["mean_bites_per_resource"], b["mean_revisit_moves"],
                     b["mean_nibble_moves"])
    w1 = bpr >= 1.5 and rev >= 15
    w2 = nib >= 15
    w[off] = {"bites_per_resource": bpr, "revisit_moves": rev,
              "nibble_moves": nib, "W1": w1, "W2": w2,
              "W3": (not w1 and not w2)}
    print(f"  off{off}: bites/res {bpr:.3f} revisit {rev:.3f} nibble {nib:.3f} "
          f"-> W1={w1} W2={w2} W3={not w1 and not w2}")

print("=== corrected survival-conditioned split (burn = 1.5T + 2.0M) ===")
corr = {}
for off in OFFS:
    rows = [r for r in lanes[off]["per_life"] if r["cond"] == "p_body"]
    per = {}
    for a in ARMS:
        rs = [r for r in rows if r["arm"] == a]
        for r in rs:
            r["burn"] = PASSIVE * r["death_step"] + MOVE * r["moves"]
            r["margin"] = INIT + r["gained"] - r["burn"]
        sv = [r for r in rs if r["surv"]]
        dt = [r for r in rs if not r["surv"]]
        per[a] = {
            "n": len(rs), "n_surv": len(sv),
            "surv_margin": mean([r["margin"] for r in sv]),
            "surv_gained": mean([r["gained"] for r in sv]),
            "surv_moves": mean([r["moves"] for r in sv]),
            "death_gained": mean([r["gained"] for r in dt]),
            "death_moves": mean([r["moves"] for r in dt]),
            "death_T": mean([r["death_step"] for r in dt]),
            "death_ledger_max_err": max((abs(r["margin"]) for r in dt), default=0.0),
            "n_over_budget": sum(1 for r in rs if r["moves"] > 100),
        }
        p = per[a]
        print(f"  off{off} {a:14s} surv {p['n_surv']:2d} | survivors margin "
              f"{p['surv_margin']:6.2f} gained {p['surv_gained']:6.1f} moves "
              f"{p['surv_moves']:5.1f} | deaths gained {p['death_gained']:6.1f} "
              f"moves {p['death_moves']:5.1f} T {p['death_T']:5.1f} "
              f"| ledger max err {p['death_ledger_max_err']:.3f} "
              f"| over-budget {p['n_over_budget']}")
    corr[off] = per

dst = ROOT / "results/pbody_1015_verdict.json"
dst.write_text(json.dumps({
    "A1": a1, "A2": a2, "A3": a3,
    "localization": verd, "waste_thresholds": w,
    "corrected_pricing": {"passive": PASSIVE, "move": MOVE, "initial": INIT,
                          "note": "move cost is ADDITIVE to passive; "
                                  "supersedes the margin column of docs/1014 §7.7"},
    "survival_conditioned_corrected": corr}, indent=2), encoding="utf-8")
print("Saved ->", dst)