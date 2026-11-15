"""docs/1352/1353: attribute the +12 forage_errors of rebase_merge on stage6.

Per-event decomposition of two arms that differ ONLY in ChainLearner.rebase_merge.
Offline replay of existing bands (zero new band, zero new world). src/ untouched.

Classes (docs/1352 §2):
  A: default holds=True, merge holds=False   (new errors)
  B: default holds=False, merge holds=True   (removed errors)
  C: identical predicted intervals but different verdict (device not comparable)
  D: answered-set difference
Verdict tree frozen in docs/1352 §3, priority E5 > E4 > E3 > E2 > E1.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)
_k.SetPriorityClass(_k.GetCurrentProcess(), 0x00004000)

import json
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import fine_grain_bin_experiment as FG  # noqa: E402
import headroom_bin_experiment as HB  # noqa: E402
from viability_agi.chain import ChainLearner  # noqa: E402
from viability_agi.chain.chain import CausalChain  # noqa: E402

OUT = ROOT / "results" / "f1_merge_error_attrib_r2_20261115.json"


def fit(band_key: str, merge: bool) -> ChainLearner:
    log_dir, band = FG.BANDS[band_key]
    fit_trans, val_trans = FG.load_trans(log_dir, band)
    lr = ChainLearner(vocabulary=HB.HEAD_VOCAB, rebase_merge=merge)
    lr.chain = CausalChain()
    for t in val_trans:
        lr.observe_validation(t)
    by_log = defaultdict(list)
    for t in fit_trans:
        by_log[t.anchor.log if t.anchor else "?"].append(t)
    for _, ts in by_log.items():
        for t in ts:
            lr.observe_fit(t)
        lr.revise()
    return lr


def per_event(lr: ChainLearner, band_key: str) -> list[dict]:
    _, val_trans = FG.load_trans(*FG.BANDS[band_key])
    rows = []
    for i, tr in enumerate(val_trans):
        pred = lr.chain.predict(tr.pre, tr.action.kind)
        if pred is None:
            rows.append({"i": i, "action": tr.action.kind.value, "answered": False})
            continue
        e = pred.effect
        rows.append({
            "i": i, "action": tr.action.kind.value, "answered": True,
            "claim": pred.claim_id,
            "lo": e.energy_lo, "hi": e.energy_hi,
            "ilo": e.integrity_lo, "ihi": e.integrity_hi,
            "holds": bool(e.holds(tr.d_energy, tr.d_integrity)),
            "de": tr.d_energy, "di": tr.d_integrity,
        })
    return rows


def contains(outer: dict, inner: dict) -> bool:
    tol = 1e-9
    return (outer["lo"] - tol <= inner["lo"] and inner["hi"] <= outer["hi"] + tol
            and outer["ilo"] - tol <= inner["ilo"] and inner["ihi"] <= outer["ihi"] + tol)


def same_interval(a: dict, b: dict) -> bool:
    return all(a[k] == b[k] for k in ("lo", "hi", "ilo", "ihi"))


def analyse(band_key: str) -> dict:
    d_rows = per_event(fit(band_key, False), band_key)
    m_rows = per_event(fit(band_key, True), band_key)
    A, B, C, D = [], [], [], []
    for d, m in zip(d_rows, m_rows):
        if d["answered"] != m["answered"]:
            D.append({"i": d["i"], "action": d["action"],
                      "default_answered": d["answered"], "merge_answered": m["answered"]})
            continue
        if not d["answered"]:
            continue
        if same_interval(d, m) and d["holds"] != m["holds"]:
            C.append({"i": d["i"]})
        if d["holds"] and not m["holds"]:
            A.append({"i": d["i"], "action": d["action"], "claim": m["claim"],
                      "default": [d["lo"], d["hi"], d["ilo"], d["ihi"]],
                      "merge": [m["lo"], m["hi"], m["ilo"], m["ihi"]],
                      "merge_contains_default": contains(m, d),
                      "observed": [d["de"], d["di"]]})
        elif m["holds"] and not d["holds"]:
            B.append({"i": d["i"], "action": d["action"], "claim": m["claim"],
                      "default": [d["lo"], d["hi"], d["ilo"], d["ihi"]],
                      "merge": [m["lo"], m["hi"], m["ilo"], m["ihi"]],
                      "observed": [d["de"], d["di"]]})
    net = len(A) - len(B)
    a_forage = sum(1 for x in A if x["action"] == "forage")
    b_forage = sum(1 for x in B if x["action"] == "forage")
    all_contain = all(x["merge_contains_default"] for x in A) if A else None
    by_claim = defaultdict(int)
    for x in A:
        by_claim[str(x["claim"])] += 1
    return {"band": band_key, "A_new_errors": len(A), "B_removed_errors": len(B),
            "net": net, "A_forage": a_forage, "B_forage": b_forage,
            "net_forage": a_forage - b_forage,
            "C_same_interval_diff_verdict": len(C), "D_answered_set_diff": len(D),
            "A_all_merge_contains_default": all_contain,
            "A_by_claim": dict(by_claim),
            "A_sample": A[:12], "B_sample": B[:12], "D_sample": D[:8]}


def verdict(res: dict, expect_net: int | None = 12) -> str:
    """expect_net=None marks a CONTROL band: no difference is the expected outcome.

    docs/1353 self-correction: r1 applied the stage6 criterion (+12) to stage6b and
    labelled the expected zero difference 'not_reproduced'. A control band must be
    judged against its own expectation, not the treatment band's.
    """
    if res["C_same_interval_diff_verdict"]:
        return "device_not_comparable"
    if expect_net is None:
        return "control_no_difference" if res["net"] == 0 else "control_unexpected_difference"
    if res["net"] != expect_net:
        return "not_reproduced"
    if res["D_answered_set_diff"]:
        return "explained_coverage_repartition"
    if res["A_all_merge_contains_default"] is False:
        return "explained_interval_shift"
    return "explained_wider_intervals"


def main() -> None:
    t0 = time.time()
    if OUT.exists():
        raise SystemExit(f"refuse to overwrite existing product: {OUT}")
    bands = {bk: analyse(bk) for bk in FG.BANDS}
    again = analyse("stage6")
    drift_keys = ("A_new_errors", "B_removed_errors", "net",
                  "C_same_interval_diff_verdict", "D_answered_set_diff")
    drift = {k: [bands["stage6"][k], again[k]] for k in drift_keys
             if bands["stage6"][k] != again[k]}
    out = {"probe": "f1_merge_error_attrib", "date": "2026-11-15", "docs": "1352/1353",
           "device": "headroom vocab + default CausalChain; arms differ ONLY in rebase_merge",
           "per_band": bands, "stage6_verdict": verdict(bands["stage6"], 12),
           "stage6b_verdict": verdict(bands["stage6b"], None),
           "r2_corrections": [
               "claim field: Prediction exposes claim_id, not claim; r1 recorded None for all events",
               "control band: stage6b now judged against its own expectation (0), not stage6's +12",
           ],
           "zero_drift": not drift, "drift_diffs": drift,
           "note": "attribution only; no gain claim, no claim that default is better; "
                   "stage6-only scope, stage6b as control",
           "elapsed_s": round(time.time() - t0, 1)}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for bk, r in bands.items():
        print(bk, "A", r["A_new_errors"], "B", r["B_removed_errors"], "net", r["net"],
              "net_forage", r["net_forage"], "C", r["C_same_interval_diff_verdict"],
              "D", r["D_answered_set_diff"], "all_contain", r["A_all_merge_contains_default"],
              flush=True)
    print("verdict stage6", out["stage6_verdict"], "| stage6b", out["stage6b_verdict"],
          "| zero_drift", out["zero_drift"], flush=True)
    print("wrote", OUT.name, "elapsed", out["elapsed_s"], flush=True)


if __name__ == "__main__":
    main()