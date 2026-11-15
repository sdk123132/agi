"""One-shot bounded state patch for docs/1277-1278 round (zero new band)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1277+1278 = headroom coverage洞机制诊断轮（chain，scripts层复用1271 headroom装置+1241 lost分类src/未改，零新带复用Stage6/6b；"
    "预注册1277先落盘；owner本会话直接确认放权后推进）**。判 **`D1_seal_carve_dominant`（两带C2_frac=1.000）**。"
    "**headroom lost转移分类**：stage6 n_lost1079/stage6b n_lost51，两带100%C2_seal_carve（C1headroom超界0/C3其他缺失0/C4异常0）；carve_blocked_gt0全中；headroom claims exceptions25/11。"
    "**核心**：headroom coverage洞同1241机制（seal carve）非headroom特有；C1=0证headroom bin覆盖完整无特有问题⇒headroom bin是纯改进（errors降94%），coverage塌是seal通病（任何specific子边carve父边留洞）。"
    "**修复方向**：修seal张力惠及所有specific子边改进（headroom+细化粮余+未来词汇）；1255三静态条件否证须新机制（fit证据覆盖/子边when设计/接受no_seal代价）。headroom采纳：接受seal coverage代价errors降94%主收益或等seal修复两全。"
    "**局限**：两带本装置；stage6b小样本51；诊断非修复；headroom纯改进本装置。"
    "**资源**：内存15.67GB、workers4、affinity=0xFFFF、BelowNormal、56.2s、外部进程未碰。"
    "产物docs/1277+1278+scripts/headroom_coverage_diag.py+results/headroom_coverage_diag_20261114.json**。"
)

EDITS = [
    ("docs_cursor: 1276（", "docs_cursor: 1278（" + SUMMARY + "**前班摘要保留如下**：1276（"),
    ("running: 1277 headroom coverage洞诊断（两带，workers4）", "running: 无"),
    ("next_chain: **⇒ 2026-11-14 21:0x（docs/1274）：",
     "next_chain: **⇒ 2026-11-14 21:2x（docs/1277/1278）：headroom coverage洞D1 seal carve两带100%（同1241机制非headroom特有），headroom纯改进coverage是seal通病**——"
     "C1headroom超界0证bin覆盖完整；coverage塌完全是seal carve通病。修seal惠及所有词汇扩展。headroom采纳errors降94%主收益+coverage塌seal通病非缺陷。"
     "**chain下一步可自主候选（按价值）**：①**seal修复新机制**（最高价值惠及headroom+所有词汇扩展：fit时确保证据覆盖/子边when设计覆盖父边区域/接受no_seal代价权衡，1255三静态条件否证后须新思路）；"
     "②**headroom bin采纳评估**（errors降94%主收益+coverage塌seal通病，owner权衡接受代价或等seal修复）；"
     "③**headroom bin独立带复现**（硬规则3：1271 Stage6/6b两带须新独立带复现errors降94%）；"
     "④**headroom bin+max_width交互**（headroom已width不增，max_width放宽是否进一步降errors）；⑤锚龄独立带复现/Ring2/Ring3。"
     "**勿重做**：注册带静态零火假设（1212）/S协议零火假设（1223）/简单负边否决（1210）/order-only重排（1215+1235）/回访路由重排/TTL兜底（1221+1225）/相位局部化（1093）/epoch域章单独采纳（1229）/1-ULP进src（1210）/1095三原假设（1233）/粮余bin粗真根因（1274修正headroom）/coverage塌粮余超界（1241）/guarded when蕴含（1245）/guarded effect包含（1249）/per-obs安全fallback（1255）/安全条件修seal（1245+1249+1255）/max_width纯改进（1259+1263）/max_width有Pareto拐点（1263）/方向B增益≈资源剩余（1267否证）/headroom bin无效（1271否证）/headroom coverage特有缺陷（1278否证是seal通病）。"
     "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
     "**引用纪律**：1278 headroom coverage洞seal carve须同引（同1241非headroom特有）；headroom纯改进coverage是seal通病；1271 errors降94%；1255三静态条件否证；1274粮余→headroom更正；1263 max_width无拐点；1229两带不一致；1235信息主导观测版口径；1231 v0.16采纳带两限定；其余沿用。"
     "**前情：**2026-11-14 21:0x（docs/1274）："),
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