"""docs/1373: mutation check -- do the new contract locks actually bite?

Restores each fixed defect on a TEMPORARY COPY of the sweep module and asserts
the corresponding lock turns red. The real script is never modified (its SHA-256
is compared before and after). A variant that fails to construct is reported as
such, never silently counted as a pass (institutional patch 3).
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = ROOT / ".venv" / "Scripts" / "python.exe"
SRC = ROOT / "scripts" / "prereg_gate_sweep.py"
OUT = ROOT / "results" / "mutation_check_1373.json"

VARIANTS = [
    {
        "id": "B1_no_recolour",
        "lock": "test_L1_declared_identity_is_recoloured_green",
        "old": '        if (color == "RED" and intent.get(r["criterion_id"])\n'
               '                and r.get("verdict") == "tautology_always_true"):\n'
               '            color = "GREEN"\n'
               '            r["recolored"] = "declared_identity"\n',
        "new": "",
    },
    {
        "id": "B2_exempt_by_expected_only",
        "lock": "test_L2_undeclared_tautology_stays_red",
        "old": '        if (color == "RED" and intent.get(r["criterion_id"])\n'
               '                and r.get("verdict") == "tautology_always_true"):\n',
        "new": '        if (color == "RED"\n'
               '                and r.get("verdict") == "tautology_always_true"):\n',
    },
    {
        "id": "B3_reuse_product_name",
        "lock": "test_L6_two_sweeps_use_distinct_product_names",
        "old": '    _seq = next(_OUT_SEQ)\n'
               '    out = tmp_dir / f"sweep_{idx}_{digest[:8]}_{_seq}.json"\n',
        "new": '    out = tmp_dir / f"sweep_{idx}_{digest[:8]}.json"\n',
    },
]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    before = sha(SRC)
    original = SRC.read_text(encoding="utf-8")
    rows = []
    with tempfile.TemporaryDirectory(prefix="mut1373_") as td:
        tmp = Path(td)
        for v in VARIANTS:
            if v["old"] not in original:
                rows.append({"id": v["id"], "constructed": False,
                             "caught": None, "note": "anchor not found"})
                continue
            patched = original.replace(v["old"], v["new"], 1)
            if patched == original:
                rows.append({"id": v["id"], "constructed": False,
                             "caught": None, "note": "replacement was a no-op"})
                continue
            work = tmp / v["id"]
            (work / "scripts").mkdir(parents=True)
            (work / "tests").mkdir()
            (work / "configs").mkdir()
            (work / "inbox").mkdir()
            (work / "scripts" / "prereg_gate_sweep.py").write_text(patched, encoding="utf-8")
            for f in ("prereg_criterion_gate.py",):
                shutil.copy2(ROOT / "scripts" / f, work / "scripts" / f)
            shutil.copy2(ROOT / "tests" / "test_prereg_gate_identity_contract.py",
                         work / "tests" / "test_prereg_gate_identity_contract.py")
            for f in (ROOT / "configs").glob("prereg_criteria_regression_1362.json"):
                shutil.copy2(f, work / "configs" / f.name)
            det = ROOT / "inbox" / "glm_h8_criterion_detector.py"
            if det.exists():
                shutil.copy2(det, work / "inbox" / det.name)
            proc = subprocess.run(
                [str(PY), "-m", "pytest",
                 f"tests/test_prereg_gate_identity_contract.py::{v['lock']}", "-q", "--no-header"],
                cwd=str(work), capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=600)
            rows.append({"id": v["id"], "lock": v["lock"], "constructed": True,
                         "caught": proc.returncode != 0,
                         "tail": (proc.stdout or "")[-200:]})

    after = sha(SRC)
    all_constructed = all(r["constructed"] for r in rows)
    all_caught = all(r.get("caught") for r in rows if r["constructed"])
    verdict = ("M1_all_mutations_caught" if (all_constructed and all_caught and before == after)
               else "M2_mutation_escaped" if all_constructed
               else "M3_variant_not_constructed")
    res = {"docs": "1373", "date": "2026-11-15", "variants": rows,
           "all_constructed": all_constructed, "all_caught": all_caught,
           "source_sha_before": before, "source_sha_after": after,
           "source_untouched": before == after, "verdict": verdict}
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "| source untouched", before == after)
    for r in rows:
        print(" ", r["id"], "constructed", r["constructed"], "caught", r.get("caught"))
    return 0


if __name__ == "__main__":
    sys.exit(main())