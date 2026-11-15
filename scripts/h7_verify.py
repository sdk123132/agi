"""1310: GLM attack2 H7 independent verification (chain, rerun self-contained demo).

Rerun inbox/glm_h7_sim_radius_learnable.py (numpy-only, seed 20261115) via subprocess,
capture stdout to logs/ (NOT inbox), extract KEY lines, compare vs original product bitwise.
Deterministic seed => should match. src/ untouched, zero new band, results/ append-only.
"""
from __future__ import annotations
import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)
import sys, json, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "h7_verify_20261115.json"
SCRIPT = ROOT / "inbox" / "glm_h7_sim_radius_learnable.py"
ORIG = ROOT / "inbox" / "glm_h7_sim_out_20261115.txt"
PY = ROOT / ".venv" / "Scripts" / "python.exe"
LOG = ROOT / "logs" / "h7_rerun_stdout.txt"


def key_lines(text):
    return [l for l in text.split("\n") if l.startswith("KEY")]


def main():
    orig = ORIG.read_text(encoding="utf-8")
    orig_keys = key_lines(orig)
    # rerun (capture stdout to logs/ file, do not write inbox)
    errlog = ROOT / "logs" / "h7_rerun_stderr.txt"
    with open(LOG, "w", encoding="utf-8") as fo, open(errlog, "w", encoding="utf-8") as fe:
        proc = subprocess.run([str(PY), "-I", str(SCRIPT)], stdout=fo, stderr=fe,
                              text=True, cwd=str(ROOT), timeout=600)
    rerun_keys = key_lines(LOG.read_text(encoding="utf-8"))
    # compare
    n_orig = len(orig_keys); n_rerun = len(rerun_keys)
    mism = []
    for i in range(max(n_orig, n_rerun)):
        a = orig_keys[i] if i < n_orig else "<missing>"
        b = rerun_keys[i] if i < n_rerun else "<missing>"
        if a != b:
            mism.append({"line": i, "orig": a[:120], "rerun": b[:120]})
    bitwise_ok = (len(mism) == 0 and n_orig == n_rerun)
    # key invariants from rerun
    inv = {}
    for l in rerun_keys:
        if "g1_constructive_pairs_verified" in l:
            inv["g1_pairs"] = "256/256" in l
        if "g1_constructive_failures" in l:
            inv["g1_failures_0"] = "0 (预期 0)" in l or l.split(":")[1].strip().startswith("0")
        if "g3_hits_only_conv_membership_violations" in l:
            inv["g3_conv_0"] = ": 0" in l
        if "g3_miss_only_n=10" in l:
            inv["g3_h_zero_0"] = "h_zero_violations=0" in l
        if "g5_B1_constant_input" in l:
            inv["g5_b1_zero"] = "0.0e+00" in l
        if "g6_p=(0.9,0)" in l:
            inv["g6_ceiling_0"] = "0/9167" in l
    inv_ok = all(inv.values()) if inv else False
    if proc.returncode != 0:
        verdict = "V4_device_error"
    elif bitwise_ok and inv_ok:
        verdict = "V1_replicates"
    elif inv_ok:
        verdict = "V2_partial"
    else:
        verdict = "V3_mismatch"
    out = {"probe": "h7_verify", "date": "2026-11-15", "docs": "1310/1311",
           "n_key_orig": n_orig, "n_key_rerun": n_rerun, "bitwise_ok": bitwise_ok,
           "n_mismatches": len(mism), "mismatches": mism[:10],
           "invariants": inv, "invariants_ok": inv_ok, "returncode": proc.returncode,
           "verdict": verdict,
           "note": "self-contained toy geometry + theory propositions NOT repo-world measurement; "
                   "deterministic seed 20261115 rerun bitwise; MC refutes not proves (G1 proof is "
                   "constructive counterexample reversibility + T2/T3); literature page-level verification; "
                   "E-H7-2 world device upgrade is owner item (radius is config constant, no learnable object); "
                   "rerun stdout to logs/ NOT inbox"}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "bitwise_ok", bitwise_ok, "n_mism", len(mism),
          "n_keys", n_orig, "/", n_rerun, "inv_ok", inv_ok, "rc", proc.returncode, flush=True)
    print("invariants", inv, flush=True)
    if mism:
        print("mism sample", json.dumps(mism[:3], ensure_ascii=False), flush=True)
    if proc.returncode != 0:
        print("STDERR", proc.stderr[-500:], flush=True)
    print("wrote", OUT, flush=True)


if __name__ == "__main__":
    main()