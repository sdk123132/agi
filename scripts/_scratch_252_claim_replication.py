"""docs/252: map each of the lab's headline claims to mainline replication status.

Read-only. For every claim we record where the lab evidence lives, whether any
mainline doc or result file exists, and the risk class (band-specific / simulation
only / theory / already adopted).

output: results/lab_claim_replication_20261107.json
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CLAIMS = [
    {
        "id": "selector_sel_sent",
        "claim": "adaptation-mode selector + sel_sent; bit-identical on tested domain, +0.20~0.42 where divergence",
        "lab_files": ["algo_lab/docs/AL48_selector.md", "algo_lab/results/al48_analysis.json"],
        "mainline_keywords": ["selector", "sel_sent", "CUSUM"],
        "risk": "band-specific (lab bands only)",
    },
    {
        "id": "combo_mp",
        "claim": "combo + marginal_pricing gives +0.219 [0.044,0.394] on two lab bands",
        "lab_files": ["algo_lab/docs/AL51_combo_mp_prereg_draft.md"],
        "mainline_keywords": ["combo_mp"],
        "risk": "replicated on mainline and FAILED (docs/251)",
    },
    {
        "id": "eb_eprocess",
        "claim": "e-process keeps heavy-tail type-I near 0.042 and cuts ASN to 28% of conservative arm",
        "lab_files": ["algo_lab/docs/AL56_mining_quality.md"],
        "mainline_keywords": ["e-process", "eprocess", "EB "],
        "risk": "simulation only (zero engine lives)",
    },
    {
        "id": "three_theorems",
        "claim": "p_scarcity survival boundary, p_body identifiable subset Sigma_id(m), P5' negative value of information",
        "lab_files": ["algo_lab/docs/AL46_structural_algorithms.md"],
        "mainline_keywords": ["p_scarcity", "identifiable", "value of information"],
        "risk": "theory + numeric check, no survival experiment",
    },
    {
        "id": "band_registry",
        "claim": "unified band ledger merged from both books, 130 segments, self-check 6/6",
        "lab_files": ["algo_lab/docs/AL43_band_registry.md"],
        "mainline_keywords": ["band_ledger", "band_registry"],
        "risk": "already consumed by mainline (docs/244/250)",
    },
]


def scan(dirpath: Path, keywords, exts=(".md", ".json")):
    hits = []
    if not dirpath.exists():
        return hits
    for p in dirpath.rglob("*"):
        if p.suffix.lower() not in exts or not p.is_file():
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")[:200000]
        except OSError:
            continue
        low = text.lower()
        for kw in keywords:
            if kw.lower() in low:
                hits.append({"file": str(p.relative_to(ROOT)), "kw": kw})
                break
    return hits[:12]


def main() -> int:
    out = []
    for c in CLAIMS:
        lab_present = [f for f in c["lab_files"] if (ROOT / f).exists()]
        doc_hits = scan(ROOT / "docs", c["mainline_keywords"])
        res_hits = scan(ROOT / "results", c["mainline_keywords"])
        out.append({
            **c,
            "lab_files_present": lab_present,
            "mainline_doc_hits": doc_hits,
            "mainline_result_hits": res_hits,
            "mainline_replicated": bool(res_hits),
        })

    payload = {
        "purpose": "which lab headline claims have mainline replication, and what risk class",
        "registry": "docs/252",
        "rule": ("a lab claim may enter the mainline only after a mainline re-registration "
                 "on fresh bands; docs/251 is the worked example of why"),
        "claims": out,
    }
    path = ROOT / "results" / "lab_claim_replication_20261107.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for c in out:
        print(f"{c['id']:18s} lab_files={len(c['lab_files_present'])} "
              f"mainline_results={len(c['mainline_result_hits'])} risk={c['risk']}")
    print("wrote", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
