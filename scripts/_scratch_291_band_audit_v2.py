"""docs/291 (v2): index refresh + band audit for the selector line (docs/250..290).

v1 of this audit counted range endpoints as bands: "FREE window 973180-973999" is a
*range*, so 973180 and 973999 showed up as two bands each "declared by three
experiment docs" and looked like collisions. They are not. v2 separates range
endpoints from single-band declarations before judging anything.

Answers:
  1. which bands the selector line declares, and in which pre-registration;
  2. does any band, as a *single* declaration, belong to two different lines
     (cross-line reuse), and which bands are re-used inside one line;
  3. do declared bands actually have result files, and are there bands in those
     files that no pre-registration declares.

output: results/band_audit_20261108_v2.json   (refuses to overwrite)
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
R = ROOT / "results"

SIX = re.compile(r"(?<![0-9])((?:7|8|9)[0-9]{5})(?![0-9])")
RANGE = re.compile(r"((?:7|8|9)[0-9]{5})\s*[–\-—~至到]\s*((?:7|8|9)[0-9]{5})")
BAND_WORD = re.compile(r"带|band", re.IGNORECASE)
PREREG = "预注册"

# lines that the selector work belongs to; anything else is another line
LINE = {
    "250": "combo_mp", "251": "combo_mp",
    "253": "selector", "255": "selector", "256": "selector", "257": "selector",
    "258": "selector", "260": "selector", "261": "selector", "276": "selector",
    "279": "selector", "281": "selector", "286": "selector", "288": "selector",
    "289": "selector", "290": "selector",
}


def doc_num(p: Path) -> str:
    m = re.match(r"(\d+)", p.name)
    return m.group(1) if m else ""


def main() -> int:
    idx = json.loads((R / "results_index_20261108.json").read_text(encoding="utf-8"))
    reg = json.loads((R / "band_registry_20261108.json").read_text(encoding="utf-8"))

    singles: dict[str, list[str]] = {}
    ranges: dict[str, list[list[str]]] = {}
    for p in sorted(DOCS.glob("*.md")):
        n = doc_num(p)
        if not n or not (250 <= int(n) <= 290):
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        for line in txt.splitlines():
            if not BAND_WORD.search(line):
                continue
            spans = [(m.start(), m.end()) for m in RANGE.finditer(line)]
            for m in RANGE.finditer(line):
                ranges.setdefault(p.name, []).append([m.group(1), m.group(2)])
            for m in SIX.finditer(line):
                if any(a <= m.start() < b for a, b in spans):
                    continue
                b = m.group(1)
                lst = singles.setdefault(b, [])
                if p.name not in lst:
                    lst.append(p.name)

    owners = {b: ds for b, ds in singles.items() if any(PREREG in d for d in ds)}
    prereg_owners = {b: [d for d in ds if PREREG in d] for b, ds in owners.items()}
    collisions = {b: ds for b, ds in prereg_owners.items()
                  if len({LINE.get(doc_num(Path(d)), doc_num(Path(d))) for d in ds}) > 1}
    intra_line_reuse = {b: ds for b, ds in prereg_owners.items()
                        if len(ds) > 1 and b not in collisions}

    band_files: dict[str, list[str]] = {}
    for rel, e in idx["files"].items():
        for b in e.get("bands", []):
            band_files.setdefault(str(b), []).append(rel)

    selector_bands = sorted(prereg_owners, key=int)
    rows = {}
    for b in selector_bands:
        files = sorted(band_files.get(b, []))
        rows[b] = {"declared_in_prereg": prereg_owners[b],
                   "also_mentioned_in": [d for d in singles[b] if d not in prereg_owners[b]],
                   "n_result_files_with_band": len(files),
                   "sample_files": files[:4]}

    # token-only inside the selector line: bands in its result files, never declared
    sel_docs = {f"docs/{p.name}": True for p in DOCS.glob("*.md")
                if LINE.get(doc_num(p)) == "selector"}
    sel_files = [rel for rel in idx["files"] if any(rel in idx["docs_to_files"].get(d, [])
                                                    for d in sel_docs)]
    undeclared = {}
    for rel in sel_files:
        for b in idx["files"][rel].get("bands", []):
            if str(b) not in singles:
                undeclared.setdefault(str(b), []).append(rel)

    out = {
        "generated_at": idx["generated_at"],
        "sources": ["results/results_index_20261108.json", "results/band_registry_20261108.json",
                    "docs/250..290"],
        "v1_correction": ("v1 counted range endpoints (e.g. the free window 973180-973999) as "
                          "bands and therefore reported 11 collisions; v2 excludes range spans "
                          "and requires a 预注册 doc on each side before calling it a collision"),
        "index": {"scanned": idx["scanned"], "totals": idx["totals"]},
        "registry": {"bands": reg["band_count"], "declared": reg["declared_count"],
                     "token_only": reg["token_only_count"], "range": reg["band_range"]},
        "docs_with_band_lines_250_290": len(ranges) + len({d.rsplit('/', 1)[-1] for ds in singles.values() for d in ds}) - len(ranges),
        "single_band_tokens": len(singles),
        "declared_in_a_prereg": len(prereg_owners),
        "cross_line_collisions": collisions,
        "intra_line_reuse": intra_line_reuse,
        "bands_without_result_files": sorted(b for b, r in rows.items()
                                             if r["n_result_files_with_band"] == 0),
        "bands": rows,
        "ranges_seen": ranges,
        "undeclared_bands_in_selector_files": undeclared,
        "dangling_refs": idx["dangling"],
        "parse_failed_files": sorted(rel for rel, e in idx["files"].items()
                                     if e.get("parse") == "failed"),
    }

    out_path = R / "band_audit_20261108_v2.json"
    if out_path.exists():
        print(f"REFUSING to overwrite {out_path}")
        return 2
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    print("single-band tokens 250-290:", len(singles))
    print("declared in a prereg:", len(prereg_owners))
    print("cross-line collisions:", collisions if collisions else "none")
    print("intra-line reuse:", {k: len(v) for k, v in intra_line_reuse.items()} or "none")
    print("declared but no result files:", out["bands_without_result_files"] or "none")
    print("undeclared in selector files:", {k: len(v) for k, v in undeclared.items()} or "none")
    print("dangling:", len(out["dangling_refs"]), "parse_failed:", len(out["parse_failed_files"]))
    print("wrote", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
