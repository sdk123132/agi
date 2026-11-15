"""One-shot bounded state patch for docs/1281-1282 round (zero new band)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1281+1282 = headroom_noseal修复coverage洞轮（chain，scripts层NoSealChain subclass+headroom词汇src/未改，零新带复用Stage6/6b；"
    "预注册1281先落盘；owner本会话直接确认放权后推进）**。判词树R4_mixed（stage6 R1/stage6b R3 ceiling）**实质headroom_noseal可行修复路径**。"
    "**三臂**：stage6 headroom_noseal err174/cov3616（cov_ratio1.537完全恢复/errors比full baseline2164低92%）/width9524（+22%）；stage6b err92/cov3091（ceiling保持）/width7973（+1.6%）。"
    "**关键对照full_noseal err2219/1229**（无headroom时no_seal errors极高）vs headroom_noseal174/92（低12.8×/13.4×）⇒**headroom谓词使no_seal可行**（精确谓词替代carve保accuracy）。"
    "**核心**：放弃carve路径成立——1255三静态guard修seal否证后新解：no_seal+headroom精确谓词⇒coverage完全恢复+errors仍低92%。修seal张力可行路径不是修carve而是放弃carve+精确谓词。"
    "**判词标签局限**：stage6b R3是ceiling非修复失败（coverage本就保持errors92极低）；树未设ceiling分支数据读数优先。"
    "**局限**：errors略升（117→174/74→92）换coverage恢复；width略增22%/1.6%远小max_width；本装置两带须独立带复现；修复≠采纳。"
    "**资源**：内存15.54GB、workers4、affinity=0xFFFF、BelowNormal、51.5s、外部进程未碰。"
    "产物docs/1281+1282+scripts/headroom_noseal_experiment.py+results/headroom_noseal_20261114.json**。"
)

EDITS = [
    ("docs_cursor: 1280（", "docs_cursor: 1282（" + SUMMARY + "**前班摘要保留如下**：1280（"),
    ("running: 1281 headroom no_seal修复实验（三臂两带，workers4）", "running: 无"),
    ("next_chain: **⇒ 2026-11-14 21:2x（docs/1277/1278）：",
     "next_chain: **⇒ 2026-11-14 22:5x（docs/1281/1282）：headroom_noseal可行修复——放弃carve+headroom精确谓词⇒coverage完全恢复+errors仍低92%（headroom谓词使no_seal可行，比full_noseal低12–13×）**——"
     "1255三静态guard否证后新解：修seal张力不是修carve而是放弃carve+精确谓词。stage6 coverage2352→3616完全恢复errors174（比full baseline低92%）；stage6b ceiling保持errors92。width仅增22%/1.6%。"
     "**chain下一步可自主候选（按价值）**：①**headroom_noseal独立带复现**（硬规则3：新独立带验coverage恢复+errors低92%）；"
     "②**headroom_noseal采纳评估**（chain过拟合修复配置headroom bin+no_seal，rank评估+owner权衡errors略升换coverage完全恢复）；"
     "③**no_seal推广其他词汇**（细化粮余+headroom联合是否也使no_seal可行）；"
     "④headroom bin+max_width交互/锚龄独立带复现/Ring2/Ring3。"
     "**勿重做**：注册带静态零火假设（1212）/S协议零火假设（1223）/简单负边否决（1210）/order-only重排（1215+1235）/回访路由重排/TTL兜底（1221+1225）/相位局部化（1093）/epoch域章单独采纳（1229）/1-ULP进src（1210）/1095三原假设（1233）/粮余bin粗真根因（1274修正headroom）/guarded when蕴含（1245）/guarded effect包含（1249）/per-obs安全fallback（1255）/静态guard修seal（1245+1249+1255否证）/max_width纯改进（1259+1263）/方向B增益≈资源剩余（1267否证）/headroom bin无效（1271否证）/headroom coverage特有缺陷（1278否证seal通病）/no_seal必然errors高（1282 headroom使no_seal可行否证）。"
     "**owner放权已生效**（本会话直接确认）：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
     "**引用纪律**：1282 headroom_noseal可行修复须同引（errors略升换coverage恢复+本装置+修复≠采纳）；headroom谓词使no_seal可行；1278 coverage洞seal通病；1271 headroom errors降94%；1255三静态条件否证；1274粮余→headroom更正；1235信息主导观测版口径；1231 v0.16采纳带两限定；其余沿用。"
     "**前情：**2026-11-14 21:2x（docs/1277/1278）："),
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