"""Band three-check, v2: field-level AND content-level, with hit classification.

Content hits are usually record_hash substrings or cross-references to other
bands, not real consumption. This prints the surrounding context so the caller
can classify instead of guessing (docs/848-850 discipline).
"""
import glob
import json
import os
import re

CANDS = {
    "D5_R1only_A": (6600000, 6600080),
    "D5_R1only_B": (6650000, 6650080),
    "VA_src_A": (6700000, 6700200),
    "VA_src_B": (6750000, 6750200),
    "explore_A": (6800000, 6800060),
    "explore_B": (6850000, 6850060),
}
want = set()
for lo, hi in CANDS.values():
    want |= set(range(lo, hi))

# 1) field-level
bad = []
n = 0
for f in glob.glob("results/*.json"):
    n += 1
    try:
        d = json.load(open(f, encoding="utf-8", errors="replace"))
    except Exception:
        continue

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(v, int) and v in want and k not in ("step", "steps", "t"):
                    bad.append((os.path.basename(f), k, v))
                    return
                walk(v)
        elif isinstance(o, list):
            for v in o[:4000]:
                walk(v)
    walk(d)

print("scanned:", n, " field-level hits(any int key except step):", len(bad))
for b in bad[:12]:
    print("   ", b)

# 2) content-level with context, to classify hash-substring vs real seed
print()
state = open("auto-state-agi.md", encoding="utf-8").read()
for name, (lo, hi) in CANDS.items():
    t = str(lo)
    print("%-14s %d-%d  in_auto_state=%s" % (name, lo, hi - 1, t in state))
    shown = 0
    for f in glob.glob("results/*.json"):
        try:
            txt = open(f, encoding="utf-8", errors="replace").read()
        except Exception:
            continue
        for m in re.finditer(r".{40}" + t + r".{25}", txt):
            frag = m.group(0).replace("\n", " ")
            # a hash substring has hex chars immediately around the digits
            i = frag.find(t)
            before = frag[max(0, i - 1):i]
            after = frag[i + len(t):i + len(t) + 1]
            kind = "HASH?" if (before.isalnum() and before.lower() in "0123456789abcdef") else "seed?"
            print("      [%s] %s | %s" % (kind, os.path.basename(f)[:38], frag[:95]))
            shown += 1
            break
        if shown >= 2:
            break