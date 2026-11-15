"""docs/1350/1351: F1 stale-rebase merge fix probe (chain, hard rule 1, zero new band).

Modes:
  --mode baseline  : record DEFAULT-branch readings BEFORE touching src/ (full fields)
  --mode after     : same readings AFTER the fix (flag default off) + merge-arm observation
                     + a second pass for zero-drift.

Device: reuse headroom_noseal_experiment.run_arm (default ChainLearner + CausalChain),
bands stage6/stage6b (existing bands, offline log replay, no new worlds).
Verdict is BIT-FOR-BIT equality of every field, not the 10% tolerance used elsewhere.
results/ append-only. Local only, workers<=4, affinity 0xFFFF, below-normal priority.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)
_k.SetPriorityClass(_k.GetCurrentProcess(), 0x00004000)  # BELOW_NORMAL_PRIORITY_CLASS

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import headroom_noseal_experiment as HN  # noqa: E402
import fine_grain_bin_experiment as FG  # noqa: E402

FIELDS = ("errors", "coverage", "width", "forage_errors", "forage_coverage",
          "n_claims", "n_seal_carves")


def default_rows() -> dict:
    """Default branch: ChainLearner defaults (rebase_merge absent/False), CausalChain."""
    return {bk: HN.run_arm("headroom_seal", bk) for bk in FG.BANDS}


def merge_rows() -> dict:
    """Observation only: same device with rebase_merge=True (NOT a verdict this round)."""
    from collections import defaultdict
    from viability_agi.chain import ChainLearner, score_chain
    import headroom_bin_experiment as HB

    out = {}
    for bk in FG.BANDS:
        log_dir, band = FG.BANDS[bk]
        fit_trans, val_trans = FG.load_trans(log_dir, band)
        learner = ChainLearner(vocabulary=HB.HEAD_VOCAB, rebase_merge=True)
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
        out[bk] = {"arm": "headroom_seal_merge", "band": bk, "errors": score.errors,
                   "coverage": score.coverage, "width": round(score.width, 2),
                   "forage_errors": f_err, "forage_coverage": f_cov,
                   "n_claims": len(learner.chain.active()),
                   "n_seal_carves": len(learner.sealed)}
    return out


def compare(a: dict, b: dict) -> dict:
    res = {}
    for bk in a:
        diffs = {f: [a[bk].get(f), b[bk].get(f)] for f in FIELDS
                 if a[bk].get(f) != b[bk].get(f)}
        res[bk] = {"bitwise_equal": not diffs, "diffs": diffs}
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["baseline", "after"], required=True)
    args = ap.parse_args()
    t0 = time.time()

    rows = default_rows()
    out: dict = {"probe": "f1_rebase_merge", "mode": args.mode, "date": "2026-11-15",
                 "docs": "1350/1351", "device": "headroom_seal arm, existing bands, offline replay",
                 "default_rows": rows, "fields": list(FIELDS)}

    if args.mode == "after":
        base_path = ROOT / "results" / "f1_rebase_merge_baseline_20261115.json"
        base = json.loads(base_path.read_text(encoding="utf-8"))["default_rows"]
        out["D1_default_bitwise"] = compare(base, rows)
        out["D1_pass"] = all(v["bitwise_equal"] for v in out["D1_default_bitwise"].values())
        again = default_rows()
        out["D3_drift"] = compare(rows, again)
        out["D3_pass"] = all(v["bitwise_equal"] for v in out["D3_drift"].values())
        out["merge_observation_only"] = merge_rows()
        out["merge_note"] = "observation only; NOT a verdict, NOT a gain claim (docs/1350 §5/§6)"

    out["elapsed_s"] = round(time.time() - t0, 1)
    dest = ROOT / "results" / f"f1_rebase_merge_{args.mode}_20261115.json"
    if dest.exists():
        raise SystemExit(f"refuse to overwrite existing product: {dest}")
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("mode", args.mode, "rows", json.dumps(rows, ensure_ascii=False), flush=True)
    if args.mode == "after":
        print("D1_pass", out["D1_pass"], "D3_pass", out["D3_pass"], flush=True)
    print("wrote", dest.name, "elapsed", out["elapsed_s"], flush=True)


if __name__ == "__main__":
    main()