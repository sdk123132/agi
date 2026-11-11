"""docs/828: one page that says whether the accounting layer is healthy.

Runs the three checkers this repo already has (expiry/keywords, block vectors, the list of
unrecomputable results) and prints their numbers side by side. It never decides anything a
checker has not already decided - it only collects.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
OUT = os.path.join(ROOT, "results", "accounting_health_20261120.json")


def run(args: list[str]) -> tuple[int, str]:
    p = subprocess.run([PY] + args, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def num(text: str, pattern: str) -> int | None:
    m = re.search(pattern, text)
    return int(m.group(1)) if m else None


def main() -> int:
    code_gap, out_gap = run(["scripts/avoidable_gap_check.py", "--strict", "--no-write"])
    code_vec, out_vec = run(["scripts/block_vector_check.py", "--strict", "--no-write"])

    list_path = os.path.join(ROOT, "results", "unrecomputable_blocks_20261120.json")
    try:
        listed = json.load(open(list_path, encoding="utf-8"))
        list_count = listed.get("count")
        list_docs = [e["doc"] for e in listed.get("entries", [])]
    except Exception:
        list_count, list_docs = None, []

    parts = {
        "avoidable_gaps": {
            "exit": code_gap,
            "checked": num(out_gap, r"checked (\d+)"),
            "violations": num(out_gap, r"violations (\d+)"),
        },
        "block_vectors": {
            "exit": code_vec,
            "files": num(out_vec, r"files (\d+)"),
            "legacy": num(out_vec, r"legacy (\d+)"),
            "violations": num(out_vec, r"violations (\d+)"),
        },
        "unrecomputable": {"count": list_count, "docs": list_docs},
    }

    healthy = (code_gap == 0 and code_vec == 0
               and parts["avoidable_gaps"]["violations"] == 0
               and parts["block_vectors"]["violations"] == 0)

    res = {
        "registry": "docs/828",
        "checks": parts,
        "gate_checks": 7,
        "rule": "health is what the checkers can see; it is not evidence that the data is complete",
        "verdict": "accounting_health_online" if healthy else "accounting_health_red",
    }
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("avoidable gaps: checked %s | violations %s | exit %d"
          % (parts["avoidable_gaps"]["checked"], parts["avoidable_gaps"]["violations"], code_gap))
    print("block vectors : files %s | legacy %s | violations %s | exit %d"
          % (parts["block_vectors"]["files"], parts["block_vectors"]["legacy"],
             parts["block_vectors"]["violations"], code_vec))
    print("unrecomputable: %s (%s)" % (list_count, ", ".join(list_docs)))
    print("verdict", res["verdict"])
    print("json", os.path.relpath(OUT, ROOT))
    return 0 if healthy else 1


if __name__ == "__main__":
    raise SystemExit(main())
