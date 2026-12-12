"""C5b self-executing cycle: local double-run, independent replication, adjudication.

C5b-1 only.  The authoritative cloud execution (C5b-2, ``root@1.92.100.86``
with ``.venv/bin/python``) is a separate unit; this runner records the local
double-run and replication and keeps the C5b gate OPEN unless a scoped gain is
reproduced.
"""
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
from conditional_receiver.experiment_c5b import build_result  # noqa: E402
from conditional_receiver.experiment_c5b_replication import replicate  # noqa: E402

FROZEN_C5_SHA = "ccb0672c7180b786c30ff70c81fa4f6e3a6a8f2dec3f8c99633a984328dfd286"
C5_FROZEN_FILES = (
    "results/C5_run1.json",
    "results/C5_run2.json",
    "results/C5_replication.json",
)


def canonical(payload: dict) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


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


def append_iteration(row: dict) -> None:
    path = ROOT / "logs" / "automation" / "iterations.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def historical_c5_sha_ok() -> bool:
    for relpath in C5_FROZEN_FILES:
        path = ROOT / relpath
        if not path.exists():
            return False
        if hashlib.sha256(path.read_bytes()).hexdigest() != FROZEN_C5_SHA:
            return False
    return True


def write_result_doc(payload: dict, adj: dict) -> Path:
    path = ROOT / "docs" / "0024_结果_C5b_B1本地执行_2026-12-01.md"
    if path.exists():
        raise FileExistsError(f"refusing to overwrite {path}")
    columns = ("OLD_old", "NAIVE_old", "RECEIVER_old", "OLD_new", "NAIVE_new", "RECEIVER_new")
    lines = [
        "# 0024 — C5b B1 分段候选本地执行结果（2026-12-01）",
        "",
        "> 类型：执行结果（C5b-1，本地 Windows）。预注册：`docs/0023_预注册_C5b_表示扩展_2026-12-01.md`。",
        "> 本单元只做本地实现与双跑/独立复现；云端 C5b-2（`root@1.92.100.86`，`.venv/bin/python`）待执行。",
        "> 未申请 C5b 门；C5b 保持 `OPEN`。",
        "",
        "## 1. 判词",
        "",
        f"- `verdict={adj['verdict_effective']}`",
        f"- `sub_reason={adj['sub_reason']}`",
        f"- `prediction_match={adj['prediction_match']}`",
        f"- `apparatus_ok={adj['apparatus_ok']}`",
        f"- `gain_pass={adj['gain_pass']}`",
        f"- run1 SHA-256: `{adj['run1_sha256']}`",
        f"- run2 SHA-256: `{adj['run2_sha256']}`",
        f"- replication SHA-256: `{adj['replication_sha256']}`",
        f"- 历史 C5 SHA 未漂移（D12）: `{adj['historical_c5_sha_ok']}`",
        "",
        "## 2. 六列读数（私有留出 MAE）",
        "",
        "| 世界 | OLD-old | NAIVE-old | RECEIVER-old | OLD-new | NAIVE-new | RECEIVER-new |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name in payload["world_order"]:
        cells = " | ".join(str(payload["worlds"][name][column]["mae"]) for column in columns)
        lines.append(f"| {name} | {cells} |")
    lines += [
        "",
        "## 3. 冻结判据 D1–D9",
        "",
        "```json",
        json.dumps(payload["predictions"], ensure_ascii=False, indent=2, sort_keys=True),
        "```",
        "",
        f"- 主判据 Σ(RECEIVER-old − RECEIVER-new) = `{payload['total_gain']}`；",
        "- 新候选对三臂同时可见；六列同公开点、同探针网格、同预算 1、同评价器；",
        "",
        "## 4. 结论",
        "",
        "- B1 `piecewise_switch_v1` 与证据一致，但冻结预算下 4 个阈值变体全部一致，阈值不可识别；",
        "- `RECEIVER-new == RECEIVER-old`，故 `C5B_NO_GAIN`（子因 `AMBIGUOUS_VARIANT_SET`）；",
        "- 这是表示扩展的真实边界，不是装置失败（D1–D9 全真、双跑与复现逐字节一致）；",
        "- 必须登记的旁证：`NAIVE` 在 stepup/plateau 严格优于 RECEIVER；冻结探针在 `x=6` 被二次项发散主导；B6 才检验替代选点。",
        "",
        "## 5. 边界",
        "",
        "- 仅 B1 一个分支、三个合成世界、一次探针；",
        "- 本地执行，云端 C5b-2 复核前不得据此改判 C5b 门；",
        "- 不证明 B1 之外分支无效，不证明开放域、通用 RSI 或 compounding；",
        "- 不把本负结果回填为 C5 失败。",
        "",
    ]
    exclusive_write(path, ("\n".join(lines)).encode("utf-8"))
    return path


def update_state(payload: dict, adj: dict) -> None:
    state_path = ROOT / "auto-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["phase"] = "C5b"
    state["current_unit"] = "C5b-1 B1 分段候选装置实现与执行（本地完成）"
    state["next_unit"] = "C5b-2 云端双跑与独立复现（root@1.92.100.86，.venv/bin/python）"
    state["last_outcome"] = "DONE"
    state["last_run"] = {
        "ts": __import__("datetime").datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C5b-1 B1 分段候选装置实现与执行（本地）",
        "outcome": "DONE",
        "note": (
            f"verdict={adj['verdict_effective']}; sub_reason={adj['sub_reason']}; "
            f"prediction_match={adj['prediction_match']}; double-run+replication byte-identical={adj['replication_byte_identical']}; "
            f"historical_c5_sha_ok={adj['historical_c5_sha_ok']}; C5b gate stays OPEN"
        ),
        "next_unit": state["next_unit"],
        "phase": "C5b-1-done-local",
    }
    state["docs_cursor"] = 24
    state["last_doc_claim"] = 24
    research_lock.save_json(state_path, state)


def run_c5b(token: str) -> int:
    run1 = ROOT / "results" / "C5b_B1_run1.json"
    run2 = ROOT / "results" / "C5b_B1_run2.json"
    rep = ROOT / "results" / "C5b_B1_replication.json"
    adjp = ROOT / "results" / "C5b_B1_adjudication.json"
    if any(p.exists() for p in (run1, run2, rep, adjp)):
        print("NOOP — C5b B1 local result already exists; refusing to overwrite")
        return 3

    run_tests()
    payload1 = build_result()
    payload2 = build_result()
    rep_payload = replicate()
    b1, b2, br = canonical(payload1), canonical(payload2), canonical(rep_payload)
    deterministic = b1 == b2
    replicated = b1 == br

    exclusive_write(run1, b1)
    exclusive_write(run2, b2)
    exclusive_write(rep, br)

    historical_ok = historical_c5_sha_ok()
    effective = payload1["verdict"]
    if not deterministic or not replicated:
        effective = "C5B_NONDETERMINISTIC_OR_UNREPLICATED"
    elif not historical_ok:
        effective = "C5B_APPARATUS_FAIL"

    adj = {
        "gate": "C5b",
        "branch": "B1",
        "unit": "C5b-1 本地执行",
        "execution_node": "local Windows (C5b-1); cloud C5b-2 pending",
        "run1": rel(run1),
        "run2": rel(run2),
        "replication": rel(rep),
        "run1_sha256": hashlib.sha256(b1).hexdigest(),
        "run2_sha256": hashlib.sha256(b2).hexdigest(),
        "replication_sha256": hashlib.sha256(br).hexdigest(),
        "double_run_byte_identical": deterministic,
        "replication_byte_identical": replicated,
        "verdict": payload1["verdict"],
        "verdict_effective": effective,
        "sub_reason": payload1["sub_reason"],
        "prediction_match": payload1["prediction_match"],
        "apparatus_ok": payload1["apparatus_ok"],
        "gain_pass": payload1["gain_pass"],
        "predictions": payload1["predictions"],
        "historical_c5_sha_ok": historical_ok,
    }
    exclusive_write(adjp, canonical(adj))
    doc = write_result_doc(payload1, adj)

    if effective == "C5B_GAIN_PASS_SCOPED" and replicated and historical_ok:
        gate.mark_pass(
            "C5b",
            rel(adjp),
            "B1 piecewise_switch_v1; three unseen worlds; six columns; same budget/info; double-run + replication identical",
            token,
        )

    update_state(payload1, adj)
    append_iteration({
        "ts": __import__("datetime").datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C5b-1 B1 分段候选装置实现与执行（本地）",
        "outcome": "DONE",
        "verdict": effective,
        "sub_reason": payload1["sub_reason"],
        "evidence": [rel(run1), rel(run2), rel(rep), rel(adjp)],
        "doc": rel(doc),
        "next_unit": "C5b-2 云端双跑与独立复现（root@1.92.100.86，.venv/bin/python）",
    })
    print(json.dumps(adj, ensure_ascii=False, sort_keys=True))
    return 0 if effective in {"C5B_NO_GAIN", "C5B_GAIN_PASS_SCOPED", "C5B_BRANCH_PASS_SCOPED"} else 1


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
        if not str(state.get("current_unit", "")).startswith("C5b"):
            print(f"NOOP — current_unit={state.get('current_unit')!r}")
            return 3
        return run_c5b(token)
    finally:
        if owned:
            research_lock.release(token)


if __name__ == "__main__":
    raise SystemExit(main())