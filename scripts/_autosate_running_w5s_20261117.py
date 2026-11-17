# -*- coding: utf-8 -*-
"""auto-state running/band_cursor in-flight update for docs/1570+1571.

Replaces the `running:` line and prepends the new band registration to the
`band_cursor:` line (single-writer: this overnight session).  No other
field touched; file re-written as UTF-8.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "auto-state-agi.md"

RUNNING_NEW = (
    "running: **W5S 大样本严格确证（docs/1570，σ=0.05 固定世界两带各 2700 命，"
    "带段 2416000/2417000/2418000 + 2419000/2421000/2422000，CP 一侧 95% 上界 "
    "严格 1e-4 判据）+ W5T σ=0.02 剂量-响应补全探针（docs/1571，带段 2423000/"
    "2424000 各 80 命，1570 收口后执行）——ZCode 侧班 2026-11-17 06:1x 起，"
    "唯一写入者；预注册 1570/1571 先落盘后执行，判词树 H8 14/14 GREEN"
    "（results/w5s_w5t_h8_schema_1570.json）；产物 results/d7_w5s_strict_cert_"
    "1570.json / d7_w5t_sigma002_1571.json（只追加）。**\n"
)

BAND_PREPEND = (
    "**2026-11-17 ZCode 侧班新登记（1570/1571，三查全过：auto-state 零命中/"
    "results 文件名零命中/docs 内容零命中，06:0x-06:1x 实测）**："
    "2416000–2418999（1570 W5S Band A，3 段 × 900 命）+ "
    "2419000–2422999（1570 W5S Band B，3 段 × 900 命）+ "
    "2423000–2424999（1571 W5T，2 段 × 80 命）；"
    "**条件预留**：2425000–2428999 + 2431000–2432999（1571 头部条件执行规则 "
    "W5U，仅 1570 判词 ∈ {J1_point_only, J2_pooled_strict, rate_floor_above} "
    "时启用）。前批："
)

text = P.read_text(encoding="utf-8")
lines = text.split("\n")
n_running = n_band = 0
for i, ln in enumerate(lines):
    if ln.startswith("running:"):
        lines[i] = RUNNING_NEW.rstrip("\n")
        n_running += 1
    elif ln.startswith("band_cursor:"):
        rest = ln[len("band_cursor:"):]
        lines[i] = "band_cursor:" + " " + BAND_PREPEND + rest.lstrip()
        n_band += 1
assert n_running == 1, f"running lines matched: {n_running}"
assert n_band == 1, f"band_cursor lines matched: {n_band}"
P.write_text("\n".join(lines), encoding="utf-8")
print("updated running + band_cursor; file lines:", len(lines))
