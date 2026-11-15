"""Cross-check every decimal in docs/1023 (and optionally docs/1022) against
the round's artifacts, mirroring scripts/_rho1021_doccheck.py.

Artifacts harvested: all results/hf_adop1022_*.json plus the five source band
artifacts cited by the five-band appendix. Integers >= 1000 are line/doc
numbers / seed offsets and skipped; small integers are listed for eyeballing.
Load-bearing fraction strings ("41/80" etc.) are asserted verbatim.

Run: .venv/Scripts/python.exe scripts/hf_adop1022_doccheck.py [--doc 1023|1022|both]
"""
import argparse, io, json, re
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ["hf_adop1022_smoke.json", "hf_adop1022_smoke_r1.json",
       "hf_adop1022_c0.json", "hf_adop1022_c2.json",
       "hf_adop1022_band_r1.json", "hf_adop1022_verdict_r1.json",
       "hf_adop1022_fiveband.json",
       "harvest_first_confirm_off0.json",
       "harvest_first_confirm_off3700000.json",
       "harvest_first_confirm_off3800000.json",
       "hf1020_path_r2_off3900000.json"]
DENOMS = (80, 120, 240, 16, 40, 20, 60, 5, 15, 3)
# load-bearing exact strings that must appear in docs/1023
MUST_STRINGS_1023 = ["41/80", "5/16", "43/60", "1/4194304", "57/16",
                     "241/80", "821/240", "59/15", "1742",
                     "adopted_v015_fifth_band"]
MUST_STRINGS_1022 = ["Fraction(57,16)", "Fraction(241,80)", "B=10000",
                     "4100500", "4150000"]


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
            for den in DENOMS:
                acc.add(round(abs(obj) / den, 4))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--doc", default="1023",
                    choices=["1022", "1023", "both"])
    args = ap.parse_args()

    allowed = set()
    for name in ART:
        p = ROOT / "results" / name
        if p.exists():
            harvest(json.load(io.open(p, encoding="utf-8")), allowed)
        else:
            print("WARN missing artifact", name)
    for f in (0.05, 0.0125, 0.025, 0.0, 1.0, 300.0, 0.1, 0.2, 0.4, 0.5):
        allowed.add(round(f, 4))

    docs = ["1022", "1023"] if args.doc == "both" else [args.doc]
    rc = 0
    for num in docs:
        hits = [p for p in (ROOT / "docs").glob(f"{num}_*.md")]
        doc = hits[0]
        body = io.open(doc, encoding="utf-8").read()
        body = re.sub(r"`[^`]*`", lambda m: m.group(0).replace(".", "\u00b7"),
                      body)  # keep code spans but protect their dots? no: keep
        # ^ simpler: check ALL decimals including code spans
        bad = []
        for m in re.finditer(r"(?<![\w.])(\d+\.\d+)(?![\w.])", body):
            v = round(float(m.group(1)), 4)
            if v in allowed:
                continue
            ln = body[:m.start()].count("\n") + 1
            bad.append((ln, m.group(1)))
        ints = sorted({int(m.group(1)) for m in
                       re.finditer(r"(?<![\w.])(\d{1,3})(?![\w.])", body)})
        must = MUST_STRINGS_1023 if num == "1023" else MUST_STRINGS_1022
        missing = [s for s in must if s not in body]
        print(f"== docs/{num}: {doc.name}")
        print("   decimals_checked",
              len(re.findall(r"(?<![\w.])(\d+\.\d+)(?![\w.])", body)))
        print("   unmatched_decimals", len(bad))
        for ln, s in bad:
            print(f"   line {ln}: {s}")
        print("   missing_required_strings", missing)
        print("   small_integers_present", ints)
        if bad or missing:
            rc = 1
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
