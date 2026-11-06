"""Build a single index of the 146-166 gate experiments from their JSON files.

Reads results/l2real_gate_*.json (heterogeneous schemas), extracts a common
summary, writes results/l2real_gate_index.json and prints a markdown table.
No numbers are typed by hand: everything comes from the JSONs.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
OUT = RESULTS / "l2real_gate_index.json"

# filename -> (docs id, one-line scope). Registry kept here so the index is
# reproducible without guessing from timestamps.
DOCS = {
    "l2real_gate_density.json": ("docs/146", "density-gated upward marking (K)"),
    "l2real_gate_sat.json": ("docs/147", "gate density rho_free"),
    "l2real_gate_timing.json": ("docs/148", "per-step gate open/close trace"),
    "l2real_gate_evidmin.json": ("docs/149", "minimum-evidence gate (N_min)"),
    "l2real_gate_horizon.json": ("docs/150", "N_min as a fraction of HORIZON"),
    "l2real_gate_grid.json": ("docs/151", "HORIZON x N_min grid"),
    "l2real_gate_ratio.json": ("docs/152", "geometric protection (r_lo >= k*prior)"),
    "l2real_gate_combo.json": ("docs/153", "geometric AND evidence gate"),
    "l2real_gate_adapt.json": ("docs/154", "adaptive k from rho_hat"),
    "l2real_gate_adapt2.json": ("docs/155", "corrected safety window + replication"),
    "l2real_gate_exhaust.json": ("docs/156", "exhaustive s x (kd,ks) x N_min"),
    "l2real_gate_crossband.json": ("docs/157", "cross-band replication of 8 candidates"),
    "l2real_gate_h450.json": ("docs/158", "candidate family at HORIZON=450"),
    "l2real_gate_h2.json": ("docs/159", "kcandidates at H=300 vs H=450"),
    "l2real_gate_time.json": ("docs/160", "time-scheduled gate (t >= f*H)"),
    "l2real_gate_plan.json": ("docs/161", "planning-channel uncapping"),
    "l2real_gate_object.json": ("docs/162", "recording-object restriction"),
    "l2real_gate_certify.json": ("docs/163", "gate4 certification on 3 pairs"),
    "l2real_gate_sweep.json": ("docs/164", "brute force 47 arms, max(dflt,cap) baseline"),
    "l2real_gate_rank.json": ("docs/165", "47 arms re-ranked with dflt baseline"),
    "l2real_gate_replicate.json": ("docs/166", "n=400 replication of top-3"),
    "l2real_gate_prereg.json": ("docs/144/145", "earlier prereg run (pre-146 lineage)"),
}


def find_verdict(obj):
    if isinstance(obj, dict):
        v = obj.get("verdict")
        if isinstance(v, dict):
            return v
        for val in obj.values():
            r = find_verdict(val)
            if r is not None:
                return r
    elif isinstance(obj, list):
        for val in obj:
            r = find_verdict(val)
            if r is not None:
                return r
    return None


def count_arms(obj):
    fams = obj.get("families")
    if not isinstance(fams, dict):
        return None
    best = 0
    for kind, per_h in fams.items():
        if not isinstance(per_h, dict):
            continue
        for band, arms in per_h.items():
            if isinstance(arms, dict):
                best = max(best, len(arms))
    return best or None


def summary_verdict(data):
    s = data.get("summary")
    if isinstance(s, dict):
        keep = {k: s[k] for k in ("n_combos", "n_admissible", "n_candidates", "n_holds",
                                  "holds", "holds_P1", "holds_P2", "cross_band",
                                  "n_eligible", "found_C2_ge_3", "found_C2p_ge_3",
                                  "n_replicate", "replicated") if k in s}
        if keep:
            return keep
    return None


def count_candidates(obj):
    # take the MAX over the alternative keys: some files expose the same list
    # both as ``combos`` and as ``grid``, and summing would double-count.
    best = 0
    for key in ("candidates", "combos", "grid"):
        v = obj.get(key)
        if isinstance(v, (list, dict)) and v:
            best = max(best, len(v))
    return best or None


def band_count(obj):
    for key in ("bands", "pairs"):
        v = obj.get(key)
        if isinstance(v, dict):
            return len(v)
    return None


def main() -> int:
    rows = []
    for path in sorted(RESULTS.glob("l2real_gate_*.json")):
        if path.name == OUT.name:
            continue
        doc = DOCS.get(path.name, ("?", "unregistered file"))
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            rows.append({"file": path.name, "docs": doc[0], "scope": doc[1],
                         "error": str(exc)[:200]})
            continue
        verdict = find_verdict(data) or summary_verdict(data)
        rows.append({
            "file": path.name,
            "docs": doc[0],
            "scope": doc[1],
            "n": data.get("n"),
            "bands": band_count(data),
            "arms": count_arms(data),
            "candidates": count_candidates(data),
            "horizons": data.get("horizons") or data.get("horizon"),
            "verdict": verdict,
            "size_bytes": path.stat().st_size,
        })

    OUT.write_text(json.dumps({"n_files": len(rows), "rows": rows},
                              ensure_ascii=False, indent=1), encoding="utf-8")

    print("| 文档 | 文件 | n | 带 | 臂 | 候选 | verdict |")
    print("|---|---|---:|---:|---:|---:|---|")
    for r in rows:
        if "error" in r:
            print("| %s | %s | – | – | – | – | ERROR: %s |"
                  % (r["docs"], r["file"], r["error"][:60]))
            continue
        v = r["verdict"]
        if isinstance(v, dict):
            flat = ", ".join("%s=%s" % (k, v[k]) for k in list(v)[:4])
        else:
            flat = str(v)
        print("| %s | %s | %s | %s | %s | %s | %s |"
              % (r["docs"], r["file"], r["n"], r["bands"], r["arms"],
                 r["candidates"], flat[:80]))
    print("\nwrote", OUT.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
