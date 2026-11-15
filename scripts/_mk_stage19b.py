"""One-shot: mechanically clone stage19 into stage19b, changing ONLY constants.

Guarantees the mechanism is byte-frozen apart from band / paths / prereg ref /
verdict names / agent name / resource note.  Refuses overwrite.  Internal
_-prefix helper.
"""
import io
import re
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scripts" / "stage19_polarity_neutral.py"
DST = ROOT / "scripts" / "stage19b_polarity_replicate.py"

REPS = [
    ("docs/1133 Stage19", "docs/1135 Stage19b"),
    ("1133_预注册_Stage19_极性中立判据强弱两级_作用域固定perlife_",
     "1135_预注册_Stage19b_极性中立单变量独立带复现_"),
    ("单变量验证来源_带2220100.md", "带2226100.md"),
    ("stage19_polarity_neutral_2220100_20261113.json",
     "stage19b_polarity_neutral_2226100_20261113.json"),
    ("BAND = 2_220_100", "BAND = 2_226_100"),
    ('name = "polarity_stage19"', 'name = "polarity_stage19b"'),
    ("docs/1133", "docs/1135"),
    ("stage19_source_immaterial_weak_holds", "stage19b_replicated_source_immaterial"),
    ("stage19_validation_source_matters", "stage19b_source_matters_replication_diverges"),
    ("stage19_source_immaterial_weak_thin", "stage19b_replication_thin"),
    ('"probe": "stage19_polarity_neutral"', '"probe": "stage19b_polarity_replicate"'),
    ('"probe": "stage19"', '"probe": "stage19b"'),
    ("free mem 5.35GB -> workers<=2", "free mem 13.16GB -> workers<=4"),
]


def main():
    if DST.exists():
        print("REFUSING to overwrite", DST)
        return 2
    t = SRC.read_text(encoding="utf-8")
    for a, b in REPS:
        if a not in t:
            print("ABORT missing anchor:", a[:60])
            return 3
        t = t.replace(a, b)
    DST.write_text(t, encoding="utf-8")
    print("written", DST.name, DST.stat().st_size, "bytes")
    print("BAND:", re.search(r"BAND = [\d_]+", t).group(0))
    print("OUT:", re.search(r"stage19b_polarity_neutral_\d+_\d+\.json", t).group(0))
    print("verdicts:", sorted(set(re.findall(r"stage19b_[a-z_]+", t))))
    # frozen-mechanism sanity: core functions must be identical
    for fn in ("def classify(", "def boot_rate(", "def boot_delta(", "def run_life("):
        a = t[t.index(fn):]
        b = SRC.read_text(encoding="utf-8")
        b = b[b.index(fn):]
        print(fn, "identical_tail:", a == b)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())