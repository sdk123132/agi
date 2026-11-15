"""1314: joint no_seal independent-band replication (chain, new bands 2267000/2267100).

Replicate 1313 V2_joint_best on two new independent bands (hard rule 3, adoption prerequisite).
Reuse headroom_noseal_replicate gen_log/load_trans/CertAgent. Five arms with joint vocab.
New threshold 1309 (err_ok_cross noseal<=full_noseal). src/ untouched, results/ append-only.
"""
from __future__ import annotations
import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)
import argparse, json, sys, time
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))
import headroom_noseal_replicate as RP
import headroom_bin_experiment as HB
import fine_grain_bin_experiment as FG
import seal_repair_experiment as SR
import viability_agi.chain.predicates as P
from viability_agi.chain import ChainLearner, score_chain
from viability_agi.chain.chain import CausalChain

OUT = ROOT / "results" / "joint_noseal_replicate_20261115.json"
BANDS = (2_267_000, 2_267_100)
JOINT_VOCAB = tuple(sorted(set(P.VOCABULARIES["full"]) | set(HB.HEAD_NAMES) | set(FG.FINE_NAMES)))
ARMS = {"fine_noseal": (FG.FINE_VOCAB, SR.NoSealChain),
        "fine_headroom_noseal": (JOINT_VOCAB, SR.NoSealChain),
        "headroom_noseal": (HB.HEAD_VOCAB, SR.NoSealChain),
        "fine_seal": (FG.FINE_VOCAB, CausalChain),
        "full_noseal": ("full", SR.NoSealChain)}


def run_arm(arm, band, log_dir):
    vocab, cls = ARMS[arm]
    fit_trans, val_trans = RP.load_trans(log_dir, band)
    learner = ChainLearner(vocabulary=vocab)
    learner.chain = cls()
    for t in val_trans:
        learner.observe_validation(t)
    by_log = defaultdict(list)
    for t in fit_trans:
        by_log[t.anchor.log if t.anchor else "?"].append(t)
    for lg, ts in by_log.items():
        for t in ts:
            learner.observe_fit(t)
        learner.revise()
    score = score_chain(learner.chain, val_trans)
    f_err = f_cov = 0
    for tr in val_trans:
        if tr.action.kind.value != "forage":
            continue
        pred = learner.chain.predict(tr.pre, tr.action.kind)
        if pred is None:
            continue
        f_cov += 1
        if not pred.effect.holds(tr.d_energy, tr.d_integrity):
            f_err += 1
    return {"arm": arm, "band": band, "forage_errors": f_err, "forage_coverage": f_cov,
            "width": round(score.width, 2), "n_claims": len(learner.chain.active())}


def band_worker(band):
    log_dir = ROOT / "logs" / f"joint_noseal_repl_{band}" / "global"
    log_dir.mkdir(parents=True, exist_ok=True)
    if not sorted(log_dir.glob("life_*.jsonl")):
        for s in range(band + RP.FIT_N, band + RP.FIT_N + RP.VAL_N):
            RP.gen_log(band, s, "validation", log_dir)
        for s in range(band, band + RP.FIT_N):
            RP.gen_log(band, s, "fit", log_dir)
    out = {arm: run_arm(arm, band, log_dir) for arm in ARMS}
    return band, out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    if OUT.exists():
        print("REFUSING to overwrite", OUT); return 2
    t0 = time.time()
    with Pool(args.workers) as pool:
        results = pool.map(band_worker, list(BANDS))
    per_band = {}
    for band, out in results:
        fine_ns = out["fine_noseal"]; joint = out["fine_headroom_noseal"]
        head = out["headroom_noseal"]; fine_seal = out["fine_seal"]; fullns = out["full_noseal"]
        cov_ok = fine_ns["forage_coverage"] >= fine_seal["forage_coverage"]
        fine_err_cross = fine_ns["forage_errors"] <= fullns["forage_errors"]
        fine_no_effect = (fine_ns["forage_errors"] == fullns["forage_errors"]
                          and fine_ns["forage_coverage"] == fullns["forage_coverage"])
        noseal_errs = {"fine_noseal": fine_ns["forage_errors"],
                       "fine_headroom_noseal": joint["forage_errors"],
                       "headroom_noseal": head["forage_errors"]}
        best = min(noseal_errs, key=noseal_errs.get)
        joint_best = (best == "fine_headroom_noseal")
        if fullns["forage_errors"] < 50:
            v = "W5_device_error"
        elif cov_ok and fine_err_cross and not fine_no_effect and joint_best:
            v = "W1_joint_replicated"
        elif cov_ok and fine_err_cross and not fine_no_effect:
            v = "W2_fine_only_replicated"
        else:
            v = "W3_not_replicated"
        per_band[str(band)] = {"arms": out, "fine_cov_ok": cov_ok, "fine_err_cross": fine_err_cross,
                               "fine_no_effect": fine_no_effect, "best_noseal_arm": best,
                               "joint_best": joint_best, "verdict": v}
    vs = [p["verdict"] for p in per_band.values()]
    if all(v == "W5_device_error" for v in vs):
        overall = "W5_device_error"
    elif all(v == "W1_joint_replicated" for v in vs):
        overall = "W1_joint_replicated"
    elif all(v in ("W1_joint_replicated", "W2_fine_only_replicated") for v in vs):
        overall = "W2_fine_only_replicated"
    elif all(v == "W3_not_replicated" for v in vs):
        overall = "W3_not_replicated"
    else:
        overall = "W4_mixed"
    payload = {"probe": "joint_noseal_replicate", "date": "2026-11-15", "docs": "1314/1315",
               "bands": list(BANDS), "joint_vocab_size": len(JOINT_VOCAB),
               "threshold": "1309 err_ok_cross", "per_band": per_band, "overall_verdict": overall,
               "elapsed_s": round(time.time() - t0, 1)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("overall", overall, flush=True)
    for band, p in per_band.items():
        a = p["arms"]
        print(band, p["verdict"], "fine err/cov", a["fine_noseal"]["forage_errors"], a["fine_noseal"]["forage_coverage"],
              "joint err", a["fine_headroom_noseal"]["forage_errors"], "head err", a["headroom_noseal"]["forage_errors"],
              "full_ns err", a["full_noseal"]["forage_errors"], "best", p["best_noseal_arm"],
              "joint width", a["fine_headroom_noseal"]["width"], flush=True)
    print("wrote", OUT, "elapsed", payload["elapsed_s"], flush=True)


if __name__ == "__main__":
    main()