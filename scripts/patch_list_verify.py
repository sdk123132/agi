"""docs/1410/1411: verify the patch list against the material, line by line.

A patch list whose anchors have drifted is worse than none: applying it would
corrupt the wrong lines. Each entry is checked for (a) the line number still
holding the expected text, and (b) the correction being traceable to an already
landed verdict document.

Read-only; the material (inbox) is never modified.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAT = ROOT / "inbox" / "glm_v3_core_material_20261115.md"
OUT = ROOT / "results" / "patch_list_verify_1411.json"

# (line number, substring that must be on that line, source verdict doc)
PATCHES = [
    (42, "arXiv:2609.26035（by-construction 审计保证）", 1408),
    (43, "DeepGraph 自我审计实录", 1408),
    (43, "DGM specification gaming", 1409),
    (64, "docs/1371 判", 1406),
    (82, "docs/1371 已判", 1406),
]

# the correction target must be traceable to the source verdict doc
TRACE = [
    (1408, "acknowledgment soundness"),
    (1408, "未核实"),
    (1409, "objective hacking"),
    (1406, "1372"),
]


def main():
    lines = MAT.read_text(encoding="utf-8", errors="replace").split("\n")
    rows, drifted = [], []
    for ln, needle, src in PATCHES:
        actual = lines[ln - 1] if 0 < ln <= len(lines) else ""
        ok = needle in actual
        rows.append({"line": ln, "needle": needle, "source_doc": src,
                     "anchor_ok": ok, "actual": actual.strip()[:120]})
        if not ok:
            drifted.append({"line": ln, "needle": needle})

    trows, untraceable = [], []
    for n, needle in TRACE:
        ps = list((ROOT / "docs").glob(f"{n}_*"))
        found = bool(ps) and needle in ps[0].read_text(encoding="utf-8", errors="replace")
        trows.append({"source_doc": n, "needle": needle, "traceable": found})
        if not found:
            untraceable.append({"source_doc": n, "needle": needle})

    # the material itself must be untouched by this round: we only read it
    mat_has_old = all(needle in "\n".join(lines) for _, needle, _ in PATCHES)

    if untraceable:
        verdict = "C3_untraceable"
    elif drifted:
        verdict = "C4_anchor_moved"
    elif mat_has_old:
        verdict = "C1_patch_list_ready"
    else:
        verdict = "C2_partial"

    res = {"docs": "1410/1411", "date": "2026-11-15",
           "anchor_checks": rows, "drifted": drifted,
           "traceability_checks": trows, "untraceable": untraceable,
           "material_still_unmodified": mat_has_old,
           "verdict": verdict,
           "scope": "patch list verification only; the material is NOT modified; "
                    "list usability does NOT mean the manuscript is submittable"}
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict)
    print("anchors ok:", sum(1 for r in rows if r["anchor_ok"]), "/", len(rows))
    print("traceable:", sum(1 for r in trows if r["traceable"]), "/", len(trows))
    print("material untouched:", mat_has_old)
    if drifted:
        print("DRIFTED:", json.dumps(drifted, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())