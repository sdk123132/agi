"""Build the canonical verdict index (AL122/F180).

Problem: docs/405 downgraded 显著优于 -> 优于, but the machine-readable results
still carried ``"verdict": "significant_better"``. Any plot, table or citation
that reads the JSON still printed the stronger word. results/ is append-only, so
the fix is an overlay rather than a rewrite:

    configs/verdict_corrections.json   path -> corrected word + why
    results/verdict_index_YYYYMMDD.json   effective verdict per artefact

Downstream code should read the index, not the individual result files.

usage: python scripts/verdict_index.py [YYYYMMDD]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
CORRECTIONS = ROOT / "configs" / "verdict_corrections.json"

PATTERNS = ("stuck_escape*.json", "deep_sweep*.json", "placebo*.json",
            "matched_placebo*.json", "split3*.json")
MAX_BYTES = 2 << 20          # never read the 600 MB summary.json files


def main() -> int:
    stamp = sys.argv[1] if len(sys.argv) > 1 else "20261111"
    out_path = R / f"verdict_index_{stamp}.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    corr = json.loads(CORRECTIONS.read_text(encoding="utf-8"))["corrections"]
    files = sorted({p for pat in PATTERNS for p in R.glob(pat) if p.is_file()})
    entries, skipped = [], []
    for path in files:
        if path.stat().st_size > MAX_BYTES:
            skipped.append({"file": f"results/{path.name}", "why": "too large"})
            continue
        try:
            blob = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            skipped.append({"file": f"results/{path.name}", "why": "not json"})
            continue
        if not isinstance(blob, dict) or "verdict" not in blob:
            continue
        rel = f"results/{path.name}"
        raw = blob["verdict"]
        fix = corr.get(rel)
        entries.append({"file": rel, "raw_verdict": raw,
                        "verdict": fix["verdict"] if fix else raw,
                        "corrected_by": fix["doc"] if fix else None})

    stale = [e for e in entries if e["corrected_by"] and e["raw_verdict"] != e["verdict"]]
    out = {"generated_from": "scripts/verdict_index.py",
           "vocabulary": "configs/policy_axisA_v7.json#verdict_vocabulary",
           "n_entries": len(entries), "n_corrected": len(stale),
           "entries": entries, "skipped": skipped,
           "note": "downstream reads this file, never the per-run verdict field"}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for e in entries:
        flag = " (corrected)" if e["corrected_by"] else ""
        print(f"{e['file']:<52} {e['verdict']}{flag}")
    print(f"{len(entries)} entries, {len(stale)} corrected, {len(skipped)} skipped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
