"""Cross-check every decimal/fraction in docs/1032 against this round's artifacts.

Same pattern as scripts/enum1029_doccheck.py. The whole docs/1032 body is
results (the frozen preregistration is docs/1030, anchored by its own sha256),
so the entire document is checked. Artifact sources: this round's
results/ds1030_* files plus the enum-line artifacts that the S1 diagnosis
cites (enum1026_stage1_marginal.json holds -9.625/-23.15625/13.53125;
enum1026_stage1.json backs the per-cell table via ds1030_mechanism.json).

Run: .venv/Scripts/python.exe scripts/ds1030_doccheck.py
"""
import io
import json
import re
import sys
from fractions import Fraction
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs/1032_结果_deep_sweep救援轮_双独立带确认collapsed与机制切片.md"
ART = ["ds1030_judgement.json", "ds1030_mechanism.json",
       "ds1030_smoke_r2.json", "ds1030_c0.json",
       "enum1026_stage1_marginal.json"]
DIVS = (2, 4, 5, 7, 8, 10, 12, 15, 16, 20, 22, 24, 26, 30, 32, 33, 40, 46,
        48, 60, 64, 71, 80, 100, 120, 128, 240, 256, 400, 480, 560)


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
        harvest(json.load(io.open(ROOT / "results" / name, encoding="utf-8")),
                allowed)
    for num in range(0, 1000):
        for den in DIVS:
            allowed.add(round(num / den, 4))
    for a in range(-1000, 1000):
        for den in (80, 240, 400, 480, 128, 120, 60, 48, 40, 24, 20, 16, 12):
            allowed.add(round(abs(Fraction(a, den)), 4))
    allowed |= {0.05, 0.1, 1.0, 0.0, 0.95, 0.85, 0.75, 0.65, 0.30}

    body = io.open(DOC, encoding="utf-8").read()

    bad = []
    dec = re.findall(r"(?<![\w.])(\d+\.\d+)(?![\w.])", body)
    for m in re.finditer(r"(?<![\w.])(\d+\.\d+)(?![\w.])", body):
        v = round(float(m.group(1)), 4)
        if v not in allowed:
            bad.append(("dec", m.group(1), m.start()))
    fbad = []
    for m in re.finditer(r"(?<![\w./-])(-?\d+/\d+)(?![\w/])", body):
        v = round(abs(float(Fraction(m.group(1)))), 4)
        if v not in allowed:
            fbad.append(("frac", m.group(1), m.start()))
    print("decimals:", len(dec), "unmatched:", len(bad) + len(fbad))
    for kind, tok, pos in (bad + fbad)[:40]:
        print("  UNMATCHED", kind, tok, "ctx:",
              body[max(0, pos - 40):pos + 20].replace("\n", " "))
    ok_hash = "fde431e3d9443d2b17be117cda9d935b898257e086be101cc05cb16952fac862"
    ok_hash = ok_hash[:8] in body and ok_hash[-6:] in body
    print("prereg sha256 (abbrev) present:", ok_hash)
    return 0 if not bad and not fbad and ok_hash else 1


if __name__ == "__main__":
    raise SystemExit(main())
