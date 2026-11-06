"""Results index: make the docs <-> results/*.json <-> band triangle queryable.

Why: every round spends time grepping results/ to find "which file holds the number
for band X" or "which doc owns this JSON". The band registry (docs/181) mapped the
band space; this maps the result space, and reports two integrity defects that are
otherwise invisible:

  orphan  - a results JSON that no doc mentions
  dangling- a doc that cites a results path which does not exist

It writes one JSON. It does not judge any result, and it never edits results/.

usage: python scripts/results_index.py [--out results/results_index_YYYYMMDD.json]
refuses to overwrite an existing output file.
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

BAND_KEYS = {
    "band", "bands", "band_id", "bandid", "band_base", "bandbase",
    "target_band", "targetband", "source_base", "sourcebase",
    "source_band", "sourceband", "band_start", "bandstart",
}
VERDICT_KEYS = ("verdict", "conclusion", "result", "falsified", "pass", "gate")

RESULTS_REF = re.compile(r"results/([A-Za-z0-9_.\-]+\.json)")
INT_6 = re.compile(r"(?<![0-9])((?:7|8|9)[0-9]{5})(?![0-9])")


def collect_bands(obj, out: list[int], depth: int = 0) -> None:
    if depth > 8:
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).lower() in BAND_KEYS:
                _absorb(v, out, depth)
            else:
                collect_bands(v, out, depth + 1)
    elif isinstance(obj, list):
        for v in obj:
            collect_bands(v, out, depth + 1)


def _absorb(v, out: list[int], depth: int) -> None:
    if isinstance(v, dict):
        for kk, vv in v.items():
            _one(vv, out, depth)
    elif isinstance(v, list):
        for vv in v:
            _one(vv, out, depth)
    else:
        _one(v, out, depth)


def _one(v, out: list[int], depth: int) -> None:
    try:
        n = int(str(v).strip())
        if 700_000 <= n <= 999_999:
            out.append(n)
            return
    except (TypeError, ValueError):
        pass
    if isinstance(v, (dict, list)):
        collect_bands(v, out, depth + 1)


def find_verdict(obj) -> str | None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if any(t in str(k).lower() for t in VERDICT_KEYS) and isinstance(v, str) and len(v) < 300:
                return f"{k}={v}"
        for v in obj.values():
            r = find_verdict(v)
            if r:
                return r
    return None


def main() -> int:
    t0 = time.time()
    files: dict[str, dict] = {}
    band_to_files: dict[str, list[str]] = {}
    nbytes = 0
    parsed = 0
    failed = 0

    for p in sorted((ROOT / "results").rglob("*.json")):
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        try:
            raw = p.read_bytes()
        except OSError:
            continue
        nbytes += len(raw)
        entry = {"size": len(raw),
                 "mtime": time.strftime("%Y-%m-%d %H:%M", time.localtime(p.stat().st_mtime))}
        try:
            data = json.loads(raw)
            parsed += 1
            entry["keys"] = list(data.keys())[:12] if isinstance(data, dict) else ["<list>"]
            bandbag: list[int] = []
            collect_bands(data, bandbag)
            bands = sorted(set(bandbag))
            entry["bands"] = bands[:12]
            entry["band_count"] = len(bands)
            for b in bands:
                band_to_files.setdefault(str(b), []).append(rel)
            v = find_verdict(data)
            if v:
                entry["verdict"] = v
        except Exception:
            failed += 1
            entry["keys"] = []
            entry["bands"] = []
            entry["band_count"] = 0
            entry["parse"] = "failed"
        files[rel] = entry

    # doc -> results refs
    docs_to_files: dict[str, list[str]] = {}
    dangling: list[dict] = []
    referenced: set[str] = set()
    for p in sorted((ROOT / "docs").glob("*.md")):
        txt = p.read_text(encoding="utf-8", errors="replace")
        name = f"docs/{p.name}"
        for m in RESULTS_REF.finditer(txt):
            ref = f"results/{m.group(1)}"
            docs_to_files.setdefault(name, [])
            if ref not in docs_to_files[name]:
                docs_to_files[name].append(ref)
            referenced.add(ref)
            if not (ROOT / ref).exists():
                dangling.append({"doc": name, "path": ref})

    indexed = set(files)
    orphans = sorted(indexed - referenced)

    out = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "scanned": {"json_files": len(files), "bytes": nbytes, "parsed": parsed,
                    "parse_failed": failed, "seconds": round(time.time() - t0, 1)},
        "totals": {
            "with_bands": sum(1 for e in files.values() if e["band_count"]),
            "with_verdict": sum(1 for e in files.values() if "verdict" in e),
            "referenced_by_docs": len(indexed & referenced),
            "orphans": len(orphans),
            "dangling_refs": len(dangling),
            "docs_with_refs": len(docs_to_files),
            "distinct_bands": len(band_to_files),
        },
        "band_to_files": {k: v[:8] for k, v in sorted(band_to_files.items())},
        "docs_to_files": docs_to_files,
        "orphans_sample": orphans[:40],
        "dangling": dangling[:40],
        "files": files,
    }

    out_path = ROOT / "results" / "results_index_20261107.json"
    if "--out" in sys.argv:
        out_path = Path(sys.argv[sys.argv.index("--out") + 1])
    if out_path.exists():
        print(f"REFUSING to overwrite {out_path}", file=sys.stderr)
        return 2
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print("scanned", out["scanned"])
    print("totals", out["totals"])
    print("wrote", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
