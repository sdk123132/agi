"""C5 self-executing cycle: double run, independent replication, adjudication."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import gate  # noqa: E402
import research_lock  # noqa: E402
from conditional_receiver.experiment_c5 import build_result  # noqa: E402
from conditional_receiver.experiment_c5_replication import replicate  # noqa: E402


def canonical(payload: dict) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def exclusive_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"refusing to overwrite {path}")
    path.write_bytes(data)


def run_tests() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)
    if result.returncode != 0:
        raise RuntimeError(f"pytest failed with exit {result.returncode}")


def write_result_doc(payload: dict, adj: dict) -> Path:
    path = ROOT / "docs" / "0020_结果_C5_多代持续增长_2026-12-01.md"
    if path.exists():
        raise FileExistsError(f"refusing to overwrite {path}")
    lines = [
        "# 0020 — C5 多代持续增长结果（2026-12-01）",
        "",
        "> 类型：执行结果。预注册：`docs/0019_预注册_C5_多代持续增长_2026-12-01.md`。",
        "> 执行节点：华为云 `root@1.92.100.86:/root/14_条件承接RSI`。",
        "",
        "## 1. 判词",
        "",
        f"- `verdict={adj['verdict']}`",
        f"- `prediction_match={adj['prediction_match']}`",
        f"- run1 SHA-256: `{adj['run1_sha256']}`",
        f"- run2 SHA-256: `{adj['run2_sha256']}`",
        f"- replication SHA-256: `{adj['replication_sha256']}`",
        "",
        "## 2. 代际读数（私有留出 MAE）",
        "",
        "| 世界 | G0 | G1 | G2 | G3 | G0−G1 | G3−G0 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, world in payload["worlds"].items():
        diffs = payload["gen_diffs"][name]
        lines.append(
            f"| {name} | {world['G0']['mae']} | {world['G1']['mae']} | "
            f"{world['G2']['mae']} | {world['G3']['mae']} | {diffs['G0_to_G1']} | "
            f"{world['G0']['mae'] - world['G3']['mae']} |"
        )
    lines += [
        "",
        "## 3. 冻结判据",
        "",
        "```json",
        json.dumps(payload["predictions"], ensure_ascii=False, indent=2, sort_keys=True),
        "```",
        "",
        "## 4. 边界",
        "",
        "- 仅三个新合成世界、四代、同预算；",
        "- `C5_SATURATED_AFTER_G1` 是边界确认，不是系统故障；",
        "- 不证明开放域或通用 RSI；",
        "- 若饱和，下一步另开 C5b 表示扩展预注册，不自动启动。",
        "",
    ]
    exclusive_write(path, ("\n".join(lines)).encode("utf-8"))
    return path


def update_state(payload: dict, adj: dict) -> None:
    state_path = ROOT / "auto-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["phase"] = "C5-done"
    state["current_unit"] = "C5 完成（饱和/复合判定已落盘）"
    state["next_unit"] = "C5b 表示扩展预注册（未启动）" if payload["verdict"] == "C5_SATURATED_AFTER_G1" else "C5 复审"
    state["last_outcome"] = "DONE"
    state["last_run"] = {
        "ts": __import__("datetime").datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C5-1 多代持续增长执行",
        "outcome": "DONE",
        "note": f"verdict={payload['verdict']}; prediction_match={payload['prediction_match']}; double-run+replication byte-identical",
        "next_unit": state["next_unit"],
        "phase": "C5-done",
    }
    state["docs_cursor"] = 20
    state["last_doc_claim"] = 20
    research_lock.save_json(state_path, state)


def append_iteration(row: dict) -> None:
    path = ROOT / "logs" / "automation" / "iterations.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def run_c5(token: str) -> int:
    run1 = ROOT / "results" / "C5_run1.json"
    run2 = ROOT / "results" / "C5_run2.json"
    rep = ROOT / "results" / "C5_replication.json"
    adjp = ROOT / "results" / "C5_adjudication.json"
    if any(p.exists() for p in (run1, run2, rep, adjp)):
        print("NOOP — C5 result already exists; refusing to overwrite")
        return 3

    run_tests()
    payload1 = build_result()
    payload2 = build_result()
    rep_payload = replicate()
    b1, b2, br = canonical(payload1), canonical(payload2), canonical(rep_payload)
    if not (b1 == b2 == br):
        print("NONDETERMINISTIC_OR_UNREPLICATED — bytes differ")
        return 4

    exclusive_write(run1, b1)
    exclusive_write(run2, b2)
    exclusive_write(rep, br)
    adj = {
        "gate": "C5",
        "run1": str(run1.relative_to(ROOT)),
        "run2": str(run2.relative_to(ROOT)),
        "replication": str(rep.relative_to(ROOT)),
        "run1_sha256": hashlib.sha256(b1).hexdigest(),
        "run2_sha256": hashlib.sha256(b2).hexdigest(),
        "replication_sha256": hashlib.sha256(br).hexdigest(),
        "double_run_byte_identical": True,
        "replication_byte_identical": True,
        "verdict": payload1["verdict"],
        "prediction_match": payload1["prediction_match"],
        "predictions": payload1["predictions"],
        "core_pass": payload1["core_pass"],
    }
    exclusive_write(adjp, canonical(adj))
    doc = write_result_doc(payload1, adj)

    if adj["core_pass"] and adj["prediction_match"]:
        gate.mark_pass(
            "C5",
            str(adjp.relative_to(ROOT)),
            "three unseen C5 worlds; G0-G3; saturation confirmed; same budget/info; double-run + independent replication",
            token,
        )
    update_state(payload1, adj)
    append_iteration({
        "ts": __import__("datetime").datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C5-1 多代持续增长执行",
        "outcome": "DONE" if adj["core_pass"] else "NEGATIVE",
        "verdict": adj["verdict"],
        "evidence": [str(run1.relative_to(ROOT)), str(run2.relative_to(ROOT)), str(rep.relative_to(ROOT)), str(adjp.relative_to(ROOT))],
        "doc": str(doc.relative_to(ROOT)),
        "next_unit": "C5b 表示扩展预注册（未启动）",
    })
    print(json.dumps(adj, ensure_ascii=False, sort_keys=True))
    return 0 if adj["core_pass"] else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--token")
    args = parser.parse_args(argv)
    if research_lock.STOP.exists():
        print("STOP_FIRE")
        return 3
    token = args.token
    owned = False
    if token:
        research_lock.require_owner(token)
    else:
        token = research_lock.acquire()
        if token is None:
            return 2
        owned = True
    try:
        state = json.loads((ROOT / "auto-state.json").read_text(encoding="utf-8"))
        if not str(state.get("current_unit", "")).startswith("C5"):
            print(f"NOOP — current_unit={state.get('current_unit')!r}")
            return 3
        return run_c5(token)
    finally:
        if owned:
            research_lock.release(token)


if __name__ == "__main__":
    raise SystemExit(main())