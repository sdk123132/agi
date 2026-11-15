"""docs/1406 wrap-up: prepend docs_cursor (history preserved)."""
from pathlib import Path

R = Path(__file__).resolve().parents[1]
p = R / "auto-state-agi.md"
lines = p.read_text(encoding="utf-8").split("\n")

NEW = (
    "docs_cursor: 1406（**1405+1406 = v3 手稿素材引用审计（chain，纯只读零新带零新世界零新测量）判 **B2_citation_errors_found**（找到错引即达成本轮目的）。"
    "**为何做**：inbox/glm_v3_core_material 是**手稿 v3 定稿用语的直接输入**，1404 只核了 UNREL 数字，**其余十余处引用从未审计**；引用若有错会直接写进论文。"
    "**唯一实质错引**：素材第 64／82 行均写「**docs/1371** 判 V2_direction_refuted」——"
    "**实测 1371 没有判词行（它是预注册）**，该字符串只出现在其**判词树候选分支表**（第57行）；**实际判词在 docs/1372**。"
    "**更正建议：两处 1371→1372**（不改素材原文，inbox 只读且属 GLM 产出）；若不改，论文会**引用一份预注册当作结果判决**。"
    "**其余全过**：LIT 1325 判词行匹配 V1_replicates；内容类 1112 惰性／1301 −526／1305 −58／1329 FAIL 全可回溯；"
    "数字类 40/55/6、781/8600、1283→18、96.9%、+50.04%、−4.70 全命中；**7.2 命/80 出处为 inbox/glm_attack_T3_20261114.md 非 docs/**；"
    "区间 docs/1084–1105 内 **22 份**存在；**三句式五项限定全带**（玩具＋已消耗行重放／M6 语义／scripts 镜像／不外发＋投稿须 owner／负结果如实）；不能写清单与 1372 判决一致。"
    "**⚠两处审计判据自纠（我的工具问题非素材问题）**：①**判据过松差点漏掉真错引**——首版「字符串包含即通过」，1371 候选分支表恰含该串故判 found=True；"
    "**收紧为必须匹配判词行 `- 判词`** 后 1371 判词行 <none> 错引现形；**教训＝审计判据要能区分「提到」与「判定」否则等于没审**；"
    "②**我把 7.2 的源文档猜成 docs/1393**，实测 docs/ 根本没有「7.2 命/80」，真实出处在 inbox T3 报告——**是我选错源不是素材错引**，已改 inbox 核验并通过。"
    "**对手稿的直接价值**：进定稿前**必须改那两处编号**；其余引用可放心用但须保持五项限定；"
    "**§2.10 六条新增外部文献仍未核原文**（FACT-E／Project Ariadne／2609.26035／DeepGraph／DGM specification gaming 等），素材自标「投稿前须逐条核原文并补题录」⇒ **投稿前硬前置，本轮未做**。"
    "**仍待 owner（素材 §5 转述不代签）**：①是否投稿；②RED 加固 8 条是否升格；③§2.10 题录核实补引；④f3 故障是否换装置重做。"
    "**限定**：只审引用编号/判词/数字/限定，不审文笔与学术定位；**审计通过≠素材已采纳或可投稿**；不改素材件与 v0–v2／v8 原文。"
    "零新带零新世界零新测量，results 只追加，inbox 零字节改动，未改 src／默认 flag／registered_*／既有编号原文。"
    "**本轮开工前已扫 inbox**：最新仍是 14:09 两份（UNREL 已于 1404 核完），**无新材料**；python procs=0 无遗留。"
    "**授权**：owner 本会话直接放权「去做吧」。**前值 1404**（"
)

idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1404（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]
p.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1404 -> 1406; history chars preserved:", len(old) - len("docs_cursor: "))