"""docs/1277: headroom-bin coverage hole mechanism diagnosis (offline, zero new band).

Reuses docs/1271 headroom device + docs/1241 lost-transition classification. For each
forage transition baseline predicts but headroom returns None, classify why headroom
has no applicable claim (C1 headroom-out-of-bin / C2 seal-carve / C3 other-cond /
C4 anomaly). Tests whether headroom coverage collapse is the same seal-carve mechanism.

Run: .venv/Scripts/python.exe scripts/headroom_coverage_diag.py --workers 4
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import argparse
import json
import sys
import time
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))

import headroom_bin_experiment as HB  # noqa: E402  (injects headroom predicates, HEAD_VOCAB)
import fine_grain_bin_experiment as FG  # noqa: E402
from viability_agi.chain import ChainLearner, predicates as P  # noqa: E402
from viability_agi.environment import ActionType  # noqa: E402

REF = {"stage6": 2164, "stage6b": 1203}
HEAD_NAMES = tuple(HB.HEAD_NAMES)


def build(vocab, band_key):
    log_dir, band = FG.BANDS[band_key]
    fit_trans, val_trans = FG.load_trans(log_dir, band)
    learner = ChainLearner(vocabulary=vocab)
    for t in val_trans:
        learner.observe_validation(t)
    by_log = defaultdict(list)
    for t in fit_trans:
        by_log[t.anchor.log if t.anchor else "?"].append(t)
    for lg, ts in by_log.items():
        for t in ts:
            learner.observe_fit(t)
        learner.revise()
    return learner, val_trans


def classify(tr, chain):
    obs = tr.pre
    forage = [c for c in chain.active() if c.do is ActionType.FORAGE]
    when_sat = carve_blocked = 0
    for c in forage:
        if not all(P.holds(n, obs) for n in c.when):
            continue
        if any(all(P.holds(n, obs) for n in r) for r in c.exceptions):
            carve_blocked += 1
        else:
            when_sat += 1
    head_sat = sum(1 for n in HEAD_NAMES if P.holds(n, obs))
    if head_sat == 0:
        cls = "C1_headroom_out_of_bin"
    elif when_sat == 0 and carve_blocked > 0:
        cls = "C2_seal_carve"
    elif when_sat == 0 and carve_blocked == 0:
        cls = "C3_other_cond_missing"
    else:
        cls = "C4_other"
    return cls, head_sat, when_sat, carve_blocked


def run_band(band_key):
    base, val_trans = build("full", band_key)
    head, _ = build(HB.HEAD_VOCAB, band_key)
    base_ferr = 0
    lost = []
    for tr in val_trans:
        if tr.action.kind.value != "forage":
            continue
        bp = base.chain.predict(tr.pre, tr.action.kind)
        if bp is not None and not bp.effect.holds(tr.d_energy, tr.d_integrity):
            base_ferr += 1
        hp = head.chain.predict(tr.pre, tr.action.kind)
        if bp is not None and hp is None:
            cls, hs, ws, cb = classify(tr, head.chain)
            lost.append({"cls": cls, "head_sat": hs, "when_sat": ws, "carve_blocked": cb})
    counts = defaultdict(int)
    for r in lost:
        counts[r["cls"]] += 1
    n = len(lost)
    fracs = {c: round(counts[c] / n, 4) if n else None for c in
             ("C1_headroom_out_of_bin", "C2_seal_carve", "C3_other_cond_missing", "C4_other")}
    selfcheck = abs(base_ferr - REF[band_key]) / REF[band_key] <= 0.10
    head_excs = sum(len(c.exceptions) for c in head.chain.active()
                    if any("油不低于9" in w or "油低于9" in w for w in c.when))
    if not selfcheck:
        verdict = "D5_device_drift"
    elif n == 0:
        verdict = "D0_no_collapse"
    elif fracs["C2_seal_carve"] >= 0.5:
        verdict = "D1_seal_carve_dominant"
    elif fracs["C1_headroom_out_of_bin"] >= 0.5:
        verdict = "D2_headroom_specific"
    elif fracs["C3_other_cond_missing"] >= 0.5:
        verdict = "D3_other_cond_dominant"
    else:
        verdict = "D4_mixed"
    return {"band": band_key, "base_forage_errors": base_ferr, "selfcheck": selfcheck,
            "n_lost": n, "class_counts": dict(counts), "class_fracs": fracs,
            "carve_blocked_gt0": sum(1 for r in lost if r["carve_blocked"] > 0),
            "headroom_claim_exceptions": head_excs, "verdict": verdict,
            "lost_sample": lost[:20]}


def worker(bk):
    return run_band(bk)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/headroom_coverage_diag_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    with Pool(args.workers) as pool:
        results = pool.map(worker, list(FG.BANDS))
    per_band = {r["band"]: r for r in results}
    payload = {"per_band": per_band, "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for bk, r in per_band.items():
        print("%s: base_ferr=%s n_lost=%s fracs=%s carve_gt0=%s head_excs=%s -> %s" % (
            bk, r["base_forage_errors"], r["n_lost"], r["class_fracs"],
            r["carve_blocked_gt0"], r["headroom_claim_exceptions"], r["verdict"]))
    print("elapsed=%ss -> %s" % (payload["elapsed_s"], dst))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())