# -*- coding: utf-8 -*-
"""auto-state running/band_cursor/docs_cursor in-flight update #2.

W5S/W5T closed (1572/1573); W5SR (1574) + W5P (1575) launched.  Updates
running field; prepends consumed band note to band_cursor; docs_cursor
bumped to 1573 (result docs landed; 1574/1575 preregs landed too ->
cursor 1575).
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "auto-state-agi.md"

RUNNING_NEW = (
    "running: **W5SR 第三带复现（docs/1574，σ=0.05+passive=0.5，带 2425000/"
    "2426000/2427000 各 900 命）+ W5P 单旋钮世界（docs/1575，σ=0.05+passive=1.0，"
    "带 2428000/2431000/2432000 + 2433000/2434000/2436000 各 900 命）——"
    "ZCode 侧班 2026-11-17 07:1x 起，唯一写入者；预注册 1574/1575 先落盘，"
    "H8 双树 15/15 GREEN（results/w5sr_h8_schema_1574.json、results/"
    "w5p_h8_schema_1575.json）。已收口：W5S 判 W5S_J1_strict_two_bands"
    "（docs/1572，主端点三门 σ=0.05 两带严格达标）+ W5T 判 W5T_above"
    "（docs/1573，v2 权威）。**\n"
)

text = P.read_text(encoding="utf-8")
lines = text.split("\n")
n_running = n_band = n_cursor = 0
for i, ln in enumerate(lines):
    if ln.startswith("running:"):
        lines[i] = RUNNING_NEW.rstrip("\n")
        n_running += 1
    elif ln.startswith("band_cursor:") and "W5SR/W5P 实跑消耗" not in ln:
        lines[i] = ln.replace(
            "**2026-11-17 ZCode 侧班新登记",
            "**2026-11-17 ZCode 侧班实跑消耗（07:1x）**：2416000–2418999+"
            "2419000–2422999 各 900×3 命（1570 W5S Band A/B，逐位产物已落）"
            "+ 2423000–2424999 各 80 命（1571 W5T）；W5U 条件未触发（1570 判 "
            "strict，规则正确不触发）→ 其预留段改登记：2425000–2427999（1574 "
            "W5SR）+ 2428000–2432000、2433000–2434000、2436000–2436999"
            "（1575 W5P；2435000 弃用避 docs/775 区间子串）。前批登记：",
            1)
        n_band += 1
    elif ln.startswith("docs_cursor:"):
        # bump the leading cursor number 1569 -> 1575 (first occurrence only)
        idx = ln.find("1569")
        if idx != -1:
            lines[i] = ln[:idx] + "1575" + ln[idx + 4:]
            n_cursor += 1
assert n_running == 1, n_running
assert n_band == 1, n_band
assert n_cursor == 1, n_cursor
P.write_text("\n".join(lines), encoding="utf-8")
print("updated running + band_cursor + docs_cursor(1575)")
