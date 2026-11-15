"""One-shot bounded state patch for docs/1083 round (auto-state-agi.md).

Replaces unique anchor substrings only; refuses if any anchor is not unique.
Zero new band this round (offline diagnosis), band_chain NOT touched.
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
    "running: docs/1082 chain 认证谓词可重放性诊断（纯离线零新带，2026-11-13 16:2x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续9（chain，docs/1080–1081：Stage4 漂移世界驱动认证空间谓词集成，fit/val 带 2203500–2203699 fit60+val40 漂移 3 相位×100 步，判 `hash_chain_anchor_broken`",
    "last_run: 2026-11-13 下午班续10（chain，docs/1082–1083：认证谓词可重放性诊断，纯离线零新带读 Stage4 产物+日志重建 transition，判 `cert_predicate_inert_confirmed`——cert_claims=[]认证谓词惰性没进链，三上下文（清空/随机/全IN）score 逐位同（errors1849/correct5099/coverage6948）故可重放性缺陷潜在未触发；根因修正 1081「widen 吸收」诊断：MAX_CLAIM_WIDTH=2.5 已收紧，真根因=离线 fit 时运行时上下文 _CERT_CTX 为空→认证谓词恒 False→_separators 永不选认证谓词；正确设计方向 (b) 认证作为 support 锚点证据而非 when 条件（保持谓词纯 obs+可重放，认证通过锚点生命周期参与自迭代，与哈希链架构兼容）；产物 results/stage4_cert_replay_diag_20261113.json、脚本 stage4_cert_replay_diag.py；src/ 一字未改；本机时钟 16:2x–16:3x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1080–1081：Stage4 漂移世界驱动认证空间谓词集成，fit/val 带 2203500–2203699 fit60+val40 漂移 3 相位×100 步，判 `hash_chain_anchor_broken`",
))

EDITS.append((
    "docs_cursor: 1081（**1080+1081 = chain Stage4 漂移世界驱动认证空间谓词集成（scripts 层，fit/val 带 2203500–2203699 fit60+val40 漂移 3 相位×100 步）判 `hash_chain_anchor_broken`",
    "docs_cursor: 1083（**1082+1083 = chain 认证谓词可重放性诊断（纯离线零新带，读 Stage4 产物+日志重建 transition）判 `cert_predicate_inert_confirmed`：cert_claims=[]认证谓词惰性没进链，三上下文（清空/随机/全IN）score 逐位同（errors1849/correct5099/coverage6948/width1900）⇒ 可重放性缺陷潜在未触发（谓词没进链故上下文无影响）。**根因修正 1081「widen 吸收」诊断：MAX_CLAIM_WIDTH=2.5 已收紧（learn.py:36），width7115/1900 是所有 claim 总和；真根因=认证谓词用 id(obs) 读运行时上下文 _CERT_CTX 非 obs 纯函数，离线 fit 时上下文为空→认证谓词恒 False→_separators(learn.py:279) holds 永假→永不选认证谓词作 separator；在线时认证 IN 对 support cut=0 区分力不足（双重原因）。正确设计方向（只建议，动 src/ 须 owner blocking⑭）：(a) 几何代理谓词（纯 obs 但是真值几何非代理信念）(b) 认证作为 support 锚点证据而非 when 条件（保持谓词纯 obs+可重放，认证通过锚点过期→support 失效→revise 修正参与自迭代，与哈希链架构兼容，推荐）(c) 扩展 Observation 携带认证字段（动 src/）。下一步：scripts 层原型验证方向 (b)；这是「可作废认证（内部信念依赖历史）与因果链可重放性（谓词须 obs 纯函数）张力」的化解关键，架构能不能用的核心**）。**前班摘要保留如下**：1080+1081 = chain Stage4 漂移世界驱动认证空间谓词集成（scripts 层，fit/val 带 2203500–2203699 fit60+val40 漂移 3 相位×100 步）判 `hash_chain_anchor_broken`",
))

EDITS.append((
    "next_chain: **Stage4 漂移闭环暴露两真问题（docs/1080/1081，判 `hash_chain_anchor_broken`）",
    "next_chain: **认证谓词根因诊断清楚（docs/1082/1083，判 `cert_predicate_inert_confirmed`）：认证谓词用运行时上下文非 obs 纯函数，离线 fit 恒 False 故没进链；正确方向 (b) 认证作为 support 锚点证据而非 when 条件（保持可重放+认证通过锚点生命周期参与自迭代）。下一步最高价值=① scripts 层原型验证方向 (b)：链 when 用纯 obs 谓词，认证主张作 support/refutation 锚点，锚点过期（TTL/即时作废）→support 失效→revise 修正链，验证可作废认证链自迭代闭环（新预注册）；② replay 漂移支持（src/replay.py，owner blocking⑭）写建议文档；③ 主线已推进到 owner 决策边界（K_B=1 采纳/v0.15 追认归 owner，p_body 换机制无现成候选），等 owner 意向。架构核心张力（可作废认证 vs 可重放性）化解方向已定位，是「没人做过」的关键设计贡献。**前情：**Stage4 漂移闭环暴露两真问题（docs/1080/1081，判 `hash_chain_anchor_broken`）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 4 anchors replaced (running / last_run / docs_cursor / next_chain); band_chain untouched (zero new band)")