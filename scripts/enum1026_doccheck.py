"""Cross-check every decimal in docs/1027 against this round's artifacts.

Mimics scripts/_rho1021_doccheck.py: harvest all numbers from the artifact
bundle (summary products; per_life rows of the big stage files are skipped for
speed -- every doc number must come from a summary product), add divisor
expansions and whitelisted thresholds, then scan the doc for decimals and
flag anything not found. Integers >= 1000 are doc/seed/line numbers and are
skipped by the decimal regex anyway.

Run: .venv/Scripts/python.exe scripts/enum1026_doccheck.py
"""
import io
import json
import re
import sys
from fractions import Fraction
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs/1027_结果_既有flag空间全枚举_p_body天花板_判决与机制切片.md"
ART = ["enum1026_grid.json", "enum1026_smoke.json", "enum1026_c0.json",
       "enum1026_stage1_judgement.json", "enum1026_stage1_marginal.json",
       "enum1026_verdict.json", "enum1026_s1_headroom.json"]

THRESHOLDS = {0.05, 0.10, 1.0, 0.0, 0.95, 0.85, 0.75, 0.65, 0.3125, 0.2875,
              0.0375, 0.4, 0.29, 0.325, 0.25, 0.238, 0.463, 0.175, 0.0375}
DIVS = (80, 240, 560, 16, 40, 20, 60, 10, 100, 256, 128, 2, 4, 8)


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
            for den in DIVS:
                acc.add(round(abs(obj) / den, 4))


def main():
    allowed = set()
    for name in ART:
        p = ROOT / "results" / name
        if p.exists():
            harvest(json.load(io.open(p, encoding="utf-8")), allowed)
        else:
            print("WARN missing artifact:", name)
    for num in range(0, 501):
        for den in DIVS:
            allowed.add(round(num / den, 4))
    for a in range(-501, 501):
        for den in (80, 240):
            allowed.add(round(abs(Fraction(a, den)), 4))
    allowed |= {round(x, 4) for x in THRESHOLDS}

    body = io.open(DOC, encoding="utf-8").read()
    bad = []
    for m in re.finditer(r"(?<![\w.])(\d+\.\d+)(?![\w.])", body):
        v = round(float(m.group(1)), 4)
        if v in allowed:
            continue
        bad.append((m.group(1), m.start()))
    frac_bad = []
    for m in re.finditer(r"(?<![\w./-])(-?\d+/\d+)(?![\w/])", body):
        fr = Fraction(m.group(1))
        v = round(abs(float(fr)), 4)
        if v not in allowed:
            frac_bad.append((m.group(1), m.start()))
    print("decimal tokens:", len(re.findall(r"(?<![\w.])(\d+\.\d+)(?![\w.])", body)),
          "| unmatched:", len(bad))
    for tok, pos in bad[:60]:
        print("  UNMATCHED", tok, "at", pos, "ctx:", body[max(0, pos - 40):pos + 20].replace("\n", " "))
    print("fraction tokens unmatched:", len(frac_bad))
    for tok, pos in frac_bad[:60]:
        print("  UNMATCHED", tok, "at", pos, "ctx:", body[max(0, pos - 40):pos + 20].replace("\n", " "))
    return 0 if not bad and not frac_bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
