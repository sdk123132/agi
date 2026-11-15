"""1300: GLM attack2 H3+H6 independent verification (chain, offline from full lives).

Recompute from glm_h36_full lives (lk-keyed): alive totals, net eatgo/chaos, regressions,
block stats (block_map = bk, band, fam, seed//100; t-test). Compare vs analysis product.
G0 read from validation. Read-only; src/ untouched, zero new band, results/ append-only.
"""
from __future__ import annotations
import sys, json, math
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "h36_verify_20261115.json"
FULL = ROOT / "inbox" / "glm_h36_full_20261114.json"
ANA = ROOT / "inbox" / "glm_h36_analysis_20261114.json"


def block_map(lk):
    p = lk.split(":")
    bk, fam, seed = p[0], p[1], p[2]
    band = p[3] if len(p) > 3 else "0"
    return (bk, band, fam, int(seed) // 100)


def block_stats(diffs):
    nb = len(diffs)
    mean = sum(diffs) / nb
    sd = math.sqrt(sum((x - mean) ** 2 for x in diffs) / (nb - 1)) if nb > 1 else 0.0
    t = mean / (sd / math.sqrt(nb)) if sd > 0 else 0.0
    return {"n_blocks": nb, "block_mean_delta": round(mean, 6), "block_sd": round(sd, 6),
            "t": round(t, 3), "k_pos": sum(1 for x in diffs if x > 0),
            "k_neg": sum(1 for x in diffs if x < 0)}


def main():
    d = json.loads(FULL.read_text(encoding="utf-8"))
    ana = json.loads(ANA.read_text(encoding="utf-8"))
    B = {s["lk"]: s for s in d["lives"]["base"]}
    E = {s["lk"]: s for s in d["lives"]["eatgo"]}
    C = {s["lk"]: s for s in d["lives"]["chaos"]}
    keys = sorted(B.keys())
    n = len(keys)
    alive = {a: sum(src[k]["alive"] for k in keys) for a, src in [("base", B), ("eatgo", E), ("chaos", C)]}
    net_eatgo = alive["eatgo"] - alive["base"]
    net_chaos = alive["chaos"] - alive["base"]
    reg_e = sum(1 for k in keys if B[k]["alive"] == 1 and E[k]["alive"] == 0)
    imp_e = sum(1 for k in keys if B[k]["alive"] == 0 and E[k]["alive"] == 1)
    reg_c = sum(1 for k in keys if B[k]["alive"] == 1 and C[k]["alive"] == 0)
    imp_c = sum(1 for k in keys if B[k]["alive"] == 0 and C[k]["alive"] == 1)
    # block diffs
    be, bc = {}, {}
    for k in keys:
        bm = block_map(k)
        be.setdefault(bm, []).append(E[k]["alive"] - B[k]["alive"])
        bc.setdefault(bm, []).append(C[k]["alive"] - B[k]["alive"])
    bs_e = block_stats([sum(v) / len(v) for v in be.values()])
    bs_c = block_stats([sum(v) / len(v) for v in bc.values()])
    val = d["validation"]
    # compare vs analysis
    checks = {
        "n_lives": n == ana["n_lives"] == 2208,
        "g0": val["base_bitwise_ok"] == 2208 and len(val["base_mismatch"]) == 0,
        "alive_base": alive["base"] == ana["alive"]["base"],
        "alive_eatgo": alive["eatgo"] == ana["alive"]["eatgo"],
        "alive_chaos": alive["chaos"] == ana["alive"]["chaos"],
        "net_eatgo": net_eatgo == ana["net"]["eatgo"],
        "net_chaos": net_chaos == ana["net"]["chaos_floor"],
        "regress_eatgo": reg_e == ana["regress_improve"]["regress_eatgo"],
        "regress_chaos": reg_c == ana["regress_improve"]["regress_chaos"],
        "block_t_eatgo": abs(bs_e["t"] - ana["block_stats"]["eatgo"]["t"]) < 0.01,
        "block_n_eatgo": bs_e["n_blocks"] == ana["block_stats"]["eatgo"]["n_blocks"],
        "block_kneg_eatgo": bs_e["k_neg"] == ana["block_stats"]["eatgo"]["k_neg"],
    }
    all_ok = all(checks.values())
    verdict = "V1_replicates" if all_ok else "V3_mismatch"
    out = {"probe": "h36_verify", "date": "2026-11-15", "docs": "1300/1301",
           "recomputed": {"n": n, "alive": alive, "net_eatgo": net_eatgo, "net_chaos": net_chaos,
                          "regress_eatgo": reg_e, "improve_eatgo": imp_e,
                          "regress_chaos": reg_c, "improve_chaos": imp_c,
                          "block_eatgo": bs_e, "block_chaos": bs_c},
           "g0_validation": val, "checks": checks, "verdict": verdict,
           "note": "H3H6 hard negative: eat_and_go commitment net -526 (-23.8pp), 28 blocks 27 neg "
                   "t=-11.39, regress 628 vs chaos 183; mechanism works (G0 2208, trigger 1786) but "
                   "does not pay (free wait -> paid move, docs/457 oracle_depart isomorph); "
                   "scripts-layer demo NOT adoption; closes this spec; corridor commitment candidate "
                   "for funnel+corridor merger negatively judged at rhythm layer"}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "all_ok", all_ok, flush=True)
    print("alive", alive, "net_eatgo", net_eatgo, "net_chaos", net_chaos, flush=True)
    print("regress_e", reg_e, "regress_c", reg_c, "block_eatgo", bs_e, flush=True)
    bad = [k for k, v in checks.items() if not v]
    if bad:
        print("FAILED checks", bad, flush=True)
    print("wrote", OUT, flush=True)


if __name__ == "__main__":
    main()