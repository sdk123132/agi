"""docs/291: index refresh + band audit for the selector line (docs/253..290).

Reads (never rewrites):
  results/results_index_20261108.json   (fresh, docs/291 artifact A)
  results/band_registry_20261108.json   (fresh, docs/291 artifact B)
  docs/253..290                         (declarations)

Answers three questions:
  1. which bands does the selector line declare, and in which doc;
  2. is any band declared by more than one experiment doc (reuse / collision);
  3. is any band used in results but declared nowhere (token-only), and do the
     declared bands actually have result files.

output: results/band_audit_20261108.json   (refuses to overwrite)
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
R = ROOT / "results"

SIX = re.compile(r"(?<![0-9])((?:7|8|9)[0-9]{5})(?![0-9])")
BAND_WORD = re.compile(r"带|band", re.IGNORECASE)
# registry/index documents are allowed to mention every band; they are not owners
INDEX_DOCS = {"181", "183", "184", "244", "270", "271", "291"}


def doc_num(p: Path) -> str:
    m = re.match(r"(\d+)", p.name)
    return m.group(1) if m else ""


def main() -> int:
    idx = json.loads((R / "results_index_20261108.json").read_text(encoding="utf-8"))
    reg = json.loads((R / "band_registry_20261108.json").read_text(encoding="utf-8"))

    # --- 1. declarations across docs 250..290 -------------------------------
    declared: dict[str, list[str]] = {}
    per_doc: dict[str, list[str]] = {}
    for p in sorted(DOCS.glob("*.md")):
        n = doc_num(p)
        if not n or not (250 <= int(n) <= 290):
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        hits = set()
        for line in txt.splitlines():
            if not BAND_WORD.search(line):
                continue
            for m in SIX.finditer(line):
                hits.add(m.group(1))
        if hits:
            per_doc[f"docs/{p.name}"] = sorted(hits)
            for b in hits:
                declared.setdefault(b, []).append(p.name)

    owners = {b: [d for d in ds if doc_num(Path(d)) not in INDEX_DOCS] for b, ds in declared.items()}
    collisions = {b: ds for b, ds in owners.items() if len(ds) > 1}

    # --- 2. result files per band (invert the index) -----------------------
    band_files: dict[str, list[str]] = {}
    for rel, e in idx["files"].items():
        for b in e.get("bands", []):
            band_files.setdefault(str(b), []).append(rel)

    selector_bands = sorted({b for ds in per_doc.values()
                             for b in ds if any(doc_num(Path(d)) in INDEX_DOCS for d in [])
                             } | {b for b in owners if any(250 <= int(doc_num(Path(d)) or 0) <= 290
                                                           for d in owners[b])})

    rows = {}
    for b in selector_bands:
        files = sorted(band_files.get(b, []))
        rows[b] = {
            "declared_in": owners.get(b, []),
            "n_result_files_with_band": len(files),
            "sample_files": files[:4],
            "registered_in_band_registry": b in reg["bands"],
            "declared_anywhere_per_registry": bool(reg["bands"].get(b, {}).get("declared")),
        }

    # --- 3. token-only bands that appear in selector-line result files -----
    sel_files = [rel for rel, e in idx["files"].items()
                 if any(str(b) in rows for b in e.get("bands", []))]
    undeclared_used = {}
    for rel in sel_files:
        for b in idx["files"][rel].get("bands", []):
            bs = str(b)
            if bs in rows and not rows[bs]["declared_in"]:
                undeclared_used.setdefault(bs, []).append(rel)

    out = {
        "generated_at": idx["generated_at"],
        "sources": ["results/results_index_20261108.json", "results/band_registry_20261108.json",
                    "docs/250..290"],
        "index_totals": idx["totals"],
        "index_scanned": idx["scanned"],
        "registry_totals": {"bands": reg["band_count"], "declared": reg["declared_count"],
                            "token_only": reg["token_only_count"],
                            "range": reg["band_range"]},
        "docs_declaring_bands": len(per_doc),
        "distinct_bands_declared_250_290": len(owners),
        "collisions": collisions,
        "bands_without_result_files": sorted(b for b, r in rows.items()
                                             if r["n_result_files_with_band"] == 0),
        "bands": rows,
        "undeclared_bands_used_by_selector_files": undeclared_used,
        "dangling_refs": idx["dangling"],
        "parse_failed_files": sorted(rel for rel, e in idx["files"].items()
                                     if e.get("parse") == "failed"),
    }

    out_path = R / "band_audit_20261108.json"
    if out_path.exists():
        print(f"REFUSING to overwrite {out_path}")
        return 2
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    print("docs declaring bands 250-290:", len(per_doc))
    print("distinct declared bands:", len(owners))
    print("collisions:", collisions if collisions else "none")
    print("declared but no result files:", out["bands_without_result_files"] or "none")
    print("undeclared used by selector files:", {k: len(v) for k, v in undeclared_used.items()} or "none")
    print("dangling:", len(out["dangling_refs"]), "parse_failed:", len(out["parse_failed_files"]))
    print("wrote", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
