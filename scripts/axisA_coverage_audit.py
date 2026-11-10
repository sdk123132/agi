"""docs/753: how much of the stored axis-A record does the family table actually cover?

docs/735 counted 102 `sparse_8` deltas and refused to pool them because they answer different
questions.  docs/740 then built a comparison registry from six named files (30 entries, five
questions) and pooled only inside a question: Q1 `sparse_8` has k=17.

This script asks the question 740 never asked: where did the other 85 go?  It re-extracts the
deltas with 735's own rule, matches the registry against them, buckets every extracted delta,
checks whether any unregistered delta carries a derivable identity that could have been pooled,
and rebuilds the table from the registry with an independent implementation to prove v2 is not
a transcription.

output: results/axisA_coverage_audit_20261120.json  (refuses to overwrite)
"""
from __future__ import annotations

import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src"))

from viability_agi.causal.gates import random_effects  # noqa: E402

R = os.path.join(ROOT, "results")
OUT = os.path.join(R, "axisA_coverage_audit_20261120.json")
REG = os.path.join(R, "comparison_registry_20261120.json")
TAB = os.path.join(R, "axisA_family_table_v2_20261120.json")
FAM_HINT = ("sparse", "sense", "clean")
ID_KEYS = ("arm", "control", "arm_a", "arm_b", "arm_name", "control_name",
           "pose", "pick", "margin", "horizon")
Z = 2.069
COUNT_735 = {"sparse_8": 102, "sparse_mid6": 69, "sparse_mid": 65, "sense_long": 11,
             "sparse_short6": 11, "sparse_short": 13, "sparse_mid4": 3,
             "sparse_short4": 3, "sparse_short5": 1}


def collect(path: str) -> list[dict]:
    """735's rule, plus whatever identity the node itself carries."""
    d = json.load(open(path, encoding="utf-8"))
    rows: list[dict] = []

    def push(fam, node, band_hint=None):
        ci = node.get("ci95")
        if not ci or ci[0] is None or node.get("mean") is None:
            return
        if fam is None:
            return
        rows.append({"family": fam, "band": node.get("band") or node.get("band_a"),
                     "band_eff": node.get("band") or node.get("band_a") or band_hint,
                     "mean": float(node["mean"]), "ci95": [float(ci[0]), float(ci[1])],
                     "identity": {k: node[k] for k in ID_KEYS if k in node},
                     "source": os.path.basename(path), "registry": d.get("registry")})

    def rec(node, fam, band_hint=None):
        if isinstance(node, dict):
            f = node.get("family") if isinstance(node.get("family"), str) else fam
            b = node.get("band") or node.get("band_a") or band_hint
            push(f, node, band_hint)
            for k, v in node.items():
                sub = k if any(h in str(k) for h in FAM_HINT) else f
                rec(v, sub, b)
        elif isinstance(node, list):
            for v in node:
                rec(v, fam, band_hint)

    rec(d, d.get("family") if isinstance(d.get("family"), str) else None)
    return rows


def rebuild(entries: list[dict]) -> dict:
    """Independent DL rebuild from the registry; must reproduce v2 cell by cell."""
    groups: dict[tuple, list[dict]] = {}
    for e in entries:
        if not e["ci95"]:
            continue
        groups.setdefault((e["question_id"], e["family"]), []).append(e)
    table: dict[str, dict] = {}
    for (q, fam), es in groups.items():
        table.setdefault(q, {})
        ds = [e["mean"] for e in es]
        ses = [(e["ci95"][1] - e["ci95"][0]) / (2 * Z) for e in es]
        if len(es) >= 2:
            ro = random_effects(ds, ses)
            table[q][fam] = {"k": len(es), "pooled": ro["pooled"], "ci95": ro["ci95"],
                             "tau": ro["tau"], "status": "pooled"}
        else:
            table[q][fam] = {"k": 1, "pooled": round(es[0]["mean"], 6),
                             "ci95": es[0]["ci95"], "tau": None, "status": "single_band"}
    return table


def compare_tables(a: dict, b: dict) -> dict:
    worst = 0.0
    cells = []
    for q, fams in b.items():
        for fam, ref in fams.items():
            got = a.get(q, {}).get(fam)
            if got is None:
                cells.append({"cell": f"{q}/{fam}", "missing": True})
                continue
            d = {"cell": f"{q}/{fam}", "k": [got["k"], ref["k"]],
                 "pooled": [got["pooled"], ref["pooled"]],
                 "tau": [got["tau"], ref["tau"]]}
            deltas = [abs(got["pooled"] - ref["pooled"])]
            deltas += [abs(got["ci95"][i] - ref["ci95"][i]) for i in (0, 1)]
            if ref["tau"] is not None and got["tau"] is not None:
                deltas.append(abs(got["tau"] - ref["tau"]))
            d["max_abs_diff"] = round(max(deltas), 12)
            worst = max(worst, max(deltas))
            cells.append(d)
    return {"cells": cells, "worst_abs_diff": round(worst, 12)}


def node_means(obj, acc: list | None = None) -> list:
    """Every stored `mean` (including `delta.mean`) in a source file."""
    acc = [] if acc is None else acc
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "mean" and isinstance(v, (int, float)):
                acc.append(float(v))
            node_means(v, acc)
    elif isinstance(obj, list):
        for v in obj:
            node_means(v, acc)
    return acc


def trace(entries: list[dict], deltas: list[dict]) -> tuple[dict, list[dict]]:
    """A registry entry is legitimate if its number can be traced to its declared source.

    Three shapes are legitimate and one is not:
      exact             the delta exists in the extraction with the same family/band/mean
      derived_binomial  the mean is cand-base recomputed from that file's stored survival
      in_source         the mean exists in the declared file, but its band sits on the parent
      phantom           the number is nowhere in the declared source
    """
    stats = {"exact": 0, "derived_binomial": 0, "in_source": 0, "phantom": 0}
    detail = []
    for e in entries:
        hits = [i for i, r in enumerate(deltas)
                if r["family"] == e["family"] and r["band"] == e["band"]
                and abs(r["mean"] - e["mean"]) <= 1e-4]
        kind = None
        if hits:
            kind = "exact"
        else:
            try:
                src = json.load(open(os.path.join(R, e["source"]), encoding="utf-8"))
            except Exception:                       # noqa: BLE001
                src = {}
            pb = src.get("per_band_survival", {}).get("effect", {})
            arm = pb.get(str(e["band"]))
            if arm and abs((arm["cand"] - arm["base"]) - e["mean"]) <= 1e-6:
                kind = "derived_binomial"
            elif any(abs(m - e["mean"]) <= 1e-4 for m in node_means(src)):
                kind = "in_source"
            else:
                kind = "phantom"
        stats[kind] += 1
        detail.append({"question_id": e["question_id"], "family": e["family"],
                       "band": e["band"], "mean": e["mean"], "source": e["source"],
                       "kind": kind, "extraction_hits": len(hits)})
    return stats, detail


def main() -> int:
    if os.path.exists(OUT):
        OUTS = [OUT.replace(".json", s + ".json") for s in ("_b", "_c", "_d")]
        free = [p for p in OUTS if not os.path.exists(p)]
        if not free:
            print("REFUSING to overwrite", OUT)
            return 2
        out_path = free[0]
    else:
        out_path = OUT
    files = sorted(glob.glob(os.path.join(R, "axisA_*.json")))
    seen: dict[tuple, dict] = {}
    skipped = []
    for p in files:
        if "coverage_audit" in os.path.basename(p):
            continue                      # never let this script's own output pollute the scan
        try:
            rows = collect(p)
        except Exception as exc:                     # noqa: BLE001 - audit must not die
            skipped.append({"file": os.path.basename(p), "reason": f"parse: {exc}"})
            continue
        if not rows:
            skipped.append({"file": os.path.basename(p), "reason": "no per-band delta"})
            continue
        for r in rows:
            key = (r["family"], r["band"], round(r["mean"], 4))
            if key in seen:
                continue
            seen[key] = dict(r, dedupe_key=list(key))

    deltas = list(seen.values())
    counts = {}
    for r in deltas:
        counts[r["family"]] = counts.get(r["family"], 0) + 1
    k1 = {fam: {"now": counts.get(fam, 0), "docs735": n, "ok": counts.get(fam, 0) == n}
          for fam, n in COUNT_735.items()}
    k1_ok = all(v["ok"] for v in k1.values())

    reg = json.load(open(REG, encoding="utf-8"))
    entries = reg["entries_detail"]
    reg_bands = {(e["family"], e["band"]) for e in entries}
    k2, trace_detail = trace(entries, deltas)
    matched = {i for i, r in enumerate(deltas)
               if any(e["family"] == r["family"] and e["band"] == r["band"]
                      and abs(e["mean"] - r["mean"]) <= 1e-4 for e in entries)}

    buckets = {"registered_exact": [], "same_band_other_mean": [], "unregistered": []}
    for i, r in enumerate(deltas):
        if i in matched:
            buckets["registered_exact"].append(r)
        elif (r["family"], r["band"]) in reg_bands:
            buckets["same_band_other_mean"].append(r)
        else:
            buckets["unregistered"].append(r)

    free = buckets["same_band_other_mean"] + buckets["unregistered"]
    derivable = [r for r in free if r["identity"]]
    unknown = [r for r in free if not r["identity"]]
    groups: dict[tuple, set] = {}
    for r in derivable:
        key = (r["family"], json.dumps(r["identity"], sort_keys=True, ensure_ascii=False))
        groups.setdefault(key, set()).add(r["band"])
    poolable = [{"family": k[0], "identity": k[1], "bands": sorted(v)} for k, v in groups.items()
                if len(v) >= 2]

    s8 = [r for r in deltas if r["family"] == "sparse_8"]
    s8_exact = [r for r in buckets["registered_exact"] if r["family"] == "sparse_8"]
    s8_reg_entries = [d for d in trace_detail
                      if d["family"] == "sparse_8" and d["kind"] != "phantom"]
    s8_bands = {r["band_eff"] for r in s8 if r["band_eff"] is not None}
    s8_bands_covered = {d["band"] for d in s8_reg_entries} & s8_bands
    k3 = {"sparse_8_total": len(s8), "registered_exact": len(s8_exact),
          "registered_entries": len(s8_reg_entries),
          "share_by_entries": round(len(s8_reg_entries) / len(s8), 4) if s8 else None,
          "bands_total": len(s8_bands), "bands_covered": len(s8_bands_covered),
          "band_share": round(len(s8_bands_covered) / len(s8_bands), 4) if s8_bands else None,
          "predicted_range": [0.10, 0.25],
          "in_range": bool(s8 and 0.10 <= len(s8_reg_entries) / len(s8) <= 0.25)}

    mine = rebuild(entries)
    v2 = json.load(open(TAB, encoding="utf-8"))["table"]
    k4 = compare_tables(mine, v2)
    k4["ok"] = k4["worst_abs_diff"] <= 1e-6

    verdict = ("audit_device_drift" if not k1_ok else
               "registry_drops_derivable_evidence" if poolable else
               "registry_complete_for_registered_questions")

    out = {"registry": "docs/753", "files_scanned": len(files),
           "deltas_extracted": len(deltas), "skipped": skipped,
           "K1_counts": k1, "K1_ok": k1_ok,
           "K2_trace": k2, "K2_ok": k2["phantom"] == 0, "K2_detail": trace_detail,
           "K3_coverage_sparse_8": k3,
           "K4_rebuild": k4,
           "buckets": {k: len(v) for k, v in buckets.items()},
           "free_split": {"derivable": len(derivable), "unknown": len(unknown),
                          "share_unknown": round(len(unknown) / len(free), 4) if free else None},
           "derivable_poolable_groups": poolable,
           "families_now": counts,
           "verdict": verdict}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("files %d | deltas %d" % (len(files), len(deltas)))
    for fam, v in k1.items():
        print("  K1 %-14s now %3d  docs735 %3d  %s" % (fam, v["now"], v["docs735"],
                                                       "ok" if v["ok"] else "DRIFT"))
    print("K2 trace %s ok=%s" % (k2, k2["phantom"] == 0))
    print("buckets %s" % out["buckets"])
    print("free: derivable %d / unknown %d (unknown share %s)"
          % (len(derivable), len(unknown), out["free_split"]["share_unknown"]))
    print("K3 sparse_8 entries %d/%d = %s | bands %d/%d = %s (predicted %s, in_range=%s)"
          % (len(s8_reg_entries), len(s8), k3["share_by_entries"],
             k3["bands_covered"], k3["bands_total"], k3["band_share"],
             k3["predicted_range"], k3["in_range"]))
    print("K4 rebuild worst diff %.2e ok=%s" % (k4["worst_abs_diff"], k4["ok"]))
    print("poolable unregistered groups:", len(poolable))
    print("verdict", verdict)
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
