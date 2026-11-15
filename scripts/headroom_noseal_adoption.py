"""1332: headroom_noseal adoption verification (chain, hard rule 1, scripts-layer recommended config).

C0 default branch not harmed: headroom_seal arm (HEAD_VOCAB + CausalChain) forage_errors vs
REF{stage6:117, stage6b:74} (1271) within 10% tolerance. C1 contract via pytest (4 tests).
C2 two-band evidence: 1285/1315/1293/1309 products exist. A1_adoptable if all pass.
src/ untouched (NoSealChain scripts subclass), zero new band, results/ append-only.
"""
from __future__ import annotations
import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)
import json, sys, time, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))
import headroom_noseal_experiment as HN

OUT = ROOT / "results" / "headroom_noseal_adoption_20261115.json"
PY = ROOT / ".venv" / "Scripts" / "python.exe"
EVIDENCE = {
    "1285_replicate": "results/headroom_noseal_replicate_20261114.json",
    "1315_joint_replicate": "results/joint_noseal_replicate_20261115.json",
    "1293_rank": "results/headroom_noseal_rank_20261114.json",
    "1309_threshold": "results/verdict_tree_threshold_fix_20261115.json",
}


def main():
    t0 = time.time()
    # C0: default branch headroom_seal vs REF (rerun stage6/stage6b)
    c0 = {}
    for bk in HN.FG.BANDS:
        row = HN.run_arm("headroom_seal", bk)
        ref = HN.REF[bk]
        err = row["forage_errors"]
        within = abs(err - ref) / ref <= 0.10 if ref else False
        c0[bk] = {"forage_errors": err, "ref": ref, "within_10pct": within,
                  "forage_coverage": row["forage_coverage"]}
    c0_pass = all(v["within_10pct"] for v in c0.values())
    # C1: contract tests via pytest
    proc = subprocess.run([str(PY), "-m", "pytest", "tests/test_noseal_chain_contract.py", "-q"],
                          capture_output=True, text=True, cwd=str(ROOT), timeout=120)
    c1_pass = (proc.returncode == 0)
    # C2: evidence products exist
    c2 = {k: (ROOT / v).exists() for k, v in EVIDENCE.items()}
    c2_pass = all(c2.values())
    verdict = "A1_adoptable" if (c0_pass and c1_pass and c2_pass) else "A2_blocked"
    out = {"probe": "headroom_noseal_adoption", "date": "2026-11-15", "docs": "1332/1333",
           "C0_default_branch": c0, "C0_pass": c0_pass,
           "C1_contract_pass": c1_pass, "C1_pytest_rc": proc.returncode,
           "C2_evidence": c2, "C2_pass": c2_pass, "verdict": verdict,
           "recommended_config": "headroom_noseal = ChainLearner(vocabulary=HEAD_VOCAB) + chain=NoSealChain()",
           "device_scope": "Stage6 S-protocol overfitting repair; NOT p_body; errors slightly up for coverage recovery (rank K1 net positive)",
           "note": "scripts-layer recommended config (R5c 1280 precedent), src/ trust root untouched; "
                   "default CausalChain unchanged; joint fine+headroom advantage band-dependent (1315); "
                   "evidence: 1282 viable + 1285/1315 four-band replication + 1293 rank K1 + 1309 new threshold R1",
           "elapsed_s": round(time.time() - t0, 1)}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "C0", c0_pass, "C1", c1_pass, "C2", c2_pass, flush=True)
    for bk, v in c0.items():
        print(bk, "err", v["forage_errors"], "ref", v["ref"], "within", v["within_10pct"], flush=True)
    print("wrote", OUT, "elapsed", out["elapsed_s"], flush=True)


if __name__ == "__main__":
    main()