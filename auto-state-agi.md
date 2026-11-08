# auto-state-agi.md — 自动化状态

last_run: 2026-11-11 00:55
docs_cursor: 405
band_cursor: 951900（已用：949220–950000 旧带、951100–951900 新带；下一可用从 952000 起，用前仍 grep）
running: PID 9400 `python scripts/check_registered.py`，日志 `logs/reg.log`（首跑需全量哈希登记集 **41,641 文件 / 8.56 GB**，约 5–10 分钟；完成后写 `logs/digest_cache.json`，此后秒级）
next: ① 等 9400 结束，若 REGISTERED ARTIFACTS INTACT 则跑 `python scripts/run_all_gates.py --skip-replay` 取退出码；② 绿则提交并推送 `docs/403`+`docs/404`+`scripts/check_registered.py`+`scripts/_scratch_391_escape_analyze.py`+本文件（已 git add，未提交）；③ 再排新块 C/T/M 三臂拆半
blocking: 登记门禁未跑完（I/O 受限，不是失败）→ 按“门禁不过不提交”，本轮**未提交**；另一个待裁决项见 docs/404 §5（8.56 GB 是否留在门禁路径上：缓存 / size cap / 移出 manifest）
last_blocks: 9
last_mde: 0.0221
last_verdict_word: 显著优于（双侧 p=0.0703、单侧 0.0352，见 docs/403；CI 下界 +0.0066）

## history（近 10 轮，一行一轮）

- 2026-11-10 12:10 docs/391–392　卡住逃逸 2,304 命　Δ −0.0911　CI [−0.1513,−0.0310]　判决：方向为负　提交 49713b6
- 2026-11-10 18:20 docs/393–399　探针 + 深度扫描 + 两版安慰剂　T−C +0.0304 / T−M +0.0148　判决：描述性　提交 ece47d7
- 2026-11-10 22:10 docs/400–402　清账 + 新块确认 2,304 命　Δ +0.0286　CI [+0.0066,+0.0507]　判决：显著优于　提交 e13d029
- 2026-11-11 00:55 docs/403–404　F175 更正（p 值 2 倍）+ 登记门禁 8.56 GB 修复　无新命　判决：不改档　**未提交（门禁 I/O 未跑完）**，文件已暂存
