"""Port step 1: copy algo_lab/algorithms/l1_loop -> src/viability_agi/l1.

Rules (docs/202 section 4): change ONLY the import path, nothing else. The script
enforces that by construction: for every output line it records whether it differs
from the input line, and asserts the difference is exactly the package substitution

    algorithms.l1_loop.  ->  viability_agi.l1.

Any other diff aborts the port instead of being written. It also refuses to overwrite
existing destination files, so a half-finished port can never be silently mixed.

Writes results/port_l1_20261107.json with a per-file manifest (bytes, line counts,
changed-line count, sha256 in/out) so the change is auditable after the fact.

Does NOT touch uv5 (step 2) and does NOT run anything.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "algo_lab" / "algorithms" / "l1_loop"
DST = ROOT / "src" / "viability_agi" / "l1"

OLD = "algorithms.l1_loop."
NEW = "viability_agi.l1."


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def main() -> int:
    files = sorted(p for p in SRC.glob("*.py"))
    if not files:
        print(f"no sources under {SRC}", file=sys.stderr)
        return 2

    plans = []
    for p in files:
        src_lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
        out_lines, changed = [], []
        for i, line in enumerate(src_lines, 1):
            new = line.replace(OLD, NEW)
            if new != line:
                # the ONLY permitted difference: the package path
                if new.replace(NEW, OLD) != line:
                    print(f"ABORT: {p.name}:{i} changes more than the package path",
                          file=sys.stderr)
                    return 3
                changed.append(i)
            out_lines.append(new)
        plans.append({"name": p.name, "src": p, "lines": out_lines,
                      "changed": changed, "in_bytes": p.stat().st_size})

    DST.mkdir(parents=True, exist_ok=True)
    manifest = []
    for plan in plans:
        dst = DST / plan["name"]
        if dst.exists():
            print(f"ABORT: {dst} already exists", file=sys.stderr)
            return 4
        text = "".join(plan["lines"])
        dst.write_text(text, encoding="utf-8")
        in_bytes = plan["src"].read_bytes()
        manifest.append({
            "file": plan["name"],
            "lines": len(plan["lines"]),
            "changed_lines": len(plan["changed"]),
            "changed_line_numbers": plan["changed"][:20],
            "sha256_in": sha(in_bytes),
            "sha256_out": sha(dst.read_bytes()),
            "bytes_in": len(in_bytes),
            "bytes_out": dst.stat().st_size,
        })

    total_changed = sum(m["changed_lines"] for m in manifest)
    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "step": "docs/202 step 1 - l1_loop only (uv5 not ported in this run)",
        "substitution": f"{OLD} -> {NEW}",
        "files": len(manifest),
        "changed_lines_total": total_changed,
        "manifest": manifest,
        "invariant": "every changed line differs only by the package substitution",
    }
    out = ROOT / "results" / "port_l1_20261107.json"
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 5
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    for m in manifest:
        print(f"{m['file']:16s} lines={m['lines']:4d} changed={m['changed_lines']:3d}")
    print(f"total changed lines = {total_changed}")
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
