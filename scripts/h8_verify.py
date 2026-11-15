"""1306: GLM attack2 H8 independent verification (chain, import detector re-judge cases).

Import glm_h8_criterion_detector.judge, re-judge all 9 cases from glm_h8_cases product,
compare verdict vs expected. Does NOT write inbox (read-only verification); output to results/.
src/ untouched, zero new band, results/ append-only.
"""
from __future__ import annotations
import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)
import sys, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "inbox"))
import glm_h8_criterion_detector as det

OUT = ROOT / "results" / "h8_verify_20261115.json"
CASES = ROOT / "inbox" / "glm_h8_cases_20261115.json"
REG = ROOT / "inbox" / "glm_h8_regression_20261115.json"


def main():
    cases = json.loads(CASES.read_text(encoding="utf-8"))["cases"]
    reg = json.loads(REG.read_text(encoding="utf-8"))
    results = []
    for c in cases:
        r = det.judge(c)
        verdict = r["verdict"]
        expected = c["expected"]
        results.append({"criterion_id": c["criterion_id"], "verdict": verdict,
                        "expected": expected, "pass": verdict == expected,
                        "gate_color": det.gate_color(verdict),
                        "instance": c.get("instance", "")})
    n_pass = sum(1 for r in results if r["pass"])
    all_pass = (n_pass == len(results))
    # compare vs regression product verdicts
    reg_verdicts = [r["verdict"] for r in reg["results"]]
    my_verdicts = [r["verdict"] for r in results]
    match_reg = (reg_verdicts == my_verdicts)
    # three pathological + two healthy
    patho = [r for r in results if r["expected"] in ("unreachable_always_false", "tautology_always_true")]
    healthy = [r for r in results if r["expected"] == "healthy_reachable"]
    patho_detected = all(r["pass"] and r["gate_color"] == "RED" for r in patho)
    healthy_green = all(r["pass"] and r["gate_color"] == "GREEN" for r in healthy)
    verdict = "V1_replicates" if (all_pass and match_reg) else "V3_mismatch"
    out = {"probe": "h8_verify", "date": "2026-11-15", "docs": "1306/1307",
           "n_cases": len(results), "n_pass": n_pass, "all_pass": all_pass,
           "match_regression_product": match_reg,
           "pathological_detected": patho_detected, "healthy_green": healthy_green,
           "results": results, "verdict": verdict,
           "note": "independent re-judge via detector.judge (NOT writing inbox); "
                   "detector is prototype for THIS repo criterion class (enum+ rational interval+affine+if/missing), "
                   "NOT universal tautology/false decider; natural-language & statistical-power criteria out of scope; "
                   "detector trusts schema-author domain model (frozen fact mislabeled as free var can fool it) "
                   "=> provenance manual check P1 NOT revoked; scripts-layer prototype NOT adoption"}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "n_pass", n_pass, "/", len(results), "match_reg", match_reg, flush=True)
    print("patho_detected", patho_detected, "healthy_green", healthy_green, flush=True)
    for r in results:
        print(r["criterion_id"], r["verdict"], "exp", r["expected"], "PASS" if r["pass"] else "FAIL", flush=True)
    print("wrote", OUT, flush=True)


if __name__ == "__main__":
    main()