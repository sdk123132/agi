"""Port step 2: copy algo_lab/algorithms/uv5 -> src/viability_agi/uv5 (4 core modules).

Same invariant as step 1: only package paths may change. Two substitutions are allowed
because uv5 imports both its own package and l1_loop:

    algorithms.uv5.        -> viability_agi.uv5.
    algorithms.l1_loop.    -> viability_agi.l1.

Every changed line must be reproducible by applying exactly these two substitutions and
reversing them; anything else aborts before writing.

Filenames are kept as in the lab (`loop_uv5.py`, `verifier_uv5.py`, ...) rather than the
`loop.py` / `verifier.py` renaming sketched in docs/202: fewer differences from the
frozen lab copy means the later bit-equality audit has less to explain.

Only the four core modules are copied. The al26_*/al35_* drivers stay in algo_lab; they
are experiment scripts and will be re-authored as a single main-tree entry point.

Writes results/port_uv5_20261107.json. Runs nothing.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "algo_lab" / "algorithms" / "uv5"
DST = ROOT / "src" / "viability_agi" / "uv5"

CORE = ["loop_uv5.py", "verifier_uv5.py", "uv5_snapshot.py", "injectors5.py"]
SUBST = [("algorithms.uv5.", "viability_uv5_TMP."),          # two-stage to avoid collisions
         ("algorithms.l1_loop.", "viability_agi.l1.")]


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def rewrite(line: str) -> str:
    return line.replace("algorithms.uv5.", "viability_agi.uv5.").replace(
        "algorithms.l1_loop.", "viability_agi.l1.")


def main() -> int:
    plans = []
    for name in CORE:
        p = SRC / name
        if not p.exists():
            print(f"missing {p}", file=sys.stderr)
            return 2
        src_lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
        out_lines, changed = [], []
        for i, line in enumerate(src_lines, 1):
            new = rewrite(line)
            if new != line:
                back = new.replace("viability_agi.uv5.", "algorithms.uv5.").replace(
                    "viability_agi.l1.", "algorithms.l1_loop.")
                if back != line:
                    print(f"ABORT: {name}:{i} changes more than package paths", file=sys.stderr)
                    return 3
                changed.append(i)
            out_lines.append(new)
        plans.append({"name": name, "src": p, "lines": out_lines, "changed": changed})

    DST.mkdir(parents=True, exist_ok=True)
    manifest = []
    for plan in plans:
        dst = DST / plan["name"]
        if dst.exists():
            print(f"ABORT: {dst} exists", file=sys.stderr)
            return 4
        dst.write_text("".join(plan["lines"]), encoding="utf-8")
        manifest.append({
            "file": plan["name"],
            "lines": len(plan["lines"]),
            "changed_lines": len(plan["changed"]),
            "changed_line_numbers": plan["changed"][:20],
            "sha256_in": sha(plan["src"].read_bytes()),
            "sha256_out": sha(dst.read_bytes()),
            "bytes_in": plan["src"].stat().st_size,
            "bytes_out": dst.stat().st_size,
        })

    if not (DST / "__init__.py").exists():
        (DST / "__init__.py").write_text('"""uv5 stack (ported from algo_lab, imports only)."""\n',
                                        encoding="utf-8")

    total = sum(m["changed_lines"] for m in manifest)
    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "step": "docs/202 step 2 - uv5 four core modules",
        "substitutions": ["algorithms.uv5. -> viability_agi.uv5.",
                          "algorithms.l1_loop. -> viability_agi.l1."],
        "files": len(manifest),
        "changed_lines_total": total,
        "manifest": manifest,
        "invariant": "every changed line differs only by the two package substitutions",
        "note": "al26_*/al35_* drivers not ported; filenames kept as in the lab copy",
    }
    out = ROOT / "results" / "port_uv5_20261107.json"
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 5
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    for m in manifest:
        print(f"{m['file']:18s} lines={m['lines']:4d} changed={m['changed_lines']:3d}")
    print(f"total changed lines = {total}")
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
