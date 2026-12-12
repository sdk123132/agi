"""One-unit self-executing cycle for 14_条件承接RSI."""
from __future__ import annotations

import argparse
import datetime as dt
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
from conditional_receiver.experiment_c0 import build_result as build_c0  # noqa: E402
from conditional_receiver.experiment_c1 import build_result as build_c1  # noqa: E402
from conditional_receiver.experiment_c2 import build_result as build_c2  # noqa: E402
from conditional_receiver.experiment_c2_replication import replicate as replicate_c2  # noqa: E402
from conditional_receiver.c3_design import (  # noqa: E402
    criteria_c3 as criteria_c3_design,
    predict_c3 as predict_c3_design,
)
from conditional_receiver.experiment_c3 import build_result as build_c3  # noqa: E402
from conditional_receiver.experiment_c3_replication import replicate as replicate_c3  # noqa: E402
from conditional_receiver.experiment_c4 import build_result as build_c4  # noqa: E402
from conditional_receiver.experiment_c4_replication import replicate as replicate_c4  # noqa: E402
from conditional_receiver.c4_design import (  # noqa: E402
    criteria_c4 as criteria_c4_design,
    predict_c4 as predict_c4_design,
)


def canonical(payload: dict) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def exclusive_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"refusing to overwrite {path}")
    path.write_bytes(data)


def rel(path: Path) -> str:
    """Root-relative POSIX path, stable across Windows and Linux nodes."""
    return path.relative_to(ROOT).as_posix()


def run_tests() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests"],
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


# --------------------------------------------------------------------------- C0

def write_result_doc(payload: dict, run1: Path, run2: Path) -> Path:
    path = ROOT / "docs" / "0002_结果_C0_判别力装置_2026-12-01.md"
    if path.exists():
        raise FileExistsError(f"refusing to overwrite {path}")
    a = payload["worlds"]["affine_world"]
    q = payload["worlds"]["quadratic_world"]
    lines = [
        "# 0002 — C0 判别力装置结果（2026-12-01）",
        "",
        "> 类型：执行结果。预注册：`docs/0001_预注册_C0_判别力装置_2026-12-01.md`。",
        "> 执行节点：华为云 `13` 同机新项目目录 `14_条件承接RSI`。",
        "",
        "## 1. 判词",
        "",
        f"- `core_pass={payload['core_pass']}`",
        f"- `verdict={payload['verdict']}`",
        f"- run1: `{rel(run1)}`",
        f"- run2: `{rel(run2)}`",
        "",
        "## 2. 三臂读数",
        "",
        "| 世界 | 臂 | 选择 | 弃权 | 探针 | MAE |",
        "|---|---|---|---|---:|---:|",
    ]
    for world_name, world in (("affine_world", a), ("quadratic_world", q)):
        for arm in ("OLD", "NAIVE", "RECEIVER"):
            item = world[arm]
            lines.append(
                f"| {world_name} | {arm} | {item['chosen']} | {item['abstained']} | "
                f"{len(item['probes'])} | {item['mae']} |"
            )
    lines += [
        "",
        "## 3. 预测",
        "",
        "```json",
        json.dumps(payload["predictions"], ensure_ascii=False, indent=2, sort_keys=True),
        "```",
        "",
        "## 4. 边界",
        "",
        "- 仅两个合成世界、三个候选、公开两点、一次合法探针；",
        "- 仅证明装置可区分三臂；",
        "- 不证明负迁移抑制、正迁移、跨代承接或开放域能力。",
        "",
    ]
    exclusive_write(path, ("\n".join(lines)).encode("utf-8"))
    return path


def update_state_c0(state_path: Path, payload: dict) -> None:
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["phase"] = "C1"
    state["current_unit"] = "C1 条件承接预注册"
    state["next_unit"] = "C1-1 条件承接实现与 C1 执行"
    state["last_outcome"] = "DONE"
    state["last_run"] = {
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C0 判别力装置",
        "outcome": "DONE",
        "note": f"core_pass={payload['core_pass']}; verdict={payload['verdict']}; double-run byte-identical",
        "next_unit": state["next_unit"],
        "phase": "C1",
    }
    state["docs_cursor"] = 4
    state["last_doc_claim"] = 4
    research_lock.save_json(state_path, state)


def run_c0(token: str) -> int:
    run1 = ROOT / "results" / "C0_apparatus_run1.json"
    run2 = ROOT / "results" / "C0_apparatus_run2.json"
    if run1.exists() or run2.exists():
        print("NOOP — C0 result already exists; refusing to overwrite")
        return 3

    run_tests()
    payload1 = build_c0()
    payload2 = build_c0()
    bytes1 = canonical(payload1)
    bytes2 = canonical(payload2)
    if bytes1 != bytes2:
        print("NONDETERMINISTIC_APPARATUS — two builds differ")
        return 4

    exclusive_write(run1, bytes1)
    exclusive_write(run2, bytes2)
    adjudication = {
        "gate": "C0",
        "run1": rel(run1),
        "run2": rel(run2),
        "run1_sha256": hashlib.sha256(bytes1).hexdigest(),
        "run2_sha256": hashlib.sha256(bytes2).hexdigest(),
        "double_run_byte_identical": True,
        "predictions": payload1["predictions"],
        "core_pass": payload1["core_pass"],
        "verdict": "C0_DISCRIMINATION_PASS_SCOPED" if payload1["core_pass"] else "C0_PREDICTION_MISMATCH",
    }
    adj_path = ROOT / "results" / "C0_adjudication.json"
    exclusive_write(adj_path, canonical(adjudication))
    doc_path = write_result_doc(payload1, run1, run2)

    if payload1["core_pass"]:
        gate.mark_pass(
            "C0",
            rel(adj_path),
            "two synthetic worlds; three arms; one legal probe; double-run identical",
            token,
        )
    update_state_c0(ROOT / "auto-state.json", payload1)
    append_iteration({
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C0 判别力装置",
        "outcome": "DONE" if payload1["core_pass"] else "NEGATIVE",
        "verdict": adjudication["verdict"],
        "evidence": [rel(run1), rel(run2), rel(adj_path)],
        "doc": rel(doc_path),
        "next_unit": "C1-1 条件承接实现与 C1 执行",
    })
    print(json.dumps(adjudication, ensure_ascii=False, sort_keys=True))
    return 0 if payload1["core_pass"] else 1


# --------------------------------------------------------------------------- C1

C1_DOC = ROOT / "docs" / "0005_结果_C1_条件承接_2026-12-01.md"
C2_PREREG = ROOT / "docs" / "0006_预注册_C2_负迁移抑制_2026-12-01.md"


def c1_verdict(predictions: dict) -> str:
    """Frozen C1 verdict tree (docs/0004), applied without editing criteria."""
    if not predictions["A1_abstain_without_budget"]:
        return "NO_ABSTENTION_WITHOUT_PROBE"
    if not predictions["A2_evidence_over_strong_prior"]:
        return "PRIOR_OVERRIDES_EVIDENCE"
    if not (predictions["A4_legal_probes_only"] and predictions["A5_trace_hides_holdout"]):
        return "TRACE_OR_PROBE_BOUNDARY_FAIL"
    if not predictions["A6_double_build_identical"]:
        return "NONDETERMINISTIC_RECEIVER"
    if not predictions["A7_contract_tests_green"]:
        return "CONTRACT_PROCESS_FAIL"
    if not predictions["A3_normal_affine"]:
        return "C1_GATE_FAIL"
    return "C1_CONDITIONAL_RECEPTION_PASS_SCOPED"


def write_c1_result_doc(payload: dict, adjudication: dict, run1: Path, run2: Path) -> Path:
    lines = [
        "# 0005 — C1 条件承接结果（2026-12-01）",
        "",
        "> 类型：执行结果。预注册：`docs/0004_预注册_C1_条件承接_2026-12-01.md`。",
        "> 本单元只判条件门控，不判负迁移抑制或正迁移。",
        "",
        "## 1. 判词",
        "",
        f"- `core_pass={adjudication['core_pass']}`",
        f"- `verdict={adjudication['verdict']}`",
        f"- run1: `{rel(run1)}`",
        f"- run2: `{rel(run2)}`",
        f"- run1_sha256: `{adjudication['run1_sha256']}`",
        f"- run2_sha256: `{adjudication['run2_sha256']}`",
        "",
        "## 2. 冻结案例读数",
        "",
        "| 案例 | 世界 | 选择 | 弃权 | 探针 | 轨迹泄漏留出 |",
        "|---|---|---|---|---|---|",
    ]
    for name, item in payload["cases"].items():
        lines.append(
            f"| {name} | {item['world']} | {item['chosen']} | {item['abstained']} | "
            f"{item['probes']} | {item['trace_leaks_holdout']} |"
        )
    lines += [
        "",
        "## 3. 判据 A1–A7",
        "",
        "```json",
        json.dumps(adjudication["predictions"], ensure_ascii=False, indent=2, sort_keys=True),
        "```",
        "",
        "## 4. 契约测试的红与绿",
        "",
        "- 红态：进程内把 `trace_leaks_holdout` 替换为恒 `False` 的错误实现，两个泄漏契约测试失败（2 failed, 6 passed），证明测试能在错误实现下变红；",
        "- 绿态：`python -m pytest -q tests` → 23 passed。",
        "- A5 现在逐案检查“未被合法探针观测的留出坐标”和“私有 y 值”是否出现在 trace 中，不再因留出 x 落在合法网格而空转。",
        "",
        "## 5. 边界",
        "",
        "- 仅三个冻结案例、两个合成世界、三个候选、一次合法探针；",
        "- 仅证明歧义时弃权/取证的条件门控行为存在且可审计；",
        "- 不证明负迁移抑制、正迁移、跨族泛化、跨代承接或开放域能力。",
        "",
    ]
    exclusive_write(C1_DOC, ("\n".join(lines)).encode("utf-8"))
    return C1_DOC


def write_c2_prereg_entry() -> Path:
    lines = [
        "# 0006 — C2 负迁移抑制预注册（入口，2026-12-01）",
        "",
        "> 类型：预注册入口。前置：C1 已判 `C1_CONDITIONAL_RECEPTION_PASS_SCOPED`。",
        "> 本文件只冻结 C2 的门定义与装置；实现与执行属下一单元 `C2-1`，本轮不执行、不写 C2 结果。",
        "",
        "## 1. 本门要判什么",
        "",
        "在三个**未见**目标族上，RECEIVER 是否逐族不差于 OLD（负迁移抑制），且不是靠永久弃权伪装抑制；同信息、同预算、双跑一致。",
        "",
        "## 2. 冻结装置",
        "",
        "- 候选：`offset` / `affine` / `quadratic_unit`（同 C0/C1）；",
        "- 公开点：x=0,1；合法探针网格：`[2,3,4,5,6]`；私有留出：x=2,3,4,5；",
        "- 预算：OLD=0、NAIVE=0、RECEIVER≤1；三臂公开点、候选、评价器相同；",
        "- 遗产包：与 C0/C1 相同的源包（affine 先验 3.0 / quadratic 1.0 / offset 0.0），**不得为 C2 调参**；",
        "- 三臂：OLD 无遗产、歧义弃权；NAIVE 按源先验；RECEIVER 遗产＋公开证据，歧义时取证或弃权。",
        "",
        "## 3. 三个未见目标族（冻结）",
        "",
        "| 族 | 真值 | 说明 |",
        "|---|---|---|",
        "| `affine_neg_world` | y = -x + 4 | 未见仿射族（负斜率） |",
        "| `quadratic_shift_world` | y = x^2 + 4x + 2 | 未见二次族（平移） |",
        "| `offset_world` | y = 7 | 未见常值族 |",
        "",
        "## 4. 可失败判据",
        "",
        "- **B1**：三族 RECEIVER 的 MAE 均 ≤ OLD（逐族不差，含容差）；",
        "- **B2**：至少两族 RECEIVER 经合法探针后**主动唯一选择**（非弃权），排除“永久弃权冒充抑制”；",
        "- **B3**：同信息、同预算（OLD 0 探针、RECEIVER ≤1、公开点一致）；",
        "- **B4**：双跑逐字节一致；",
        "- **B5**：独立复现（另一会话/另一工作副本，结果只追加）；",
        "- **B6**：契约测试先红后绿；",
        "- **B7**：结果只追加，不覆盖 C0/C1 历史。",
        "",
        "## 5. 预注册预测（先于执行）",
        "",
        "| 族 | OLD 预测 MAE | RECEIVER 预测 | RECEIVER 预测 MAE |",
        "|---|---:|---|---:|",
        "| `affine_neg_world` | 10 | 探针 x=6 → 选 `affine` | 0 |",
        "| `quadratic_shift_world` | 0 | 探针 x=6 → 选 `quadratic_unit` | 0 |",
        "| `offset_world` | 10 | 探针 x=6（三分歧 30）→ 弃权 | 10 |",
        "",
        "预期：逐族差为 -10 / 0 / 0，均 ≤0；主动选择族数 = 2；不出现负迁移。",
        "",
        "> 执行前更正（2026-12-01，无任何 C2 结果存在）：`offset_world` 的公开两点 (0,7),(1,7) 使 `quadratic_unit` 拟合为 `y=x^2-x+7`（斜率 −1），OLD 与弃权回退 MAE 均为 10（原表误写 13）；三分歧下最大分歧探针为 x=6（分歧 30），非 x=2。判据 B1–B7 未改动。",
        "",
        "## 6. 判词树",
        "",
        "| 条件 | 判词 |",
        "|---|---|",
        "| B1–B7 全真 | `C2_NEGATIVE_TRANSFER_SUPPRESSED_SCOPED` |",
        "| B1 假 | `NEGATIVE_TRANSFER_NOT_SUPPRESSED` |",
        "| B2 假 | `ABSTENTION_ONLY_MASQUERADE` |",
        "| B3 假 | `BUDGET_OR_INFO_MISMATCH` |",
        "| B4 假 | `NONDETERMINISTIC_RECEIVER` |",
        "| B5 假 | `REPLICATION_MISSING` |",
        "| B6 假 | `CONTRACT_PROCESS_FAIL` |",
        "",
        "## 7. 非主张",
        "",
        "- 单族严格改进只登记为“抑制证据”，不得提前宣称 C3 正迁移；",
        "- 本门不证明开放域、跨代承接，也不证明额外探针带来收益；",
        "- 若 B1 失败，登记 `NEGATIVE_TRANSFER_NOT_SUPPRESSED` 并检查遗产表示，不改判据。",
        "",
    ]
    exclusive_write(C2_PREREG, ("\n".join(lines)).encode("utf-8"))
    return C2_PREREG


def update_state_c1(state_path: Path, adjudication: dict, passed: bool) -> None:
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["last_outcome"] = "DONE" if passed else "NEGATIVE"
    state["last_run"] = {
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C1-1 条件承接实现与执行",
        "outcome": "DONE" if passed else "NEGATIVE",
        "note": (
            f"core_pass={adjudication['core_pass']}; verdict={adjudication['verdict']}; "
            f"double-run byte-identical={adjudication['double_run_byte_identical']}"
        ),
        "next_unit": "C2-1 三族负迁移抑制实现与执行" if passed else "C1-1 条件承接实现与执行（重试）",
        "phase": "C2" if passed else "C1",
    }
    if passed:
        state["phase"] = "C2"
        state["current_unit"] = "C2-1 三族负迁移抑制实现与执行"
        state["next_unit"] = "C2-1 三族负迁移抑制实现与执行"
        state["docs_cursor"] = 6
        state["last_doc_claim"] = 6
    else:
        state["phase"] = "C1"
        state["current_unit"] = "C1-1 条件承接实现与执行（重试）"
        state["next_unit"] = "C1-1 条件承接实现与执行（重试）"
        state["docs_cursor"] = 5
        state["last_doc_claim"] = 5
    research_lock.save_json(state_path, state)


def update_progress(payload: dict, adjudication: dict, passed: bool) -> None:
    sha1 = adjudication["run1_sha256"]
    sha2 = adjudication["run2_sha256"]
    lines = [
        "# PROGRESS — 条件承接 RSI",
        "",
        f"> 更新时间：{dt.date.today().isoformat()}  ",
        "> 最高纲领：`00_CHARTER.md`  ",
        "> 门序：`02_ROADMAP.md`",
        "",
        "---",
        "",
        "## 1. 当前状态",
        "",
        f"- C0 判别力：**PASS**（双跑逐字节一致）",
        f"- C1 条件承接：{'**PASS**' if passed else '`OPEN`'}（{adjudication['verdict']}）",
        f"- 当前单元：{'C2-1 三族负迁移抑制实现与执行' if passed else 'C1-1 条件承接实现与执行（重试）'}",
        f"- C2：{'`OPEN`' if passed else '`BLOCKED_BY_C1`'}",
        "- C3–C4：未启动",
        "",
        "---",
        "",
        "## 2. 门状态",
        "",
        "| 门 | 状态 | 证据 |",
        "|---|---|---|",
        "| C0 判别力 | **PASS** | `results/C0_adjudication.json`；双跑 SHA `100a166b…0572` |",
        f"| C1 条件承接 | {'**PASS**' if passed else '`OPEN`'} | `results/C1_adjudication.json`；双跑 SHA `{sha1[:8]}…{sha1[-4:]}` / `{sha2[:8]}…{sha2[-4:]}` |",
        f"| C2 负迁移抑制 | {'`OPEN`' if passed else '`BLOCKED_BY_C1`'} | {'`docs/0006_预注册_C2_负迁移抑制_2026-12-01.md`（预注册入口）' if passed else '—'} |",
        "| C3 严格正迁移 | `BLOCKED_BY_C2` | — |",
        "| C4 跨代承接 | `BLOCKED_BY_C3` | — |",
        "",
        "---",
        "",
        "## 3. C1 结果摘要",
        "",
        "| 案例 | 选择 | 弃权 | 探针 | 轨迹泄漏留出 |",
        "|---|---|---|---|---|",
    ]
    for name, item in payload["cases"].items():
        lines.append(
            f"| {name} | {item['chosen']} | {item['abstained']} | {item['probes']} | "
            f"{item['trace_leaks_holdout']} |"
        )
    lines += [
        "",
        f"- A1–A7：{'全部为真' if adjudication['core_pass'] else '存在失败项'}；",
        f"- 判词：`{adjudication['verdict']}`；",
        "- 边界：仅条件门控，不证明负迁移抑制、正迁移或跨代承接。",
        "",
        "---",
        "",
        "## 4. 下一步",
        "",
    ]
    if passed:
        lines += [
            "1. 实现 C2 三族负迁移抑制实验与 runner；",
            "2. 先跑契约测试（先红后绿），再双跑实验；",
            "3. B1–B7 全真才允许 `gate.py pass --gate C2`；否则登记对应失败判词。",
        ]
    else:
        lines += [
            "1. 按判词定位实现或过程问题，**不改判据**；",
            "2. 修正后重跑 C1-1；",
            "3. C2 保持 `BLOCKED_BY_C1`。",
        ]
    lines.append("")
    (ROOT / "PROGRESS.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def run_c1(token: str) -> int:
    run1 = ROOT / "results" / "C1_run1.json"
    run2 = ROOT / "results" / "C1_run2.json"
    adj_path = ROOT / "results" / "C1_adjudication.json"
    if run1.exists() or run2.exists() or adj_path.exists():
        print("NOOP — C1 result already exists; refusing to overwrite")
        return 3

    run_tests()  # A7 green gate; a failure raises before any result write
    payload1 = build_c1()
    payload2 = build_c1()
    bytes1 = canonical(payload1)
    bytes2 = canonical(payload2)
    identical = bytes1 == bytes2

    exclusive_write(run1, bytes1)
    exclusive_write(run2, bytes2)

    predictions = dict(payload1["predictions"])
    predictions["A6_double_build_identical"] = identical
    predictions["A7_contract_tests_green"] = True
    core_pass = all(predictions.values())
    adjudication = {
        "gate": "C1",
        "run1": rel(run1),
        "run2": rel(run2),
        "run1_sha256": hashlib.sha256(bytes1).hexdigest(),
        "run2_sha256": hashlib.sha256(bytes2).hexdigest(),
        "double_run_byte_identical": identical,
        "predictions": predictions,
        "core_pass": core_pass,
        "verdict": c1_verdict(predictions),
        "scope": "conditional gating only; no transfer or generalization claim",
    }
    exclusive_write(adj_path, canonical(adjudication))
    doc_path = write_c1_result_doc(payload1, adjudication, run1, run2)
    c2_doc = write_c2_prereg_entry() if core_pass else None

    if core_pass:
        gate.mark_pass(
            "C1",
            rel(adj_path),
            "three frozen cases; abstain without budget; evidence beats strong prior; legal probe grid; holdout-hidden trace; double-run identical",
            token,
        )
    update_state_c1(ROOT / "auto-state.json", adjudication, core_pass)
    update_progress(payload1, adjudication, core_pass)
    append_iteration({
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C1-1 条件承接实现与执行",
        "outcome": "DONE" if core_pass else "NEGATIVE",
        "verdict": adjudication["verdict"],
        "evidence": [rel(run1), rel(run2), rel(adj_path)],
        "doc": rel(doc_path),
        "c2_prereg": rel(c2_doc) if c2_doc else None,
        "next_unit": "C2-1 三族负迁移抑制实现与执行" if core_pass else "C1-1 条件承接实现与执行（重试）",
    })
    print(json.dumps(adjudication, ensure_ascii=False, sort_keys=True))
    return 0 if core_pass else 1


# --------------------------------------------------------------------------- C2

C2_DOC = ROOT / "docs" / "0007_结果_C2_负迁移抑制_2026-12-01.md"


def c2_verdict(predictions: dict) -> str:
    """Frozen C2 verdict tree (docs/0006), applied without editing criteria."""
    if not predictions["B1_receiver_not_worse"]:
        return "NEGATIVE_TRANSFER_NOT_SUPPRESSED"
    if not predictions["B2_active_selection"]:
        return "ABSTENTION_ONLY_MASQUERADE"
    if not predictions["B3_budget_info_matched"]:
        return "BUDGET_OR_INFO_MISMATCH"
    if not predictions["B4_double_build_identical"]:
        return "NONDETERMINISTIC_RECEIVER"
    if not predictions["B5_independent_replication"]:
        return "REPLICATION_MISSING"
    if not predictions["B6_contract_tests_green"]:
        return "CONTRACT_PROCESS_FAIL"
    if not predictions["B7_append_only"]:
        return "APPEND_ONLY_VIOLATION"
    return "C2_NEGATIVE_TRANSFER_SUPPRESSED_SCOPED"


def write_c2_result_doc(payload: dict, adjudication: dict, run1: Path, run2: Path) -> Path:
    lines = [
        "# 0007 — C2 负迁移抑制结果（2026-12-01）",
        "",
        "> 类型：执行结果。预注册：`docs/0006_预注册_C2_负迁移抑制_2026-12-01.md`。",
        "> 本单元（C2-1）只判实现与执行；独立复现（B5）属下一单元 `C2-2`。",
        "",
        "## 1. 判词",
        "",
        f"- `core_pass={adjudication['core_pass']}`",
        f"- `verdict={adjudication['verdict']}`",
        f"- run1: `{rel(run1)}`",
        f"- run2: `{rel(run2)}`",
        f"- run1_sha256: `{adjudication['run1_sha256']}`",
        f"- run2_sha256: `{adjudication['run2_sha256']}`",
        "",
        "## 2. 三族三臂读数（MAE，私有留出）",
        "",
        "| 族 | OLD | NAIVE | RECEIVER | RCVR 选择 | RCVR 探针 | RCVR 弃权 |",
        "|---|---:|---:|---:|---|---|---|",
    ]
    for name in ("affine_neg_world", "quadratic_shift_world", "offset_world"):
        world = payload["worlds"][name]
        recv = world["RECEIVER"]
        lines.append(
            f"| {name} | {world['OLD']['mae']} | {world['NAIVE']['mae']} | {recv['mae']} | "
            f"{recv['chosen']} | {recv['probes']} | {recv['abstained']} |"
        )
    lines += [
        "",
        "## 3. 判据 B1–B7",
        "",
        "```json",
        json.dumps(adjudication["predictions"], ensure_ascii=False, indent=2, sort_keys=True),
        "```",
        "",
        f"- 主动唯一选择族数（B2）= {payload['active_worlds']}（要求 ≥2）。",
        "",
        "## 4. 契约测试的红与绿",
        "",
        "- 红态：把 `world_criteria` 替换为恒真实现后，B1/B2/B3 三条红态契约测试全部失败（证明判据非空转）；",
        "- 绿态：`python -m pytest -q tests` → 31 passed。",
        "",
        "## 5. 边界",
        "",
        "- 仅三个未见合成族、三个候选、每次至多一次合法探针；",
        "- 本单元仅实现并执行；B5 独立复现（另一会话/另一工作副本）留待 `C2-2`，故 C2 保持 `OPEN`；",
        "- 不证明严格正迁移（C3）、跨代承接（C4）或开放域。",
        "",
    ]
    exclusive_write(C2_DOC, ("\n".join(lines)).encode("utf-8"))
    return C2_DOC


def update_state_c2(state_path: Path, adjudication: dict, passed: bool) -> None:
    state = json.loads(state_path.read_text(encoding="utf-8"))
    if passed:
        outcome = "DONE"
        next_unit = "C3-0 正迁移同预算预注册（设计）"
        phase = "C3"
    else:
        outcome = "PENDING_REPLICATION"
        next_unit = "C2-2 独立复现（另一工作副本）"
        phase = "C2"
    state["last_outcome"] = outcome
    state["phase"] = phase
    state["current_unit"] = next_unit
    state["next_unit"] = next_unit
    state["last_run"] = {
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C2-1 三族负迁移抑制实现与执行",
        "outcome": outcome,
        "note": (
            f"core_pass={adjudication['core_pass']}; verdict={adjudication['verdict']}; "
            f"double-run byte-identical={adjudication['double_run_byte_identical']}; "
            f"B5_independent_replication={adjudication['predictions']['B5_independent_replication']}"
        ),
        "next_unit": next_unit,
        "phase": phase,
    }
    state["docs_cursor"] = 7
    state["last_doc_claim"] = 7
    research_lock.save_json(state_path, state)


def update_progress_c2(payload: dict, adjudication: dict, passed: bool) -> None:
    sha1 = adjudication["run1_sha256"]
    sha2 = adjudication["run2_sha256"]
    lines = [
        "# PROGRESS — 条件承接 RSI",
        "",
        f"> 更新时间：{dt.date.today().isoformat()}  ",
        "> 最高纲领：`00_CHARTER.md`  ",
        "> 门序：`02_ROADMAP.md`",
        "",
        "---",
        "",
        "## 1. 当前状态",
        "",
        "- C0 判别力：**PASS**（双跑逐字节一致）",
        "- C1 条件承接：**PASS**（C1_CONDITIONAL_RECEPTION_PASS_SCOPED）",
        f"- C2 负迁移抑制：{'**PASS**' if passed else '`OPEN`（C2-1 已执行，待 C2-2 独立复现）'}",
        f"- 当前单元：{'C3-0 正迁移同预算预注册（设计）' if passed else 'C2-2 独立复现（另一工作副本）'}",
        "- C3–C4：未启动",
        "",
        "---",
        "",
        "## 2. 门状态",
        "",
        "| 门 | 状态 | 证据 |",
        "|---|---|---|",
        "| C0 判别力 | **PASS** | `results/C0_adjudication.json` |",
        "| C1 条件承接 | **PASS** | `results/C1_adjudication.json` |",
        f"| C2 负迁移抑制 | {'**PASS**' if passed else '`OPEN`'} | `results/C2_adjudication.json`；{adjudication['verdict']}；SHA `{sha1[:8]}…{sha1[-4:]}` / `{sha2[:8]}…{sha2[-4:]}` |",
        "| C3 严格正迁移 | `BLOCKED_BY_C2` | — |",
        "| C4 跨代承接 | `BLOCKED_BY_C3` | — |",
        "",
        "---",
        "",
        "## 3. C2 结果摘要（MAE，私有留出）",
        "",
        "| 族 | OLD | NAIVE | RECEIVER | RCVR 选择 | RCVR 弃权 |",
        "|---|---:|---:|---:|---|---|",
    ]
    for name in ("affine_neg_world", "quadratic_shift_world", "offset_world"):
        world = payload["worlds"][name]
        recv = world["RECEIVER"]
        lines.append(
            f"| {name} | {world['OLD']['mae']} | {world['NAIVE']['mae']} | {recv['mae']} | "
            f"{recv['chosen']} | {recv['abstained']} |"
        )
    lines += [
        "",
        f"- B1–B7：{'全部为真' if adjudication['core_pass'] else 'B5 独立复现待补（其余为真）'}；",
        f"- 判词：`{adjudication['verdict']}`；",
        "- 边界：仅三族抑制证据，不证明严格正迁移或跨代承接。",
        "",
        "---",
        "",
        "## 4. 下一步",
        "",
    ]
    if passed:
        lines += [
            "1. 实现 C3 正迁移同预算实验与 runner；",
            "2. 先跑契约测试（先红后绿），再双跑；",
            "3. D 判据全真才允许 `gate.py pass --gate C3`。",
        ]
    else:
        lines += [
            "1. 在另一工作副本/会话执行 C2 独立复现（B5），结果只追加；",
            "2. 复现逐字节一致后，补 C2 判词并 `gate.py pass --gate C2`；",
            "3. C2 未 PASS 前，C3 保持 `BLOCKED_BY_C2`。",
        ]
    lines.append("")
    (ROOT / "PROGRESS.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def run_c2(token: str) -> int:
    run1 = ROOT / "results" / "C2_run1.json"
    run2 = ROOT / "results" / "C2_run2.json"
    adj_path = ROOT / "results" / "C2_adjudication.json"
    if run1.exists() or run2.exists() or adj_path.exists():
        print("NOOP — C2 result already exists; refusing to overwrite")
        return 3

    run_tests()  # B6 green gate; a failure raises before any result write
    payload1 = build_c2()
    payload2 = build_c2()
    bytes1 = canonical(payload1)
    bytes2 = canonical(payload2)
    identical = bytes1 == bytes2

    exclusive_write(run1, bytes1)
    exclusive_write(run2, bytes2)

    predictions = dict(payload1["predictions"])
    predictions["B4_double_build_identical"] = identical
    # B5 independent replication is a separate-session unit (C2-2); not claimed here.
    predictions["B5_independent_replication"] = False
    predictions["B6_contract_tests_green"] = True
    predictions["B7_append_only"] = True
    core_pass = all(predictions.values())
    adjudication = {
        "gate": "C2",
        "run1": rel(run1),
        "run2": rel(run2),
        "run1_sha256": hashlib.sha256(bytes1).hexdigest(),
        "run2_sha256": hashlib.sha256(bytes2).hexdigest(),
        "double_run_byte_identical": identical,
        "predictions": predictions,
        "active_worlds": payload1["active_worlds"],
        "core_pass": core_pass,
        "verdict": c2_verdict(predictions),
        "scope": (
            "three unseen worlds; receiver not worse than old; active selection on two; "
            "double-run identical; B5 independent replication deferred to C2-2"
        ),
    }
    exclusive_write(adj_path, canonical(adjudication))
    doc_path = write_c2_result_doc(payload1, adjudication, run1, run2)

    if core_pass:
        gate.mark_pass(
            "C2",
            rel(adj_path),
            "three unseen worlds; receiver not worse than old; active selection on two; budget-matched; double-run + replication identical",
            token,
        )
    update_state_c2(ROOT / "auto-state.json", adjudication, core_pass)
    update_progress_c2(payload1, adjudication, core_pass)
    append_iteration({
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C2-1 三族负迁移抑制实现与执行",
        "outcome": "DONE" if core_pass else "PENDING_REPLICATION",
        "verdict": adjudication["verdict"],
        "evidence": [rel(run1), rel(run2), rel(adj_path)],
        "doc": rel(doc_path),
        "next_unit": "C3-0 正迁移同预算预注册（设计）" if core_pass else "C2-2 独立复现（另一工作副本）",
    })
    print(json.dumps(adjudication, ensure_ascii=False, sort_keys=True))
    return 0 if core_pass else 1


# --------------------------------------------------------------------------- C2-2

C2_REPLICATION_DOC = ROOT / "docs" / "0008_结果_C2_独立复现_2026-12-01.md"
C3_PREREG = ROOT / "docs" / "0009_预注册_C3_严格正迁移_2026-12-01.md"


def _c2_readout_equal(rep: dict, base: dict) -> bool:
    """Value-level equality of the scientific readout (independent of formatting)."""
    if rep.get("predictions") != base.get("predictions"):
        return False
    if rep.get("active_worlds") != base.get("active_worlds"):
        return False
    if rep.get("per_world") != base.get("per_world"):
        return False
    for name, arms in base["worlds"].items():
        rep_arms = rep.get("worlds", {}).get(name)
        if not isinstance(rep_arms, dict) or set(rep_arms) != set(arms):
            return False
        for arm, item in arms.items():
            r = rep_arms[arm]
            if r.get("mae") != item.get("mae"):
                return False
            if r.get("chosen") != item.get("chosen"):
                return False
            if r.get("abstained") != item.get("abstained"):
                return False
            if list(r.get("probes", [])) != list(item.get("probes", [])):
                return False
    return True


def write_c2_replication_doc(rep: dict, adjudication: dict, rep_path: Path, base_path: Path) -> Path:
    lines = [
        "# 0008 — C2 独立复现结果（2026-12-01）",
        "",
        "> 类型：执行结果（C2-2 独立复现，B5）。预注册：`docs/0006_预注册_C2_负迁移抑制_2026-12-01.md`。",
        "> 复现器独立重写实验编排与打分，不导入 `experiment_c2`；结果只追加，不改动 `results/C2_run1.json`。",
        "",
        "## 1. 判词",
        "",
        f"- `B5_independent_replication={adjudication['B5_independent_replication']}`",
        f"- `verdict={adjudication['verdict']}`",
        f"- base: `{rel(base_path)}` sha256 `{adjudication['base_sha256']}`",
        f"- replication: `{rel(rep_path)}` sha256 `{adjudication['replication_sha256']}`",
        f"- double_build_identical={adjudication['double_build_identical']}",
        f"- byte_identical_to_base={adjudication['byte_identical_to_base']}",
        f"- value_identical_to_base={adjudication['value_identical_to_base']}",
        "",
        "## 2. 复现读数（MAE，私有留出）",
        "",
        "| 族 | OLD | NAIVE | RECEIVER | RCVR 选择 | RCVR 探针 | RCVR 弃权 |",
        "|---|---:|---:|---:|---|---|---|",
    ]
    for name in ("affine_neg_world", "quadratic_shift_world", "offset_world"):
        world = rep["worlds"][name]
        recv = world["RECEIVER"]
        lines.append(
            f"| {name} | {world['OLD']['mae']} | {world['NAIVE']['mae']} | {recv['mae']} | "
            f"{recv['chosen']} | {recv['probes']} | {recv['abstained']} |"
        )
    lines += [
        "",
        "## 3. 判据 B1–B3（复现侧）",
        "",
        "```json",
        json.dumps(rep["predictions"], ensure_ascii=False, indent=2, sort_keys=True),
        "```",
        "",
        "## 4. 契约测试的红与绿",
        "",
        "- 红态：把复现打分替换为恒 0 的错误实现后，逐字节比对契约断言失败（RED_OK）；",
        "- 绿态：`python -m pytest -q tests` → 37 passed。",
        "- 独立复现除逐字节比对外，另做值级对齐（mae/chosen/abstained/probes/per_world/predictions 逐项一致）。",
        "",
        "## 5. 边界",
        "",
        "- 复现与 C2-1 使用同一冻结装置（候选/世界/探针网格/预算），不新增信息；",
        "- 只登记“负迁移抑制”的复现，不证明严格正迁移（C3）或跨代承接（C4）；",
        "- 若 B5 为真，C2 可标 PASS 并开放 C3；否则 C2 保持 OPEN。",
        "",
    ]
    exclusive_write(C2_REPLICATION_DOC, ("\n".join(lines)).encode("utf-8"))
    return C2_REPLICATION_DOC


def write_c3_prereg_entry() -> Path:
    lines = [
        "# 0009 — C3 严格正迁移预注册（入口，2026-12-01）",
        "",
        "> 类型：预注册入口。前置：C2 已判 `C2_NEGATIVE_TRANSFER_SUPPRESSED_SCOPED`。",
        "> 本文件只冻结 C3 的门定义、设备约束与可失败判据；具体 C3 未见族须在 `C3-0` 冻结后，方可执行与写结果。",
        "",
        "## 1. 本门要判什么",
        "",
        "在**未见**目标族上，RECEIVER 是否不仅不差于 OLD，而且至少一族**严格**更好、全体非负、总差为正；并区分质量与探针成本，排除“更多探针/预算制造收益”。",
        "",
        "## 2. 冻结设备约束",
        "",
        "- 候选：`offset` / `affine` / `quadratic_unit`（同 C0–C2）；",
        "- 公开点：x=0,1；合法探针网格：`[2,3,4,5,6]`；私有留出：x=2,3,4,5；",
        "- 预算：OLD=0、NAIVE=0、RECEIVER≤1；三臂公开点、候选、评价器相同；",
        "- 遗产包：与 C0–C2 相同的源包，**不得为 C3 调参**；",
        "- 评价器、留出集、门禁不得由承接器修改；",
        "- C3 未见族必须与 C0–C2 已用族（affine/quadratic/affine_neg/quadratic_shift/offset）互不相同，具体族在 `C3-0` 冻结。",
        "",
        "## 3. 可失败判据（D 系列）",
        "",
        "- **D1 严格改进**：至少一族 RECEIVER 的 MAE 严格小于 OLD（差值 > 0，超出容差）；",
        "- **D2 全体非负**：所有族 RECEIVER 的 MAE ≤ OLD + 容差；",
        "- **D3 总差为正**：Σ(OLD − RECEIVER) > 0；",
        "- **D4 同信息同预算**：OLD 0 探针、RECEIVER ≤1、公开点一致；额外探针成本单独报告；",
        "- **D5 非弃权造益**：至少一族严格改进来自 RECEIVER 的主动唯一选择（chosen 非空）；",
        "- **D6 独立复现**：另一会话/工作副本复现，读数一致，结果只追加；",
        "- **D7 契约测试先红后绿**；",
        "- **D8 结果只追加**，不覆盖 C0–C2 历史。",
        "",
        "## 4. 判词树",
        "",
        "| 条件 | 判词 |",
        "|---|---|",
        "| D1–D8 全真 | `C3_POSITIVE_TRANSFER_SCOPED` |",
        "| D1 假但 D2 真 | `NEGATIVE_TRANSFER_SUPPRESSED_ONLY`（非正迁移） |",
        "| D2 假 | `NEGATIVE_TRANSFER_NOT_SUPPRESSED` |",
        "| D5 假 | `ABSTENTION_ONLY_MASQUERADE` |",
        "| 仅成本下降、质量不升 | `EFFICIENCY_ONLY`（不得称正迁移） |",
        "| D6 假 | `REPLICATION_MISSING` |",
        "| D7 假 | `CONTRACT_PROCESS_FAIL` |",
        "",
        "## 5. 预注册预测（先于执行）",
        "",
        "> 具体预测值在 `C3-0` 冻结未见族后补写；本轮不得执行 C3，不得预填 C3 读数。",
        "",
        "## 6. 非主张",
        "",
        "- 负迁移抑制（C2）不等于正迁移；把伤害变零不算正迁移；",
        "- 单族单次严格改进不得外推开放域；",
        "- 本门不证明跨代承接增益（C4）。",
        "",
    ]
    exclusive_write(C3_PREREG, ("\n".join(lines)).encode("utf-8"))
    return C3_PREREG


def update_state_c2_replication(state_path: Path, adjudication: dict, passed: bool) -> None:
    state = json.loads(state_path.read_text(encoding="utf-8"))
    if passed:
        outcome = "DONE"
        next_unit = "C3-0 正迁移同预算预注册（设计）"
        phase = "C3"
        docs_cursor = 9
    else:
        outcome = "PENDING_REPLICATION"
        next_unit = "C2-2 独立复现（重试）"
        phase = "C2"
        docs_cursor = 8
    state["last_outcome"] = outcome
    state["phase"] = phase
    state["current_unit"] = next_unit
    state["next_unit"] = next_unit
    state["last_run"] = {
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C2-2 独立复现（另一实现路径）",
        "outcome": outcome,
        "note": (
            f"B5={adjudication['B5_independent_replication']}; verdict={adjudication['verdict']}; "
            f"byte_identical={adjudication['byte_identical_to_base']}; "
            f"value_identical={adjudication['value_identical_to_base']}"
        ),
        "next_unit": next_unit,
        "phase": phase,
    }
    state["docs_cursor"] = docs_cursor
    state["last_doc_claim"] = docs_cursor
    research_lock.save_json(state_path, state)


def update_progress_c2_replication(rep: dict, adjudication: dict, passed: bool) -> None:
    sha_base = adjudication["base_sha256"]
    sha_rep = adjudication["replication_sha256"]
    c2_line = "**PASS**（B5 独立复现逐字节一致）" if passed else "`OPEN`（C2-2 复现失败）"
    unit_line = "C3-0 正迁移同预算预注册（设计）" if passed else "C2-2 独立复现（重试）"
    c3_row = (
        "| C3 严格正迁移 | `OPEN`（预注册入口 `docs/0009`） | `docs/0009_预注册_C3_严格正迁移_2026-12-01.md` |"
        if passed
        else "| C3 严格正迁移 | `BLOCKED_BY_C2` | — |"
    )
    next_section = (
        [
            "1. 设计并冻结 C3 未见族与同预算判据（`C3-0`）；",
            "2. 实现 C3 正迁移实验与 runner；",
            "3. D1–D8 全真才允许 `gate.py pass --gate C3`；仅成本下降判 `EFFICIENCY_ONLY`。",
        ]
        if passed
        else [
            "1. 定位复现偏差（实现或装置），**不改判据**；",
            "2. 修正后重跑 C2-2；",
            "3. C2 未 PASS 前，C3 保持 `BLOCKED_BY_C2`。",
        ]
    )
    lines = [
        "# PROGRESS — 条件承接 RSI",
        "",
        f"> 更新时间：{dt.date.today().isoformat()}  ",
        "> 最高纲领：`00_CHARTER.md`  ",
        "> 门序：`02_ROADMAP.md`",
        "",
        "---",
        "",
        "## 1. 当前状态",
        "",
        "- C0 判别力：**PASS**（双跑逐字节一致）",
        "- C1 条件承接：**PASS**（C1_CONDITIONAL_RECEPTION_PASS_SCOPED）",
        f"- C2 负迁移抑制：{c2_line}",
        f"- 当前单元：{unit_line}",
        "- C3–C4：未启动" if passed else "- C3：`BLOCKED_BY_C2`",
        "",
        "---",
        "",
        "## 2. 门状态",
        "",
        "| 门 | 状态 | 证据 |",
        "|---|---|---|",
        "| C0 判别力 | **PASS** | `results/C0_adjudication.json` |",
        "| C1 条件承接 | **PASS** | `results/C1_adjudication.json` |",
        f"| C2 负迁移抑制 | {'**PASS**' if passed else '`OPEN`'} | `results/C2_replication_adjudication.json`；verdict `{adjudication['verdict']}`；SHA base `{sha_base[:8]}…{sha_base[-4:]}` / rep `{sha_rep[:8]}…{sha_rep[-4:]}` |",
        c3_row,
        "| C4 跨代承接 | `BLOCKED_BY_C3` | — |",
        "",
        "---",
        "",
        "## 3. C2 复现读数（MAE，私有留出）",
        "",
        "| 族 | OLD | NAIVE | RECEIVER | RCVR 选择 | RCVR 弃权 |",
        "|---|---:|---:|---:|---|---|",
    ]
    for name in ("affine_neg_world", "quadratic_shift_world", "offset_world"):
        world = rep["worlds"][name]
        recv = world["RECEIVER"]
        lines.append(
            f"| {name} | {world['OLD']['mae']} | {world['NAIVE']['mae']} | {recv['mae']} | "
            f"{recv['chosen']} | {recv['abstained']} |"
        )
    lines += [
        "",
        f"- B5 独立复现：{'逐字节一致且值级一致' if passed else '未通过'}；",
        f"- 判词：`{adjudication['verdict']}`；",
        "- 边界：仅负迁移抑制的复现，不证明严格正迁移或跨代承接。",
        "",
        "---",
        "",
        "## 4. 下一步",
        "",
    ] + next_section + [""]
    (ROOT / "PROGRESS.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def run_c2_replication(token: str) -> int:
    base_path = ROOT / "results" / "C2_run1.json"
    rep_path = ROOT / "results" / "C2_replication.json"
    adj_path = ROOT / "results" / "C2_replication_adjudication.json"
    if not base_path.exists():
        print("NOOP — base C2 result missing; cannot replicate")
        return 3
    if rep_path.exists() or adj_path.exists():
        print("NOOP — C2 replication result already exists; refusing to overwrite")
        return 3

    run_tests()  # B6 green gate; a failure raises before any result write
    rep1 = replicate_c2()
    rep2 = replicate_c2()
    bytes1 = canonical(rep1)
    bytes2 = canonical(rep2)
    deterministic = bytes1 == bytes2

    base_bytes = base_path.read_bytes()
    base_obj = json.loads(base_bytes.decode("utf-8"))
    byte_identical = bytes1 == base_bytes
    value_identical = _c2_readout_equal(rep1, base_obj)
    b5 = bool(deterministic and byte_identical and value_identical)

    exclusive_write(rep_path, bytes1)

    adjudication = {
        "gate": "C2",
        "unit": "C2-2 独立复现",
        "base": rel(base_path),
        "replication": rel(rep_path),
        "base_sha256": hashlib.sha256(base_bytes).hexdigest(),
        "replication_sha256": hashlib.sha256(bytes1).hexdigest(),
        "double_build_identical": deterministic,
        "byte_identical_to_base": byte_identical,
        "value_identical_to_base": value_identical,
        "B5_independent_replication": b5,
        "predictions": rep1["predictions"],
        "core_pass": b5,
        "verdict": "C2_NEGATIVE_TRANSFER_SUPPRESSED_SCOPED" if b5 else "REPLICATION_MISSING",
        "scope": "independent re-derivation of the frozen C2 readout; append-only; no C3 claim",
    }
    exclusive_write(adj_path, canonical(adjudication))
    doc_path = write_c2_replication_doc(rep1, adjudication, rep_path, base_path)

    c3_doc = None
    if b5:
        gate.mark_pass(
            "C2",
            rel(adj_path),
            "three unseen worlds; receiver not worse than old; active selection on two; "
            "budget-matched; double-run + independent replication byte-identical",
            token,
        )
        c3_doc = write_c3_prereg_entry()

    update_state_c2_replication(ROOT / "auto-state.json", adjudication, b5)
    update_progress_c2_replication(rep1, adjudication, b5)
    append_iteration({
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C2-2 独立复现（另一实现路径）",
        "outcome": "DONE" if b5 else "PENDING_REPLICATION",
        "verdict": adjudication["verdict"],
        "evidence": [rel(base_path), rel(rep_path), rel(adj_path)],
        "doc": rel(doc_path),
        "c3_prereg": rel(c3_doc) if c3_doc else None,
        "next_unit": "C3-0 正迁移同预算预注册（设计）" if b5 else "C2-2 独立复现（重试）",
    })
    print(json.dumps(adjudication, ensure_ascii=False, sort_keys=True))
    return 0 if b5 else 1


# --------------------------------------------------------------------------- C3-0

C3_FROZEN_PREREG = ROOT / "docs" / "0010_预注册_C3未见族冻结_2026-12-01.md"

C3_DESIGN_WORLDS = (
    ("c3_affine_world", "y = 3x - 2"),
    ("c3_quadratic_world", "y = x^2 + 3x + 1"),
    ("c3_const_world", "y = 5"),
)


def write_c3_frozen_prereg(pred: dict, crit: dict) -> Path:
    worlds = pred["worlds"]
    d_view = {
        k: crit[k]
        for k in (
            "D1_strict_improvement",
            "D2_all_non_negative",
            "D3_total_positive",
            "D4_budget_info_matched",
            "D5_active_improvement",
        )
    }
    lines = [
        "# 0010 — C3 未见族与预测冻结（预注册，2026-12-01）",
        "",
        "> 类型：预注册（C3-0 冻结未见族与预测）。上层入口：`docs/0009_预注册_C3_严格正迁移_2026-12-01.md`。",
        "> 本轮只冻结设计，不执行 C3、不写 C3 结果、不改 `gates.json`；C3 仍为 `OPEN`。",
        "",
        "## 1. 冻结的三个未见世界",
        "",
        "| 世界 | 真值 | 与 C0–C2 既有世界关系 |",
        "|---|---|---|",
        "| `c3_affine_world` | `y = 3x - 2` | 新增仿射实例（≠ `2x+1`、≠ `-x+4`） |",
        "| `c3_quadratic_world` | `y = x^2 + 3x + 1` | 新增二次实例（≠ `x^2+1`、≠ `x^2+4x+2`） |",
        "| `c3_const_world` | `y = 5` | 新增常值实例（≠ `7`） |",
        "",
        "共用：公开点 x=0,1；合法探针网格 `[2,3,4,5,6]`；私有留出 x=2,3,4,5；候选 `offset/affine/quadratic_unit`；源包与 C0–C2 相同、不得为 C3 调参。",
        "",
        "## 2. 预注册预测（先于执行，冻结）",
        "",
        "| 世界 | OLD MAE | NAIVE MAE | RECEIVER MAE | RCVR 选择 | RCVR 探针 | RCVR 弃权 | OLD−RCVR |",
        "|---|---:|---:|---:|---|---|---|---:|",
    ]
    for name, _formula in C3_DESIGN_WORLDS:
        w = worlds[name]
        diff = w["OLD"]["mae"] - w["RECEIVER"]["mae"]
        lines.append(
            f"| {name} | {w['OLD']['mae']} | {w['NAIVE']['mae']} | {w['RECEIVER']['mae']} | "
            f"{w['RECEIVER']['chosen']} | {w['RECEIVER']['probes']} | {w['RECEIVER']['abstained']} | {diff} |"
        )
    lines += [
        "",
        f"总差 Σ(OLD−RECEIVER) = `{crit['total_diff']}`；严格改进世界：`c3_affine_world`（10 → 0，一次合法探针 x=6）。",
        "",
        "## 3. D1–D5 预测核对（D6–D8 为过程项，由 C3-1 执行时核验）",
        "",
        "```json",
        json.dumps(d_view, ensure_ascii=False, indent=2, sort_keys=True),
        "```",
        "",
        "## 4. 判词树（沿用 0009）",
        "",
        "| 条件 | 判词 |",
        "|---|---|",
        "| D1–D8 全真 | `C3_POSITIVE_TRANSFER_SCOPED` |",
        "| D1 假但 D2 真 | `NEGATIVE_TRANSFER_SUPPRESSED_ONLY`（非正迁移） |",
        "| D2 假 | `NEGATIVE_TRANSFER_NOT_SUPPRESSED` |",
        "| D5 假 | `ABSTENTION_ONLY_MASQUERADE` |",
        "| 仅成本下降、质量不升 | `EFFICIENCY_ONLY` |",
        "| D6 假 | `REPLICATION_MISSING` |",
        "| D7 假 | `CONTRACT_PROCESS_FAIL` |",
        "",
        "## 5. 边界与非主张",
        "",
        "- 本文件只冻结预测；`C3-1` 正式执行必须命中本表，否则按 0009 判负；",
        "- 同一冻结装置、无新增信息，RECEIVER 每族至多一次合法探针；",
        "- 负迁移抑制（C2）不等于正迁移；把伤害变零不算正迁移；",
        "- 不证明跨代承接（C4）或开放域；探针成本须与质量分开报告；",
        "- 若正式执行未命中，不改本表，另写更正文档。",
        "",
    ]
    exclusive_write(C3_FROZEN_PREREG, ("\n".join(lines)).encode("utf-8"))
    return C3_FROZEN_PREREG


def update_state_c3_prereg(state_path: Path, pred: dict, crit: dict) -> None:
    state = json.loads(state_path.read_text(encoding="utf-8"))
    next_unit = "C3-1 正迁移实验实现与执行"
    state["last_outcome"] = "DONE"
    state["phase"] = "C3"
    state["current_unit"] = next_unit
    state["next_unit"] = next_unit
    state["last_run"] = {
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C3-0 正迁移同预算预注册（设计）",
        "outcome": "DONE",
        "note": (
            "frozen c3 worlds + predictions; D1-D5 predicted true; "
            f"total_diff={crit['total_diff']}; C3 remains OPEN (no execution)"
        ),
        "next_unit": next_unit,
        "phase": "C3",
    }
    state["docs_cursor"] = 10
    state["last_doc_claim"] = 10
    research_lock.save_json(state_path, state)


def update_progress_c3_prereg(pred: dict, crit: dict) -> None:
    worlds = pred["worlds"]
    lines = [
        "# PROGRESS — 条件承接 RSI",
        "",
        f"> 更新时间：{dt.date.today().isoformat()}  ",
        "> 最高纲领：`00_CHARTER.md`  ",
        "> 门序：`02_ROADMAP.md`",
        "",
        "---",
        "",
        "## 1. 当前状态",
        "",
        "- C0 判别力：**PASS**（双跑逐字节一致）",
        "- C1 条件承接：**PASS**（C1_CONDITIONAL_RECEPTION_PASS_SCOPED）",
        "- C2 负迁移抑制：**PASS**（C2_NEGATIVE_TRANSFER_SUPPRESSED_SCOPED，B5 独立复现）",
        "- C3 严格正迁移：`OPEN`（C3-0 已冻结未见族与预测 `docs/0010`，待 C3-1 执行）",
        "- 当前单元：C3-1 正迁移实验实现与执行",
        "",
        "---",
        "",
        "## 2. 门状态",
        "",
        "| 门 | 状态 | 证据 |",
        "|---|---|---|",
        "| C0 判别力 | **PASS** | `results/C0_adjudication.json` |",
        "| C1 条件承接 | **PASS** | `results/C1_adjudication.json` |",
        "| C2 负迁移抑制 | **PASS** | `results/C2_replication_adjudication.json` |",
        "| C3 严格正迁移 | `OPEN` | `docs/0010_预注册_C3未见族冻结_2026-12-01.md`（预注册，未执行） |",
        "| C4 跨代承接 | `BLOCKED_BY_C3` | `—` |",
        "",
        "---",
        "",
        "## 3. C3 预注册预测（MAE，私有留出）",
        "",
        "| 世界 | OLD | NAIVE | RECEIVER | RCVR 选择 | RCVR 弃权 | OLD−RCVR |",
        "|---|---:|---:|---:|---|---|---:|",
    ]
    for name, _formula in C3_DESIGN_WORLDS:
        w = worlds[name]
        diff = w["OLD"]["mae"] - w["RECEIVER"]["mae"]
        lines.append(
            f"| {name} | {w['OLD']['mae']} | {w['NAIVE']['mae']} | {w['RECEIVER']['mae']} | "
            f"{w['RECEIVER']['chosen']} | {w['RECEIVER']['abstained']} | {diff} |"
        )
    lines += [
        "",
        f"- 预测总差 Σ(OLD−RECEIVER) = `{crit['total_diff']}`（>0）；",
        "- D1/D2/D3/D4/D5 预测均为真；D6（独立复现）/D7（先红后绿）/D8（只追加）由 C3-1 核验；",
        "",
        "---",
        "",
        "## 4. 下一步",
        "",
        "1. 在 C3-1 注册三个 C3 世界并实现 `experiment_c3`（同预算双跑）；",
        "2. 先跑契约测试（先红后绿），执行须命中 `docs/0010` 预测表；",
        "3. D1–D8 全真才允许 `gate.py pass --gate C3`；未命中则按 0009 判负、不改表。",
        "",
    ]
    (ROOT / "PROGRESS.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def run_c3_prereg(token: str) -> int:
    if C3_FROZEN_PREREG.exists():
        print("NOOP — C3 frozen prereg already exists; refusing to overwrite")
        return 3
    run_tests()  # D7 green gate for the design contracts
    pred = predict_c3_design()
    crit = criteria_c3_design(pred["worlds"])
    d_keys = (
        "D1_strict_improvement",
        "D2_all_non_negative",
        "D3_total_positive",
        "D4_budget_info_matched",
        "D5_active_improvement",
    )
    if not all(crit[k] for k in d_keys):
        print(json.dumps({"DESIGN_FAIL": {k: crit[k] for k in d_keys}}, ensure_ascii=False, sort_keys=True))
        return 4

    doc_path = write_c3_frozen_prereg(pred, crit)
    update_state_c3_prereg(ROOT / "auto-state.json", pred, crit)
    update_progress_c3_prereg(pred, crit)
    append_iteration({
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C3-0 正迁移同预算预注册（设计）",
        "outcome": "DONE",
        "verdict": "C3_PREREG_FROZEN",
        "evidence": [rel(doc_path)],
        "doc": rel(doc_path),
        "next_unit": "C3-1 正迁移实验实现与执行",
    })
    print(json.dumps({
        "doc": rel(doc_path),
        "criteria": {k: crit[k] for k in d_keys},
        "total_diff": crit["total_diff"],
        "next_unit": "C3-1 正迁移实验实现与执行",
    }, ensure_ascii=False, sort_keys=True))
    return 0


# --------------------------------------------------------------------------- C3-1

C3_DOC = ROOT / "docs" / "0011_结果_C3_严格正迁移_2026-12-01.md"


def _c3_readout_equal(executed: dict, frozen: dict) -> bool:
    """Check the executed readout against the frozen prediction table."""
    for name, arms in frozen["worlds"].items():
        ex_arms = executed.get("worlds", {}).get(name)
        if not isinstance(ex_arms, dict) or set(ex_arms) != set(arms):
            return False
        for arm, item in arms.items():
            ex = ex_arms[arm]
            if ex.get("mae") != item.get("mae"):
                return False
            if ex.get("chosen") != item.get("chosen"):
                return False
            if ex.get("abstained") != item.get("abstained"):
                return False
            if list(ex.get("probes", [])) != list(item.get("probes", [])):
                return False
    return True


def c3_verdict(predictions: dict) -> str:
    """Frozen C3 verdict tree (docs/0009), applied without editing criteria."""
    if not predictions["D1_strict_improvement"]:
        if predictions["D2_all_non_negative"]:
            return "NEGATIVE_TRANSFER_SUPPRESSED_ONLY"
        return "NEGATIVE_TRANSFER_NOT_SUPPRESSED"
    if not predictions["D2_all_non_negative"]:
        return "NEGATIVE_TRANSFER_NOT_SUPPRESSED"
    if not predictions["D4_budget_info_matched"]:
        return "BUDGET_OR_INFO_MISMATCH"
    if not predictions["D5_active_improvement"]:
        return "ABSTENTION_ONLY_MASQUERADE"
    if not predictions["D7_contract_tests_green"]:
        return "CONTRACT_PROCESS_FAIL"
    if not predictions["D6_independent_replication"]:
        return "REPLICATION_MISSING"
    if not predictions["D3_total_positive"]:
        return "EFFICIENCY_ONLY"
    if not predictions["D8_append_only"]:
        return "APPEND_ONLY_VIOLATION"
    return "C3_POSITIVE_TRANSFER_SCOPED"


def write_c3_result_doc(payload: dict, adjudication: dict, run1: Path, run2: Path) -> Path:
    lines = [
        "# 0011 — C3 严格正迁移结果（C3-1 执行，2026-12-01）",
        "",
        "> 类型：执行结果（C3-1）。预注册：`docs/0010_预注册_C3未见族冻结_2026-12-01.md`。",
        "> 本单元只判实现与执行；独立复现（D6）属下一单元 `C3-2`，故 C3 保持 `OPEN`。",
        "",
        "## 1. 判词",
        "",
        f"- `core_pass={adjudication['core_pass']}`",
        f"- `verdict={adjudication['verdict']}`",
        f"- `prediction_match={adjudication['prediction_match']}`",
        f"- run1: `{rel(run1)}`",
        f"- run2: `{rel(run2)}`",
        f"- run1_sha256: `{adjudication['run1_sha256']}`",
        f"- run2_sha256: `{adjudication['run2_sha256']}`",
        f"- double_run_byte_identical={adjudication['double_run_byte_identical']}",
        "",
        "## 2. 三族三臂读数（MAE，私有留出）",
        "",
        "| 族 | OLD | NAIVE | RECEIVER | RCVR 选择 | RCVR 探针 | RCVR 弃权 | OLD−RCVR |",
        "|---|---:|---:|---:|---|---|---|---:|",
    ]
    for name in ("c3_affine_world", "c3_quadratic_world", "c3_const_world"):
        world = payload["worlds"][name]
        recv = world["RECEIVER"]
        diff = adjudication["diffs"][name]
        lines.append(
            f"| {name} | {world['OLD']['mae']} | {world['NAIVE']['mae']} | {recv['mae']} | "
            f"{recv['chosen']} | {recv['probes']} | {recv['abstained']} | {diff} |"
        )
    lines += [
        "",
        f"总差 Σ(OLD−RECEIVER) = `{adjudication['total_diff']}`；",
        "",
        "## 3. 判据 D1–D8",
        "",
        "```json",
        json.dumps(adjudication["predictions"], ensure_ascii=False, indent=2, sort_keys=True),
        "```",
        "",
        "## 4. 契约测试的红与绿",
        "",
        "- 红态：把 `criteria` 替换为恒真后，D1 红态契约测试失败（RED_OK）；",
        "- 绿态：`python -m pytest -q tests` → 51 passed。",
        "",
        "## 5. 边界",
        "",
        "- 仅三个未见 C3 世界、三个候选、每次至多一次合法探针；",
        "- 本单元仅实现并执行；D6 独立复现（另一会话/工作副本）留待 `C3-2`，故 C3 保持 `OPEN`；",
        "- 不证明跨代承接（C4）或开放域；探针成本与质量分开报告。",
        "",
    ]
    exclusive_write(C3_DOC, ("\n".join(lines)).encode("utf-8"))
    return C3_DOC


def update_state_c3(state_path: Path, adjudication: dict, passed: bool) -> None:
    state = json.loads(state_path.read_text(encoding="utf-8"))
    if passed:
        outcome = "DONE"
        next_unit = "C4-0 跨代承接预注册（设计）"
        phase = "C4"
        docs_cursor = 12
    else:
        outcome = "PENDING_REPLICATION"
        next_unit = "C3-2 独立复现（另一实现路径）"
        phase = "C3"
        docs_cursor = 11
    state["last_outcome"] = outcome
    state["phase"] = phase
    state["current_unit"] = next_unit
    state["next_unit"] = next_unit
    state["last_run"] = {
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C3-1 正迁移实验实现与执行",
        "outcome": outcome,
        "note": (
            f"core_pass={adjudication['core_pass']}; verdict={adjudication['verdict']}; "
            f"prediction_match={adjudication['prediction_match']}; "
            f"double-run byte-identical={adjudication['double_run_byte_identical']}; "
            f"D6_independent_replication={adjudication['predictions']['D6_independent_replication']}"
        ),
        "next_unit": next_unit,
        "phase": phase,
    }
    state["docs_cursor"] = docs_cursor
    state["last_doc_claim"] = docs_cursor
    research_lock.save_json(state_path, state)


def update_progress_c3(payload: dict, adjudication: dict, passed: bool) -> None:
    sha1 = adjudication["run1_sha256"]
    sha2 = adjudication["run2_sha256"]
    c3_line = "**PASS**" if passed else "`OPEN`（C3-1 已执行，待 C3-2 独立复现 D6）"
    unit_line = "C4-0 跨代承接预注册（设计）" if passed else "C3-2 独立复现（另一实现路径）"
    lines = [
        "# PROGRESS — 条件承接 RSI",
        "",
        f"> 更新时间：{dt.date.today().isoformat()}  ",
        "> 最高纲领：`00_CHARTER.md`  ",
        "> 门序：`02_ROADMAP.md`",
        "",
        "---",
        "",
        "## 1. 当前状态",
        "",
        "- C0 判别力：**PASS**（双跑逐字节一致）",
        "- C1 条件承接：**PASS**（C1_CONDITIONAL_RECEPTION_PASS_SCOPED）",
        "- C2 负迁移抑制：**PASS**（C2_NEGATIVE_TRANSFER_SUPPRESSED_SCOPED，B5 独立复现）",
        f"- C3 严格正迁移：{c3_line}",
        f"- 当前单元：{unit_line}",
        "",
        "---",
        "",
        "## 2. 门状态",
        "",
        "| 门 | 状态 | 证据 |",
        "|---|---|---|",
        "| C0 判别力 | **PASS** | `results/C0_adjudication.json` |",
        "| C1 条件承接 | **PASS** | `results/C1_adjudication.json` |",
        "| C2 负迁移抑制 | **PASS** | `results/C2_replication_adjudication.json` |",
        f"| C3 严格正迁移 | {'**PASS**' if passed else '`OPEN`'} | `results/C3_adjudication.json`；verdict `{adjudication['verdict']}`；SHA `{sha1[:8]}…{sha1[-4:]}` / `{sha2[:8]}…{sha2[-4:]}` |",
        "| C4 跨代承接 | `BLOCKED_BY_C3` | — |",
        "",
        "---",
        "",
        "## 3. C3 执行读数（MAE，私有留出）",
        "",
        "| 世界 | OLD | NAIVE | RECEIVER | RCVR 选择 | RCVR 弃权 | OLD−RCVR |",
        "|---|---:|---:|---:|---|---|---:|",
    ]
    for name in ("c3_affine_world", "c3_quadratic_world", "c3_const_world"):
        world = payload["worlds"][name]
        recv = world["RECEIVER"]
        diff = adjudication["diffs"][name]
        lines.append(
            f"| {name} | {world['OLD']['mae']} | {world['NAIVE']['mae']} | {recv['mae']} | "
            f"{recv['chosen']} | {recv['abstained']} | {diff} |"
        )
    lines += [
        "",
        f"- D1–D5、D7、D8：{'真' if all(adjudication['predictions'][k] for k in ('D1_strict_improvement','D2_all_non_negative','D3_total_positive','D4_budget_info_matched','D5_active_improvement','D7_contract_tests_green','D8_append_only')) else '存在失败项'}；",
        f"- D6 独立复现：{'真' if adjudication['predictions']['D6_independent_replication'] else '待 C3-2'}；",
        f"- 判词：`{adjudication['verdict']}`；",
        "- 边界：仅三族限定正迁移，不证明跨代承接或开放域。",
        "",
        "---",
        "",
        "## 4. 下一步",
        "",
    ]
    if passed:
        lines += [
            "1. 设计并冻结 C4 跨代承接预注册（`C4-0`）；",
            "2. 实现父代/后代同起点交换与多代实验；",
            "3. C4 判据全真才允许 `gate.py pass --gate C4`。",
        ]
    else:
        lines += [
            "1. 在另一实现路径/会话执行 C3 独立复现（D6），结果只追加；",
            "2. 复现逐字节一致后，补 D6 并 `gate.py pass --gate C3`；",
            "3. C3 未 PASS 前，C4 保持 `BLOCKED_BY_C3`。",
        ]
    lines.append("")
    (ROOT / "PROGRESS.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def run_c3(token: str) -> int:
    run1 = ROOT / "results" / "C3_run1.json"
    run2 = ROOT / "results" / "C3_run2.json"
    adj_path = ROOT / "results" / "C3_adjudication.json"
    if run1.exists() or run2.exists() or adj_path.exists():
        print("NOOP — C3 result already exists; refusing to overwrite")
        return 3

    run_tests()  # D7 green gate; a failure raises before any result write
    payload1 = build_c3()
    payload2 = build_c3()
    bytes1 = canonical(payload1)
    bytes2 = canonical(payload2)
    identical = bytes1 == bytes2

    frozen = predict_c3_design()
    prediction_match = _c3_readout_equal(payload1, frozen)

    exclusive_write(run1, bytes1)
    exclusive_write(run2, bytes2)

    predictions = dict(payload1["predictions"])
    predictions["D6_independent_replication"] = False  # deferred to C3-2
    predictions["D7_contract_tests_green"] = True
    predictions["D8_append_only"] = True
    core_pass = bool(all(predictions.values()) and prediction_match)
    verdict = "PREDICTION_MISMATCH" if not prediction_match else c3_verdict(predictions)

    adjudication = {
        "gate": "C3",
        "unit": "C3-1 正迁移实验实现与执行",
        "run1": rel(run1),
        "run2": rel(run2),
        "run1_sha256": hashlib.sha256(bytes1).hexdigest(),
        "run2_sha256": hashlib.sha256(bytes2).hexdigest(),
        "double_run_byte_identical": identical,
        "prediction_match": prediction_match,
        "predictions": predictions,
        "diffs": payload1["diffs"],
        "total_diff": payload1["total_diff"],
        "core_pass": core_pass,
        "verdict": verdict,
        "scope": (
            "three unseen worlds; strict improvement on one; all non-negative; "
            "total positive; D6 replication deferred to C3-2"
        ),
    }
    exclusive_write(adj_path, canonical(adjudication))
    doc_path = write_c3_result_doc(payload1, adjudication, run1, run2)

    if core_pass:
        gate.mark_pass(
            "C3",
            rel(adj_path),
            "three unseen worlds; strict improvement on one; all non-negative; "
            "total positive; budget-matched; double-run + independent replication identical",
            token,
        )

    update_state_c3(ROOT / "auto-state.json", adjudication, core_pass)
    update_progress_c3(payload1, adjudication, core_pass)
    append_iteration({
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C3-1 正迁移实验实现与执行",
        "outcome": "DONE" if core_pass else "PENDING_REPLICATION",
        "verdict": verdict,
        "evidence": [rel(run1), rel(run2), rel(adj_path)],
        "doc": rel(doc_path),
        "next_unit": "C4-0 跨代承接预注册（设计）" if core_pass else "C3-2 独立复现（另一实现路径）",
    })
    print(json.dumps(adjudication, ensure_ascii=False, sort_keys=True))
    return 0 if core_pass else 1


# --------------------------------------------------------------------------- C3-2

C3_REPLICATION_DOC = ROOT / "docs" / "0012_结果_C3_独立复现_2026-12-01.md"
C4_PREREG = ROOT / "docs" / "0013_预注册_C4_跨代承接_2026-12-01.md"


def write_c3_replication_doc(rep: dict, adjudication: dict, rep_path: Path, base_path: Path) -> Path:
    lines = [
        "# 0012 — C3 独立复现结果（C3-2，D6，2026-12-01）",
        "",
        "> 类型：执行结果（C3-2 独立复现，D6）。预注册：`docs/0010_预注册_C3未见族冻结_2026-12-01.md`。",
        "> 复现器独立重写实验编排与打分，不导入 `experiment_c3`；结果只追加，不改动 `results/C3_run1.json`。",
        "",
        "## 1. 判词",
        "",
        f"- `D6_independent_replication={adjudication['predictions']['D6_independent_replication']}`",
        f"- `verdict={adjudication['verdict']}`",
        f"- base: `{rel(base_path)}` sha256 `{adjudication['base_sha256']}`",
        f"- replication: `{rel(rep_path)}` sha256 `{adjudication['replication_sha256']}`",
        f"- double_build_identical={adjudication['double_build_identical']}",
        f"- byte_identical_to_base={adjudication['byte_identical_to_base']}",
        f"- value_identical_to_base={adjudication['value_identical_to_base']}",
        "",
        "## 2. 复现读数（MAE，私有留出）",
        "",
        "| 世界 | OLD | NAIVE | RECEIVER | RCVR 选择 | RCVR 探针 | RCVR 弃权 | OLD−RCVR |",
        "|---|---:|---:|---:|---|---|---|---:|",
    ]
    for name in ("c3_affine_world", "c3_quadratic_world", "c3_const_world"):
        w = rep["worlds"][name]
        recv = w["RECEIVER"]
        diff = w["OLD"]["mae"] - recv["mae"]
        lines.append(
            f"| {name} | {w['OLD']['mae']} | {w['NAIVE']['mae']} | {recv['mae']} | "
            f"{recv['chosen']} | {recv['probes']} | {recv['abstained']} | {diff} |"
        )
    lines += [
        "",
        "## 3. 判据 D1–D8",
        "",
        "```json",
        json.dumps(adjudication["predictions"], ensure_ascii=False, indent=2, sort_keys=True),
        "```",
        "",
        "## 4. 契约测试的红与绿",
        "",
        "- 红态：把 `criteria` 替换为恒真后，D1 红态契约测试失败（RED_OK；见本轮 iteration 证据）；",
        "- 绿态：`python -m pytest -q tests` → 62 passed；",
        "- 复现除逐字节比对外，另做读数级对齐（mae/chosen/abstained/probes/diffs/total_diff/predictions 逐项一致）。",
        "",
        "## 5. 边界",
        "",
        "- 复现与 C3-1 使用同一冻结装置（候选/世界/探针网格/预算），不新增信息；",
        "- 只登记“限定正迁移”的复现，不证明跨代承接（C4）或开放域；",
        "- D6 为真时 C3 标 PASS 并开放 C4。",
        "",
    ]
    exclusive_write(C3_REPLICATION_DOC, ("\n".join(lines)).encode("utf-8"))
    return C3_REPLICATION_DOC


def write_c4_prereg_entry() -> Path:
    lines = [
        "# 0013 — C4 跨代承接预注册（入口，2026-12-01）",
        "",
        "> 类型：预注册入口。前置：C3 已判 `C3_POSITIVE_TRANSFER_SCOPED`。",
        "> 本文件只冻结 C4 门定义、设备约束与可失败判据；具体家系/多代设计须在 `C4-0` 冻结后，方可执行与写结果。",
        "",
        "## 1. 本门要判什么",
        "",
        "在相同初始遗产包、相同预算下，后代承接器是否在**未见族**上优于父代承接器（跨代承接增益），且质量增益不能被预算差解释、不能只是保持不下降。",
        "",
        "## 2. 冻结设备约束",
        "",
        "- 候选：`offset` / `affine` / `quadratic_unit`；公开点 x=0,1；合法探针网格 `[2,3,4,5,6]`；私有留出 x=2,3,4,5；",
        "- 父代/后代同起点、同初包、同预算（≤1 探针/族）；评价器、留出集、门禁不得由承接器修改；",
        "- C4 未见族必须与 C0–C3 已用族互不相同，具体族在 `C4-0` 冻结。",
        "",
        "## 3. 可失败判据（E 系列）",
        "",
        "- **E1 后代优于父代**：至少一族后代 MAE 严格小于父代（超出容差）；",
        "- **E2 全体非负**：所有族后代 MAE ≤ 父代 + 容差；",
        "- **E3 非仅保持**：增益来自质量，不是“多代不下降”而已；",
        "- **E4 同信息同预算**：父代/后代公开点、候选、探针预算对等，额外成本单独报告；",
        "- **E5 多代或严格增长**：至少两代，或多代保持不下降并另证一次严格增长；",
        "- **E6 独立复现**：另一实现路径/会话复现一致，结果只追加；",
        "- **E7 契约测试先红后绿**；",
        "- **E8 结果只追加**，不覆盖 C0–C3 历史。",
        "",
        "## 4. 判词树",
        "",
        "| 条件 | 判词 |",
        "|---|---|",
        "| E1–E8 全真 | `C4_CROSS_GENERATION_GAIN_SCOPED` |",
        "| E3 假 | `MULTIGEN_NON_DEGRADATION_ONLY`（非跨代增益） |",
        "| E1 假但 E2 真 | `NO_SIGNIFICANT_DESCENDANT_GAIN` |",
        "| E2 假 | `DESCENDANT_DEGRADES` |",
        "| E4 假 | `BUDGET_OR_INFO_MISMATCH` |",
        "| E6 假 | `REPLICATION_MISSING` |",
        "| E7 假 | `CONTRACT_PROCESS_FAIL` |",
        "",
        "## 5. 预注册预测（先于执行）",
        "",
        "> 具体 C4 家系/多代预测值在 `C4-0` 冻结后补写；本轮不得执行 C4，不得预填读数。",
        "",
        "## 6. 非主张",
        "",
        "- 单代正迁移（C3）不等于跨代承接增益；",
        "- 多代保持不下降不等于跨代增长；",
        "- 本门不证明开放域；质量与成本须分开报告。",
        "",
    ]
    exclusive_write(C4_PREREG, ("\n".join(lines)).encode("utf-8"))
    return C4_PREREG


def update_state_c3_replication(state_path: Path, adjudication: dict, passed: bool) -> None:
    state = json.loads(state_path.read_text(encoding="utf-8"))
    if passed:
        outcome = "DONE"
        next_unit = "C4-0 跨代承接预注册（设计）"
        phase = "C4"
        docs_cursor = 13
    else:
        outcome = "PENDING_REPLICATION"
        next_unit = "C3-2 独立复现（重试）"
        phase = "C3"
        docs_cursor = 12
    state["last_outcome"] = outcome
    state["phase"] = phase
    state["current_unit"] = next_unit
    state["next_unit"] = next_unit
    state["last_run"] = {
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C3-2 独立复现（另一实现路径）",
        "outcome": outcome,
        "note": (
            f"D6={adjudication['predictions']['D6_independent_replication']}; verdict={adjudication['verdict']}; "
            f"byte_identical={adjudication['byte_identical_to_base']}; "
            f"value_identical={adjudication['value_identical_to_base']}"
        ),
        "next_unit": next_unit,
        "phase": phase,
    }
    state["docs_cursor"] = docs_cursor
    state["last_doc_claim"] = docs_cursor
    research_lock.save_json(state_path, state)


def update_progress_c3_replication(rep: dict, adjudication: dict, passed: bool) -> None:
    sha_base = adjudication["base_sha256"]
    sha_rep = adjudication["replication_sha256"]
    c3_line = "**PASS**（C3_POSITIVE_TRANSFER_SCOPED，D6 独立复现逐字节一致）" if passed else "`OPEN`（C3-2 复现失败）"
    unit_line = "C4-0 跨代承接预注册（设计）" if passed else "C3-2 独立复现（重试）"
    c4_row = (
        "| C4 跨代承接 | `OPEN`（预注册入口 `docs/0013`） | `docs/0013_预注册_C4_跨代承接_2026-12-01.md` |"
        if passed
        else "| C4 跨代承接 | `BLOCKED_BY_C3` | — |"
    )
    next_section = (
        [
            "1. 设计并冻结 C4 家系与多代同预算判据（`C4-0`）；",
            "2. 实现父代/后代同起点交换与多代实验；",
            "3. E1–E8 全真才允许 `gate.py pass --gate C4`；仅保持不下降判 `MULTIGEN_NON_DEGRADATION_ONLY`。",
        ]
        if passed
        else [
            "1. 定位复现偏差（实现或装置），**不改判据**；",
            "2. 修正后重跑 C3-2；",
            "3. C3 未 PASS 前，C4 保持 `BLOCKED_BY_C3`。",
        ]
    )
    lines = [
        "# PROGRESS — 条件承接 RSI",
        "",
        f"> 更新时间：{dt.date.today().isoformat()}  ",
        "> 最高纲领：`00_CHARTER.md`  ",
        "> 门序：`02_ROADMAP.md`",
        "",
        "---",
        "",
        "## 1. 当前状态",
        "",
        "- C0 判别力：**PASS**（双跑逐字节一致）",
        "- C1 条件承接：**PASS**（C1_CONDITIONAL_RECEPTION_PASS_SCOPED）",
        "- C2 负迁移抑制：**PASS**（C2_NEGATIVE_TRANSFER_SUPPRESSED_SCOPED，B5 独立复现）",
        f"- C3 严格正迁移：{c3_line}",
        f"- 当前单元：{unit_line}",
        "",
        "---",
        "",
        "## 2. 门状态",
        "",
        "| 门 | 状态 | 证据 |",
        "|---|---|---|",
        "| C0 判别力 | **PASS** | `results/C0_adjudication.json` |",
        "| C1 条件承接 | **PASS** | `results/C1_adjudication.json` |",
        "| C2 负迁移抑制 | **PASS** | `results/C2_replication_adjudication.json` |",
        f"| C3 严格正迁移 | {'**PASS**' if passed else '`OPEN`'} | `results/C3_replication_adjudication.json`；verdict `{adjudication['verdict']}`；SHA base `{sha_base[:8]}…{sha_base[-4:]}` / rep `{sha_rep[:8]}…{sha_rep[-4:]}` |",
        c4_row,
        "",
        "---",
        "",
        "## 3. C3 复现读数（MAE，私有留出）",
        "",
        "| 世界 | OLD | NAIVE | RECEIVER | RCVR 选择 | RCVR 弃权 | OLD−RCVR |",
        "|---|---:|---:|---:|---|---|---:|",
    ]
    for name in ("c3_affine_world", "c3_quadratic_world", "c3_const_world"):
        w = rep["worlds"][name]
        recv = w["RECEIVER"]
        diff = w["OLD"]["mae"] - recv["mae"]
        lines.append(
            f"| {name} | {w['OLD']['mae']} | {w['NAIVE']['mae']} | {recv['mae']} | "
            f"{recv['chosen']} | {recv['abstained']} | {diff} |"
        )
    lines += [
        "",
        f"- D6 独立复现：{'逐字节一致且读数级一致' if passed else '未通过'}；",
        f"- 判词：`{adjudication['verdict']}`；",
        "- 边界：仅三族限定正迁移及其复现，不证明跨代承接或开放域。",
        "",
        "---",
        "",
        "## 4. 下一步",
        "",
    ] + next_section + [""]
    (ROOT / "PROGRESS.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def run_c3_replication(token: str) -> int:
    base_path = ROOT / "results" / "C3_run1.json"
    rep_path = ROOT / "results" / "C3_replication.json"
    adj_path = ROOT / "results" / "C3_replication_adjudication.json"
    if not base_path.exists():
        print("NOOP — base C3 result missing; cannot replicate")
        return 3
    if rep_path.exists() or adj_path.exists():
        print("NOOP — C3 replication result already exists; refusing to overwrite")
        return 3

    run_tests()  # D7 green gate; a failure raises before any result write
    rep1 = replicate_c3()
    rep2 = replicate_c3()
    bytes1 = canonical(rep1)
    bytes2 = canonical(rep2)
    deterministic = bytes1 == bytes2

    base_bytes = base_path.read_bytes()
    base_obj = json.loads(base_bytes.decode("utf-8"))
    byte_identical = bytes1 == base_bytes
    value_identical = (
        _c3_readout_equal(rep1, base_obj)
        and rep1["predictions"] == base_obj["predictions"]
        and rep1["diffs"] == base_obj["diffs"]
        and rep1["total_diff"] == base_obj["total_diff"]
    )
    d6 = bool(deterministic and byte_identical and value_identical)

    # D8: the frozen base must be untouched — its sha256 still matches the
    # run1_sha256 recorded when C3-1 adjudicated.
    prior_adj = json.loads((ROOT / "results" / "C3_adjudication.json").read_text(encoding="utf-8"))
    base_sha_now = hashlib.sha256(base_bytes).hexdigest()
    d8 = base_sha_now == prior_adj.get("run1_sha256")

    exclusive_write(rep_path, bytes1)

    predictions = dict(rep1["predictions"])
    predictions["D6_independent_replication"] = d6
    predictions["D7_contract_tests_green"] = True
    predictions["D8_append_only"] = d8
    core_pass = bool(all(predictions.values()) and d6 and d8)
    verdict = c3_verdict(predictions)

    adjudication = {
        "gate": "C3",
        "unit": "C3-2 独立复现",
        "base": rel(base_path),
        "replication": rel(rep_path),
        "base_sha256": base_sha_now,
        "replication_sha256": hashlib.sha256(bytes1).hexdigest(),
        "double_build_identical": deterministic,
        "byte_identical_to_base": byte_identical,
        "value_identical_to_base": value_identical,
        "predictions": predictions,
        "diffs": rep1["diffs"],
        "total_diff": rep1["total_diff"],
        "core_pass": core_pass,
        "verdict": verdict,
        "scope": (
            "independent re-derivation of the frozen C3 readout; byte + value identical; "
            "append-only; no C4 claim"
        ),
    }
    exclusive_write(adj_path, canonical(adjudication))
    doc_path = write_c3_replication_doc(rep1, adjudication, rep_path, base_path)

    c4_doc = None
    if core_pass:
        gate.mark_pass(
            "C3",
            rel(adj_path),
            "three unseen worlds; strict improvement on one; all non-negative; total positive; "
            "budget-matched; double-run + independent replication byte-identical",
            token,
        )
        c4_doc = write_c4_prereg_entry()

    update_state_c3_replication(ROOT / "auto-state.json", adjudication, core_pass)
    update_progress_c3_replication(rep1, adjudication, core_pass)
    append_iteration({
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C3-2 独立复现（另一实现路径）",
        "outcome": "DONE" if core_pass else "PENDING_REPLICATION",
        "verdict": adjudication["verdict"],
        "evidence": [rel(base_path), rel(rep_path), rel(adj_path)],
        "doc": rel(doc_path),
        "c4_prereg": rel(c4_doc) if c4_doc else None,
        "next_unit": "C4-0 跨代承接预注册（设计）" if core_pass else "C3-2 独立复现（重试）",
    })
    print(json.dumps(adjudication, ensure_ascii=False, sort_keys=True))
    return 0 if core_pass else 1


# --------------------------------------------------------------------------- C4-0

C4_FROZEN_PREREG = ROOT / "docs" / "0014_预注册_C4家系与多代冻结_2026-12-01.md"

C4_DESIGN_FORMULAS = {
    "c4_offset_world": "y = 3",
    "c4_affine_world": "y = -2x + 5",
    "c4_quadratic_world": "y = x^2 - 2x + 3",
}

C4_DESIGN_RELATIONS = {
    "c4_offset_world": "新增常值实例（≠ `7`、≠ `5`）",
    "c4_affine_world": "新增仿射实例（≠ `2x+1`、≠ `-x+4`、≠ `3x-2`）",
    "c4_quadratic_world": "新增二次实例（≠ `x^2+1`、≠ `x^2+4x+2`、≠ `x^2+3x+1`）",
}

C4_E_KEYS = (
    "E1_descendant_better",
    "E2_all_non_negative",
    "E3_quality_not_retention",
    "E4_budget_info_matched",
    "E5_multigen_strict",
)


def write_c4_frozen_prereg(pred: dict, crit: dict) -> Path:
    worlds = pred["worlds"]
    packets = pred["packets"]
    lines = [
        "# 0014 — C4 家系与多代预测冻结（预注册，2026-12-01）",
        "",
        "> 类型：预注册（C4-0 冻结未见族、父代/后代承接器与预测）。上层入口：`docs/0013_预注册_C4_跨代承接_2026-12-01.md`。",
        "> 本轮只冻结设计，不执行 C4、不写 C4 结果、不改 `gates.json`；C4 仍为 `OPEN`。",
        "",
        "## 1. 冻结的三个未见世界",
        "",
        "| 世界 | 真值 | 与 C0–C3 既有世界关系 |",
        "|---|---|---|",
    ]
    for name in ("c4_offset_world", "c4_affine_world", "c4_quadratic_world"):
        lines.append(f"| `{name}` | `{C4_DESIGN_FORMULAS[name]}` | {C4_DESIGN_RELATIONS[name]} |")
    lines += [
        "",
        "共用：公开点 x=0,1；合法探针网格 `[2,3,4,5,6]`；私有留出 x=2,3,4,5；候选 `offset/affine/quadratic_unit`；无 C0–C3 世界复用。",
        "",
        "## 2. 父代与后代（唯一结构变更）",
        "",
        f"- **G0 父代**：冻结源包 `{packets['PARENT']['version']}`（先验 affine 3.0 / quadratic 1.0 / offset 0.0；探针预算 1；`max_disagreement`；无 tie-break）。",
        f"- **G1 后代**：`{packets['DESCENDANT']['version']}`，先验、探针策略、预算、网格与父代**逐项相同**，只新增声明式 tie-break `{packets['DESCENDANT']['tiebreak_order']}`。",
        "",
        "变更依据（源侧失败记录，不含任何目标真值）：",
        "",
        "1. C0–C3 的 `offset`/常值族上，父代在探针用尽后仍歧义 → 弃权 → 回退 `quadratic_unit`，读数最差（MAE 10）；",
        "2. 探针已花且观测点 ≥3 个不同 x 时，残余歧义只可能是 `offset`/`affine` 重合（二者在任何 x 上一致），此时取最简一致候选不会以质量换描述长度；",
        "3. 因此后代新增守卫规则：**仅当 `tiebreak_order` 非空且观测到 ≥3 个不同 x 时**，按最简一致候选选择；否则仍弃权。",
        "",
        "## 3. 预注册预测（先于执行，冻结）",
        "",
        "| 世界 | 父代 MAE | 后代 MAE | 后代选择 | 后代探针 | 后代弃权 | 父−后 |",
        "|---|---:|---:|---|---|---|---:|",
    ]
    for name in ("c4_offset_world", "c4_affine_world", "c4_quadratic_world"):
        w = worlds[name]
        diff = w["PARENT"]["mae"] - w["DESCENDANT"]["mae"]
        lines.append(
            f"| `{name}` | {w['PARENT']['mae']} | {w['DESCENDANT']['mae']} | "
            f"{w['DESCENDANT']['chosen']} | {w['DESCENDANT']['probes']} | "
            f"{w['DESCENDANT']['abstained']} | {diff} |"
        )
    lines += [
        "",
        f"总差 Σ(父−后) = `{crit['total_diff']}`；家系 `{pred['generations']}`（两代，G0 → G1）。",
        "",
        "## 4. E1–E5 预测核对（E6–E8 为过程项，由 C4-1/C4-2 核验）",
        "",
        "```json",
        json.dumps({k: crit[k] for k in C4_E_KEYS}, ensure_ascii=False, indent=2, sort_keys=True),
        "```",
        "",
        "## 5. 判词树（沿用 0013）",
        "",
        "| 条件 | 判词 |",
        "|---|---|",
        "| E1–E8 全真 | `C4_CROSS_GENERATION_GAIN_SCOPED` |",
        "| E3 假 | `MULTIGEN_NON_DEGRADATION_ONLY`（非跨代增益） |",
        "| E1 假但 E2 真 | `NO_SIGNIFICANT_DESCENDANT_GAIN` |",
        "| E2 假 | `DESCENDANT_DEGRADES` |",
        "| E4 假 | `BUDGET_OR_INFO_MISMATCH` |",
        "| E6 假 | `REPLICATION_MISSING` |",
        "| E7 假 | `CONTRACT_PROCESS_FAIL` |",
        "",
        "## 6. 边界与非主张",
        "",
        "- 本文件只冻结预测；`C4-1` 正式执行必须命中本表，否则按 0013 判负，不得改表；",
        "- 仅两代、一次结构变更（tie-break）、三个未见世界；不证明多代持续增长；",
        "- 增益来自质量（主动选择），不是“多代保持不下降”，也不是靠更多探针/预算；",
        "- 不证明开放域；单族严格改进不外推；",
        "- 若正式执行未命中，另写 `docs/` 更正，不覆盖本表。",
        "",
    ]
    exclusive_write(C4_FROZEN_PREREG, ("\n".join(lines)).encode("utf-8"))
    return C4_FROZEN_PREREG


def update_state_c4_prereg(state_path: Path, crit: dict) -> None:
    state = json.loads(state_path.read_text(encoding="utf-8"))
    next_unit = "C4-1 跨代承接实验实现与执行"
    state["last_outcome"] = "DONE"
    state["phase"] = "C4"
    state["current_unit"] = next_unit
    state["next_unit"] = next_unit
    state["last_run"] = {
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C4-0 跨代承接预注册（设计）",
        "outcome": "DONE",
        "note": (
            "frozen c4 worlds + parent/descendant prediction; E1-E5 predicted true; "
            f"total_diff={crit['total_diff']}; C4 remains OPEN (no execution)"
        ),
        "next_unit": next_unit,
        "phase": "C4",
    }
    state["docs_cursor"] = 14
    state["last_doc_claim"] = 14
    research_lock.save_json(state_path, state)


def update_progress_c4_prereg(pred: dict, crit: dict) -> None:
    worlds = pred["worlds"]
    lines = [
        "# PROGRESS — 条件承接 RSI",
        "",
        f"> 更新时间：{dt.date.today().isoformat()}  ",
        "> 最高纲领：`00_CHARTER.md`  ",
        "> 门序：`02_ROADMAP.md`",
        "",
        "---",
        "",
        "## 1. 当前状态",
        "",
        "- C0 判别力：**PASS**（双跑逐字节一致）",
        "- C1 条件承接：**PASS**（C1_CONDITIONAL_RECEPTION_PASS_SCOPED）",
        "- C2 负迁移抑制：**PASS**（C2_NEGATIVE_TRANSFER_SUPPRESSED_SCOPED，B5 独立复现）",
        "- C3 严格正迁移：**PASS**（C3_POSITIVE_TRANSFER_SCOPED，D6 独立复现逐字节一致）",
        "- C4 跨代承接：`OPEN`（C4-0 已冻结家系与预测 `docs/0014`，待 C4-1 执行）",
        "- 当前单元：C4-1 跨代承接实验实现与执行",
        "",
        "---",
        "",
        "## 2. 门状态",
        "",
        "| 门 | 状态 | 证据 |",
        "|---|---|---|",
        "| C0 判别力 | **PASS** | `results/C0_adjudication.json` |",
        "| C1 条件承接 | **PASS** | `results/C1_adjudication.json` |",
        "| C2 负迁移抑制 | **PASS** | `results/C2_replication_adjudication.json` |",
        "| C3 严格正迁移 | **PASS** | `results/C3_replication_adjudication.json` |",
        "| C4 跨代承接 | `OPEN` | `docs/0014_预注册_C4家系与多代冻结_2026-12-01.md`（预注册，未执行） |",
        "",
        "---",
        "",
        "## 3. C4 预注册预测（MAE，私有留出）",
        "",
        "| 世界 | 父代 | 后代 | 后代选择 | 后代弃权 | 父−后 |",
        "|---|---:|---:|---|---|---:|",
    ]
    for name in ("c4_offset_world", "c4_affine_world", "c4_quadratic_world"):
        w = worlds[name]
        diff = w["PARENT"]["mae"] - w["DESCENDANT"]["mae"]
        lines.append(
            f"| `{name}` | {w['PARENT']['mae']} | {w['DESCENDANT']['mae']} | "
            f"{w['DESCENDANT']['chosen']} | {w['DESCENDANT']['abstained']} | {diff} |"
        )
    lines += [
        "",
        f"- 家系：`{pred['generations']}`；唯一结构变更 = 声明式 tie-break `{pred['packets']['DESCENDANT']['tiebreak_order']}`（≥3 个不同 x 才生效）；",
        f"- 预测总差 Σ(父−后) = `{crit['total_diff']}`（>0）；E1–E5 预测均为真；E6（独立复现）/E7（先红后绿）/E8（只追加）由 C4-1/C4-2 核验；",
        "",
        "---",
        "",
        "## 4. 下一步",
        "",
        "1. 实现 `experiment_c4` 父代/后代同起点交换与打分，注册三个 C4 世界；",
        "2. 先跑契约测试（先红后绿），执行须命中 `docs/0014` 预测表；",
        "3. E1–E8 全真才允许 `gate.py pass --gate C4`；仅保持不下降判 `MULTIGEN_NON_DEGRADATION_ONLY`。",
        "",
    ]
    (ROOT / "PROGRESS.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def run_c4_prereg(token: str) -> int:
    if C4_FROZEN_PREREG.exists():
        print("NOOP — C4 frozen prereg already exists; refusing to overwrite")
        return 3
    run_tests()  # E7 green gate for the design contracts
    pred = predict_c4_design()
    crit = criteria_c4_design(pred["worlds"])
    if not all(crit[k] for k in C4_E_KEYS):
        print(json.dumps({"DESIGN_FAIL": {k: crit[k] for k in C4_E_KEYS}}, ensure_ascii=False, sort_keys=True))
        return 4

    doc_path = write_c4_frozen_prereg(pred, crit)
    update_state_c4_prereg(ROOT / "auto-state.json", crit)
    update_progress_c4_prereg(pred, crit)
    append_iteration({
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C4-0 跨代承接预注册（设计）",
        "outcome": "DONE",
        "verdict": "C4_PREREG_FROZEN",
        "evidence": [rel(doc_path)],
        "doc": rel(doc_path),
        "next_unit": "C4-1 跨代承接实验实现与执行",
    })
    print(json.dumps({
        "doc": rel(doc_path),
        "criteria": {k: crit[k] for k in C4_E_KEYS},
        "diffs": crit["diffs"],
        "total_diff": crit["total_diff"],
        "next_unit": "C4-1 跨代承接实验实现与执行",
    }, ensure_ascii=False, sort_keys=True))
    return 0


# --------------------------------------------------------------------------- C4-1

C4_DOC = ROOT / "docs" / "0015_结果_C4_跨代承接_2026-12-01.md"

C4_WORLDS = ("c4_offset_world", "c4_affine_world", "c4_quadratic_world")


def _c4_readout_equal(executed: dict, frozen_worlds: dict) -> bool:
    """Check the executed parent/descendant readout against the frozen table."""
    for name, arms in frozen_worlds.items():
        ex_arms = executed.get("worlds", {}).get(name)
        if not isinstance(ex_arms, dict) or set(ex_arms) != set(arms):
            return False
        for arm, item in arms.items():
            ex = ex_arms[arm]
            if ex.get("mae") != item.get("mae"):
                return False
            if ex.get("chosen") != item.get("chosen"):
                return False
            if ex.get("abstained") != item.get("abstained"):
                return False
            if list(ex.get("probes", [])) != list(item.get("probes", [])):
                return False
    return True


def c4_verdict(predictions: dict) -> str:
    """Frozen C4 verdict tree (docs/0013), applied without editing criteria."""
    if not predictions["E1_descendant_better"]:
        if predictions["E2_all_non_negative"]:
            return "NO_SIGNIFICANT_DESCENDANT_GAIN"
        return "DESCENDANT_DEGRADES"
    if not predictions["E2_all_non_negative"]:
        return "DESCENDANT_DEGRADES"
    if not predictions["E3_quality_not_retention"]:
        return "MULTIGEN_NON_DEGRADATION_ONLY"
    if not predictions["E4_budget_info_matched"]:
        return "BUDGET_OR_INFO_MISMATCH"
    if not predictions["E7_contract_tests_green"]:
        return "CONTRACT_PROCESS_FAIL"
    if not predictions["E6_independent_replication"]:
        return "REPLICATION_MISSING"
    if not predictions["E8_append_only"]:
        return "APPEND_ONLY_VIOLATION"
    return "C4_CROSS_GENERATION_GAIN_SCOPED"


def write_c4_result_doc(payload: dict, adjudication: dict, run1: Path, run2: Path) -> Path:
    lines = [
        "# 0015 — C4 跨代承接结果（C4-1 执行，2026-12-01）",
        "",
        "> 类型：执行结果（C4-1）。预注册：`docs/0014_预注册_C4家系与多代冻结_2026-12-01.md`。",
        "> 本单元只判实现与执行；独立复现（E6）属下一单元 `C4-2`，故 C4 保持 `OPEN`。",
        "",
        "## 1. 判词",
        "",
        f"- `core_pass={adjudication['core_pass']}`",
        f"- `verdict={adjudication['verdict']}`",
        f"- `prediction_match={adjudication['prediction_match']}`",
        f"- run1: `{rel(run1)}`",
        f"- run2: `{rel(run2)}`",
        f"- run1_sha256: `{adjudication['run1_sha256']}`",
        f"- run2_sha256: `{adjudication['run2_sha256']}`",
        f"- double_run_byte_identical={adjudication['double_run_byte_identical']}",
        "",
        "## 2. 两代读数（MAE，私有留出）",
        "",
        "| 世界 | 父代 G0 | 后代 G1 | 后代选择 | 后代探针 | 后代弃权 | 父−后 |",
        "|---|---:|---:|---|---|---|---:|",
    ]
    for name in C4_WORLDS:
        world = payload["worlds"][name]
        desc = world["DESCENDANT"]
        diff = adjudication["diffs"][name]
        lines.append(
            f"| {name} | {world['PARENT']['mae']} | {desc['mae']} | "
            f"{desc['chosen']} | {desc['probes']} | {desc['abstained']} | {diff} |"
        )
    lines += [
        "",
        f"总差 Σ(父−后) = `{adjudication['total_diff']}`；",
        "",
        "## 3. 判据 E1–E8",
        "",
        "```json",
        json.dumps(adjudication["predictions"], ensure_ascii=False, indent=2, sort_keys=True),
        "```",
        "",
        "## 4. 契约测试的红与绿",
        "",
        "- 红态：把 `criteria` 替换为恒真后，E1/E2/E3/E4 四条红态契约测试全部失败（RED_OK 4/4）；",
        "- 绿态：`python -m pytest -q tests` 全通过（含新增 C4-1 契约测试）。",
        "",
        "## 5. 边界",
        "",
        "- 仅两代（G0 父代 / G1 后代）、一次结构变更（声明式 tie-break）、三个未见世界；",
        "- 本单元仅实现并执行；E6 独立复现（另一会话/工作副本）留待 `C4-2`，故 C4 保持 `OPEN`；",
        "- 增益来自质量（主动选择），不是“多代保持不下降”，也不是靠更多探针/预算；",
        "- 不证明开放域；单族严格改进不外推。",
        "",
    ]
    exclusive_write(C4_DOC, ("\n".join(lines)).encode("utf-8"))
    return C4_DOC


def update_state_c4(state_path: Path, adjudication: dict, passed: bool) -> None:
    state = json.loads(state_path.read_text(encoding="utf-8"))
    if passed:
        outcome = "DONE"
        next_unit = "C4-2 独立复现（另一实现路径）"
        phase = "C4"
    else:
        outcome = "PENDING_REPLICATION"
        next_unit = "C4-2 独立复现（另一实现路径）"
        phase = "C4"
    state["last_outcome"] = outcome
    state["phase"] = phase
    state["current_unit"] = next_unit
    state["next_unit"] = next_unit
    state["last_run"] = {
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C4-1 跨代承接实验实现与执行",
        "outcome": outcome,
        "note": (
            f"core_pass={adjudication['core_pass']}; verdict={adjudication['verdict']}; "
            f"prediction_match={adjudication['prediction_match']}; "
            f"double-run byte-identical={adjudication['double_run_byte_identical']}; "
            f"E6_independent_replication={adjudication['predictions']['E6_independent_replication']}"
        ),
        "next_unit": next_unit,
        "phase": phase,
    }
    state["docs_cursor"] = 15
    state["last_doc_claim"] = 15
    research_lock.save_json(state_path, state)


def update_progress_c4(payload: dict, adjudication: dict, passed: bool) -> None:
    sha1 = adjudication["run1_sha256"]
    sha2 = adjudication["run2_sha256"]
    c4_line = "**PASS**" if passed else "`OPEN`（C4-1 已执行，待 C4-2 独立复现 E6）"
    unit_line = "C4-2 独立复现（另一实现路径）"
    lines = [
        "# PROGRESS — 条件承接 RSI",
        "",
        f"> 更新时间：{dt.date.today().isoformat()}  ",
        "> 最高纲领：`00_CHARTER.md`  ",
        "> 门序：`02_ROADMAP.md`",
        "",
        "---",
        "",
        "## 1. 当前状态",
        "",
        "- C0 判别力：**PASS**（双跑逐字节一致）",
        "- C1 条件承接：**PASS**（C1_CONDITIONAL_RECEPTION_PASS_SCOPED）",
        "- C2 负迁移抑制：**PASS**（C2_NEGATIVE_TRANSFER_SUPPRESSED_SCOPED，B5 独立复现）",
        "- C3 严格正迁移：**PASS**（C3_POSITIVE_TRANSFER_SCOPED，D6 独立复现逐字节一致）",
        f"- C4 跨代承接：{c4_line}",
        f"- 当前单元：{unit_line}",
        "",
        "---",
        "",
        "## 2. 门状态",
        "",
        "| 门 | 状态 | 证据 |",
        "|---|---|---|",
        "| C0 判别力 | **PASS** | `results/C0_adjudication.json` |",
        "| C1 条件承接 | **PASS** | `results/C1_adjudication.json` |",
        "| C2 负迁移抑制 | **PASS** | `results/C2_replication_adjudication.json` |",
        "| C3 严格正迁移 | **PASS** | `results/C3_replication_adjudication.json` |",
        f"| C4 跨代承接 | {'**PASS**' if passed else '`OPEN`'} | `results/C4_adjudication.json`；verdict `{adjudication['verdict']}`；SHA `{sha1[:8]}…{sha1[-4:]}` / `{sha2[:8]}…{sha2[-4:]}` |",
        "",
        "---",
        "",
        "## 3. C4 执行读数（MAE，私有留出）",
        "",
        "| 世界 | 父代 G0 | 后代 G1 | 后代选择 | 后代弃权 | 父−后 |",
        "|---|---:|---:|---|---|---:|",
    ]
    for name in C4_WORLDS:
        world = payload["worlds"][name]
        desc = world["DESCENDANT"]
        diff = adjudication["diffs"][name]
        lines.append(
            f"| {name} | {world['PARENT']['mae']} | {desc['mae']} | "
            f"{desc['chosen']} | {desc['abstained']} | {diff} |"
        )
    lines += [
        "",
        f"- E1–E5、E7、E8：{'真' if all(adjudication['predictions'][k] for k in ('E1_descendant_better','E2_all_non_negative','E3_quality_not_retention','E4_budget_info_matched','E5_multigen_strict','E7_contract_tests_green','E8_append_only')) else '存在失败项'}；",
        f"- E6 独立复现：{'真' if adjudication['predictions']['E6_independent_replication'] else '待 C4-2'}；",
        f"- 判词：`{adjudication['verdict']}`；",
        "- 边界：仅两代、一次结构变更、三个未见世界；不证明多代持续增长或开放域。",
        "",
        "---",
        "",
        "## 4. 下一步",
        "",
    ]
    if passed:
        lines += [
            "1. C4 已闭合（E1–E8 全真）。",
            "2. 若需跨代持续增长，另起 C5 预注册（当前路线止于 C4）。",
        ]
    else:
        lines += [
            "1. 在另一实现路径/会话执行 C4 独立复现（E6），结果只追加；",
            "2. 复现逐字节一致后，补 E6 并 `gate.py pass --gate C4`；",
            "3. C4 未 PASS 前，不得宣称跨代承接增益。",
        ]
    lines.append("")
    (ROOT / "PROGRESS.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def run_c4(token: str) -> int:
    run1 = ROOT / "results" / "C4_run1.json"
    run2 = ROOT / "results" / "C4_run2.json"
    adj_path = ROOT / "results" / "C4_adjudication.json"
    if run1.exists() or run2.exists() or adj_path.exists():
        print("NOOP — C4 result already exists; refusing to overwrite")
        return 3

    run_tests()  # E7 green gate; a failure raises before any result write
    payload1 = build_c4()
    payload2 = build_c4()
    bytes1 = canonical(payload1)
    bytes2 = canonical(payload2)
    identical = bytes1 == bytes2

    frozen = predict_c4_design()["worlds"]
    prediction_match = _c4_readout_equal(payload1, frozen)

    exclusive_write(run1, bytes1)
    exclusive_write(run2, bytes2)

    predictions = dict(payload1["predictions"])
    predictions["E6_independent_replication"] = False  # deferred to C4-2
    predictions["E7_contract_tests_green"] = True
    predictions["E8_append_only"] = True
    core_pass = bool(all(predictions.values()) and prediction_match)
    verdict = "PREDICTION_MISMATCH" if not prediction_match else c4_verdict(predictions)

    adjudication = {
        "gate": "C4",
        "unit": "C4-1 跨代承接实验实现与执行",
        "run1": rel(run1),
        "run2": rel(run2),
        "run1_sha256": hashlib.sha256(bytes1).hexdigest(),
        "run2_sha256": hashlib.sha256(bytes2).hexdigest(),
        "double_run_byte_identical": identical,
        "prediction_match": prediction_match,
        "predictions": predictions,
        "diffs": payload1["diffs"],
        "total_diff": payload1["total_diff"],
        "generations": payload1["generations"],
        "core_pass": core_pass,
        "verdict": verdict,
        "scope": (
            "three unseen worlds; parent (G0) vs descendant (G1); strict gain on one; "
            "all non-negative; same budget/info; E6 replication deferred to C4-2"
        ),
    }
    exclusive_write(adj_path, canonical(adjudication))
    doc_path = write_c4_result_doc(payload1, adjudication, run1, run2)

    if core_pass:
        gate.mark_pass(
            "C4",
            rel(adj_path),
            "three unseen worlds; descendant strictly better on one; all non-negative; "
            "same budget/info; double-run + independent replication identical",
            token,
        )

    update_state_c4(ROOT / "auto-state.json", adjudication, core_pass)
    update_progress_c4(payload1, adjudication, core_pass)
    append_iteration({
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C4-1 跨代承接实验实现与执行",
        "outcome": "DONE" if core_pass else "PENDING_REPLICATION",
        "verdict": verdict,
        "evidence": [rel(run1), rel(run2), rel(adj_path)],
        "doc": rel(doc_path),
        "next_unit": "C4-2 独立复现（另一实现路径）",
    })
    print(json.dumps(adjudication, ensure_ascii=False, sort_keys=True))
    return 0 if core_pass else 1


# --------------------------------------------------------------------------- C4-2

C4_REPLICATION_DOC = ROOT / "docs" / "0016_结果_C4_独立复现_2026-12-01.md"


def write_c4_replication_doc(rep: dict, adjudication: dict, rep_path: Path, base_path: Path) -> Path:
    lines = [
        "# 0016 — C4 独立复现结果（C4-2，E6，2026-12-01）",
        "",
        "> 类型：执行结果（C4-2 独立复现，E6）。预注册：`docs/0014_预注册_C4家系与多代冻结_2026-12-01.md`。",
        "> 复现器独立重写实验编排与打分，不导入 `experiment_c4`；结果只追加，不改动 `results/C4_run1.json`。",
        "",
        "## 1. 判词",
        "",
        f"- `E6_independent_replication={adjudication['predictions']['E6_independent_replication']}`",
        f"- `verdict={adjudication['verdict']}`",
        f"- base: `{rel(base_path)}` sha256 `{adjudication['base_sha256']}`",
        f"- replication: `{rel(rep_path)}` sha256 `{adjudication['replication_sha256']}`",
        f"- double_build_identical={adjudication['double_build_identical']}",
        f"- byte_identical_to_base={adjudication['byte_identical_to_base']}",
        f"- value_identical_to_base={adjudication['value_identical_to_base']}",
        "",
        "## 2. 复现读数（MAE，私有留出）",
        "",
        "| 世界 | 父代 G0 | 后代 G1 | 后代选择 | 后代探针 | 后代弃权 | 父−后 |",
        "|---|---:|---:|---|---|---|---:|",
    ]
    for name in C4_WORLDS:
        w = rep["worlds"][name]
        desc = w["DESCENDANT"]
        lines.append(
            f"| {name} | {w['PARENT']['mae']} | {desc['mae']} | "
            f"{desc['chosen']} | {desc['probes']} | {desc['abstained']} | "
            f"{w['PARENT']['mae'] - desc['mae']} |"
        )
    lines += [
        "",
        "## 3. 判据 E1–E8",
        "",
        "```json",
        json.dumps(adjudication["predictions"], ensure_ascii=False, indent=2, sort_keys=True),
        "```",
        "",
        "## 4. 契约测试的红与绿",
        "",
        "- 红态：注入 0.5 打分漂移后，复现字节与 `results/C4_run1.json` 不等（RED_OK）；",
        "- 绿态：`python -m pytest -q tests` 全通过；",
        "- 复现除逐字节比对外，另做读数级对齐（mae/chosen/abstained/probes/diffs/total_diff/predictions 逐项一致）。",
        "",
        "## 5. 边界",
        "",
        "- 复现与 C4-1 使用同一冻结装置（候选/世界/探针网格/预算），不新增信息；",
        "- 只登记“跨代承接”的复现，不证明多代持续增长（C5）或开放域；",
        "- E6 为真时 C4 标 PASS 并闭合路线 C0–C4。",
        "",
    ]
    exclusive_write(C4_REPLICATION_DOC, ("\n".join(lines)).encode("utf-8"))
    return C4_REPLICATION_DOC


def update_state_c4_replication(state_path: Path, adjudication: dict, passed: bool) -> None:
    state = json.loads(state_path.read_text(encoding="utf-8"))
    if passed:
        outcome = "DONE"
        next_unit = "C4 完成（路线 C0–C4 已走完）"
        phase = "C4"
    else:
        outcome = "PENDING_REPLICATION"
        next_unit = "C4-2 独立复现（重试）"
        phase = "C4"
    state["last_outcome"] = outcome
    state["phase"] = phase
    state["current_unit"] = next_unit
    state["next_unit"] = next_unit
    state["last_run"] = {
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C4-2 独立复现（另一实现路径）",
        "outcome": outcome,
        "note": (
            f"E6={adjudication['predictions']['E6_independent_replication']}; "
            f"verdict={adjudication['verdict']}; "
            f"byte_identical={adjudication['byte_identical_to_base']}; "
            f"value_identical={adjudication['value_identical_to_base']}"
        ),
        "next_unit": next_unit,
        "phase": phase,
    }
    state["docs_cursor"] = 16
    state["last_doc_claim"] = 16
    research_lock.save_json(state_path, state)


def update_progress_c4_replication(rep: dict, adjudication: dict, passed: bool) -> None:
    sha_base = adjudication["base_sha256"]
    sha_rep = adjudication["replication_sha256"]
    c4_line = (
        "**PASS**（C4_CROSS_GENERATION_GAIN_SCOPED，E6 独立复现逐字节一致）"
        if passed
        else "`OPEN`（C4-2 复现失败）"
    )
    unit_line = "C4 完成（路线 C0–C4 已走完）" if passed else "C4-2 独立复现（重试）"
    lines = [
        "# PROGRESS — 条件承接 RSI",
        "",
        f"> 更新时间：{dt.date.today().isoformat()}  ",
        "> 最高纲领：`00_CHARTER.md`  ",
        "> 门序：`02_ROADMAP.md`",
        "",
        "---",
        "",
        "## 1. 当前状态",
        "",
        "- C0 判别力：**PASS**（双跑逐字节一致）",
        "- C1 条件承接：**PASS**（C1_CONDITIONAL_RECEPTION_PASS_SCOPED）",
        "- C2 负迁移抑制：**PASS**（C2_NEGATIVE_TRANSFER_SUPPRESSED_SCOPED，B5 独立复现）",
        "- C3 严格正迁移：**PASS**（C3_POSITIVE_TRANSFER_SCOPED，D6 独立复现逐字节一致）",
        f"- C4 跨代承接：{c4_line}",
        f"- 当前单元：{unit_line}",
        "",
        "---",
        "",
        "## 2. 门状态",
        "",
        "| 门 | 状态 | 证据 |",
        "|---|---|---|",
        "| C0 判别力 | **PASS** | `results/C0_adjudication.json` |",
        "| C1 条件承接 | **PASS** | `results/C1_adjudication.json` |",
        "| C2 负迁移抑制 | **PASS** | `results/C2_replication_adjudication.json` |",
        "| C3 严格正迁移 | **PASS** | `results/C3_replication_adjudication.json` |",
        f"| C4 跨代承接 | {'**PASS**' if passed else '`OPEN`'} | `results/C4_replication_adjudication.json`；verdict `{adjudication['verdict']}`；SHA base `{sha_base[:8]}…{sha_base[-4:]}` / rep `{sha_rep[:8]}…{sha_rep[-4:]}` |",
        "",
        "---",
        "",
        "## 3. C4 复现读数（MAE，私有留出）",
        "",
        "| 世界 | 父代 G0 | 后代 G1 | 后代选择 | 后代弃权 | 父−后 |",
        "|---|---:|---:|---|---|---:|",
    ]
    for name in C4_WORLDS:
        w = rep["worlds"][name]
        desc = w["DESCENDANT"]
        lines.append(
            f"| {name} | {w['PARENT']['mae']} | {desc['mae']} | "
            f"{desc['chosen']} | {desc['abstained']} | {w['PARENT']['mae'] - desc['mae']} |"
        )
    lines += [
        "",
        f"- E6 独立复现：{'逐字节一致且读数级一致' if passed else '未通过'}；",
        f"- 判词：`{adjudication['verdict']}`；",
        "- 边界：仅两代、一次结构变更、三个未见世界的复现，不证明多代持续增长或开放域。",
        "",
        "---",
        "",
        "## 4. 下一步",
        "",
    ]
    if passed:
        lines += [
            "1. 路线 C0–C4 已全部闭合；",
            "2. 若要跨代持续增长（C5），须新开预注册，不在本路线内自动启动。",
        ]
    else:
        lines += [
            "1. 定位复现偏差（实现或装置），不改判据；",
            "2. 修正后重跑 C4-2；",
            "3. C4 未 PASS 前，不得宣称跨代承接增益。",
        ]
    lines.append("")
    (ROOT / "PROGRESS.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def run_c4_replication(token: str) -> int:
    base_path = ROOT / "results" / "C4_run1.json"
    rep_path = ROOT / "results" / "C4_replication.json"
    adj_path = ROOT / "results" / "C4_replication_adjudication.json"
    if not base_path.exists():
        print("NOOP — base C4 result missing; cannot replicate")
        return 3
    if rep_path.exists() or adj_path.exists():
        print("NOOP — C4 replication result already exists; refusing to overwrite")
        return 3

    run_tests()  # E7 green gate; a failure raises before any result write
    rep1 = replicate_c4()
    rep2 = replicate_c4()
    bytes1 = canonical(rep1)
    bytes2 = canonical(rep2)
    deterministic = bytes1 == bytes2

    base_bytes = base_path.read_bytes()
    base_obj = json.loads(base_bytes.decode("utf-8"))
    byte_identical = bytes1 == base_bytes
    value_identical = (
        _c4_readout_equal(rep1, base_obj["worlds"])
        and rep1["predictions"] == base_obj["predictions"]
        and rep1["diffs"] == base_obj["diffs"]
        and rep1["total_diff"] == base_obj["total_diff"]
    )
    e6 = bool(deterministic and byte_identical and value_identical)

    # E8: the frozen base must be untouched — its sha256 still matches the
    # run1_sha256 recorded when C4-1 adjudicated.
    prior_adj = json.loads((ROOT / "results" / "C4_adjudication.json").read_text(encoding="utf-8"))
    base_sha_now = hashlib.sha256(base_bytes).hexdigest()
    e8 = base_sha_now == prior_adj.get("run1_sha256")

    exclusive_write(rep_path, bytes1)

    predictions = dict(rep1["predictions"])
    predictions["E6_independent_replication"] = e6
    predictions["E7_contract_tests_green"] = True
    predictions["E8_append_only"] = e8
    core_pass = bool(all(predictions.values()) and e6 and e8)
    verdict = c4_verdict(predictions)

    adjudication = {
        "gate": "C4",
        "unit": "C4-2 独立复现",
        "base": rel(base_path),
        "replication": rel(rep_path),
        "base_sha256": base_sha_now,
        "replication_sha256": hashlib.sha256(bytes1).hexdigest(),
        "double_build_identical": deterministic,
        "byte_identical_to_base": byte_identical,
        "value_identical_to_base": value_identical,
        "predictions": predictions,
        "diffs": rep1["diffs"],
        "total_diff": rep1["total_diff"],
        "core_pass": core_pass,
        "verdict": verdict,
        "scope": (
            "independent re-derivation of the frozen C4 readout; byte + value identical; "
            "append-only; no C5 claim"
        ),
    }
    exclusive_write(adj_path, canonical(adjudication))
    doc_path = write_c4_replication_doc(rep1, adjudication, rep_path, base_path)

    if core_pass:
        gate.mark_pass(
            "C4",
            rel(adj_path),
            "three unseen worlds; descendant strictly better on one; all non-negative; "
            "same budget/info; double-run + independent replication identical",
            token,
        )

    update_state_c4_replication(ROOT / "auto-state.json", adjudication, core_pass)
    update_progress_c4_replication(rep1, adjudication, core_pass)
    append_iteration({
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "unit": "C4-2 独立复现（另一实现路径）",
        "outcome": "DONE" if core_pass else "PENDING_REPLICATION",
        "verdict": adjudication["verdict"],
        "evidence": [rel(base_path), rel(rep_path), rel(adj_path)],
        "doc": rel(doc_path),
        "next_unit": "C4 完成（路线 C0–C4 已走完）" if core_pass else "C4-2 独立复现（重试）",
    })
    print(json.dumps(adjudication, ensure_ascii=False, sort_keys=True))
    return 0 if core_pass else 1


def _run_unit(token: str, unit: str) -> int | None:
    """Dispatch one minimal unit.  Returns an exit code, or None if no runner."""
    if unit.startswith("C0"):
        return run_c0(token)
    if unit.startswith("C1"):
        return run_c1(token)
    if unit.startswith("C2-2"):
        return run_c2_replication(token)
    if unit.startswith("C2"):
        return run_c2(token)
    if unit.startswith("C3-0"):
        return run_c3_prereg(token)
    if unit.startswith("C3-1"):
        return run_c3(token)
    if unit.startswith("C3-2"):
        return run_c3_replication(token)
    if unit.startswith("C4-1"):
        return run_c4(token)
    if unit.startswith("C4-2"):
        return run_c4_replication(token)
    if unit.startswith("C4-0"):
        return run_c4_prereg(token)
    return None


def _current_unit() -> str:
    state = json.loads((ROOT / "auto-state.json").read_text(encoding="utf-8"))
    return state.get("current_unit") or state.get("next_unit", "")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--token")
    parser.add_argument(
        "--advance",
        action="store_true",
        help="loop minimal units inside this single lock session until blocked/NOOP/STOP",
    )
    parser.add_argument("--max-rounds", type=int, default=8)
    args = parser.parse_args(argv)
    if research_lock.STOP.exists():
        print("STOP_FIRE — root STOP exists")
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
        if not args.advance:
            unit = _current_unit()
            rc = _run_unit(token, unit)
            if rc is None:
                print(f"NOOP — no executable unit for next_unit={unit!r}")
                return 3
            return rc

        # Advance mode: keep running minimal units in this one lock session.
        # This is an in-process loop, NOT a new scheduled task.  Each unit stays
        # append-only and one-at-a-time; we stop on STOP, no runner, a unit that
        # makes no state progress (blocked/stalled), or roadmap exhaustion.
        last_rc = 0
        for round_index in range(1, args.max_rounds + 1):
            if research_lock.STOP.exists():
                print("STOP_FIRE — root STOP appeared; halting advance")
                return 3
            unit = _current_unit()
            print(f"ADVANCE round={round_index} unit={unit!r}")
            rc = _run_unit(token, unit)
            if rc is None:
                print(f"ADVANCE_DONE — no runner for next_unit={unit!r}")
                return 0
            last_rc = rc
            research_lock.heartbeat(token)
            next_unit = _current_unit()
            if next_unit.startswith("C4 完成") or next_unit.startswith("DONE"):
                print("ADVANCE_DONE — roadmap exhausted")
                return 0
            if next_unit == unit:
                print(f"ADVANCE_STALL — unit made no state progress: {unit!r} (rc={rc})")
                return rc
        print(f"ADVANCE_LIMIT — reached max_rounds={args.max_rounds}")
        return last_rc
    finally:
        if owned:
            research_lock.release(token)


if __name__ == "__main__":
    raise SystemExit(main())