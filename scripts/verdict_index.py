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
            "matched_placebo*.json", "split3*.json",
            "*_blocks_*.json")   # docs/523: the P3 block files were invisible here
MAX_BYTES = 2 << 20          # never read the 600 MB summary.json files


def _word_from_blocks(blob):
    """Compute the word for a block file that carries no `verdict` key (docs/523).

    Numbers only; the vocabulary still comes from v7 via scripts/verdict.py.
    """
    try:
        from verdict import word           # same directory when run as a script
    except Exception:                      # pragma: no cover
        import importlib.util
        spec = importlib.util.spec_from_file_location("verdict",
                                                      Path(__file__).with_name("verdict.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        word = mod.word
    bd = blob.get("block_delta") or {}
    s = blob.get("signs") or bd      # some files keep the counts inside block_delta
    if "ci95" not in bd or bd.get("ci95") is None:
        return None
    kp, kn = s.get("positive", 0), s.get("negative", 0)
    p = s.get("p_two_sided")
    if p is None and (kp + kn) > 0:          # files that store counts but no p
        import math
        n_eff = kp + kn
        tail = sum(math.comb(n_eff, i) for i in range(0, min(kp, kn) + 1)) / 2 ** n_eff
        p = min(1.0, 2 * tail)
    return word(kp, kn, bd["ci95"][0], bd["ci95"][1], 1.0 if p is None else p,
                blob.get("blocks", 0))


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
        if not isinstance(blob, dict):
            continue
        rel = f"results/{path.name}"
        if "verdict" in blob:
            raw, computed = blob["verdict"], False
        else:
            raw, computed = _word_from_blocks(blob), True
            if raw is None:
                skipped.append({"file": rel, "why": "no verdict and no block summary"})
                continue
        fix = corr.get(rel)
        entries.append({"file": rel, "raw_verdict": raw,
                        "verdict": fix["verdict"] if fix else raw,
                        "computed": computed,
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
