"""One-shot bounded state patch for docs/1079 round (auto-state-agi.md).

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
    "running: docs/1078 Stage3c 认证链接回 ChainLearner 闭环原型（chain，band_chain 2203100，2026-11-13 15:4x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续7（主线，docs/1076–1077：K_B=1 三带证据离线整合，零新带零新世界，纯离线读 kb1052/kb1054/kb1066 产物重算，判 `kb1_sparse8_robust_short6_thin`",
    "last_run: 2026-11-13 下午班续8（chain，docs/1078–1079：Stage3c 认证链接回 ChainLearner 闭环最小原型，fit/val 带 2203100–2203199 fit60+val40 静态 horizon100，判 `spatial_predicate_not_integrated`——四件①哈希链锚点 C1 过③fit-val 切分 C3 过④序列化重放 C6 过、C4 闭环跑通 1accept+2rollback、C0 逐位、零漂移 5/5；但②空间认证谓词未进链条件 C2 不过（静态世界 forage 反例被 widen 吸收无需 split，链 3claim 全无条件根边 width1083.5）、C5 打乱对照不过（同根因）；机制：认证谓词需漂移世界驱动「认证 IN 旧→forage 失败」反例才能成 separator（Stage4）；scripts 层 monkey-patch predicates.REGISTRY 注入认证谓词 src 字节不动；产物 results/stage3c_loop_2203100_20261113.json + logs/stage3c_2203100/、脚本 stage3c_loop.py + stage3c_predicates.py；src/ 一字未改；本机时钟 15:4x–15:5x，workers=6，AC922 未调用，未装依赖；两线交替本轮 chain）。**前班摘要保留如下**：docs/1076–1077：K_B=1 三带证据离线整合，零新带零新世界，纯离线读 kb1052/kb1054/kb1066 产物重算，判 `kb1_sparse8_robust_short6_thin`",
))

EDITS.append((
    "docs_cursor: 1077（**1076+1077 = 主线 K_B=1 三带证据离线整合（零新带零新世界，纯离线读 kb1052/kb1054/kb1066 产物重算）判 `kb1_sparse8_robust_short6_thin`",
    "docs_cursor: 1079（**1078+1079 = chain Stage3c 认证链接回 ChainLearner 闭环最小原型（scripts 层，fit/val 带 2203100–2203199 fit60+val40 静态 horizon100）判 `spatial_predicate_not_integrated`：四件①哈希链锚点（C1 anchor 接 record_hash+verify+replay 过）③fit-val 切分（C3 零泄漏）④序列化（C6 to_dict→from_dict 离线重判 2528=2528）验证通过；C4 闭环跑通（1accept+2rollback）；C0 逐位、零漂移 5/5。**但②空间认证谓词未进链条件（C2 cert_claims=[]）、C5 打乱对照不过（real=control=2528）：静态世界 forage 反例被 widen 候选吸收（区间放宽 width1083.5 即可容纳，无需空间条件分裂），链 3claim 全无条件根边；认证 IN/OUT 谓词已注入词汇但无驱动。机制定论：认证谓词要成 separator 需「同动作不同认证状态结果不同」的漂移世界（认证 IN 旧→换世界后 forage 失败反例）⇒ Stage4 非平稳世界链继承是合流完整闭环的关键。闭环装置（①③④+C4）已就绪，缺漂移世界驱动空间谓词集成。下一步 Stage4：漂移世界跑同闭环驱动 C2，验证链继承有效期；正式集成（认证谓词写 src/predicates.py、CertTTLAgent 接 JsonlEventLog）须 owner 指定单一 owner（blocking⑭）**）。**前班摘要保留如下**：1076+1077 = 主线 K_B=1 三带证据离线整合（零新带零新世界，纯离线读 kb1052/kb1054/kb1066 产物重算）判 `kb1_sparse8_robust_short6_thin`",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
    "；**2203100–2203199（docs/1078/1079 Stage3c 闭环原型 fit/val 带，2026-11-13，fit60+val40 静态 100 命，results/stage3c_loop_2203100_20261113.json + logs/stage3c_2203100/；开轮前 Python 精确核验空闲 non-hash=0；零漂移临时目录 logs/stage3c_2203100_zerodrift/）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
))

EDITS.append((
    "next_chain: **Stage3b ttl3_eid 健全性两带确立（docs/1074/1075，判 `ttl3_soundness_established_two_bands`）",
    "next_chain: **Stage3c 闭环原型就绪（docs/1078/1079，判 `spatial_predicate_not_integrated`）：四件①哈希链锚点③fit-val 切分④序列化验证通过、C4 闭环跑通（1accept+2rollback）；②空间认证谓词未进链（静态世界反例被 widen 吸收，需漂移世界驱动）。下一步最高价值=Stage4 非平稳世界链继承：漂移世界（换世界）跑同闭环，让认证 IN/OUT 成区分 forage 成功/失败的空间条件（驱动 C2），验证链继承有效期（换世界截断重认）；这是「因果推断与自迭代合流」完整闭环的关键。正式集成（认证谓词写 src/predicates.py、CertTTLAgent 接 JsonlEventLog）须 owner 指定单一 owner（blocking⑭），先 scripts 层。**前情：**Stage3b ttl3_eid 健全性两带确立（docs/1074/1075，判 `ttl3_soundness_established_two_bands`）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")