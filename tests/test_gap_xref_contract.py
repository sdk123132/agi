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
    """docs/1375: lock the BEHAVIOUR, not a historical snapshot.

    The original assertion `violations == 90` froze the measurement taken in
    docs/1367 §4 as a permanent constant. That was a one-off before/after
    comparison, not an invariant: any new pre-registration missing its gaps line
    would turn this red for a reason unrelated to the cross-reference. The real
    invariant is checked by pairing in test_x5 below.
    """
    p, counts = _run()
    assert counts is not None, "checker must still print its counts"
    checked, violations = counts
    assert checked > 0 and violations >= 0
    assert "[xref]" in p.stdout, "cross-reference line must appear"
    # exit code is driven by gaps violations alone
    assert p.returncode == (1 if violations else 0)


def test_x5_xref_does_not_change_counts_paired():
    """The genuine invariant: same document set, xref on vs off => same counts.

    Runs the checker twice in-process, once with the cross-reference printer
    stubbed out, and compares. This is the before/after comparison docs/1367 §4
    performed by hand, made permanent without hardcoding its result.
    """
    import importlib.util

    spec = importlib.util.spec_from_file_location("gapchk_pair", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["gapchk_pair"] = mod
    spec.loader.exec_module(mod)

    def counts_with(xref_enabled):
        """Return (checked, violations, exit_code).

        The exit code MUST be part of the comparison: the counts line is printed
        before the xref call, so a defect that inflates `violations` afterwards
        leaves the printed numbers untouched and only shows up in the return
        value. The first version of this lock compared printed counts alone and
        the mutation escaped (docs/1376 §3).
        """
        argv = sys.argv
        stdout = sys.stdout
        import io
        buf = io.StringIO()
        original = mod.print_criterion_gate_xref
        try:
            if not xref_enabled:
                mod.print_criterion_gate_xref = lambda: None
            sys.argv = ["avoidable_gap_check.py", "--strict", "--no-write"]
            sys.stdout = buf
            rc = mod.main()
        finally:
            mod.print_criterion_gate_xref = original
            sys.argv = argv
            sys.stdout = stdout
        m = re.search(r"checked (\d+) \| violations (\d+)", buf.getvalue())
        assert m, "counts line must be printed in both arms"
        return int(m.group(1)), int(m.group(2)), rc

    assert counts_with(True) == counts_with(False)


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