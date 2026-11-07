"""docs/254 smoke: does the staged al48sel package reproduce the lab module?

Two lives per arm on one dynamic family, comparing the fields run_job returns.
This is a smoke check, not the 560-life fidelity gate.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "scripts"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

CASES = [("F1", 911_200, 0), ("F1", 911_200, 1),
         ("S14", 911_400, 0), ("S14", 911_400, 1)]
ARMS = ("selector", "rls_nocap")


def load_lab():
    p = ROOT / "algo_lab" / "algorithms" / "al48_selector" / "al48_agent.py"
    spec = importlib.util.spec_from_file_location("lab_al48", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["lab_al48"] = mod
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    lab = load_lab()
    from viability_agi.al48sel import agent as ported

    rows = []
    for family, band, seed in CASES:
        for arm in ARMS:
            job = {"arm": arm, "family": family, "band": band, "seed": seed}
            try:
                a = lab.run_job(job)
            except Exception as e:                                  # noqa: BLE001
                a = {"error": f"{type(e).__name__}: {e}"}
            try:
                b = ported.run_job(job)
            except Exception as e:                                  # noqa: BLE001
                b = {"error": f"{type(e).__name__}: {e}"}
            rows.append({"job": job, "identical": a == b,
                         "lab": a if "error" in a else {k: a[k] for k in list(a)[:6]},
                         "ported": b if "error" in b else {k: b[k] for k in list(b)[:6]}})

    same = sum(1 for r in rows if r["identical"])
    payload = {"cases": rows, "identical": same, "total": len(rows),
               "all_identical": same == len(rows)}
    out = ROOT / "results" / "al48sel_port_smoke_20261107.json"
    if out.exists():
        print("REFUSING to overwrite", out, file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"identical {same}/{len(rows)}")
    for r in rows:
        if not r["identical"]:
            print("MISMATCH", r["job"])
            print("  lab   ", r["lab"])
            print("  ported", r["ported"])
    return 0 if payload["all_identical"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
