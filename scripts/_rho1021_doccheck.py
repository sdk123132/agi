"""Cross-check every decimal in docs/1021 §6.6 against the round's artifacts.

The repo-wide check_doc_numbers.py only covers a handful of legacy docs, so the
new section needs its own pass. Integers >= 1000 are line numbers / doc numbers /
seed offsets and are skipped; registered thresholds are whitelisted.
"""
import io
import json
import re
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs/1021_预注册_把死掉的空间密度场接回前沿决策_往哪探索_更正docs179零效应解释.md"
ART = ["rho1021_judgement.json", "rho1021_stageB_off0_r2.json",
       "rho1021_stageB_off4000000_r2.json", "rho1021_dose.json",
       "rho1021_stageA_r3.json", "rho1021_precheck.json"]

THRESHOLDS = {0.05, 0.10, 1.25, 10.0, 2.0, 0.025, 0.0125, 0.95, 0.8, 5.0, 1.5,
              0.5, 1.0, 0.0, 2.5, 4.0, 0.4, 0.25, 0.75, 0.2, 0.9, 0.02, 0.975}


def harvest(obj, acc):
    if isinstance(obj, dict):
        for v in obj.values():
            harvest(v, acc)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            harvest(v, acc)
    elif isinstance(obj, bool):
        acc.add(0.0 if not obj else 1.0)
    elif isinstance(obj, (int, float)):
        acc.add(round(float(obj), 4))
        acc.add(round(abs(float(obj)), 4))
        if isinstance(obj, int) and obj != 0:
            for den in (80, 120, 240, 16, 40, 20, 60, 560, 720):
                acc.add(round(abs(obj) / den, 4))


def main():
    allowed = set()
    for name in ART:
        p = ROOT / "results" / name
        if p.exists():
            harvest(json.load(io.open(p, encoding="utf-8")), allowed)
    # exact rationals the judge used for the threshold gates
    for a in (-3, -1, 0, 1, 3, 7, 11, -7, -11):
        for b in (80, 120, 240, 16, 40, 60):
            allowed.add(round(abs(float(Fraction(a, b))), 4))
    allowed |= {round(x, 4) for x in THRESHOLDS}

    lines = io.open(DOC, encoding="utf-8").read().splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("### 6.6"))
    body = "\n".join(lines[start:])

    bad = []
    for m in re.finditer(r"(?<![\w.])(\d+\.\d+)(?![\w.])", body):
        v = round(float(m.group(1)), 4)
        if v in allowed:
            continue
        ln = start + body[:m.start()].count("\n") + 1
        bad.append((ln, m.group(1)))

    ints = sorted({int(m.group(1)) for m in re.finditer(r"(?<![\w.])(\d{1,3})(?![\w.])", body)})
    print("section_lines", len(lines) - start)
    print("decimals_checked", len(re.findall(r"(?<![\w.])(\d+\.\d+)(?![\w.])", body)))
    print("unmatched_decimals", len(bad))
    for ln, s in bad:
        print("  line", ln, s, "|", lines[ln - 1].strip()[:150])
    print("small_integers_present", ints)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())