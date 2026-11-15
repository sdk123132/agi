"""docs/1286: independent verification of GLM attack2 H1 (read-code + rerun reallearn).

Imports glm_h1_reallearn (main-guarded, safe), reruns E1/E2/E2b/E3/E5, and compares
key readings against the GLM artifact. F1/F2 code gaps verified by reading learn.py
(:301 stale widen assignment, :176-184 ungated root-add). Output to results/ (does
NOT overwrite GLM inbox artifact). src/ read-only.

Run: .venv/Scripts/python.exe scripts/h1_verify.py
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts", ROOT / "src", ROOT / "inbox"):
    sys.path.insert(0, str(p))

import glm_h1_reallearn_20261114 as RL  # noqa: E402

GLM = ROOT / "inbox" / "glm_h1_reallearn_20261114.json"


def main():
    dst = ROOT / "results/h1_verify_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    glm = json.loads(GLM.read_text(encoding="utf-8"))
    # rerun
    mine = {}
    mine["E1_stale_rebase_val_excl_far"] = RL.e1_stale_rebase(far_in_val=False)
    mine["E1_stale_rebase_val_incl_far"] = RL.e1_stale_rebase(far_in_val=True)
    mine["E2_global_regime_flip"] = RL.run_epochs("global")
    mine["E2b_reset_regime_flip"] = RL.run_epochs("reset")
    mine["E3_stamp_regime_flip"] = RL.run_epochs("stamp")
    mine["E5_widen_gate_power"] = RL.run_epochs_counted("global") if hasattr(RL, "run_epochs_counted") else None
    # compare key readings
    checks = {}
    e1e = mine["E1_stale_rebase_val_excl_far"]; g1e = glm["E1_stale_rebase_val_excl_far"]
    checks["E1_excl_root_final"] = {"mine": e1e.get("root_final"), "glm": g1e.get("root_final"),
                                    "match": e1e.get("root_final") == g1e.get("root_final")}
    checks["E1_excl_far_recovered"] = {"mine": e1e.get("far_minus0.9_recovered"),
                                       "glm": g1e.get("far_minus0.9_recovered"),
                                       "match": e1e.get("far_minus0.9_recovered") == g1e.get("far_minus0.9_recovered")}
    e1i = mine["E1_stale_rebase_val_incl_far"]; g1i = glm["E1_stale_rebase_val_incl_far"]
    checks["E1_incl_root_final"] = {"mine": e1i.get("root_final"), "glm": g1i.get("root_final"),
                                    "match": e1i.get("root_final") == g1i.get("root_final")}
    # E2b reset oscillation: compare full structure
    checks["E2b_reset_match"] = {"match": mine["E2b_reset_regime_flip"] == glm["E2b_reset_regime_flip"]}
    checks["E2_global_match"] = {"match": mine["E2_global_regime_flip"] == glm["E2_global_regime_flip"]}
    checks["E3_stamp_match"] = {"match": mine["E3_stamp_regime_flip"] == glm["E3_stamp_regime_flip"]}
    # F1/F2 code facts (verified by reading learn.py)
    code_facts = {"F1_stale_widen_assignment_learn301": True,
                  "F2_ungated_root_add_learn176": True}
    key_matches = [checks["E1_excl_root_final"]["match"], checks["E1_excl_far_recovered"]["match"],
                   checks["E1_incl_root_final"]["match"], checks["E2b_reset_match"]["match"]]
    if all(key_matches):
        verdict = "V1_verified"
    elif any(key_matches):
        verdict = "V2_partial"
    else:
        verdict = "V3_not_replicated"
    payload = {"code_facts": code_facts, "checks": checks, "mine": mine,
               "verdict": verdict, "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for name, c in checks.items():
        print("%s: %s" % (name, c))
    print("code_facts:", code_facts)
    print("VERDICT=%s elapsed=%ss -> %s" % (verdict, payload["elapsed_s"], dst))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())