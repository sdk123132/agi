# auto-state-agi.md — 自动化状态

last_run: 2026-11-11 06:40
docs_cursor: 410
band_cursor: 951900（已用：949220–950000、951100–951900；952000–953400 已在 docs/408 预注册但**尚未跑**；用前仍 grep）
running: 无
next: 重跑 docs/408 的 15 块扩容（952000–953400，5,760 命，~40 s；上一轮被中止、未落盘），把 T−M 从"优于（未达显著）"推到可判
blocking: **v7 在「≥6 块且 0.05 ≤ p < 0.10」是空格**（正负两侧）→ 现按保守侧写"优于（未达显著）"；补格仍需所有者裁决（A 维持 0.05 / B 放宽到 0.10，B 会同时放宽 392）
last_blocks: 9
last_mde: 0.0221（T−C）；407 的 T−M 为 0.0090
last_verdict_word: 优于（未达显著）——T−M +0.0104（7 正/2 负，双侧 p=0.1797）；T−C +0.0286（双侧 p=0.0703）；判决词以 configs/policy_axisA_v7.json 为准

## 门禁凭据（2026-11-11 06:35，strict）

- `run_all_gates.py --skip-replay --strict` → **ALL GATES GREEN (3 checks)**
- registered：**0 entries reused**（strict 强制全量重算），41,641 文件 0 changed / 0 deleted / 0 new，INTACT
- tests：100%（2 skipped）；doc numbers：ALL CONSISTENT；replay：**跳过**

## 同步机制（docs/409）

- 判决词单一来源：`configs/policy_axisA_v7.json#verdict_vocabulary`；脚本走 `scripts/verdict.py`
- 机读层覆盖：`configs/verdict_corrections.json` + `scripts/verdict_index.py` → `results/verdict_index_20261111.json`（8 条，2 条更正）
- lint 断言（≥409）：VOCAB-SRC（用了判决词必须引 v7）、VOCAB-TABLE（禁止复制表格）

## history（近 10 轮，一行一轮）

- 2026-11-10 12:10 docs/391–392　卡住逃逸 2,304 命　Δ −0.0911　8 负 1 平（400 更正）　提交 49713b6
- 2026-11-10 18:20 docs/393–399　探针 + 深度扫描 + 两版安慰剂　T−C +0.0304 / T−M +0.0148　描述性　提交 ece47d7
- 2026-11-10 22:10 docs/400–402　清账 + 新块确认 2,304 命　Δ +0.0286　提交 e13d029
- 2026-11-11 00:55 docs/403–404　F175 p 值 2 倍 + 登记门禁 8.56 GB 修复　提交 e110fca
- 2026-11-11 02:40 docs/405　F178 降档 + F179 缓存绑定　提交 90a08e1
- 2026-11-11 03:50 docs/406–407　新块三臂 3,456 命　T−M +0.0104 / M−C +0.0182 / T−C +0.0286　提交 98cc683
- 2026-11-11 06:40 docs/408–409　F180 机读降档 + F181 词表单源 + F182 门禁可观测；15 块扩容**已预注册未跑**　本轮提交
