"""docs/519: the seven pending decisions, written as executable patches (nothing applied).

Every round since docs/469 has produced evidence; seven decisions have been waiting on the
owner and are restated in the state file as one line each. This turns them into a machine-
readable sheet: target file, exact change, evidence, risk, rollback. No file is touched.

output: results/decision_sheet_20261115.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, "results")

ITEMS = [
    {"id": "D1", "title": "撤销 469/471 的\"按出生点分档开 P3\"提案",
     "targets": ["docs/469", "docs/471", "configs/policy_axisA_v7.json#per_family.sparse_short6"],
     "patch": "在 469/471 顶部加一行\"本提案已被 477/479/480 否证，见 493 §4\"；v7 不加子群字段",
     "evidence": ["477（好格子 +0.061）", "479（中间格 +0.227）", "480（机制：用完就走）"],
     "risk": "若分档其实有用，会少拿一档收益——但 477/479 已显示分档会切掉峰值",
     "rollback": "删那一行即可；v7 本来就没改"},
    {"id": "D2", "title": "475 §4 判据更正：G1b 是流行率，不是装置门",
     "targets": ["docs/475"],
     "patch": "把 474 的\"不可判（触发漂移）\"在更正文档里重读为按 M1 判；不改 474 原文",
     "evidence": ["475（触发率随密度漂 0.000–0.219）", "473/474 数据（+1.23pp，CI [+0.67,+1.80]pp）"],
     "risk": "放宽了一个门；但它本来就不是装置门（G1a 已在 474 通过 0.2512）",
     "rollback": "保留 474 的原文判决即可"},
    {"id": "D3", "title": "`sparse_8` 明令不入族内采纳表",
     "targets": ["configs/policy_axisA_v7.json#per_family.sparse_8"],
     "patch": "status 由\"direction negative (2 blocks)\"改为\"below the gate (31 blocks, -0.020)\"，plan_full_lo 保持 false",
     "evidence": ["486（−0.01966，CI [−0.042,+0.003]）", "484（好出生点 −0.059）"],
     "risk": "无——开关本来就是 false，只改描述",
     "rollback": "改回 v7 原字符串"},
    {"id": "D4", "title": "`sparse_short6` 效应量口径改为 +0.13",
     "targets": ["configs/policy_axisA_v7.json#per_family.sparse_short6", "docs/371 的引用处"],
     "patch": "evidence 改为\"502+506, 62 blocks, +0.130, CI [0.114,0.147]\"；371 标注\"6 块、点估计偏低、未被否证\"",
     "evidence": ["502（+0.14037）", "506（+0.12172）", "507（合并 +0.13029，CI [0.114,0.147]）"],
     "risk": "把效应量说大了；但 371 的 0.0872 与合并值差 z=1.62，未达否证，属精度升级",
     "rollback": "恢复 371 的字符串"},
    {"id": "D5", "title": "写 v8（证据/状态追上 31 块，开关不变）",
     "targets": ["configs/policy_axisA_v8.json（新建）"],
     "patch": "照 docs/512 §4 的五行写；verdict_vocabulary 与 ceiling_rule 原样继承",
     "evidence": ["512 的漂移表（5/5 过期）"],
     "risk": "低——不改任何开关，只改描述；但配置文件变更仍属口径",
     "rollback": "删 v8，v7 仍是活配置"},
    {"id": "D6", "title": "新结果带 `verdict` 字段 + `verdict_index.py` 扩 PATTERNS",
     "targets": ["scripts/*（结果写出处）", "scripts/verdict_index.py"],
     "patch": "blocks 文件写出时加 `verdict = verdict.word(...)`；PATTERNS 加 `*_blocks_*.json`",
     "evidence": ["513（13/13 无 verdict 字段；索引看不见这条线）"],
     "risk": "改脚本公共行为 → 需零漂移复核（≥40 命 digest 不变）",
     "rollback": "去掉字段与模式项；索引回到旧行为"},
    {"id": "D7", "title": "是否注册新族以定半径拐点",
     "targets": ["src/viability_agi/perturbations.py（新增家族）"],
     "patch": "若批：加 sense_mid（半径 4.5/5.0/5.5 中的一档，24×25 或 6×50）",
     "evidence": ["516（半径 4.0≈2.5，6.0 起跳）", "518（24×25 行 r2.5 −0.090 / r6.0 −0.049）"],
     "risk": "新增世界定义 = 改引擎/世界，且只影响曲线形状，不改变采纳口径",
     "rollback": "不注册；网格停在注册表上限"},
]


def main() -> int:
    out_path = os.path.join(R, "decision_sheet_20261115.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    out = {"registry": "docs/519", "items": ITEMS,
           "note": "nothing applied; each patch is text-only unless stated (D6 touches scripts)"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for it in ITEMS:
        print("%s | %s | targets=%d | %s" % (it["id"], it["title"], len(it["targets"]),
                                             it["risk"][:40]))
    print("items %d" % len(ITEMS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
