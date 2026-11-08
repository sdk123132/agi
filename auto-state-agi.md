# auto-state-agi.md — 自动化状态

last_run: 2026-11-11 02:40
docs_cursor: 406
band_cursor: 951900（已用：949220–950000 旧带、951100–951900 新带；下一可用从 952000 起，用前仍 grep）
running: 无
next: 新块 951100–951900 上跑 C/T/M 三臂（9×32×4×3 = 3,456 命，约 30 s），验证 docs/399 的“一半增益来自方向”在新块是否仍成立（旧结论只在新块之外的 9 块上测过）
blocking: **v7 在「≥6 块 且 0.05 ≤ p < 0.10」是空格**（正负两侧同型）。docs/405 已按保守路线把 402 降档为「优于（未达显著）」，但补格属改判决口径，需所有者裁决：A 维持 p<0.05（本项目此类结果一律写“优于”）；B ≥6 档放宽到 0.10（同时放宽 392 的“显著劣于”）
last_blocks: 9
last_mde: 0.0221
last_verdict_word: 优于（未达显著；双侧 p=0.0703 > 0.05，块级 CI 下界 +0.0066 > 0）

## 门禁凭据（2026-11-11 02:35）

- `check_registered.py`：`digests: 0 cached, 41642 computed` → `41,641 registered files checked: 0 changed, 0 deleted, 0 new — REGISTERED ARTIFACTS INTACT`
- 复跑（缓存）：`41642 cached, 0 computed`，3.8 s，`cache digest_cache.json: sha256 88b2f377856a6fac (6.41 MB)`
- `check_doc_numbers.py`：PASS；`pytest`：100%（2 skipped，stderr 空，后台启动未捕退出码）；replay：**跳过**

## history（近 10 轮，一行一轮）

- 2026-11-10 12:10 docs/391–392　卡住逃逸 2,304 命　Δ −0.0911　CI [−0.1513,−0.0310]　判决：8 负 1 平（400 更正）　提交 49713b6
- 2026-11-10 18:20 docs/393–399　探针 + 深度扫描 + 两版安慰剂　T−C +0.0304 / T−M +0.0148　判决：描述性　提交 ece47d7
- 2026-11-10 22:10 docs/400–402　清账 + 新块确认 2,304 命　Δ +0.0286　CI [+0.0066,+0.0507]　判决：当时写“显著优于”　提交 e13d029
- 2026-11-11 00:55 docs/403–404　F175 p 值 2 倍 + 登记门禁 8.56 GB 修复　无新命　提交 e110fca
- 2026-11-11 02:40 docs/405　F178 降档为“优于”+ F179 缓存绑定 manifest / 计数 / 自身 sha / --no-cache　无新命　本次提交
