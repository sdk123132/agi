"""docs/1076 main-line K_B=1 three-band evidence synthesis (OFFLINE, zero new band).

Reads results/kb1052_main.json, kb1054_main.json, kb1066_main.json (seed_rows)
and their judgement files.  Recomputes: three-band sign table, pooled McNemar
(b/c summed, n=4500/family), capture rate per band, G2 net rescue.  Clarifies
K_B=1 (kb1) vs v0.16 K=3 (kb3) relationship: kb3 IS the v0.16 dual-signal
trigger, so delta_delta = kb1 - kb3 is the marginal gain of lowering B-side K
from 3 to 1 ON TOP of v0.16.  Writes synthesis artifact + verdict (docs/1076 s3).
Does NOT adopt; adoption draft is docs/1077 (owner-gated).  Refuses overwrite.
"""
from __future__ import annotations

import io
import json
import math
import os
import sys
import time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")
PREREG = os.path.join(ROOT, "docs",
                      "1076_预注册_主线KB1证据整合与采纳预注册草案_纯离线零新带_三带池化.md")
OUT = os.path.join(RES, "kb1076_synthesis_20261113.json")
BANDS = [("band1", "kb1052"), ("band2", "kb1054"), ("band3", "kb1066")]
FAMS = ["sparse_8", "sparse_short6"]
Z = 1.959963984540054


def mcnemar(pairs):
    n = len(pairs)
    b = sum(1 for x, y in pairs if x == 1 and y == 0)
    c = sum(1 for x, y in pairs if x == 0 and y == 1)
    delta = (b - c) / n
    se = math.sqrt((b + c) / n / n)
    return {"n": n, "b": b, "c": c, "delta_pp": round(delta * 100, 4),
            "ci95_pp": [round((delta - Z * se) * 100, 4),
                        round((delta + Z * se) * 100, 4)],
            "ci_excludes_zero": bool((delta - Z * se) > 0 or (delta + Z * se) < 0)}


def mean4(xs):
    return round(sum(xs) / len(xs), 4)


def main():
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    assert os.path.exists(PREREG), "hard rule 2: docs/1076 on disk first"
    t0 = time.time()

    mains, judges = {}, {}
    for tag, stem in BANDS:
        mp = os.path.join(RES, f"{stem}_main.json")
        jp = os.path.join(RES, f"{stem}_judgement.json")
        if not (os.path.exists(mp) and os.path.exists(jp)):
            print("INPUT MISSING", mp, jp)
            return 2
        mains[tag] = json.load(open(mp, encoding="utf-8"))
        judges[tag] = json.load(open(jp, encoding="utf-8"))

    # ---- per-band sign table + capture + G2 (recomputed from seed_rows) -------
    sign_table = {f: {} for f in FAMS}
    capture = {f: {} for f in FAMS}
    g2 = {f: {} for f in FAMS}
    pooled_bc = {f: {"b": 0, "c": 0, "n": 0} for f in FAMS}
    band_meta = {}
    for tag, stem in BANDS:
        m = mains[tag]
        rows = m["seed_rows"]
        by = {(r["cell"], r["family"], r["global_s"]): r for r in rows}
        n = m["band_segment"]["n"]
        S = list(range(n))
        band_meta[tag] = {"band": m["band_segment"]["band"], "n": n,
                          "source": f"results/{stem}_main.json"}

        def alive(cell, fam, s):
            return by[(cell, fam, s)]["alive"]

        for fam in FAMS:
            base = mean4([alive("v015_S", fam, s) for s in S])
            reset = mean4([alive("v015r_S", fam, s) for s in S])
            kb1 = mean4([alive("kb1_S", fam, s) for s in S])
            kb3 = mean4([alive("kb3_S", fam, s) for s in S])
            mc = mcnemar([(alive("kb1_S", fam, s), alive("kb3_S", fam, s))
                          for s in S])
            sign_table[fam][tag] = {
                "carry": base, "kb3": kb3, "kb1": kb1, "reset": reset,
                "delta_delta_pp": mc["delta_pp"], "ci95_pp": mc["ci95_pp"],
                "b": mc["b"], "c": mc["c"],
                "lower_gt_zero": mc["ci95_pp"][0] > 0}
            capture[fam][tag] = (round((kb1 - base) / (reset - base), 4)
                                 if reset != base else None)
            pooled_bc[fam]["b"] += mc["b"]
            pooled_bc[fam]["c"] += mc["c"]
            pooled_bc[fam]["n"] += n
            # G2: exposed (steps>=101) but kb3 never fired
            ids = [s for s in S if by[("v015_S", fam, s)]["steps"] >= 101
                   and by[("kb3_S", fam, s)]["trig_fired_total"] == 0]
            fired = [s for s in ids if by[("kb1_S", fam, s)]["trig_fired_total"] > 0]
            saved = [s for s in fired if by[("kb1_S", fam, s)]["alive"] == 1
                     and by[("kb3_S", fam, s)]["alive"] == 0]
            lost = [s for s in fired if by[("kb1_S", fam, s)]["alive"] == 0
                    and by[("kb3_S", fam, s)]["alive"] == 1]
            g2[fam][tag] = {"n_G2": len(ids), "n_newly_fired": len(fired),
                            "n_saved": len(saved), "n_lost": len(lost),
                            "net": len(saved) - len(lost)}

    pooled = {}
    for fam in FAMS:
        b, c, nn = pooled_bc[fam]["b"], pooled_bc[fam]["c"], pooled_bc[fam]["n"]
        delta = (b - c) / nn
        se = math.sqrt((b + c) / nn / nn)
        pooled[fam] = {"n": nn, "b": b, "c": c,
                       "delta_pp": round(delta * 100, 4),
                       "ci95_pp": [round((delta - Z * se) * 100, 4),
                                   round((delta + Z * se) * 100, 4)]}

    # ---- cross-check pooled vs 1066 judge (must match bit-for-bit) -----------
    j3 = judges["band3"]
    xcheck = {}
    for fam in FAMS:
        ref = j3["pooled_three_bands"][fam]
        mine = pooled[fam]
        xcheck[fam] = {"match": (mine["b"] == ref["b"] and mine["c"] == ref["c"]
                                 and mine["delta_pp"] == ref["delta_pp"]
                                 and mine["ci95_pp"] == ref["ci95_pp"]),
                       "mine": mine, "ref_1066": ref}

    # ---- verdict tree (docs/1076 s3) -----------------------------------------
    s8_allpos = all(sign_table["sparse_8"][t]["lower_gt_zero"]
                    for t, _ in BANDS)
    s8_pool_pos = pooled["sparse_8"]["ci95_pp"][0] > 0
    both_pool_pos = all(pooled[f]["ci95_pp"][0] > 0 for f in FAMS)
    if not all(xcheck[f]["match"] for f in FAMS):
        verdict = "synthesis_input_incomplete"
    elif s8_allpos and s8_pool_pos:
        verdict = "kb1_sparse8_robust_short6_thin"
    elif s8_pool_pos:
        verdict = "kb1_sparse8_pooled_only"
    elif not both_pool_pos:
        verdict = "kb1_no_pooled_evidence"
    else:
        verdict = "kb1_sparse8_robust_short6_thin"

    out = {"doc": "docs/1076 synthesis", "prereg": "docs/1076",
           "verdict": verdict, "verdict_tree": "docs/1076 s3 first match frozen",
           "offline": True, "new_band_consumed": 0, "new_worlds": 0,
           "band_meta": band_meta,
           "relationship": ("kb3 = v0.16 dual-signal trigger (K=3); "
                            "delta_delta = kb1 - kb3 = marginal gain of B-side "
                            "K 3->1 ON TOP of v0.16; v0.16(K=3) vs carry gain "
                            "is borne by docs/1039/1043/1046 three bands"),
           "sign_table": sign_table, "pooled_three_bands": pooled,
           "capture_per_band": capture, "G2_per_band": g2,
           "pooled_crosscheck_vs_1066": xcheck,
           "s8_all_bands_positive": s8_allpos,
           "no_adoption": ("adoption draft is docs/1077, owner-gated; this round "
                           "does NOT adopt, change defaults, or touch src/"),
           "seconds": round(time.time() - t0, 2)}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("pooled cross-check vs 1066:",
          {f: xcheck[f]["match"] for f in FAMS})
    for fam in FAMS:
        print(f"\n{fam}:")
        for tag, _ in BANDS:
            st = sign_table[fam][tag]
            print(f"  {tag}: ΔΔ {st['delta_delta_pp']}pp CI {st['ci95_pp']} "
                  f"lo>0 {st['lower_gt_zero']} capture {capture[fam][tag]}")
        print(f"  POOLED {pooled[fam]}")
        print(f"  G2 net per band: {[g2[fam][t]['net'] for t, _ in BANDS]}")
    print("\ns8_all_bands_positive:", s8_allpos)
    print("VERDICT:", verdict)
    print("wrote", os.path.relpath(OUT, ROOT), f"({out['seconds']}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())