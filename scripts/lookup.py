"""lookup: one query surface over the band registry (docs/181) and the results index (docs/183).

The two indexes answer different halves of the same question:
  docs/181  -> which band ids exist, and where they were declared/used
  docs/183  -> which results JSON exists, which bands it holds, which doc cites it

Neither is much use by hand. This joins them:

  --band 949100     what is this band, which files carry it, which doc declared it,
                    which docs cite those files
  --file results/x.json   what is in this file, which bands, is any doc citing it
  --dangling        doc references to results paths that do not exist, with
                    exact-filename candidates found elsewhere (reported, not asserted)

It only reads the two snapshot JSONs plus results/ file names. It re-scans nothing,
so its freshness is exactly the freshness of those snapshots.

usage:
  python scripts/lookup.py --band 949100
  python scripts/lookup.py --file results/l2real_frc_grid.json
  python scripts/lookup.py --dangling
  python scripts/lookup.py --band 949100 --json
  python scripts/lookup.py --smoke-out results/lookup_smoke_YYYYMMDD.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / "results" / "band_registry_20261107_v2.json"
IDX = ROOT / "results" / "results_index_20261107.json"


def load() -> tuple[dict, dict]:
    if not REG.exists() or not IDX.exists():
        raise SystemExit(f"missing index snapshot: {REG.name if not REG.exists() else ''} "
                         f"{IDX.name if not IDX.exists() else ''}".strip())
    return (json.loads(REG.read_text(encoding="utf-8")),
            json.loads(IDX.read_text(encoding="utf-8")))


def docs_citing(idx: dict, path: str) -> list[str]:
    return [d for d, files in idx["docs_to_files"].items() if path in files]


def band_view(reg: dict, idx: dict, band: int) -> dict:
    key = str(band)
    r = reg["bands"].get(key)
    view = {
        "band": band,
        "declared": key in reg.get("declared_bands", {}),
        "declared_in": reg.get("declared_bands", {}).get(key, []),
        "registry_counts": None if r is None else {
            "doc_hits": r["doc_hits"], "config_hits": r["config_hits"],
            "filename_hits": r["filename_hits"], "json_hits": r["json_hits"],
            "jsonl_hits": r.get("jsonl_hits", 0),
        },
        "results_files": idx["band_to_files"].get(key, []),
    }
    view["cited_by_docs"] = sorted({d for f in view["results_files"] for d in docs_citing(idx, f)})
    return view


def file_view(idx: dict, path: str) -> dict:
    entry = idx["files"].get(path)
    if entry is None:
        return {"path": path, "indexed": False,
                "note": "not in the docs/183 snapshot; either absent or added after the snapshot"}
    return {"path": path, "indexed": True, **entry, "cited_by_docs": docs_citing(idx, path)}


def dangling_view(idx: dict) -> list[dict]:
    names: dict[str, list[str]] = {}
    for rel in idx["files"]:
        names.setdefault(Path(rel).name, []).append(rel)
    out = []
    for d in idx["dangling"]:
        base = Path(d["path"]).name
        out.append({**d, "exact_filename_candidates": names.get(base, [])})
    return out


def render(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def main(argv: list[str]) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    as_json = "--json" in argv
    reg, idx = load()

    if "--smoke-out" in argv:
        out = Path(argv[argv.index("--smoke-out") + 1])
        if out.exists():
            print(f"REFUSING to overwrite {out}", file=sys.stderr)
            return 2
        bundle = {
            "generated_from": [REG.name, IDX.name],
            "queries": {
                "band_949100": band_view(reg, idx, 949100),
                "band_946100": band_view(reg, idx, 946100),
                "file_l2real_frc_grid": file_view(idx, "results/l2real_frc_grid.json"),
                "dangling": dangling_view(idx),
            },
        }
        out.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"wrote {out}")
        return 0

    if "--band" in argv:
        band = int(argv[argv.index("--band") + 1])
        v = band_view(reg, idx, band)
        render(v) if as_json else _print_band(v)
        return 0
    if "--file" in argv:
        v = file_view(idx, argv[argv.index("--file") + 1].replace("\\", "/"))
        render(v) if as_json else _print_file(v)
        return 0
    if "--dangling" in argv:
        v = dangling_view(idx)
        render(v) if as_json else _print_dangling(v)
        return 0

    print(__doc__)
    return 1


def _print_band(v: dict) -> None:
    print(f"band {v['band']}")
    print(f"  declared: {v['declared']}  in: {', '.join(v['declared_in']) or '-'}")
    c = v["registry_counts"]
    print("  registry counts: " + ("none (never seen)" if c is None else
          f"docs={c['doc_hits']} configs={c['config_hits']} filenames={c['filename_hits']} "
          f"json={c['json_hits']} jsonl={c['jsonl_hits']}"))
    print(f"  results files ({len(v['results_files'])}):")
    for f in v["results_files"]:
        print(f"    {f}")
    print(f"  cited by docs ({len(v['cited_by_docs'])}):")
    for d in v["cited_by_docs"]:
        print(f"    {d}")


def _print_file(v: dict) -> None:
    if not v["indexed"]:
        print(f"{v['path']}: not indexed ({v['note']})")
        return
    print(f"{v['path']}  size={v['size']}  mtime={v['mtime']}")
    print(f"  keys: {', '.join(map(str, v.get('keys', []))) or '-'}")
    print(f"  bands: {', '.join(map(str, v.get('bands', []))) or '-'}"
          + (f" (total {v['band_count']})" if v.get("band_count", 0) > len(v.get("bands", [])) else ""))
    if v.get("verdict"):
        print(f"  verdict: {v['verdict']}")
    print(f"  cited by docs ({len(v['cited_by_docs'])}): " + (", ".join(v["cited_by_docs"]) or "none"))


def _print_dangling(v: list[dict]) -> None:
    print(f"dangling doc references: {len(v)}")
    for d in v:
        cand = d["exact_filename_candidates"]
        print(f"  {d['doc']} -> {d['path']}")
        print(f"    same-filename candidates: {', '.join(cand) if cand else 'NONE'}")


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
