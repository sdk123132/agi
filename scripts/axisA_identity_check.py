"""docs/757: does a new axis-A result carry the identity its deltas need?

docs/735 found the identity of each delta lived in filenames and memory; docs/754 measured the
cost: of 272 deltas that are not in the registry, zero carry an arm or a control, so they can
never be pooled and can never be recovered.  This checker makes the field a write-time
obligation — as a warning first, for two rounds, in the rhythm of docs/749.

A delta node is any object with `mean` and `ci95` (the same rule docs/735 used).  It may carry
`comparison{arm, control, anchor, question_id}` itself, or the whole file may carry one such
block.  Files older than the cutoff in configs/axisA_identity_cutoff.json are grandfathered:
counted, never flagged, never rewritten.

usage:
    python scripts/axisA_identity_check.py            # warn only, exit 0
    python scripts/axisA_identity_check.py --strict   # exit 1 when a new file is missing identity
output: results/axisA_identity_check_20261120.json
"""
from __future__ import annotations

import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, "results")
CFG = os.path.join(ROOT, "configs", "axisA_identity_cutoff.json")
OUT = os.path.join(R, "axisA_identity_check_20261120.json")
KEYS = ("arm", "control", "anchor", "question_id")
EXCLUDE = ("identity_check", "coverage_audit", "family_table")


def deltas(obj, acc: list | None = None) -> list:
    """Every object carrying both `mean` and `ci95`, at any depth."""
    acc = [] if acc is None else acc
    if isinstance(obj, dict):
        if isinstance(obj.get("mean"), (int, float)) and obj.get("ci95"):
            acc.append(obj)
        for v in obj.values():
            deltas(v, acc)
    elif isinstance(obj, list):
        for v in obj:
            deltas(v, acc)
    return acc


def has_identity(d) -> bool:
    return (isinstance(d, dict)
            and all(k in d and d[k] not in (None, "") for k in KEYS))


def question_ok(comp, vocab) -> bool:
    """docs/765: a complete comparison block is still useless if its key is not in the book."""
    if vocab is None:
        return True
    return isinstance(comp, dict) and comp.get("question_id") in vocab


def values_ok(comp, anchors) -> bool:
    """docs/769 + 785: anchor must be one the device runs, blocks and seeds sane counts."""
    if anchors is None:
        return True
    a = comp.get("anchor")
    ok_anchor = ((isinstance(a, int) and not isinstance(a, bool) and a in anchors)
                 or (isinstance(a, float) and float(a).is_integer() and int(a) in anchors))
    if not ok_anchor:
        return False
    b = comp.get("blocks")
    if b is not None and not (isinstance(b, int) and not isinstance(b, bool) and 1 <= b <= 96):
        return False
    s = comp.get("seeds")
    if s is not None and not (isinstance(s, int) and not isinstance(s, bool) and 1 <= s <= 64):
        return False
    return True


def seed_blocks(data):
    """docs/773: the block count the run actually used, if the file records it.

    Two shapes exist in this repository: a dict with a `blocks` field (recent runs) and a list
    of per-life rows with a `block` field (the 739 batch).  Anything else is unverifiable
    rather than wrong.
    """
    sr = data.get("seed_rows") if isinstance(data, dict) else None
    if isinstance(sr, dict):
        b = sr.get("blocks")
        if isinstance(b, int) and not isinstance(b, bool):
            return b
        return None
    if isinstance(sr, list) and sr and all(isinstance(r, dict) for r in sr):
        vals = {r.get("block") for r in sr if r.get("block") is not None}
        return len(vals) if vals else None
    return None


def seed_count(data):
    """docs/785: the seed count the run actually used.  The axis-A corpus is list-shaped."""
    sr = data.get("seed_rows") if isinstance(data, dict) else None
    if isinstance(sr, dict):
        s = sr.get("seeds")
        return s if isinstance(s, int) and not isinstance(s, bool) else None
    if isinstance(sr, list) and sr and all(isinstance(r, dict) for r in sr):
        vals = {r.get("seed") for r in sr if r.get("seed") is not None}
        return len(vals) if vals else None
    return None


def check_file(path: str, cutoff_epoch: float, vocab=None, anchors=None) -> dict:
    name = os.path.basename(path)
    try:
        data = json.load(open(path, encoding="utf-8"))
    except Exception as exc:                      # noqa: BLE001 - a scan must not die
        return {"file": name, "status": "parse_error", "error": str(exc),
                "deltas": 0, "with_identity": 0, "violations": 0,
                "unknown_question": 0, "bad_value": 0, "blocks_mismatch": 0,
                "blocks_unverifiable": 0, "seed_blocks": None,
                "seeds_mismatch": 0, "seeds_unverifiable": 0, "seed_count": None,
                "missing_seed_rows": 0, "has_seed_rows": False}
    nodes = deltas(data)
    has_sr = isinstance(data.get("seed_rows"), (dict, list)) if isinstance(data, dict) else False
    if not nodes:
        return {"file": name, "status": "no_deltas", "deltas": 0,
                "with_identity": 0, "violations": 0, "unknown_question": 0,
                "bad_value": 0, "blocks_mismatch": 0, "blocks_unverifiable": 0,
                "seed_blocks": seed_blocks(data), "missing_seed_rows": 0,
                "seeds_mismatch": 0, "seeds_unverifiable": 0,
                "seed_count": seed_count(data), "has_seed_rows": has_sr}
    top = data.get("comparison") if isinstance(data, dict) else None
    sb = seed_blocks(data)
    sc = seed_count(data)
    with_id = unknown_q = bad_val = blocks_mis = unverif = 0
    seeds_mis = seeds_unverif = 0
    for n in nodes:
        comp = n.get("comparison")
        if not has_identity(comp):
            comp = top if has_identity(top) else None
        if comp is None:
            continue
        if not question_ok(comp, vocab):
            unknown_q += 1
        elif not values_ok(comp, anchors):
            bad_val += 1
        elif comp.get("blocks") is not None and sb is not None and comp["blocks"] != sb:
            blocks_mis += 1
        elif comp.get("blocks") is not None and sb is None:
            unverif += 1
            with_id += 1          # docs/773: unverifiable is reported, not a violation
        elif comp.get("seeds") is not None and sc is not None and comp["seeds"] != sc:
            seeds_mis += 1
        elif comp.get("seeds") is not None and sc is None:
            seeds_unverif += 1
            with_id += 1
        else:
            with_id += 1
    grandfathered = os.path.getmtime(path) < cutoff_epoch
    missing = 0 if (grandfathered or has_sr) else 1
    # docs/781: a missing ledger now counts, not just reports
    violations = (0 if grandfathered else len(nodes) - with_id) + missing
    return {"file": name, "status": ("grandfathered" if grandfathered else
                                     "ok" if violations == 0 else "violation"),
            "deltas": len(nodes), "with_identity": with_id, "violations": violations,
            "unknown_question": unknown_q, "bad_value": bad_val,
            "blocks_mismatch": blocks_mis, "blocks_unverifiable": unverif,
            "seeds_mismatch": seeds_mis, "seeds_unverifiable": seeds_unverif,
            "seed_count": sc,
            "seed_blocks": sb, "has_seed_rows": has_sr,
            "missing_seed_rows": missing}


def exit_code(violations: int, strict: bool) -> int:
    return 1 if (strict and violations > 0) else 0


def main() -> int:
    strict = "--strict" in sys.argv
    no_write = "--no-write" in sys.argv
    root = R
    if "--root" in sys.argv:
        root = sys.argv[sys.argv.index("--root") + 1]
    out_path = OUT
    if "--out" in sys.argv:
        out_path = sys.argv[sys.argv.index("--out") + 1]
    if not no_write and os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    cfg = json.load(open(CFG, encoding="utf-8"))
    cutoff = float(cfg["cutoff_epoch"])
    vocab_path = os.path.join(ROOT, "configs", "axisA_question_vocabulary.json")
    try:
        vocab = set(json.load(open(vocab_path, encoding="utf-8"))["questions"])
    except Exception as exc:                      # noqa: BLE001 - the gate depends on it
        print("VOCABULARY MISSING OR UNREADABLE:", vocab_path, exc)
        return 2
    anchor_path = os.path.join(ROOT, "configs", "axisA_anchor_vocabulary.json")
    try:
        anchors = set(json.load(open(anchor_path, encoding="utf-8"))["anchors"])
    except Exception as exc:                      # noqa: BLE001
        print("ANCHOR VOCABULARY MISSING OR UNREADABLE:", anchor_path, exc)
        return 2
    files = [p for p in sorted(glob.glob(os.path.join(root, "axisA_*.json")))
             if not any(x in os.path.basename(p) for x in EXCLUDE)]
    rows = [check_file(p, cutoff, vocab, anchors) for p in files]
    by_status: dict[str, int] = {}
    for r in rows:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1
    violations = sum(r["violations"] for r in rows)
    unknown = sum(r["unknown_question"] for r in rows)
    bad_val = sum(r["bad_value"] for r in rows)
    blocks_mis = sum(r["blocks_mismatch"] for r in rows)
    unverif = sum(r["blocks_unverifiable"] for r in rows)
    with_sb = sum(1 for r in rows if r.get("seed_blocks") is not None)
    seeds_mis = sum(r.get("seeds_mismatch", 0) for r in rows)
    seeds_unv = sum(r.get("seeds_unverifiable", 0) for r in rows)
    with_sc = sum(1 for r in rows if r.get("seed_count") is not None)
    missing_sr = sum(r.get("missing_seed_rows", 0) for r in rows)
    with_sr = sum(1 for r in rows if r.get("has_seed_rows"))
    device_anchors = None
    try:
        sys.path.insert(0, ROOT)
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        sys.path.insert(0, os.path.join(ROOT, "src"))
        from scripts.causal_scm_v2_run import ANCHORS as DEVICE_ANCHORS  # noqa: E402
        device_anchors = {"device": list(DEVICE_ANCHORS),
                          "vocab": sorted(anchors),
                          "equal": set(DEVICE_ANCHORS) == anchors}
    except Exception as exc:                      # noqa: BLE001 - report, do not hide
        device_anchors = {"error": str(exc)}
    reg_path = os.path.join(R, "comparison_registry_20261120.json")
    match = None
    if os.path.exists(reg_path):
        reg_ids = {e["question_id"] for e in
                   json.load(open(reg_path, encoding="utf-8"))["entries_detail"]}
        match = {"registry_ids": sorted(reg_ids), "only_in_vocab": sorted(vocab - reg_ids),
                 "only_in_registry": sorted(reg_ids - vocab), "equal": reg_ids == vocab}
    out = {"registry": "docs/765", "cutoff_epoch": cutoff, "cutoff_iso": cfg["cutoff_iso"],
           "mode": "strict" if strict else "warn", "root": root,
           "vocabulary": sorted(vocab), "vocabulary_vs_registry": match,
           "anchors": sorted(anchors), "anchors_vs_device": device_anchors,
           "files_scanned": len(files),
           "by_status": by_status,
           "deltas_total": sum(r["deltas"] for r in rows),
           "deltas_with_identity": sum(r["with_identity"] for r in rows),
           "unknown_question": unknown,
           "bad_value": bad_val,
           "blocks_mismatch": blocks_mis,
           "blocks_unverifiable": unverif,
           "seeds_mismatch": seeds_mis,
           "seeds_unverifiable": seeds_unv,
           "files_with_seed_counts": with_sc,
           "files_with_seed_blocks": with_sb,
           "missing_seed_rows": missing_sr,
           "files_with_seed_rows": with_sr,
           "violations": violations, "rows": rows,
           "rule": "a delta node in a file written after the cutoff must carry "
                   "comparison{arm,control,anchor,question_id}, on the node or at file level"}
    if not no_write:
        json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("files %d | %s | deltas %d (with identity %d) | violations %d | "
          "unknown_question %d | bad_value %d | blocks_mismatch %d | unverifiable %d | "
          "seeds_mismatch %d | seeds_unverifiable %d | seed_rows %d/%d (missing %d) | "
          "seed counts %d"
          % (len(files), by_status, out["deltas_total"], out["deltas_with_identity"],
             violations, unknown, bad_val, blocks_mis, unverif, seeds_mis, seeds_unv,
             with_sr, len(rows), missing_sr, with_sc))
    for r in rows:
        if r["status"] == "violation":
            print("  VIOLATION %-52s %d/%d deltas without identity"
                  % (r["file"], r["violations"], r["deltas"]))
    code = exit_code(violations, strict)
    print("mode %s -> exit %d%s" % (out["mode"], code,
                                    "" if strict else " (warn only)"))
    print("json", out_path if not no_write else "(not written, --no-write)")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
