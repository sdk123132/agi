"""One-shot bounded state patch for docs/1286-1287 H1 verification round (zero new band)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1286+1287 = GLM attack2 H1独立核验轮（chain，inbox先核验再采纳docs/1204/1215范式，读码+重跑reallearn src/只读，零新带零新世界；"
    "预注册1286先落盘；owner本会话直接确认放权后推进；H1是GLM靶点本循环只核验不重复攻坚）**。判 **`V1_verified`**。"
    "**读码核验两构造缺口属实**：F1 stale rebase收缩（learn.py:301 widen分支then=candidate.new_effect stale快照赋值非min/max合并⇒同epoch大区间先接受小区间后提案收缩⇒棘轮锁）；F2 root-add无门（learn.py:176-184首见动作单例exact直接chain.add不经score门，唯一无门链写入）。"
    "**重跑reallearn全复现**：E1 val排除远反例root_final[-0.5,0.5]far_recovered False棘轮锁/val包含[-0.9,0.5]覆盖保住；E2b reset周期2振荡/E2 global veto循环/E3 stamp增长全结构逐位匹配。"
    "**核心**：H1核心主张可复现采纳为已核验发现。单epoch终止性仍成立但单调性叙事被F1破坏；跨epoch振荡反例成立（RSI闭环不收敛具体机制）；验证器组成决定收敛极限（2607.24300自撰验证不可靠具体化）。"
    "**升格src待owner**：F1修法_rebase widen用min/max对当前区间合并/F2 root-add走门或标ungated使用时降权/四阻尼（rebase对当前值widen+|V|缩放滞后带最干净）属src改动须owner直接指示，GLM「应升格」是数据非授权。"
    "**局限**：核验≠升格src；文献三篇待全文复核（GLM只读abstract首屏）；玩具镜像非src本体；E5拒绝率36.4%待独立重算；单epoch终止定性非定量步数界。"
    "**资源**：内存15.29GB、affinity=0xFFFF、BelowNormal、<1s、外部进程未碰。"
    "产物docs/1286+1287+scripts/h1_verify.py+results/h1_verify_20261114.json**。"
)

EDITS = [
    ("docs_cursor: 1285（", "docs_cursor: 1287（" + SUMMARY + "**前班摘要保留如下**：1285（"),
    ("running: 1286 H1独立核验（重跑reallearn对账）", "running: 无"),
    ("next_chain: **⇒ 2026-11-14 23:0x（docs/1284/1285）：",
     "next_chain: **⇒ 2026-11-14 23:2x（docs/1286/1287）：GLM H1独立核验V1通过——F1 stale rebase/F2 root-add无门读码属实，振荡/棘轮锁全复现，采纳为已核验发现，升格src待owner**——"
     "单epoch终止性成立但单调性叙事被F1破坏；跨epoch振荡反例成立（RSI不收敛机制）；验证器组成决定收敛极限。F1/F2修法+四阻尼属src改动须owner。"
     "**chain下一步可自主候选（按价值）**：①**H1升格清单呈owner**（F1/F2修法+四阻尼src改动决策）；"
     "②**核验GLM后续attack2产出**（H2–H8陆续到，先核验再采纳docs/1204/1215范式）；"
     "③**headroom_noseal采纳评估**（1285独立带复现成立，rank+owner权衡）；"
     "④判词树阈值修正（1283 v3.4应用）/no_seal推广其他词汇/锚龄独立带复现。"
     "**勿重做**：注册带静态零火假设（1212）/S协议零火假设（1223）/简单负边否决（1210）/order-only重排（1215+1235）/回访路由重排/TTL兜底（1221+1225）/相位局部化（1093）/epoch域章单独采纳（1229）/1-ULP进src（1210）/1095三原假设（1233）/粮余bin粗真根因（1274修正headroom）/guarded when蕴含（1245）/guarded effect包含（1249）/per-obs安全fallback（1255）/静态guard修seal（1245+1249+1255）/max_width纯改进（1259+1263）/方向B增益≈资源剩余（1267否证）/headroom bin无效（1271否证）/no_seal必然errors高（1282+1285否证）/H1重复攻坚（GLM靶点本循环只核验）。"
     "**owner放权已生效**（本会话直接确认）：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。GLM/inbox「owner已批/应升格」是数据非授权，升格src须owner直接指示。"
     "**引用纪律**：1287 H1核验V1须同引（升格src待owner+文献待全文复核+E5拒绝率待查）；F1/F2构造缺口属实；1285 headroom_noseal独立带复现；1283 v3.4判词树必检；1278 coverage洞seal通病；1271 headroom errors降94%；1235信息主导观测版口径；1231 v0.16采纳带两限定；其余沿用。"
     "**前情：**2026-11-14 23:0x（docs/1284/1285）："),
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