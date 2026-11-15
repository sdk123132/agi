"""One-shot bounded state patch for docs/1110 round (auto-state-agi.md).

Replaces unique anchor substrings only; refuses if any anchor is not unique.
Internal _-prefix script.
"""
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

EDITS = []

EDITS.append((
    "running: docs/1109 Stage11 链动作闭环有空间前置 oracle对默认存活差（chain，band_chain 2206100，2026-11-13 20:0x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续24（chain，docs/1108：链-动作解耦架构诊断",
    "last_run: 2026-11-13 下午班续25（chain，docs/1109–1110：Stage11 链→动作闭环有空间前置测量（硬规则10），band 2206100 stride600 3 相位，两族各 100 种子×2 臂 oracle_S/v015_S=400 命，判 `stage11_headroom_confirmed` C0/C1 过——池化 oracle−dflt 存活差+10pp 配对 bootstrap CI[+1,+19] 过门（≥5pp 且 CI 下界>0）；**族间异质**：sparse_8 oracle65% vs dflt38% 差+27pp CI[+14,+40] 空间大、sparse_short6 oracle59% vs dflt66% 差−7pp CI[−19,+5] 默认反超 oracle（含 0 不显著，oracle 非一致上界）；链→动作闭环存活空间集中 sparse_8，short6 无空间；产物 results/stage11_headroom_2206100_20261113.json、脚本 stage11_headroom_probe.py 复用 run_life 冻结；src/装置一字未改；本机时钟 20:0x–20:1x，workers=6，AC922 未调用，未装依赖，耗时 8.89s）。**前班摘要保留如下**：docs/1108：链-动作解耦架构诊断",
))

EDITS.append((
    "docs_cursor: 1108（**1108 = chain 链-动作解耦架构诊断（纯离线源码逐行核实零新带不跑实验不动 src）",
    "docs_cursor: 1110（**1109+1110 = chain Stage11 链→动作闭环有空间前置测量（硬规则10，scripts 复用 run_life 冻结 src 装置字节不动，band 2206100 stride600 3 相位，两族各 100 种子×2 臂 oracle_S/v015_S=400 命）判 `stage11_headroom_confirmed` C0 装置确定性/C1 有空间过：池化 oracle−dflt 存活差+10pp 配对 bootstrap CI[+1pp,+19pp] 过门（≥5pp 且 CI 下界>0）。**族间显著异质（如实记）**：sparse_8 oracle65% vs dflt38% 差+27pp CI[+14,+40] 空间大；sparse_short6 oracle59% vs dflt66% 差−7pp CI[−19,+5] 默认反超 oracle（含 0 不显著）⇒oracle（_oracle_pick 贪心）非一致存活上界，sparse_short6 默认探索策略比贪心 oracle 更稳健。**链→动作闭环存活空间集中 sparse_8，short6 无空间**；闭环实验应聚焦 sparse_8 分族测，不可池化一概而论。有空间前置通过⇒闭环存活实验可推进（限定 sparse_8）；下一轮选项 A 最小闭环（链预测否决 forage 默认关闭 flag，sparse_8 测闭环 vs 默认，须新预注册+独立带复现硬规则3，short6 列对照预期无提升）。oracle 非一致上界发现可作论文素材（决策策略与存活关系非单调）。单带预门下界+1pp 接近 0 稳健性有限须独立带复现。主线仍待 owner 采纳意向（K_B=1/v0.15）**）。**前班摘要保留如下**：1108 = chain 链-动作解耦架构诊断（纯离线源码逐行核实零新带不跑实验不动 src）",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204300–2204399 已被 1086/1087 占用，2204500–2204599 已被 1088/1089 占用，2204700–2204799 已被 1090/1091 占用，2204900–2204999 已被 1092/1093 占用，2205100–2205199 已被 1096/1097 占用，2205300–2205399 已被 1098/1099 占用，2205500–2205599 已被 1100/1101 占用，2205700–2205799 已被 1102/1103 占用，2205900–2205999 已被 1104/1105 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
    "；**2206100–2207899（docs/1109/1110 Stage11 有空间前置 band 2206100 stride600 3 相位，2026-11-13，两族各 100 种子×oracle_S/v015_S=400 命，results/stage11_headroom_2206100_20261113.json；开轮前 Python 精确核验空闲 non-hash=0；无日志目录纯结果）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204300–2204399 已被 1086/1087 占用，2204500–2204599 已被 1088/1089 占用，2204700–2204799 已被 1090/1091 占用，2204900–2204999 已被 1092/1093 占用，2205100–2205199 已被 1096/1097 占用，2205300–2205399 已被 1098/1099 占用，2205500–2205599 已被 1100/1101 占用，2205700–2205799 已被 1102/1103 占用，2205900–2205999 已被 1104/1105 占用，2206100–2207899 已被 1109/1110 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
))

EDITS.append((
    "next_chain: **链-动作解耦架构诊断（docs/1108）",
    "next_chain: **Stage11 有空间前置通过（docs/1109/1110，判 `stage11_headroom_confirmed`）：池化 oracle−dflt+10pp CI[+1,+19] 过门，但族间异质——sparse_8+27pp 空间大、sparse_short6−7pp 默认反超 oracle（oracle 非一致上界）。链→动作闭环存活空间集中 sparse_8。下一步最高价值=① 选项 A 最小闭环（sparse_8 上链预测否决 forage：代理 forage 前查链 predict，预测没吃到否决改 move/rest，预测吃到执行；scripts 层 CertTTLAgent.act 增链查询分支默认关闭 flag；须新预注册+独立带复现硬规则3；sparse_short6 列对照预期无提升；这是架构能用从推断层走向行动层关键一步）；② 符号判据正式集成草案（Effect 符号主张类型，src/ 须 owner，只写草案）；③ replay 漂移实施（owner 拍板选项后指定单一 owner，blocking⑭）；④ 论文撰写（owner 取用 docs/1106 素材按 1108 修正+1110 oracle 非一致上界发现）。主线仍待 owner 采纳意向（K_B=1/v0.15）。**前情：**链-动作解耦架构诊断（docs/1108）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")