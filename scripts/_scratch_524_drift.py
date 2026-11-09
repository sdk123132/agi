"""docs/524: zero-drift proof for the added transfer family `sparse_short5`.

The rule for touching src/ is "prove the old results did not move". This builds every
EXISTING transfer family from both the backup version of perturbations.py and the current
one, over 40 seeds, and compares the configs field by field. It also shows the new family
exists only in the current version.

No episodes are run.

output: results/sparse_short5_drift_20261115.json  (refuses to overwrite)
"""
from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src"))

from viability_agi import perturbations as new_mod

EXISTING = ["source", "same_density", "stale_cost", "reach_tight", "reach_wide",
            "stride_short", "stride_long", "both_wrong", "both_reverse",
            "sense_short", "sense_long", "sparse_short", "sparse_mid", "sparse_8",
            "sparse_mid4", "sparse_short4", "sparse_mid6", "sparse_short6"]
BACKUP = "backup/pre-decisions-20261115"
SEEDS = [1024000 + 100 * i + j for i in range(10) for j in range(4)]


def load_backup():
    src = subprocess.check_output(
        ["git", "show", f"{BACKUP}:src/viability_agi/perturbations.py"], cwd=ROOT).decode("utf-8")
    import re
    src = re.sub(r"from \.(\w+)", r"from viability_agi.\1", src)
    tmp = os.path.join(tempfile.gettempdir(), "perturbations_backup_524.py")
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(src)
    spec = importlib.util.spec_from_file_location("perturbations_backup_524", tmp)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["perturbations_backup_524"] = mod   # dataclasses needs the module registered
    spec.loader.exec_module(mod)
    return mod


def digest(cfg):
    payload = repr(dataclasses.astuple(cfg.frozen()) if hasattr(cfg, "frozen") else cfg)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def main() -> int:
    out_path = os.path.join(ROOT, "results", "sparse_short5_drift_20261115.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    old = load_backup()
    rows, drift = [], 0
    for kind in EXISTING:
        same = 0
        for seed in SEEDS:
            a = digest(old.transfer_world(kind, seed))
            b = digest(new_mod.transfer_world(kind, seed))
            same += int(a == b)
        drift += len(SEEDS) - same
        rows.append({"kind": kind, "seeds": len(SEEDS), "identical": same})
    # the new family must exist only in the new module
    try:
        new_mod.transfer_world("sparse_short5", SEEDS[0])
        new_ok = True
    except Exception as exc:                     # pragma: no cover
        new_ok = f"{type(exc).__name__}: {exc}"
    try:
        old.transfer_world("sparse_short5", SEEDS[0])
        old_ok = True
    except Exception:
        old_ok = False
    out = {"registry": "docs/524", "backup": BACKUP, "kinds": len(EXISTING),
           "seeds_per_kind": len(SEEDS), "configs_compared": len(EXISTING) * len(SEEDS),
           "drift": drift, "rows": rows,
           "new_family_in_new_module": new_ok, "new_family_in_backup": old_ok}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    bad = [r["kind"] for r in rows if r["identical"] != len(SEEDS)]
    print("compared %d configs across %d kinds | drift %d | mismatched kinds %s"
          % (out["configs_compared"], len(EXISTING), drift, bad or "none"))
    print("sparse_short5 in new module: %s | in backup: %s"
          % (new_ok, old_ok))
    return 0


if __name__ == "__main__":
    sys.exit(main())
