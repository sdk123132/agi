"""docs/238: what non-hand-written quantities does the engine actually expose?

Read-only audit, no lives. Enumerates:
  1. the raw Observation schema (what any representation could consume),
  2. the 11 scalars the current carrier uses (all hand-written summaries of agent
     internals, not raw observations),
  3. how the registered world families differ on the frozen physical fields, i.e.
     what a transfer experiment would actually have to generalise across.
"""
from __future__ import annotations

import dataclasses
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "scripts"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

OUT = ROOT / "results" / "representation_audit_20261107.json"


def main() -> int:
    from viability_agi import environment as E
    from viability_agi.perturbations import FAMILIES, FROZEN_FIELDS, perturbed_world  # noqa: F401
    import l2real_neural_transfer as R

    obs_fields = [{"name": f.name, "type": str(f.type)} for f in dataclasses.fields(E.Observation)]
    ent_fields = [{"name": f.name, "type": str(f.type)} for f in dataclasses.fields(E.ObservedEntity)]

    feat_src = (ROOT / "scripts" / "l2real_neural_transfer.py").read_text(encoding="utf-8")
    head = feat_src.split("def features(")[1].split("def make_hook")[0]
    feature_lines = [ln.strip() for ln in head.splitlines()
                     if ln.strip() and not ln.strip().startswith(("n_res", "return", "]", ")", "def"))]

    # family spread on the physical fields a transfer test must generalise across
    names = list(FAMILIES) + ["sense_long", "sparse_short6", "sparse_mid6"]
    spread = {}
    for name in names:
        try:
            cfg = perturbed_world(name, 500)
        except Exception as e:                                  # noqa: BLE001
            spread[name] = {"error": f"{type(e).__name__}: {e}"}
            continue
        row = {}
        for f in dataclasses.fields(cfg):
            v = getattr(cfg, f.name)
            if isinstance(v, (int, float, str, bool)):
                row[f.name] = v
        row["n_resources"] = len(getattr(cfg, "resources", []) or [])
        row["n_hazards"] = len(getattr(cfg, "hazards", []) or [])
        spread[name] = row

    # which physical fields actually differ across families
    varying = sorted({k for name, row in spread.items() if isinstance(row, dict)
                      for k in row if len({str(spread[n].get(k)) for n in spread
                                           if isinstance(spread[n], dict)}) > 1})

    payload = {
        "purpose": "which quantities are raw vs hand-written, and what varies across families",
        "observation_schema": obs_fields,
        "observed_entity_schema": ent_fields,
        "observation_note": ("raw observation = agent position/energy/integrity/step plus a "
                            "variable-length set of visible resources and hazards; nothing "
                            "in it is a hand-written summary of agent internals"),
        "carrier_features_source": feature_lines,
        "carrier_feature_count": len([x for x in feature_lines if x.startswith("(") or "," in x]),
        "family_spread": spread,
        "fields_varying_across_families": varying,
        "conclusion": ("the 11 carrier features are summaries of agent internals (frontier size, "
                       "rho_hat, sigma, meal/step_cost); the raw Observation offers a different "
                       "substrate (entity sets with relative positions and remaining energy) that "
                       "no current arm consumes"),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("observation fields:", [f["name"] for f in obs_fields])
    print("observed entity:", [f["name"] for f in ent_fields])
    print("carrier feature lines:")
    for ln in feature_lines:
        print("   ", ln)
    print("varying across families:", varying)
    for name, row in spread.items():
        keys = [k for k in varying if k in row][:8]
        print(f"  {name:20s}", {k: row[k] for k in keys})
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
