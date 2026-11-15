"""docs/1375: does the new paired xref lock actually bite?

The old lock hardcoded `violations == 90`, which caught nothing about the
cross-reference itself -- it just froze a historical snapshot. The replacement
pairs xref-on against xref-off on the same document set. To prove it is not
ceremonial, restore the defect it claims to prevent (xref mutating the count)
on a TEMPORARY COPY and require the lock to turn red.

The real checker is never modified; its SHA-256 is compared before and after.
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
SRC = ROOT / "scripts" / "avoidable_gap_check.py"
OUT = ROOT / "results" / "mutation_check_1375_v4.json"

# The defect: the aside mutates the violation count.
#
# docs/1376 §3: the first mutant was `violations += 1`, which is a CONSTANT-
# CONSERVATIVE perturbation on this document set -- violations is already 90, so
# the strict exit code stays 1 in both arms and the printed line is emitted
# before the mutation. It escaped for a legitimate reason: it changed no
# observable. Institutional patch 3 forbids exactly this kind of mutant.
# Zeroing the count DOES flip the exit code (1 -> 0), so it is observable.
# docs/1376 §3, third iteration -- the honest conclusion:
# the PAIRED lock (x5) cannot catch count contamination BY DESIGN. It disables
# the aside by replacing the function, and a function cannot rebind main()'s
# local `violations`; contamination can only happen at the call site, which the
# stub does not remove. So the structural lock x2 (source assertion: nothing
# after the xref call may rebind `violations`) is the one with teeth here.
# This mutant therefore targets the call site and the WHOLE lock file is run,
# recording which lock actually fires.
ANCHOR = '    print_criterion_gate_xref()'
MUTANT = '    print_criterion_gate_xref()\n    violations += 1'


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    before = sha(SRC)
    original = SRC.read_text(encoding="utf-8")
    if ANCHOR not in original:
        res = {"docs": "1375", "constructed": False,
               "note": "anchor not found", "verdict": "M3_variant_not_constructed"}
        if OUT.exists():
            print("refuse to overwrite", OUT)
            return 1
        OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print("verdict M3_variant_not_constructed (anchor missing)")
        return 1

    patched = original.replace(ANCHOR, MUTANT, 1)
    rows = []
    with tempfile.TemporaryDirectory(prefix="mut1375_") as td:
        work = Path(td)
        (work / "scripts").mkdir(parents=True)
        (work / "tests").mkdir()
        (work / "docs").mkdir()
        (work / "results").mkdir()
        (work / "scripts" / "avoidable_gap_check.py").write_text(patched, encoding="utf-8")
        shutil.copy2(ROOT / "tests" / "test_gap_xref_contract.py",
                     work / "tests" / "test_gap_xref_contract.py")
        # the checker needs the claims registry and the document set
        for f in (ROOT / "results").glob("claims_registry_forward_*.json"):
            shutil.copy2(f, work / "results" / f.name)
        for f in (ROOT / "docs").glob("*.md"):
            shutil.copy2(f, work / "docs" / f.name)
        proc = subprocess.run(
            [str(PY), "-m", "pytest", "tests/test_gap_xref_contract.py",
             "-q", "--no-header"],
            cwd=str(work), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=1800)
        out = proc.stdout or ""
        fired = sorted({ln.split("::")[1].split()[0]
                        for ln in out.splitlines() if ln.startswith("FAILED")})
        rows.append({"id": "B1_xref_rebinds_violations_after_call",
                     "locks_run": "all five",
                     "constructed": True, "caught": proc.returncode != 0,
                     "locks_that_fired": fired,
                     "tail": out[-400:]})

    after = sha(SRC)
    caught = rows[0]["caught"]
    verdict = ("M1_mutation_caught" if (caught and before == after)
               else "M2_mutation_escaped" if before == after
               else "M4_source_modified")
    res = {"docs": "1375", "date": "2026-11-15", "variants": rows,
           "source_sha_before": before, "source_sha_after": after,
           "source_untouched": before == after, "verdict": verdict}
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "| source untouched", before == after)
    for r in rows:
        print(" ", r["id"], "caught", r["caught"])
    return 0


if __name__ == "__main__":
    sys.exit(main())