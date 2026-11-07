"""docs/291: classify the dangling results references instead of counting them raw.

docs/183 counted 7 dangling refs; the 2026-11-08 refresh counts 23. The difference is
mostly self-reference: the index documents themselves quote placeholder paths such as
``results/xxx.json`` or ``results/lookup_smoke_YYYYMMDD.json`` as examples, and a naive
regex counts them as citations.

output: results/dangling_refs_20261108.json   (refuses to overwrite)
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"

PLACEHOLDER = re.compile(r"xxx|YYYYMMDD|YYYY-MM-DD|<[^>]*>|\*")


def main() -> int:
    audit = json.loads((R / "band_audit_20261108_v2.json").read_text(encoding="utf-8"))
    rows = audit["dangling_refs"]

    placeholder = [r for r in rows if PLACEHOLDER.search(Path(r["path"]).name)]
    real = [r for r in rows if r not in placeholder]

    # a real dangling ref is less alarming if a same-stem sibling exists
    resolved_by_sibling = []
    for r in real:
        stem = Path(r["path"]).stem
        sibs = sorted(str(p.relative_to(ROOT)).replace("\\", "/")
                      for p in (ROOT / "results").glob(f"{stem}*.json"))
        r["siblings"] = sibs[:4]
        if sibs:
            resolved_by_sibling.append(r["path"])

    out = {
        "source": "results/band_audit_20261108_v2.json -> dangling_refs",
        "total_matches": len(rows),
        "placeholder_matches": len(placeholder),
        "real_missing": len(real),
        "distinct_real_paths": len(sorted({r["path"] for r in real})),
        "real_with_sibling_file": sorted(set(resolved_by_sibling)),
        "placeholder": placeholder,
        "real": real,
        "read": ("a dangling ref means a doc cites a results path that does not exist. "
                 "Placeholders are examples, not claims; only 'real' rows are missing evidence."),
    }
    out_path = R / "dangling_refs_20261108.json"
    if out_path.exists():
        print(f"REFUSING to overwrite {out_path}")
        return 2
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    print("total", len(rows), "placeholder", len(placeholder), "real", len(real),
          "distinct real", out["distinct_real_paths"])
    print("real paths:", sorted({r["path"] for r in real}))
    print("with sibling:", out["real_with_sibling_file"] or "none")
    print("wrote", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
