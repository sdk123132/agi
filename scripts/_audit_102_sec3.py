"""Re-audit of docs/102 §3 from the saved lifelong JSONs (no rerun needed).

For each world and each carry mode, compare the 'learned' (carry-over) arm with
the 'fresh' arm inside the same trajectories. Blocks: lives 1-2 (before any
carry could matter), 3-5, 6-10. The §3.2 table reported three deltas per mode;
this script prints every block so the claim can be re-derived instead of quoted.
"""
import glob
import json
import os

WORLDS = ["clean", "p_vision", "p_hazard", "p_body"]
MODES = ["counts", "sigma", "cal", "full"]
BLOCKS = ["lives_1-2", "lives_3-5", "lives_6-10"]

print("%-9s %-7s %10s %10s %10s   %10s %10s" % (
    "world", "mode", BLOCKS[0], BLOCKS[1], BLOCKS[2], "L6-10", "learn-fresh"))
print("-" * 78)
summary = {}
for w in WORLDS:
    for m in MODES:
        p = "results/curiosity_lifelong_%s_%s_ab.json" % (w, m)
        if not os.path.exists(p):
            print("MISSING", p)
            continue
        d = json.load(open(p, encoding="utf-8"))
        cells = []
        for b in BLOCKS:
            v = d["blocks"].get(b, {})
            lr, fr = v.get("learned"), v.get("fresh")
            cells.append("n/a" if lr is None else "%+.3f" % (lr - fr))
        v = d["blocks"].get("lives_6-10", {})
        delta = None if v.get("learned") is None else v["learned"] - v["fresh"]
        summary[(w, m)] = delta
        print("%-9s %-7s %10s %10s %10s" % (w, m, cells[0], cells[1], cells[2]))
print()
print("Per-mode mean over the four worlds (learned - fresh, lives 6-10):")
for m in MODES:
    vals = [summary[(w, m)] for w in WORLDS if (w, m) in summary and summary[(w, m)] is not None]
    if vals:
        print("  %-7s n=%d  mean %+.4f   values %s" % (
            m, len(vals), sum(vals) / len(vals), ["%+.3f" % v for v in vals]))
