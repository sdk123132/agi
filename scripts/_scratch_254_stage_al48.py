"""docs/254: stage the AL48 selector dependency closure into src/ and patch only the
path constants. Byte copies; the pinned engine copy keeps its md5.

Writes: src/viability_agi/al48sel/{agent.py,harness_al32.py,al32_agent.py,
al42_agent.py,cur_pinned.py,__init__.py}
"""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DST = ROOT / "src" / "viability_agi" / "al48sel"

FILES = {
    "algo_lab/algorithms/al48_selector/al48_agent.py": "agent.py",
    "algo_lab/algorithms/al32_dynamic_body/harness_al32.py": "harness_al32.py",
    "algo_lab/algorithms/al32_dynamic_body/al32_agent.py": "al32_agent.py",
    "algo_lab/algorithms/al42_remine/al42_agent.py": "al42_agent.py",
    "algo_lab/tmp/al32/cur_08f2e172_raw.py": "cur_pinned.py",
}

PATCHES = {
    "al32_agent.py": [
        ('PIN_PATH = os.path.join(ROOT, "algo_lab", "tmp", "al32", "cur_08f2e172_raw.py")',
         'PIN_PATH = os.path.join(HERE, "cur_pinned.py")'),
    ],
    "agent.py": [
        ('AL32_DIR = os.path.join(ROOT, "algo_lab", "algorithms", "al32_dynamic_body")',
         'AL32_DIR = HERE'),
        ('AL42_DIR = os.path.join(ROOT, "algo_lab", "algorithms", "al42_remine")',
         'AL42_DIR = HERE'),
    ],
}


def main() -> int:
    DST.mkdir(parents=True, exist_ok=True)
    report = {}
    for src, dst in FILES.items():
        s = ROOT / src
        d = DST / dst
        shutil.copyfile(s, d)
        text = d.read_text(encoding="utf-8")
        applied = []
        for old, new in PATCHES.get(dst, []):
            if old in text:
                text = text.replace(old, new)
                applied.append(old.split("=")[0].strip())
        if applied:
            d.write_text(text, encoding="utf-8")
        report[dst] = {
            "src_md5": hashlib.md5(s.read_bytes()).hexdigest(),
            "patched": applied,
        }
    (DST / "__init__.py").write_text(
        '"""docs/254: AL48 selector dependency closure (byte copies of algo_lab files)."""\n',
        encoding="utf-8")

    import json
    print(json.dumps(report, indent=2))
    print("pinned md5", report["cur_pinned.py"]["src_md5"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
