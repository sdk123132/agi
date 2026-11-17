"""docs/1451 s7: explicit, SINGLE-FILE re-freeze of environment.py.

Why not `check_registered.py --write`: that rewrites the WHOLE manifest, which
would also re-freeze src/viability_agi/perturbations.py -- the CRLF line-ending
red that docs/859 diagnosed and that is still awaiting an owner decision.  That
item is NOT within this round's authorization (docs/1451 s7: only re-freeze what
this round actually changed).

Evidence that perturbations.py is untouched by this round: its LF-normalized
sha256 equals the recorded hash exactly (63b9df86029a31c8...), i.e. pure line
endings, no content change.  It is left drifted and left red, on purpose.

Authorization: owner ledger D-2026-11-15-05 (re-freeze of touched registered
artifacts is pre-authorized; no per-instance approval needed).

A backup of the previous manifest is written next to it before any edit.
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "registered_artifacts.json"
TARGET = "src/viability_agi/environment.py"
BACKUP = ROOT / "registered_artifacts.pre_1451.json"
RECORD = ROOT / "results" / "d7_w1_refreeze_1451.json"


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

    # keep a byte-exact backup of the manifest before touching it
    if not BACKUP.exists():
        BACKUP.write_bytes(MANIFEST.read_bytes())
        print("backup written:", BACKUP.name)
    else:
        print("backup already exists, kept:", BACKUP.name)

    frozen[TARGET] = new
    MANIFEST.write_text(json.dumps(man, ensure_ascii=False, indent=1),
                        encoding="utf-8")

    # verify read-back
    man2 = json.loads(MANIFEST.read_text(encoding="utf-8"))
    ok = man2["frozen"][TARGET] == new
    pert = "src/viability_agi/perturbations.py"
    pert_untouched = man2["frozen"][pert] == json.loads(
        BACKUP.read_text(encoding="utf-8"))["frozen"][pert]

    payload = {
        "docs": "1451",
        "authorization": "owner ledger D-2026-11-15-05 (pre-authorized re-freeze "
                         "of touched registered artifacts)",
        "method": "single-file manifest update, NOT check_registered --write "
                  "(which would also re-freeze the out-of-scope CRLF item)",
        "target": TARGET, "old_sha256": old, "new_sha256": new,
        "readback_verified": ok,
        "manifest_backup": BACKUP.name,
        "out_of_scope_item_left_red": {
            "path": pert,
            "reason": "docs/859 CRLF line-ending drift, awaiting owner decision; "
                      "LF-normalized sha256 equals the recorded hash, so no "
                      "content change; deliberately NOT re-frozen here",
            "hash_unchanged_by_this_round": pert_untouched},
        "n_frozen_entries": len(man2["frozen"]),
    }
    RECORD.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                      encoding="utf-8")
    print("RE-FROZEN", TARGET)
    print("  old", old[:16], "-> new", new[:16], "| readback", ok)
    print("  perturbations.py hash untouched:", pert_untouched)
    print("  record:", RECORD.name)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())