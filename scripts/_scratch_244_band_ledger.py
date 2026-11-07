"""docs/244 (P0.2): merge the lab ledger and the mainline registry into one view.

Read-only: loads the same JSONs the lab audit uses, applies the same conservative
+499 rule for mainline declared bases, merges overlapping segments and reports the
free gaps. Nothing is registered here; this is the instrument the next
registration must consult.

output: results/band_ledger_merged_20261107.json
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "band_ledger_merged_20261107.json"

EXTRA = [
    (590000, 590179, "AL30 own band"),
    (890100, 890499, "AL31 ghost bands"),
    (895100, 895499, "AL31 ghost bands"),
    (910000, 910099, "AL32 main_A"),
    (910500, 910599, "AL32 main_B"),
    (911000, 911099, "AL32 static_fp_control"),
    (932000, 959999, "episodic v4 formal ablation block"),
    (962000, 966999, "episodic v4.1 formal training"),
    (967000, 971999, "episodic v4.1 formal target"),
    (990000, 991199, "episodic v4.1 femacomp training"),
    (995000, 996199, "episodic v4.1 femacomp target"),
    (973000, 973079, "AL35 second band"),
    (960100, 960179, "docs/207 independent band"),
    (949100, 949299, "l2real bands A (949100-949299)"),
    (949600, 949799, "l2real bands B (949600-949799)"),
    (950100, 950159, "l2real source sparse_mid6"),
]

QUERIES = [(974000, 974739), (911200, 911999), (943100, 943699), (943600, 943699)]


def merge(segs):
    segs = sorted(segs)
    out = []
    for lo, hi, src in segs:
        if out and lo <= out[-1][1] + 1:
            if hi > out[-1][1]:
                out[-1] = (out[-1][0], hi, out[-1][2] + " + " + src)
        else:
            out.append((lo, hi, src))
    return out


def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def main() -> int:
    segs = []
    al20 = load("algo_lab/results/uv4/al20_seed_audit.json")
    for s in al20["consumed_segments"]:
        segs.append((int(s["start"]), int(s["end"]), "AL20 base ledger"))
    n_al20 = len(segs)

    al30 = load("algo_lab/results/al30/al30_seed_audit.json")
    post = al30["post_ledger_segments"]
    for s in post:
        segs.append((int(s["start"]), int(s["end"]), "AL30 post ledger"))
    n_al30 = len(post)

    segs.extend(EXTRA)

    reg = load("results/band_registry_20261107_v2.json")["declared_bands"]
    reg_bases = sorted(int(k) for k in reg)
    n_reg = 0
    for b in reg_bases:
        if 900000 <= b <= 999999:
            segs.append((b, b + 499, f"mainline registry base {b} (+499 conservative)"))
            n_reg += 1

    merged = merge(segs)

    # free gaps inside the 900000-999999 window
    gaps = []
    prev = 899999
    for lo, hi, _ in merged:
        if hi < 900000 or lo > 999999:
            continue
        if lo - prev - 1 >= 80:
            gaps.append({"start": prev + 1, "end": lo - 1, "size": lo - prev - 1})
        prev = max(prev, hi)
    if prev < 999999:
        gaps.append({"start": prev + 1, "end": 999999, "size": 999999 - prev})

    queries = {}
    for lo, hi in QUERIES:
        hit = [(a, b, s) for a, b, s in merged if not (b < lo or a > hi)]
        queries[f"{lo}-{hi}"] = {
            "free": not hit,
            "overlaps": [{"start": a, "end": b, "provenance": s} for a, b, s in hit],
        }

    payload = {
        "purpose": "single merged view of lab ledger + mainline registry (P0.2)",
        "registry": "docs/244",
        "sources": {
            "al20_seed_audit_segments": n_al20,
            "al30_post_segments": n_al30,
            "mainline_registry_bases_in_window": n_reg,
            "extra_handlisted": len(EXTRA),
        },
        "merged_segments": len(merged),
        "merged": [{"start": a, "end": b, "provenance": s} for a, b, s in merged],
        "free_gaps_900k_999k_min80": gaps,
        "queries": queries,
        "note": ("no band is registered by this file; it only reports what the two "
                 "ledgers together already claim"),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("sources", payload["sources"])
    print("merged segments", len(merged))
    print("free gaps (>=80) in 900k-999k:", [(g["start"], g["end"], g["size"]) for g in gaps][:12])
    for q, v in queries.items():
        print(q, "free" if v["free"] else "OCCUPIED", v["overlaps"][:2])
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
