"""docs/257: stage AL50 bifurcation agent into src/viability_agi/al48sel and smoke it.

AL50 reuses the same closure already ported for AL48 (harness_al32, al42_agent,
al32_agent, pinned engine). Only the agent file and its two path constants change.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "algo_lab" / "algorithms" / "al50_bifurcation" / "al50_agent.py"
DST = ROOT / "src" / "viability_agi" / "al48sel" / "al50_agent.py"

PATCH = [
    ('AL32_DIR = os.path.join(ROOT, "algo_lab", "algorithms", "al32_dynamic_body")',
     'AL32_DIR = HERE'),
    ('AL42_DIR = os.path.join(ROOT, "algo_lab", "algorithms", "al42_remine")',
     'AL42_DIR = HERE'),
]


def main() -> int:
    shutil.copyfile(SRC, DST)
    text = DST.read_text(encoding="utf-8")
    applied = []
    for old, new in PATCH:
        if old in text:
            text = text.replace(old, new)
            applied.append(old.split("=")[0].strip())
    DST.write_text(text, encoding="utf-8")
    print(json.dumps({
        "src_md5": hashlib.md5(SRC.read_bytes()).hexdigest(),
        "dst": str(DST.relative_to(ROOT)),
        "patched": applied,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
