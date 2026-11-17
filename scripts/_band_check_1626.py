"""Three-check candidate seed bands before any new run (docs discipline)."""
import glob
import json
import os

CANDS = {
    "D5_R1only_A": (6200000, 6200080),
    "D5_R1only_B": (6250000, 6250080),
    "VA_src_A": (6300000, 6300200),
    "VA_src_B": (6350000, 6350200),
    "explore_A": (6400000, 6400060),
    "explore_B": (6450000, 6450060),
}
want = set()
for lo, hi in CANDS.values():
    want |= set(range(lo, hi))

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
                if k in ("seed", "world", "world_seed") and isinstance(v, int) and v in want:
                    bad.append((os.path.basename(f), k, v))
                    return
                walk(v)
        elif isinstance(o, list):
            for v in o[:4000]:
                walk(v)
    walk(d)

print("scanned result JSONs:", n)
print("real seed-field hits:", len(bad))
for b in bad[:10]:
    print("  ", b)

state = open("auto-state-agi.md", encoding="utf-8").read()
for name, (lo, hi) in CANDS.items():
    print("%-14s %d-%d  in_auto_state=%s" % (name, lo, hi - 1, str(lo) in state))