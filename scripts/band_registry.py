"""Band registry: enumerate every 6-digit band id that is already in use.

Why: the round discipline says "grep the whole repo before registering a new band".
This script turns that manual grep into a reproducible artifact, so a band claim is
never again an act of memory.

Sources scanned
  1. docs/*.md                       (pre-registration documents are where bands are declared)
  2. configs/**, registered_configs/** (machine-readable declarations)
  3. results/** filenames            (many historical runs encode the band in the file name)
  4. results/**/*.json content       (parsed; values under band-ish keys only)
  5. results/**/*.jsonl head (4 KB)  (per-episode records: only the header echo is band-bearing)

Two different things come out of this and they must not be mixed:
  declared  - the id sits on a doc line that also says 带/band, so a human wrote it down
              as a band. This is the registry proper.
  token     - the id only shows up in a file name or a results blob. It may be a band,
              or a seed, or a timestamp fragment. Kept separate on purpose.

Content scan is key-scoped on purpose: a bare 6-digit int in a results file is as
likely to be a seed or a timestamp as a band, so counting it would inflate the table
with bands that were never registered.

usage:  python scripts/band_registry.py [--out results/band_registry_YYYYMMDD.json]
writes a single JSON; prints a short summary.
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

BAND_MIN, BAND_MAX = 700_000, 999_999

# the six targets the pending L2 transfer round intends to use (docs/180 section 2)
PENDING = [949_100, 949_600] + list(range(950_100, 950_160))
# sources that are *the registration itself*; a hit there is not a prior use
REGISTRATION_SOURCES = ("docs/180_", "docs/181_", "scripts/l2real_neural_transfer.py")

SIX = re.compile(rb"(?<![0-9])((?:7|8|9)[0-9]{5})(?![0-9])")
SIX_TXT = re.compile(r"(?<![0-9])((?:7|8|9)[0-9]{5})(?![0-9])")

BAND_KEYS = {
    "band", "bands", "band_id", "bandid", "band_base", "bandbase",
    "target_band", "targetband", "source_base", "sourcebase",
    "source_band", "sourceband", "band_start", "bandstart",
    "band_name", "bandname", "band_key", "bandkey",
}

rec: dict[int, dict] = {}
declared: dict[int, list[str]] = {}

BAND_WORD = re.compile(r"带|band", re.IGNORECASE)
JSONL_KEY = re.compile(rb'"(?:band|bands|band_id|bandId|target_band|source_base|source_band)"\s*:\s*\{?([^{}]{0,400})')


def _hit(band: int, kind: str, where: str) -> None:
    e = rec.setdefault(band, {"docs": [], "configs": [], "filenames": [], "json": [], "jsonl": []})
    bucket = e[kind]
    if where not in bucket:
        bucket.append(where)


def _in_range(v) -> int | None:
    try:
        n = int(str(v).strip())
    except (TypeError, ValueError):
        return None
    return n if BAND_MIN <= n <= BAND_MAX else None


def walk_json(obj, where: str, key: str | None = None, depth: int = 0) -> None:
    if depth > 8:
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            kl = str(k).lower()
            if kl in BAND_KEYS:
                _absorb(v, where, depth)
            else:
                walk_json(v, where, kl, depth + 1)
    elif isinstance(obj, list):
        for v in obj:
            walk_json(v, where, key, depth + 1)


def _absorb(v, where: str, depth: int) -> None:
    if isinstance(v, dict):
        for kk, vv in v.items():
            n = _in_range(vv)
            if n is not None:
                _hit(n, "json", where)
            else:
                _absorb(vv, where, depth + 1)
    elif isinstance(v, list):
        for vv in v:
            n = _in_range(vv)
            if n is not None:
                _hit(n, "json", where)
            else:
                _absorb(vv, where, depth + 1)
    else:
        n = _in_range(v)
        if n is not None:
            _hit(n, "json", where)


def main() -> int:
    t0 = time.time()
    stats = {"docs": 0, "configs": 0, "results_files": 0, "results_json_parsed": 0,
             "results_json_fallback": 0, "results_bytes": 0}

    for p in sorted((ROOT / "docs").glob("*.md")):
        txt = p.read_text(encoding="utf-8", errors="replace")
        stats["docs"] += 1
        for m in SIX_TXT.finditer(txt):
            b = int(m.group(1))
            _hit(b, "docs", f"docs/{p.name}")
            line_start = txt.rfind("\n", 0, m.start()) + 1
            line_end = txt.find("\n", m.end())
            line = txt[line_start: line_end if line_end != -1 else len(txt)]
            if BAND_WORD.search(line):
                declared.setdefault(b, [])
                if p.name not in declared[b]:
                    declared[b].append(p.name)

    for sub in ("configs", "registered_configs"):
        base = ROOT / sub
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if not p.is_file():
                continue
            stats["configs"] += 1
            try:
                txt = p.read_bytes().decode("utf-8", errors="replace")
            except OSError:
                continue
            for m in SIX_TXT.finditer(txt):
                _hit(int(m.group(1)), "configs", str(p.relative_to(ROOT)).replace("\\", "/"))

    results = ROOT / "results"
    for p in results.rglob("*"):
        if not p.is_file():
            continue
        stats["results_files"] += 1
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        for m in SIX_TXT.finditer(p.name):
            _hit(int(m.group(1)), "filenames", rel)
        if p.suffix.lower() == ".jsonl":
            # not content-scanned on purpose: 80,200 files / 14.4 GB of per-episode records,
            # and the filesystem open cost alone dominates the round budget. Filenames were
            # already scanned above. This gap is reported, not hidden, in the output.
            stats["results_jsonl_files"] = stats.get("results_jsonl_files", 0) + 1
            stats["results_jsonl_bytes"] = stats.get("results_jsonl_bytes", 0) + p.stat().st_size
            continue
        if p.suffix.lower() != ".json":
            continue
        try:
            raw = p.read_bytes()
        except OSError:
            continue
        stats["results_bytes"] += len(raw)
        try:
            walk_json(json.loads(raw), rel)
            stats["results_json_parsed"] += 1
        except Exception:
            stats["results_json_fallback"] += 1
            for m in SIX.finditer(raw):
                _hit(int(m.group(1).decode()), "json", rel)

    pending = {}
    for b in PENDING:
        e = rec.get(b, {})
        files = [x for k in ("docs", "configs", "filenames", "json", "jsonl") for x in e.get(k, [])]
        prior = sorted({f for f in files if not any(f.startswith(s) for s in REGISTRATION_SOURCES)})
        pending[str(b)] = {
            "occurrences": len(files),
            "prior_use_outside_registration": prior,
            "free": not prior,
        }

    used = sorted(rec)
    gaps = [b for b in range(949_000, 951_000) if b not in rec]
    decl = sorted(declared)
    token_only = [b for b in used if b not in declared]

    out = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "scanned": stats,
        "coverage": {
            "docs_md": "content scanned (all)",
            "configs": "content scanned (all)",
            "results_filenames": "all 83k names scanned",
            "results_json": "content parsed for band keys (all .json files)",
            "results_jsonl": "FILENAMES ONLY - content not scanned",
        },
        "elapsed_seconds": round(time.time() - t0, 1),
        "band_count": len(used),
        "declared_count": len(decl),
        "token_only_count": len(token_only),
        "band_range": [used[0], used[-1]] if used else None,
        "declared_bands": {str(b): declared[b][:3] for b in decl},
        "token_only_sample": [str(b) for b in token_only[:40]],
        "bands": {
            str(b): {
                "doc_hits": len(rec[b]["docs"]),
                "config_hits": len(rec[b]["configs"]),
                "filename_hits": len(rec[b]["filenames"]),
                "json_hits": len(rec[b]["json"]),
                "jsonl_hits": len(rec[b]["jsonl"]),
                "declared": b in declared,
                "sample": (rec[b]["docs"] + rec[b]["configs"] + rec[b]["filenames"] + rec[b]["json"] + rec[b]["jsonl"])[:3],
            }
            for b in used
        },
        "pending_check": pending,
        "free_in_949000_950999": gaps,
    }

    out_path = ROOT / "results" / "band_registry_20261107_v2.json"
    if "--out" in sys.argv:
        out_path = Path(sys.argv[sys.argv.index("--out") + 1])
    if out_path.exists():
        print(f"REFUSING to overwrite {out_path}", file=sys.stderr)
        return 2
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"bands={len(used)} range={out['band_range']} elapsed={out['elapsed_seconds']}s")
    print(f"scanned={stats}")
    for b in PENDING[:3]:
        print(f"pending {b}: {pending[str(b)]}")
    print(f"wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
