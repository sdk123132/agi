"""1320: GLM V15 E-H7-1 independent verification (chain, rerun verify_cert + product invariants).

Rerun glm_v15_verify_cert.py (reads kgrid/streams JSON, stdout only) capture to logs/ (NOT inbox).
Compare KEY lines vs original. Check kgrid buckets/theorem/SYN1 + streams w_min/inf invariants.
Does NOT rerun recon/kgrid (they write inbox JSON). src/ untouched, zero new band, results/ append-only.
"""
from __future__ import annotations
import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)
import sys, json, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "v15_verify_20261115.json"
SCRIPT = ROOT / "inbox" / "glm_v15_verify_cert.py"
ORIG = ROOT / "inbox" / "glm_v15_verify_out_20261115.txt"
PY = ROOT / ".venv" / "Scripts" / "python.exe"
LOG = ROOT / "logs" / "v15_rerun_stdout.txt"
KGRID = ROOT / "inbox" / "glm_v15_eh71_kgrid_20261115.json"
STREAMS = ROOT / "inbox" / "glm_v15_eh71_streams_20261115.json"


def key_lines(text):
    return [l for l in text.split("\n") if l.startswith("KEY")]


def main():
    orig_keys = key_lines(ORIG.read_text(encoding="utf-8"))
    errlog = ROOT / "logs" / "v15_rerun_stderr.txt"
    with open(LOG, "w", encoding="utf-8") as fo, open(errlog, "w", encoding="utf-8") as fe:
        proc = subprocess.run([str(PY), "-I", str(SCRIPT)], stdout=fo, stderr=fe,
                              text=True, cwd=str(ROOT), timeout=300)
    rerun_keys = key_lines(LOG.read_text(encoding="utf-8"))
    # compare KEY lines (exclude elapsed which varies)
    def norm(keys):
        return [l for l in keys if not l.startswith("KEY elapsed")]
    o = norm(orig_keys); r = norm(rerun_keys)
    mism = [{"i": i, "orig": o[i] if i < len(o) else "<missing>",
             "rerun": r[i] if i < len(r) else "<missing>"}
            for i in range(max(len(o), len(r)))
            if (o[i] if i < len(o) else None) != (r[i] if i < len(r) else None)]
    bitwise_ok = (len(mism) == 0)
    # kgrid invariants
    kg = json.loads(KGRID.read_text(encoding="utf-8"))
    buckets = kg["buckets"]
    kg_checks = {
        "certified_1": buckets.get("certified") == 1,
        "ceiling_223": buckets.get("ceiling") == 223,
        "spread_280": buckets.get("spread") == 280,
        "thin_108": buckets.get("thin") == 108,
        "exact_empty_503": kg["exact_empty_cr"] == 503,
        "theorem_holds": kg["theorem_R_gt_m_holds"] is True,
        "grid_artifact_0": len(kg["grid_artifact_on_exact_empty"]) == 0,
    }
    syn1 = kg["synthetic"].get("SYN1_square4_hit", {}).get("fine", {})
    kg_checks["syn1_mstar_0.699"] = abs(syn1.get("M_star", 0) - 0.699466114) < 1e-4
    # streams invariants
    st = json.loads(STREAMS.read_text(encoding="utf-8"))
    streams = st["streams"]
    hit_streams = [s for s in streams if s.get("n_hits", 0) > 0]
    w_finite = [s["w"] for s in streams if s.get("w") is not None and s["w"] != float("inf")]
    w_inf = sum(1 for s in streams if s.get("w") == float("inf") or s.get("w") is None)
    st_checks = {
        "total_849": len(streams) == 849,
        "hit_612": len(hit_streams) == 612,
        "w_min_0.1346": abs(min(w_finite) - 0.134603456) < 1e-4 if w_finite else False,
    }
    all_inv = all(kg_checks.values()) and all(st_checks.values())
    if proc.returncode != 0:
        verdict = "V4_device_error"
    elif bitwise_ok and all_inv:
        verdict = "V1_replicates"
    elif all_inv:
        verdict = "V2_partial"
    else:
        verdict = "V3_mismatch"
    out = {"probe": "v15_verify", "date": "2026-11-15", "docs": "1320/1321",
           "verify_cert_bitwise_ok": bitwise_ok, "n_key_mismatches": len(mism),
           "key_mismatches": mism[:8], "returncode": proc.returncode,
           "kgrid_checks": kg_checks, "streams_checks": st_checks,
           "buckets": buckets, "w_finite_min": min(w_finite) if w_finite else None,
           "verdict": verdict,
           "note": "offline measurement NOT experiment; real streams sparse_8/sparse_short6 two consumed bands "
                   "NOT p_body (H7-1a original caliber p_body); grid over-approximation (grid-empty=>continuous-empty "
                   "reliable); r-pinned idealized disk proxy not device verbatim; main prophecy certified-IN(m=cr)=0 "
                   "611/612=99.84% but 1 counterexample (tight-bracket w=0.1346, r-free certified margin 0.3806); "
                   "99.8% streams die of incentive starvation not geometric disability; rerun stdout to logs/ NOT inbox"}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "bitwise_ok", bitwise_ok, "n_mism", len(mism), "all_inv", all_inv, flush=True)
    print("kgrid", kg_checks, flush=True)
    print("streams", st_checks, "buckets", buckets, flush=True)
    if mism:
        print("mism", json.dumps(mism[:3], ensure_ascii=False), flush=True)
    print("wrote", OUT, flush=True)


if __name__ == "__main__":
    main()