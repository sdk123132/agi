"""Normalize away run-specific provenance and re-compare the two drift runs.

A log record carries created_utc and event_id, so record_hash is run-specific by
construction; the log directory name differs too. Neither is a judgment quantity.
This strips exactly those two fields from every anchor and reports what is left.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "results/chain_mech_2193000_v040_20261112_backup.json"
B = ROOT / "results/chain_mech_2193000_v040_r2_20261112.json"
PROVENANCE = {"log", "record_hash"}


def strip(node):
    if isinstance(node, dict):
        return {k: strip(v) for k, v in node.items() if k not in PROVENANCE}
    if isinstance(node, list):
        return [strip(v) for v in node]
    return node


def diff_paths(x, y, path=""):
    if type(x) is not type(y):
        return [f"{path}: type {type(x).__name__} vs {type(y).__name__}"]
    if isinstance(x, dict):
        out = []
        for k in sorted(set(x) | set(y)):
            if k not in x or k not in y:
                out.append(f"{path}.{k}: missing on one side")
            else:
                out += diff_paths(x[k], y[k], f"{path}.{k}")
        return out
    if isinstance(x, list):
        if len(x) != len(y):
            return [f"{path}: length {len(x)} vs {len(y)}"]
        out = []
        for i, (u, v) in enumerate(zip(x, y)):
            out += diff_paths(u, v, f"{path}[{i}]")
        return out
    return [] if x == y else [f"{path}: {x!r} vs {y!r}"]


def main() -> None:
    a, b = (json.loads(p.read_text(encoding="utf-8")) for p in (A, B))
    report = {}
    for key in ("mechanisms", "params", "journal", "refutations", "unidentified",
                "terms_offered", "counts", "text"):
        raw_same = a["learner"][key] == b["learner"][key]
        d = diff_paths(strip(a["learner"][key]), strip(b["learner"][key]))
        report[key] = {"raw_identical": raw_same,
                       "identical_mod_provenance": not d,
                       "n_residual_diffs": len(d),
                       "residual": d[:8]}
        print(f"{key:16s} raw={raw_same!s:5s} mod_provenance={not d!s:5s} residual={len(d)}")
        for line in d[:4]:
            print("   ", line)

    steps_a = [s["step"] for m in a["learner"]["mechanisms"] for s in m["support"]]
    steps_b = [s["step"] for m in b["learner"]["mechanisms"] for s in m["support"]]
    report["support_steps"] = {"a": steps_a, "b": steps_b, "identical": steps_a == steps_b}
    print("support steps", steps_a, "==", steps_b, steps_a == steps_b)

    brackets = {}
    for name, p in sorted(a["learner"]["params"].items()):
        q = b["learner"]["params"][name]
        same = (p["lo"], p["hi"], p["identified"], p["pinned"]) == \
               (q["lo"], q["hi"], q["identified"], q["pinned"])
        brackets[name] = {"lo": p["lo"], "hi": p["hi"], "identical": same}
    report["brackets"] = brackets
    n_bad = sum(not v["identical"] for v in brackets.values())
    print(f"brackets: {len(brackets)} params, {n_bad} differing")
    report["all_judgment_quantities_identical"] = (
        n_bad == 0 and all(v["identical_mod_provenance"] for k, v in report.items()
                           if isinstance(v, dict) and "identical_mod_provenance" in v)
        and steps_a == steps_b)
    print("ALL JUDGMENT QUANTITIES IDENTICAL:", report["all_judgment_quantities_identical"])

    out = ROOT / "results/chain_mech_drift_normalized_20261112.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", out.name)


if __name__ == "__main__":
    main()