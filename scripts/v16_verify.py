"""1322: GLM V16 NFB theorem independent verification (chain, rerun enum with OUT monkeypatch).

Import glm_v16_nfb_enum, set OUT to logs/ (NOT inbox), run main() (deterministic seed 20261115).
Compare expectation_verdicts (E1-E8) + CE1 (3219/75000) + CE8b vs original product.
src/ untouched, zero new band, results/ append-only.
"""
from __future__ import annotations
import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)
import sys, json, io, contextlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "inbox"))
import glm_v16_nfb_enum as EN

OUT = ROOT / "results" / "v16_verify_20261115.json"
ORIG = ROOT / "inbox" / "glm_v16_nfb_out_20261115" / "glm_v16_enum_20261115.json"
MYOUT = ROOT / "logs" / "v16_verify_out"


def main():
    orig = json.loads(ORIG.read_text(encoding="utf-8"))
    MYOUT.mkdir(parents=True, exist_ok=True)
    EN.OUT = MYOUT  # monkeypatch: write to logs/, NOT inbox
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        EN.main()
    (ROOT / "logs" / "v16_rerun_console.txt").write_text(buf.getvalue(), encoding="utf-8")
    rerun = json.loads((MYOUT / "glm_v16_enum_20261115.json").read_text(encoding="utf-8"))
    ov = orig["expectation_verdicts"]; rv = rerun["expectation_verdicts"]
    verdicts_match = (ov == rv)
    all_pass = all(rv.values())
    ce1_o = orig["CE1_ulp"]; ce1_r = rerun["CE1_ulp"]
    ce1_match = (ce1_o["n_evals"] == ce1_r["n_evals"] and ce1_o["n_straddle"] == ce1_r["n_straddle"]
                 and ce1_o["tol_1e9_flips"] == ce1_r["tol_1e9_flips"])
    ce8b_match = (orig["CE8b_hash_seed"]["all_verdicts_equal"] == rerun["CE8b_hash_seed"]["all_verdicts_equal"])
    if all_pass and verdicts_match and ce1_match and ce8b_match:
        verdict = "V1_replicates"
    elif all_pass:
        verdict = "V2_partial"
    else:
        verdict = "V3_mismatch"
    out = {"probe": "v16_verify", "date": "2026-11-15", "docs": "1322/1323",
           "rerun_expectation_verdicts": rv, "orig_expectation_verdicts": ov,
           "verdicts_match": verdicts_match, "all_pass": all_pass,
           "ce1_rerun": {kk: ce1_r[kk] for kk in ["n_evals", "n_straddle", "straddle_rate", "tol_1e9_flips"]},
           "ce1_match": ce1_match, "ce8b_match": ce8b_match,
           "verdict": verdict,
           "note": "scripts-layer mirror proof NOT src machine-checked theorem (upgrade needs contract test "
                   "locking branch order A6 + single-source derivation A2); L3 relies on SHA-256 collision "
                   "resistance (cryptographic assumption); CE are device-level constructive counterexamples "
                   "natural-flow frequency untested; CE1 +/-2ULP neighborhood not full input space; "
                   "verification confirms counterexample measurements reproducible NOT theorem correctness proof; "
                   "B2 residual fact-layer differs from H4 by <=9/arm (two fact semantics); OUT monkeypatch to logs/ NOT inbox"}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "all_pass", all_pass, "verdicts_match", verdicts_match,
          "ce1_match", ce1_match, "ce8b_match", ce8b_match, flush=True)
    print("rerun verdicts", rv, flush=True)
    print("CE1", out["ce1_rerun"], flush=True)
    print("wrote", OUT, flush=True)


if __name__ == "__main__":
    main()