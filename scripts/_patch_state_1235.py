"""One-shot bounded state patch for docs/1234-1235 round."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1234+1235 = T1失败分类独立核验轮（主线，scripts层离线读GLM T1产物src/未改，零新带；"
    "预注册1234先落盘；owner本会话直接确认放权后推进；inbox先核验再采纳1204范式）**。判 **`V1_info_failure_dominant`**+**`R1_verification_replicates`**（独立重算362/362=100%复现GLM分类）。"
    "**362死命（hf_surv=0）独立重算**：pure_info220（60.77%）/mixed127（35.08%）/all_eaten14/late_only1/**pure_search0**。agree362/362=100%。"
    "**核心科学问题答案**：信息失败主导（60.8%关键食物从未发现，搜索失败0）⇒信息重要；funnel蒸馏（只用已发现信息）价值上界受限（pure_info60.8%换序够不着，与1215一致）。"
    "**机制深化**：info_never关键食物2620个x中位12.87（远离出生点2,2）；pure_info命mean_rest_frac0.496（约50%时间rest探索腿不足）⇒改进方向应是探索策略（增远处覆盖）非路由重排。"
    "**两次自我更正**：①基数v1用hf_surv=1且obs=0（125命）错→修正hf_surv=0（362命GLM in362同基数）；②late归类v2把info+late归mixed错→读GLM life_class源码修正（late只加旗标不影响pure_info，只看search vs info）⇒v3 100%复现。v1/v2产物保留。"
    "**局限**：观测版口径I1无噪声/I2无限算力/I3hazard全知非信息论不可行证明；信息主导≠funnel无用（mixed/all_eaten39%或有价值）；探索腿不足是相关观察因果待验证。"
    "**资源**：内存9.54GB、单进程、affinity=0xFFFF、BelowNormal、外部GLM避让。"
    "产物docs/1234+1235+scripts/t1_verify_diag.py+results/t1_verify_diag_20261114_v3.json（v1/v2保留）**。"
)

EDITS = [
    ("docs_cursor: 1233（", "docs_cursor: 1235（" + SUMMARY + "**前班摘要保留如下**：1233（"),
    ("running: 1234 T1失败分类独立核验（离线读GLM产物零新带）", "running: 无"),
    ("next_algorithm: **⇒ 2026-11-14 16:2x（docs/1230/1231）：",
     "next_algorithm: **⇒ 2026-11-14 16:4x（docs/1234/1235）：T1失败分类独立核验100%复现，信息失败主导60.8%搜索失败0**——"
    "核心科学问题答案：信息重要（关键食物从未发现主导），funnel蒸馏价值上界受限（pure_info60.8%换序够不着）。"
    "机制：info_never食物x中位12.87远离出生点+pure_info命rest_frac0.496探索腿不足⇒改进方向探索策略（增远处覆盖）非路由重排。"
    "**下一步可自主候选（按价值）**：①**探索策略改进实验**（信息失败主导⇒增远处覆盖，新预注册+新带先grep核空闲，测探索腿增加是否降信息失败提存活，「更好」真靶点）；"
    "②**funnel价值上界量化**（对mixed/all_eaten39%命离线测funnel可捕获slack，给funnel新带实验效应量先验）；"
    "③**harvest_chain_funnel新带实验**（cron优先②，6000000/6100000，须先有探索改进或funnel上界输入，离线100%≠在线兑现，fullinfo口径两带复现）；"
    "④**v0.16采纳后监测**（short6薄/捕获率递减）；⑤T2死因终局解剖（85死命守着粮饿死，recon_lives_full per-step）。"
    "**勿重做**：short6第四带/sparse_8观测触发器轮/p_body oracle口径有空间前置/世界指纹硬版本语义/order-only重排（1215五门全灭+1235信息主导）/回访路由重排/注册带静态零火假设（1212证伪）/S协议零火假设（1223）/TTL兜底（1221+1225收口）/相位局部化（1093失败）/epoch域章单独采纳（1229种子依赖）/1-ULP进src（1210无增益）。"
    "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
    "**前情：**2026-11-14 16:2x（docs/1230/1231）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (cursor/running/next_algorithm); band lines untouched (zero new band)")
t2 = F.read_text(encoding="utf-8")
print("cursor:", re.search(r"^docs_cursor:\s*(\d+)", t2, re.M).group(1))
print("running:", re.search(r"^running:\s*(\S+)", t2, re.M).group(1))