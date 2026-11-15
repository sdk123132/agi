"""1288: GLM attack2 H2 independent verification (chain, scripts layer, inbox verify-before-adopt).

Two checks: (1) recompute discrimination from the audit rows (hyb_ref OFF out_used_wrong should be 86,
ON used wrong 0, downgraded all wrong); (2) rerun a G0 subset (hyb_ref OFF, S protocol, 2 families x 20
lives = 40) and compare FROZEN_FIELDS bitwise vs the frozen product (default branch not harmed).
Read-only verification; src/ untouched, zero new band (reuse consumed band 2200300).
"""
from __future__ import annotations
import sys, os, json, time, collections
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "inbox"))
import glm_h2_use_time_wiring as H2

OUT = ROOT / "results" / "h2_verify_20261114.json"
AUDIT = ROOT / "inbox" / "glm_h2_out_20261114" / "h2_out_claim_audit_20261114.json"
FROZEN = ROOT / "results" / "stage3b_ttl_2200300_20261113.json"
SUB_N = 20


def recompute_discrimination():
    rows = json.loads(AUDIT.read_text(encoding="utf-8"))
    # arm separates OFF (hyb_ref) vs ON (hyb_ref@epoch_strict); used='out' released, 'amb' downgraded
    agg = collections.defaultdict(lambda: {"used": 0, "used_wrong": 0, "down": 0, "down_wrong": 0})
    for r in rows:
        a = agg[r["arm"]]
        wrong = r.get("wrong", 0)
        if r.get("used") == "out":
            a["used"] += 1; a["used_wrong"] += wrong
        elif r.get("used") == "amb":
            a["down"] += 1; a["down_wrong"] += wrong
    return {k: dict(v) for k, v in agg.items()}, rows[:3]


def g0_job(s):
    fam = "sparse_8" if s < SUB_N else "sparse_short6"
    ss = s % SUB_N
    row, _out_rows, _in_cnt = H2.run_life(("off", "hyb_ref"), fam, ss, "S")
    return {"s": ss, "family": fam, "row": H2.project(row, H2.FROZEN_FIELDS)}


def main():
    t0 = time.time()
    disc, sample = recompute_discrimination()
    print("discrimination recomputed:", json.dumps(disc, ensure_ascii=False), flush=True)
    print("audit sample:", json.dumps(sample, ensure_ascii=False)[:300], flush=True)
    # G0 subset
    frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
    flife = frozen.get("per_life", frozen if isinstance(frozen, list) else [])
    fidx = {(r["family"], r["s"]): r for r in flife if r.get("arm") == "hyb_ref" and r.get("protocol") == "S"}
    with ProcessPoolExecutor(max_workers=4) as ex:
        res = list(ex.map(g0_job, range(SUB_N * 2)))
    mism = []
    for item in res:
        fr = fidx.get((item["family"], item["s"]))
        if fr is None:
            mism.append({"s": item["s"], "fam": item["family"], "reason": "no frozen row"})
            continue
        for k in H2.FROZEN_FIELDS:
            if k in ("arm", "protocol", "family", "s"):
                continue
            if item["row"].get(k) != fr.get(k):
                mism.append({"s": item["s"], "fam": item["family"], "field": k,
                             "rerun": item["row"].get(k), "frozen": fr.get(k)})
    g0_pass = (len(mism) == 0)
    print("G0 subset %d lives mismatches=%d" % (len(res), len(mism)), flush=True)
    if mism:
        print("  sample mism:", json.dumps(mism[:5], ensure_ascii=False), flush=True)
    # discrimination match vs GLM: OFF hyb_ref used_wrong=86; ON epoch_strict used_wrong=0, down all wrong
    off = disc.get("hyb_ref", {})
    on = disc.get("hyb_ref@epoch_strict", {})
    disc_match = (off.get("used_wrong") == 86 and on.get("used_wrong") == 0
                  and on.get("down", 0) > 0 and on.get("down_wrong") == on.get("down"))
    if disc_match and g0_pass:
        verdict = "V1_replicates"
    elif disc_match and not g0_pass:
        verdict = "V2_partial"
    else:
        verdict = "V3_mismatch"
    out = {"probe": "h2_verify", "date": "2026-11-14", "docs": "1288/1289",
           "discrimination_recomputed": disc, "audit_sample": sample,
           "off_hyb_ref": off, "on_epoch_strict": on, "disc_match": disc_match,
           "g0_subset_n": len(res), "g0_mismatches": mism, "g0_pass": g0_pass,
           "verdict": verdict,
           "note": "single band 2200300 no independent replication (hard rule 3) => verify not adopt; "
                   "ON used 12 small sample => within-band discrimination not universal",
           "elapsed_s": round(time.time() - t0, 1)}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", OUT, "elapsed", out["elapsed_s"], flush=True)


if __name__ == "__main__":
    main()