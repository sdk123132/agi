# -*- coding: utf-8 -*-
"""A2 战线 runner：批量跑 H8 judge（分批、可断点续跑、逐 case 计时）。

用法：
  .venv/Scripts/python.exe -I scripts/_a2_run_sweep.py            # 全量
  .venv/Scripts/python.exe -I scripts/_a2_run_sweep.py --slice a:b # 断点续跑
产物：inbox/night_20261117/_a2_judge_rows.json（追加式合并）
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "inbox"))
sys.path.insert(0, str(ROOT / "scripts"))

OUT = ROOT / "inbox" / "night_20261117" / "_a2_judge_rows.json"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slice", default=None, help="case 下标区间 a:b")
    args = ap.parse_args()

    det = load_module("glm_h8_criterion_detector", ROOT / "inbox" / "glm_h8_criterion_detector.py")
    cases_mod = load_module("_a2_cases_20261117", ROOT / "scripts" / "_a2_cases_20261117.py")
    cases = cases_mod.CASES

    lo, hi = 0, len(cases)
    if args.slice:
        a, b = args.slice.split(":")
        lo = int(a) if a else 0
        hi = int(b) if b else len(cases)

    rows = []
    if OUT.exists():
        rows = json.loads(OUT.read_text(encoding="utf-8"))
    done = {r["criterion_id"] for r in rows}

    sys.stdout.reconfigure(encoding="utf-8")
    print(f"total cases {len(cases)}, running slice [{lo}:{hi}]", flush=True)
    for i in range(lo, min(hi, len(cases))):
        c = cases[i]
        if c["criterion_id"] in done:
            print(f"[{i}] {c['criterion_id']} SKIP (already judged)", flush=True)
            continue
        t0 = time.time()
        try:
            res = det.judge(c)
            verdict = res["verdict"]
            extra = {k: v for k, v in res.items() if k not in ("verdict",)}
        except Exception as exc:
            verdict = f"schema_error:{type(exc).__name__}"
            extra = {"error": str(exc)[:300]}
        color = det.gate_color(verdict) if not verdict.startswith("schema_error") else "AMBER"
        row = {
            "criterion_id": c["criterion_id"], "doc": c["doc"], "instance": c["instance"],
            "expected": c.get("expected"), "verdict": verdict, "gate_color": color,
            "elapsed_s": round(time.time() - t0, 2),
            "expected_match": verdict == c.get("expected"),
        }
        if isinstance(extra, dict) and extra.get("witness") is not None:
            row["witness"] = extra["witness"]
        if isinstance(extra, dict) and extra.get("error"):
            row["error"] = extra["error"]
        rows.append(row)
        flag = "OK " if row["expected_match"] else "MISMATCH"
        print(f"[{i}] {flag} {c['criterion_id']} -> {verdict} ({color}) {row['elapsed_s']}s", flush=True)
        OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"done; rows written {len(rows)} -> {OUT.name}", flush=True)


if __name__ == "__main__":
    main()
