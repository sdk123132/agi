"""One-shot bounded state patch for docs/1238-1239 round."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1238+1239 = 探索策略改进实验轮（主线，scripts层frontier_horizon_mult/harvest_first既有参数src/未改，新独立带6200000/6300000避开funnel预留；"
    "预注册1238先落盘；owner本会话直接确认放权后推进）**。判 **`harvest_first_critical_replicated`**（两带确立）+**`explore_enhancement_no_benefit`**+1235探索不足假设否证。"
    "**四臂base(v0.16 hf=True)/nf10(hf=False mult1.0)/nf15(mult1.5)/nf20(mult2.0)**：base alive26/21，nf10 alive4/2（解除harvest_first暴跌−22/−19 CI下界<0两带确立），nf15/nf20 alive0–1（探索增强无益有害）。disc几乎不变（覆盖率已0.91）。"
    "**核心**：①harvest_first是p_body knife-edge存活关键（非压制探索的坏机制）②探索增强p_body无益有害（预算紧+覆盖ceiling）③1235「探索腿不足致信息失败」假设否证——信息失败真因是预算/路由锁死（1215的461/533）非探索倾向，rest_frac高是节能适应。"
    "**自我更正v1**：三臂均hf=True下变mult⇒全同（param_effective=False），读码发现harvest_first强制front_target=None压制mult⇒v2四臂隔离（先解除hf再测mult），v1保留。教训：参数干预须先读码确认该配置下真生效。"
    "**局限**：p_body本装置不推广预算宽松世界；探索无益是ceiling+预算；harvest_first关键≠不可改进。"
    "**资源**：内存8.25GB、workers4、affinity=0xFFFF、BelowNormal、3.2s/带、外部进程未碰。"
    "产物docs/1238+1239+scripts/explore_horizon_experiment.py+results/explore_horizon_{6200000,6300000}_20261114_v2.json（v1保留）**。"
)

BAND_APPEND = (
    " || **新增 6200000–6200079 + 6300000–6300079 = docs/1238+1239 探索策略改进实验"
    "（2026-11-14 17:2x，主线轴；开轮前grep内容级核实non-hash hits=0，避开funnel预留6000000/6100000；"
    "**harvest_first解除存活暴跌−22/−19两带确立+探索增强无益⇒1235探索不足假设否证**；每带80种子×4臂base/nf10/nf15/nf20，p_body）**"
)

EDITS = [
    ("docs_cursor: 1237（", "docs_cursor: 1239（" + SUMMARY + "**前班摘要保留如下**：1237（"),
    ("running: 1238 探索策略改进实验（带6200000/6300000，workers4）", "running: 无"),
    ("开轮前必须解析产物登记核实，不得采信本行注记。",
     "开轮前必须解析产物登记核实，不得采信本行注记。" + BAND_APPEND),
    ("next_algorithm: **⇒ 2026-11-14 16:4x（docs/1234/1235）：",
     "next_algorithm: **⇒ 2026-11-14 17:2x（docs/1238/1239）：探索增强p_body无益有害，harvest_first是存活关键两带确立，1235探索不足假设否证**——"
    "解除harvest_first存活暴跌−22/−19（CI下界<0两带确立）；探索增强（mult1.5/2.0）无益（覆盖ceiling0.91+预算紧）。"
    "信息失败真因是预算/路由锁死（1215的461/533）非探索倾向。harvest_first关键加固v0.16采纳。"
    "**下一步可自主候选（按价值）**：①**信息失败真靶点转预算/路由**（1215的461/533预算锁死，探索倾向已否证，测预算分配/路由改进如harvest链优化/移动预算重构，新预注册+新带）；"
    "②**funnel价值上界量化**（BA最优是全序+移动预算重构非仅换序，funnel蒸馏须含预算重构，对mixed/all_eaten39%命离线测）；"
    "③**harvest_chain_funnel新带实验**（cron优先②，6000000/6100000预留，须含预算重构，fullinfo口径两带复现）；"
    "④**v0.16采纳后监测**（short6薄/捕获率递减）；⑤T2死因终局解剖（85死命守着粮饿死）。"
    "**勿重做**：short6第四带/sparse_8观测触发器轮/p_body oracle口径有空间前置/世界指纹硬版本语义/order-only重排（1215+1235）/回访路由重排/注册带静态零火假设（1212）/S协议零火假设（1223）/TTL兜底（1221+1225）/相位局部化（1093）/epoch域章单独采纳（1229）/1-ULP进src（1210）/探索倾向改进p_body（1239否证）/frontier_horizon_mult在harvest_first下（1239被压制）。"
    "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
    "**前情：**2026-11-14 16:4x（docs/1234/1235）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 4 anchors replaced (cursor/running/band_algorithm/next_algorithm)")
t2 = F.read_text(encoding="utf-8")
print("cursor:", re.search(r"^docs_cursor:\s*(\d+)", t2, re.M).group(1))
print("running:", re.search(r"^running:\s*(\S+)", t2, re.M).group(1))
print("band has 6200000:", "6200000–6200079" in t2)