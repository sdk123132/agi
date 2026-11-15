"""1292: headroom_noseal rank evaluation (chain, offline from 1282/1285 products).

Use ChainLearner Score.rank = (-correct, errors, width), correct = coverage - errors,
lower better. Compare headroom_noseal vs headroom_seal vs full_noseal vs full_seal across
four bands (stage6/stage6b from 1282, band2266000/2266100 from 1285). Forage caliber
(forage_coverage/forage_errors) primary (both products have it); global caliber secondary
(1282 only). Rank evaluation ONLY, NOT adoption (owner value tradeoff per docs/1285 5.5).
Zero new band, src/ untouched, results/ append-only.
"""
from __future__ import annotations
import sys, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from viability_agi.chain.learn import Score

OUT = ROOT / "results" / "headroom_noseal_rank_20261114.json"
P1282 = ROOT / "results" / "headroom_noseal_20261114.json"
P1285 = ROOT / "results" / "headroom_noseal_replicate_20261114.json"
ARMS = ["headroom_seal", "headroom_noseal", "full_noseal", "full_seal"]


def rank_forage(a):
    cov = a["forage_coverage"]; err = a["forage_errors"]; w = a["width"]
    s = Score(errors=err, coverage=cov, width=w)
    return {"correct": s.correct, "errors": err, "coverage": cov,
            "width": round(w, 6), "rank": list(s.rank)}


def rank_global(a):
    if "errors" not in a or "coverage" not in a:
        return None
    s = Score(errors=a["errors"], coverage=a["coverage"], width=a["width"])
    return {"correct": s.correct, "errors": a["errors"], "coverage": a["coverage"],
            "width": round(a["width"], 6), "rank": list(s.rank)}


def cmp_rank(r1, r2):
    # r1 = noseal, r2 = seal; lower rank better
    if r1 == r2:
        return "no_diff"
    return "noseal_better" if tuple(r1) < tuple(r2) else "seal_better"


def main():
    j1282 = json.loads(P1282.read_text(encoding="utf-8"))["per_band"]
    j1285 = json.loads(P1285.read_text(encoding="utf-8"))["per_band"]
    bands = {}
    for bname, arms in j1282.items():
        bands[bname] = {a: arms[a] for a in ARMS if a in arms}
    for bname, bd in j1285.items():
        bands[bname] = {a: bd["arms"][a] for a in ARMS if a in bd["arms"]}
    result = {}
    verdicts = []
    for bname, arms in bands.items():
        fr = {a: rank_forage(arms[a]) for a in arms}
        gl = {a: rank_global(arms[a]) for a in arms if rank_global(arms[a])}
        # sort by forage rank
        order = sorted(fr.keys(), key=lambda a: tuple(fr[a]["rank"]))
        ns = fr.get("headroom_noseal"); se = fr.get("headroom_seal")
        cmp_f = cmp_rank(ns["rank"], se["rank"]) if ns and se else "missing_arm"
        cmp_g = None
        if "headroom_noseal" in gl and "headroom_seal" in gl:
            cmp_g = cmp_rank(gl["headroom_noseal"]["rank"], gl["headroom_seal"]["rank"])
        result[bname] = {"forage_rank": fr, "global_rank": gl,
                         "forage_order_best_to_worst": order,
                         "noseal_vs_seal_forage": cmp_f,
                         "noseal_vs_seal_global": cmp_g}
        verdicts.append(cmp_f)
    # overall verdict
    if all(v == "noseal_better" for v in verdicts):
        overall = "K1_noseal_rank_better"
    elif all(v == "seal_better" for v in verdicts):
        overall = "K3_seal_better"
    elif all(v == "no_diff" for v in verdicts):
        overall = "K_no_diff"
    elif "noseal_better" in verdicts and "seal_better" in verdicts:
        overall = "K4_mixed_band"
    else:
        overall = "K2_tradeoff"
    out = {"probe": "headroom_noseal_rank", "date": "2026-11-14", "docs": "1292/1293",
           "caliber": "forage primary (both products), global secondary (1282 only)",
           "rank_definition": "Score.rank=(-correct,errors,width), correct=coverage-errors, lower better",
           "per_band": result, "overall_verdict": overall,
           "note": "rank evaluation ONLY not adoption; adoption needs owner value tradeoff "
                   "(errors slightly up for coverage recovery, docs/1285 5.5); easy band correct diff small"}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("overall", overall, flush=True)
    for bname, r in result.items():
        print(bname, "noseal_vs_seal_forage", r["noseal_vs_seal_forage"],
              "global", r["noseal_vs_seal_global"], "order", r["forage_order_best_to_worst"], flush=True)
    print("wrote", OUT, flush=True)


if __name__ == "__main__":
    main()