"""One-shot bounded state patch for docs/1254-1255 round (zero new band)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1254+1255 = per-obs动态seal实验轮（chain，scripts层SafeFallbackChain subclass覆写predict/copy src/未改，零新带复用Stage6/6b日志；"
    "预注册1254先落盘；owner本会话直接确认放权后推进）**。判词树机械V1_perobs_repairs（cov_ratio1.0/err_ratio1.0）**但实质no_effect（perobs≡baseline coverage未恢复）**——标签局限如实披露。"
    "**三臂**：stage6/stage6b perobs_fallback与baseline逐字段全同（457/2368、523/3073，carves55/44同）。诊断（_diag_perobs）：subclass生效，stage6 matching空+carved parents obs1248个但**safe=0**（无applicable子边作安全参照）。"
    "**核心第三静态条件否证**：per-obs安全fallback条件「父contains applicable子」永不满足——洞区域子边when也不满足（1241子边更specific）⇒无applicable子⇒无安全参照⇒fallback不触发。"
    "三方向均否证：1245when蕴含退化no_seal/1249effect包含更糟/1255per-obs安全fallback no_effect⇒**seal carve coverage洞无法用安全条件回退父边修复，须放弃carve（no_seal接受errors代价）或新机制（fit证据覆盖/子边when设计）**。"
    "**判词树设计缺陷**：V1未排除perobs≡baseline情形，事后披露不改原文（硬规则4）；数据读数优先标签。"
    "**资源**：内存10.83GB、workers4、affinity=0xFFFF、BelowNormal、98.1s、外部进程未碰。"
    "产物docs/1254+1255+scripts/seal_perobs_experiment.py+scripts/_diag_perobs.py+results/seal_perobs_20261114.json**。"
)

EDITS = [
    ("docs_cursor: 1253（", "docs_cursor: 1255（" + SUMMARY + "**前班摘要保留如下**：1253（"),
    ("running: 1254 per-obs动态seal实验（三臂两带，workers4）", "running: 无"),
    ("next_chain: **⇒ 2026-11-14 18:4x（docs/1248/1249）：",
     "next_chain: **⇒ 2026-11-14 19:4x（docs/1254/1255）：per-obs安全fallback永不满足（no_effect实质），第三静态条件否证，seal修复须放弃carve或新机制**——"
     "perobs≡baseline（cov_ratio1.0），诊断stage6洞obs1248但safe=0（洞区域无applicable子边作安全参照）。三方向均否证（1245when蕴含/1249effect包含/1255per-obs）⇒seal coverage洞无法用安全条件回退修复。"
     "1233→1237→1241→1245→1249→1255闭环：seal张力定论（carve保accuracy伤coverage且洞不可安全回退）。成文以v8(docs/1199)为权威版不变。"
     "**chain下一步可自主候选（按价值）**：①**seal修复方向收口评估**（最高价值：三静态条件否证⇒建议收口安全条件修seal方向；若需coverage接受no_seal代价stage6 errors+35%换coverage+53%或细化bin采纳权衡，须owner决定方向）；"
     "②**细化bin采纳权衡**（errors大降79%/57%是主收益coverage塌副作用，若owner接受coverage代价细化bin可采纳须两带errors稳健）；"
     "③**新机制探索**（fit时确保证据覆盖/子边when设计覆盖父边区域，比predict安全条件更根本）；"
     "④forage增益建模为资源剩余函数（1095方向B比bin/seal更根本，备选）；⑤锚龄独立带复现/Ring2/Ring3/核验GLM后续。"
     "**勿重做**：注册带静态零火假设（1212）/S协议零火假设（1223）/简单负边否决（1210）/order-only重排（1215+1235）/回访路由重排/TTL兜底（1221+1225）/相位局部化（1093）/epoch域章单独采纳（1229）/1-ULP进src（1210）/1095三原假设（1233）/粮余bin粗（1237细化对症）/coverage塌粮余超界（1241 C1=0）/coverage塌其他条件缺失（1241 C3=0）/guarded when蕴含（1245）/guarded effect包含（1249）/per-obs安全fallback静态条件（1255 safe=0）/安全条件修seal（1245+1249+1255三否证）。"
     "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
     "**引用纪律**：1255判词V1标签是设计缺陷实质no_effect须同引；三静态条件否证；seal修复须放弃carve或新机制；1249 effect guard否证；1245 seal修复带依赖；1241诊断≠修复有效；1237 errors大降稳健coverage带依赖；1229两带不一致；1235信息主导观测版口径；1231 v0.16采纳带两限定；其余沿用。"
     "**前情：**2026-11-14 18:4x（docs/1248/1249）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (cursor/running/next_chain)")
t2 = F.read_text(encoding="utf-8")
print("cursor:", re.search(r"^docs_cursor:\s*(\d+)", t2, re.M).group(1))
print("running:", re.search(r"^running:\s*(\S+)", t2, re.M).group(1))