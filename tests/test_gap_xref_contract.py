"""docs/1367/1368: the criterion-gate cross-reference must stay an ASIDE.

Two ways this could rot, both locked here:
  X2 it silently joins the violation count / exit code (baseline shift)
  X3 a broken or absent sweep makes the gaps checker itself fail (fragility)
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = ROOT / ".venv" / "Scripts" / "python.exe"
CHECKER = ROOT / "scripts" / "avoidable_gap_check.py"


def _run():
    p = subprocess.run([str(PY), str(CHECKER), "--strict", "--no-write"],
                       cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=600)
    m = re.search(r"checked (\d+) \| violations (\d+)", p.stdout)
    return p, (int(m.group(1)), int(m.group(2))) if m else None


def test_x1_counts_and_exit_unchanged_and_xref_present():
    p, counts = _run()
    assert counts is not None, "checker must still print its counts"
    checked, violations = counts
    # historical baseline recorded in docs/1367 §4 (pre-wiring measurement)
    assert violations == 90, f"violation count shifted: {violations}"
    assert checked >= 242
    assert "[xref]" in p.stdout, "cross-reference line must appear"
    # exit code still driven by gaps violations only (90 > 0 => strict exit 1)
    assert p.returncode == 1


def test_x2_xref_not_counted_as_violation():
    src = CHECKER.read_text(encoding="utf-8")
    body = src[src.index("def main()"):]
    # the xref call must sit AFTER violations is finalised and must not rebind it
    assert "print_criterion_gate_xref()" in body
    tail = body[body.index("print_criterion_gate_xref()"):]
    assert "violations" not in tail.split("return")[0], "xref must not touch violations"
    assert "return 1 if (strict and violations) else 0" in body


def test_x3_absent_sweep_degrades_not_fails(tmp_path, monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location("gapchk", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["gapchk"] = mod
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "ROOT", str(tmp_path))  # no scripts/ dir here
    mod.print_criterion_gate_xref()  # must not raise


def test_x4_zero_drift():
    _, a = _run()
    _, b = _run()
    assert a == b