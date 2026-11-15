"""Cross-check every decimal/fraction in docs/1029 against this round's artifacts.

Same pattern as scripts/enum1026_doccheck.py. docs/1029 section 8 must only
contain numbers backed by results/enum1029_bands.json (+ the enumerated
fraction/divisor expansions), plus the preregistration sha256 and a few
whitelisted integers-as-text.

Run: .venv/Scripts/python.exe scripts/enum1029_doccheck.py
"""
import io
import json
import re
import sys
from fractions import Fraction
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs/1029_预注册加结果_枚举幸存配置盲带复现_五条新独立带_确认轮.md"
ART = ["enum1029_bands.json"]
DIVS = (80, 240, 560, 16, 40, 20, 60, 10, 100, 256, 128, 2, 4, 8, 400)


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
    for num in range(0, 580):
        for den in DIVS:
            allowed.add(round(num / den, 4))
    for a in range(-580, 580):
        for den in (80, 240, 400):
            allowed.add(round(abs(Fraction(a, den)), 4))
    allowed |= {0.05, 0.1, 1.0, 0.0, 0.95, 0.85, 0.75, 0.65}

    body = io.open(DOC, encoding="utf-8").read()
    # only section 8 onward is checked against artifacts (section 1-7 is the
    # frozen preregistration, verified by its sha256 recorded in section 8)
    start = body.index("## 8. 结果")
    body = body[start:]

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
    # prereg hash presence
    ok_hash = "ed8e34ef91a9ef56c56f5b03264591af2344ad3cd04422ad39dcaf9516543879" in body
    print("prereg sha256 present:", ok_hash)
    return 0 if not bad and not fbad and ok_hash else 1


if __name__ == "__main__":
    raise SystemExit(main())
