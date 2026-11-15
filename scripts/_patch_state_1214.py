"""One-shot bounded state patch for docs/1213-1214 round."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1213+1214 = T4 RSI闭环缺三环scripts层原型轮（chain，谓词运行时注入src/未改，合成演示零新带零新世界；"
    "预注册1213先落盘；owner本会话直接确认放权后推进）**。判 **`P1_three_rings_demonstrated`**（R1∧R2∧R3冒烟全过3/3）。"
    "**Ring1 epoch域章入链**：claim when含epoch_is_0⇒epoch1立即不applies（epoch驱动作废），TTL-only对照仍applies⇒两路径可区分。"
    "**Ring2 使用时检查门**：同obs旁路模式forage/use-check模式rest⇒链从旁路入决策路径。"
    "**Ring3 负条件边**：W5[B]分裂驱动长出(认证OUT,forage)→[0,0]负边，predict OUT=0/IN=24区分正确（root support11/accepts1）。"
    "**首次把三环各做成可演示最小件并冒烟全过**，为RSI闭环升格提供可执行设计基础。"
    "**附src升格设计清单（只设计不执行，T4交付定义）**：Ring1须接env phase信号、Ring2须默认关flag+更细判据（避1210简单负边否决97–99%误否覆辙）、Ring3机制本身不缺须测strong留出泛化（1140缺口）。"
    "**局限**：合成演示≠真实增益；原型可演示≠可部署；升格src未执行留待后续轮单独预注册。"
    "**资源**：内存6.83GB、单进程、affinity=0xFFFF、BelowNormal、<1s、外部进程未碰。"
    "产物docs/1213+1214+scripts/t4_rsi_three_rings_proto.py+results/t4_rsi_three_rings_proto_20261114.json**。"
)

EDITS = [
    ("docs_cursor: 1212（", "docs_cursor: 1214（" + SUMMARY + "**前班摘要保留如下**：1212（"),
    ("running: 1213 T4三环原型（epoch域章/使用时检查/负条件边，scripts层零新带）", "running: 无"),
    ("next_chain: **⇒ 2026-11-14 13:1x（docs/1209/1210）：",
     "next_chain: **⇒ 2026-11-14 14:0x（docs/1213/1214）：T4三环原型全演示P1（3/3）**——"
    "Ring1 epoch驱动作废/Ring2使用时门控/Ring3负条件边均冒烟过，附src升格设计清单（只设计不执行）。"
    "首次把三环各做成可演示最小件，为RSI闭环升格提供设计基础。成文以v8(docs/1199)为权威版不变。"
    "**chain下一步可自主候选（按价值）**：①**Ring2真实世界use-check预注册**（更细判据非简单负边否决避1210覆辙，测链入决策路径真实存活效应，新带先grep核空闲）；"
    "②**Ring3负边泛化测试**（short6 strong holdout，1140缺口，新预注册）；"
    "③**Ring1 epoch接env信号**（_EPOCH_CTX换env phase，测epoch驱动vs TTL真实差异）；"
    "④**src升格**（若真实效应成立按硬规则1单独预注册，默认关flag+契约测试+默认分支逐位复现+零漂移）；"
    "⑤TTL兜底场景细化（W4§13）/核验GLM后续。"
    "**勿重做**：注册带静态零火假设（1212已证伪）/简单负边否决（1210误否97–99%）/回访路由重排（1015 W1）。"
    "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
    "**引用纪律**：1010关闭读法已降格（按1206）；1210开IN无增益须同引装置限定；1214三环是合成演示须同引「非真实增益」限定；其余沿用。"
    "**前情：**2026-11-14 13:1x（docs/1209/1210）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (cursor/running/next_chain); band lines untouched (zero new band)")
t2 = F.read_text(encoding="utf-8")
print("cursor:", re.search(r"^docs_cursor:\s*(\d+)", t2, re.M).group(1))
print("running:", re.search(r"^running:\s*(\S+)", t2, re.M).group(1))