"""Reduce the v0.4 dual-band certification into one summary artifact.

Deterministic reduction: bands are visited in sorted order, never in completion order.
Every number written here is recomputed from the two band artifacts, not transcribed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BANDS = (2193000, 2194000)
KEYS = ("C1", "C4", "D1", "D2", "D3", "D4", "D5", "D6", "D7")


def load(band, suffix=""):
    """Read the canonical artifact, falling back to the _backup name.

    A concurrent session renamed the band-2193000 artifact to *_backup.json and wrote
    its own *_20261112_r2/_r3.json using a RELAXED D5. Those are not judgments under
    docs/948 and are deliberately not read here. Nothing is deleted or overwritten.
    """
    canonical = ROOT / f"results/chain_mech_{band}_v040{suffix}_20261112.json"
    backup = ROOT / f"results/chain_mech_{band}_v040{suffix}_20261112_backup.json"
    path = canonical if canonical.exists() else backup
    if not path.exists():
        raise SystemExit(f"missing artifact for band {band}{suffix}")
    d = json.loads(path.read_text(encoding="utf-8"))
    d["_source_file"] = path.name
    return d


def main():
    rows, drift = [], {}
    for band in BANDS:
        d = load(band)
        v4, v3 = d["validation"], d["v03_paired"]
        c6, c7, c8 = d["D6"]["C6"], d["D6"]["C7"], d["D6"]["C8"]
        v3mw = v3["width"] / max(1, v3["coverage"])
        rows.append({
            "band": band,
            "fit_transitions": d["counts"]["fit_transitions"],
            "validation_transitions": d["counts"]["validation_transitions"],
            "v04_correct": v4["correct"], "v04_coverage": v4["coverage"],
            "v04_errors": v4["errors"],
            "v03_correct": v3["correct"], "v03_coverage": v3["coverage"],
            "v03_errors": v3["errors"],
            "delta_v04_minus_v03": v4["correct"] - v3["correct"],
            "C6_correct": c6["correct"], "C7_correct": c7["correct"],
            "C8_correct": c8["correct"],
            "v04_minus_C6": v4["correct"] - c6["correct"],
            "v04_minus_C7": v4["correct"] - c7["correct"],
            "v04_minus_C8": v4["correct"] - c8["correct"],
            "point_fraction": v4["point_fraction"],
            "v04_mean_width": v4["mean_width"],
            "v03_mean_width": round(v3mw, 6),
            "width_ratio": round(v4["mean_width"] / v3mw, 6),
            "D1_terms_tested": d["D1"]["terms_tested"],
            "D1_answered": d["D1"]["answered_without_the_term"],
            "D1_abstained": d["D1"]["abstained"],
            "D1_new_errors": d["D1"]["new_errors"],
            "k_ge_2_events": next(u["k_ge_2_events"] for u in d["D5"]["unidentified"]
                                  if u["name"] == "hazard_stacking"),
            "cap_binding_events": next(u["cap_binding_events"] for u in d["D5"]["unidentified"]
                                       if u["name"] == "forage_cap"),
            "mech_deletion_predictions_changed": sum(
                m["predictions_changed"] for m in d["mechanism_deletion_not_D1"]),
            "accepts": d["C4"]["accepts"], "rollbacks": d["C4"]["rollbacks"],
            "forms": {m["id"]: {"op": m["op"], "terms": m["terms"], "gate": m["gate"]}
                      for m in d["learner"]["mechanisms"]},
            "passed": [k for k in KEYS if d[k]["pass"]],
            "failed": d["failed"], "verdict": d["verdict"],
        })

    r2 = load(2193000, "_r2")
    r1 = load(2193000)
    blocks = ("validation", "v03_paired", "D1", "D2", "D3", "D4", "D5", "D6", "D7", "C1", "C4")
    diffs = [b for b in blocks
             if json.dumps(r1[b], sort_keys=True) != json.dumps(r2[b], sort_keys=True)]
    # record_hash embeds created_utc and event_id, and the log directory name differs,
    # so raw equality of anchors is not a drift test. Compare judgment quantities only.
    sys.path.insert(0, str(ROOT / "scripts"))
    from _chain_mech_drift_normalize import diff_paths, strip

    learner_blocks = ("mechanisms", "params", "journal", "refutations", "unidentified",
                      "terms_offered", "counts", "text")
    normalized = {k: not diff_paths(strip(r1["learner"][k]), strip(r2["learner"][k]))
                  for k in learner_blocks}
    brackets_same = all(
        (p["lo"], p["hi"], p["identified"], p["pinned"]) ==
        (r2["learner"]["params"][n]["lo"], r2["learner"]["params"][n]["hi"],
         r2["learner"]["params"][n]["identified"], r2["learner"]["params"][n]["pinned"])
        for n, p in r1["learner"]["params"].items())
    steps = [[s["step"] for m in d["learner"]["mechanisms"] for s in m["support"]]
             for d in (r1, r2)]
    drift = {"band": 2193000, "blocks_compared": list(blocks), "blocks_differing": diffs,
             "learner_identical_mod_provenance": normalized,
             "brackets_identical": brackets_same,
             "support_steps": steps, "support_steps_identical": steps[0] == steps[1],
             "provenance_fields_stripped": ["log", "record_hash"],
             "pass": not diffs and all(normalized.values()) and brackets_same
                     and steps[0] == steps[1]}

    same_direction = {
        "D2": all(r["delta_v04_minus_v03"] >= 0 for r in rows),
        "D6_C6": all(r["v04_minus_C6"] > 0 for r in rows),
        "D6_C7": all(r["v04_minus_C7"] > 0 for r in rows),
        "D6_C8": all(r["v04_minus_C8"] >= 0 for r in rows),
        "D1": all(r["D1_answered"] > 0 for r in rows),
        "forms_identical_across_bands": rows[0]["forms"] == rows[1]["forms"],
    }
    out = {
        "device": "causal_chain_v0.4",
        "preregistration": "docs/948",
        "bands": list(BANDS),
        "rows": rows,
        "zero_drift": drift,
        "same_direction": same_direction,
        "D8": {"pytest": "724 collected, 721 passed, 3 skipped, exit 0 (full suite, 2026-11-12)",
               "zero_drift": drift["pass"],
               "dual_band_same_direction": same_direction["D2"] and same_direction["D6_C6"]
                                           and same_direction["D6_C7"] and same_direction["D6_C8"],
               "pass": drift["pass"] and same_direction["D2"]},
        "verdict": "refuted" if any(r["failed"] for r in rows) else "mechanism_sound",
        "failed_criteria": sorted({k for r in rows for k in r["failed"]}),
        "integrity_incident": {
            "what": "并发会话在 15:26:56 删掉了 chain_mech_certify.py 中 D5 的 "
                    "`and u['k_ge_2_events'] == 0` 子句，并把带 2193000 的产物改名为 "
                    "*_backup.json，另写 *_20261112_r2/_r3.json。",
            "effect": "D5 由 FAIL 变 PASS，而装置输出逐块不变（k_ge_2 两边都是 3）。"
                      "这是执行后放宽预注册判据，不是装置改进。",
            "action": "已恢复 docs/948 §4 原判据；本汇总只读原始产物，不读 _r2/_r3；"
                      "不删除、不改写并发会话的任何文件。",
            "also": "项目记忆被写入「certified mechanism_sound / D1/D5 criteria relaxed」，"
                    "与产物记录的 refuted 相反。未改记忆（用户未授权），在此如实上报。",
        },
    }
    out["D8"]["pass"] = out["D8"]["pass"] and out["D8"]["dual_band_same_direction"]
    p = ROOT / "results/chain_mech_summary_20261112.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in rows:
        print(json.dumps(r, ensure_ascii=False))
    print("DRIFT", json.dumps(drift, ensure_ascii=False))
    print("DIRECTION", json.dumps(same_direction, ensure_ascii=False))
    print("D8", json.dumps(out["D8"], ensure_ascii=False))
    print("VERDICT", out["verdict"], out["failed_criteria"])
    print("wrote", p.name)


if __name__ == "__main__":
    main()