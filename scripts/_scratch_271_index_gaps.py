"""docs/271: close the two open items from docs/270.

(a) itemise the 14 JSON files the index failed to parse
(b) separate placeholder references (examples inside prose) from real dangling refs

Read-only. Writes one JSON.

output: results/index_gaps_20261107.json
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
DOCS = ROOT / "docs"
OUT = RES / "index_gaps_20261107.json"

REF = re.compile(r"results/[A-Za-z0-9_\-./]+\.json")
PLACEHOLDER = re.compile(r"xxx|yyy|\*\*|\.\.\.|<[a-z]+>|\{")   # obvious example markers


def scan_json():
    fails, ok = [], 0
    for p in sorted(RES.rglob("*.json")):
        try:
            json.loads(p.read_text(encoding="utf-8"))
            ok += 1
        except Exception as e:                                    # noqa: BLE001
            fails.append({"path": str(p.relative_to(ROOT)), "bytes": p.stat().st_size,
                          "error": f"{type(e).__name__}: {str(e)[:120]}"})
    return ok, fails


def scan_refs():
    real, placeholder, present = [], [], 0
    for p in sorted(DOCS.glob("*.md")):
        text = p.read_text(encoding="utf-8", errors="ignore")
        for m in REF.finditer(text):
            ref = m.group(0)
            if (ROOT / ref).exists():
                present += 1
                continue
            row = {"doc": str(p.relative_to(ROOT)), "ref": ref}
            if PLACEHOLDER.search(ref):
                placeholder.append(row)
            else:
                real.append(row)
    return present, real, placeholder


def main() -> int:
    ok, fails = scan_json()
    present, real, placeholder = scan_refs()
    payload = {
        "json_scan": {"parsed_ok": ok, "failures": fails,
                      "note": "read with json.loads; a failure here is a real defect"},
        "ref_scan": {"resolved": present,
                     "dangling_real": real,
                     "dangling_placeholder": placeholder,
                     "rule": "refs containing xxx/yyy/**/.../<tag>/{{ are treated as examples"},
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("json ok", ok, "failures", len(fails))
    for f in fails[:16]:
        print("   FAIL", f["path"], f["bytes"], f["error"][:80])
    print("refs resolved", present, "| dangling real", len(real), "| placeholder", len(placeholder))
    for r in real[:10]:
        print("   REAL", r["doc"], r["ref"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
