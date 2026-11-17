"""docs/1539 s3: explicit, SINGLE-FILE re-freeze of environment.py (W2).

Same procedure as the W1 precedent scripts/_refreeze_environment_1451.py:
rewrite only the hash of src/viability_agi/environment.py in
registered_artifacts.json, keep a byte-exact manifest backup first, and
never touch src/viability_agi/perturbations.py (the CRLF red of docs/859 is
an owner-decision item and stays drifted on purpose).

Zero-drift evidence before this re-freeze (docs/1539 s3):
  * pytest full suite 823 passed / 10 skipped / 0 failed (12:20);
  * W2 contract tests 7/7 (tests/test_timevarying_radius.py);
  * docs/1535 v2 anchor rerun on the changed src reproduces
    alive 68 / width 0.6821 / cert_wrong 16 / fired 594 bit-for-bit.

Authorization: owner mandate D-2026-11-16-03 s4 (re-freeze of touched
registered artifacts pre-authorized) + this session's direct instruction.
"""
from __future__ import annotations

import hashlib
import io
import json
import shutil
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "registered_artifacts.json"
TARGET = "src/viability_agi/environment.py"
BACKUP = ROOT / "registered_artifacts.pre_1539.json"
RECORD = ROOT / "results" / "d7_w2_refreeze_1539.json"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    frozen = man["frozen"]
    if TARGET not in frozen:
        print("TARGET_NOT_IN_FROZEN_SET", TARGET)
        return 1
    old = frozen[TARGET]
    new = sha(ROOT / TARGET)
    if old == new:
        print("NO_CHANGE_NEEDED", TARGET)
        return 0

    if not BACKUP.exists():
        shutil.copyfile(MANIFEST, BACKUP)
    frozen[TARGET] = new
    MANIFEST.write_text(json.dumps(man, indent=1, sort_keys=True),
                        encoding="utf-8")
    record = {
        "action": "single-file re-freeze",
        "target": TARGET,
        "old_sha256": old,
        "new_sha256": new,
        "backup": BACKUP.name,
        "date": "2026-11-17",
        "prereg": "docs/1539",
        "zero_drift_evidence": [
            "pytest full suite 823 passed / 10 skipped / 0 failed",
            "W2 contract tests 7/7 (tests/test_timevarying_radius.py)",
            "docs/1535 v2 anchor rerun bit-for-bit (68/0.6821/16/594)",
        ],
        "not_touched": "src/viability_agi/perturbations.py (docs/859 CRLF "
                       "red stays drifted, owner decision pending)",
    }
    if RECORD.exists():
        print("refuse to overwrite:", RECORD)
        return 1
    RECORD.write_text(json.dumps(record, ensure_ascii=False, indent=1),
                      encoding="utf-8")
    print("REFROZE", TARGET)
    print("  old", old[:16], "-> new", new[:16])
    print("  backup", BACKUP.name, "| record", RECORD.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
