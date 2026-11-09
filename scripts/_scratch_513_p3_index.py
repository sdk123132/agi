"""docs/513: the canonical index cannot see the P3 block results, and none of them carry a verdict.

docs/409 made results/verdict_index_*.json the single downstream entry point, but it scans a
fixed PATTERNS list (stuck_escape, deep_sweep, placebo, matched_placebo, split3) from that
era. Every P3 result since then is a *_blocks_*.json with no "verdict" key, so downstream
code reading the index sees none of docs/469-511.

This builds the missing view - one entry per block file, with the word computed by
scripts/verdict.py:word() (v7 is the only source) - and cross-checks it against the word
each document actually used. A mismatch is a real finding, not a formatting nit.

output: results/p3_index_20261115.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
R = os.path.join(ROOT, "results")

from scripts.verdict import word  # noqa: E402

# what each document claims, for the cross-check
CLAIMED = {
    "p3_worst_spawn_blocks_20261113.json": "显著优于",
    "p3_good_spawn_blocks_20261113.json": "显著优于",
    "p3_mid_spawn_blocks_20261113.json": "显著优于",
    "p3_sparse8_blocks_20261113.json": "显著优于",
    "p3_sparse8_mid_blocks_20261113.json": "低于可判门",
    "p3_sparse8_ge2_blocks_20261113.json": "劣于",
    "p3_sparse8_family_blocks_20261113.json": "低于可判门",
    "p3_sparse_short_blocks_20261113.json": "低于可判门",
    "p3_nominlo_blocks_20261113.json": "显著优于",
    "p3_repl_blocks_20261113.json": "显著优于",
    "p3_sense_long_blocks_20261113.json": "显著劣于",
    "p3_sparse_mid_blocks_20261113.json": "显著劣于",
    "opp_cost_blocks_20261113.json": "低于可判门",
}


def main() -> int:
    out_path = os.path.join(R, "p3_index_20261115.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    entries, mismatches, no_verdict = [], [], 0
    for f in sorted(os.listdir(R)):
        if not (f.endswith(".json") and "blocks_" in f and f.startswith(("p3_", "opp_cost"))):
            continue
        d = json.load(open(os.path.join(R, f), encoding="utf-8"))
        bd = d.get("block_delta")
        if not bd or "ci95" not in bd:
            continue
        s = d.get("signs") or {}
        w = word(s.get("positive", 0), s.get("negative", 0),
                 bd["ci95"][0], bd["ci95"][1],
                 s.get("p_two_sided", 1.0), d.get("blocks", 0))
        if "verdict" not in d:
            no_verdict += 1
        claimed = CLAIMED.get(f)
        entries.append({"file": f, "family": d.get("family"), "blocks": d.get("blocks"),
                        "mean": bd["mean"], "ci": bd["ci95"], "mde": bd.get("mde"),
                        "signs": [s.get("positive"), s.get("negative"), s.get("tie")],
                        "p_two": s.get("p_two_sided"), "machine_word": w,
                        "documented_word": claimed,
                        "has_verdict_key": "verdict" in d})
        if claimed is not None and claimed != w:
            mismatches.append({"file": f, "documented": claimed, "machine": w})
    out = {"registry": "docs/513", "indexed": len(entries),
           "without_verdict_key": no_verdict, "mismatches": mismatches,
           "entries": entries,
           "note": "machine_word from scripts/verdict.py:word() reading "
                   "configs/policy_axisA_v7.json#verdict_vocabulary"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for e in entries:
        flag = "" if (e["documented_word"] in (None, e["machine_word"])) else "  <-- MISMATCH"
        print("%-42s blocks %2d mean %+.5f | %s%s"
              % (e["file"], e["blocks"], e["mean"], e["machine_word"], flag))
    print("indexed %d | without verdict key %d | mismatches %d"
          % (len(entries), no_verdict, len(mismatches)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
