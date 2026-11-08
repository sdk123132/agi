# auto-state-agi.md — 自动化状态

last_run: 2026-11-11 09:30
docs_cursor: 413
band_cursor: 956400（已用：949220–950000、951100–951900、952000–953400、953500–954900(sense_long)、955000–956400(sparse_mid)；下一可用从 956500 起，用前仍 grep）
running: 无
next: ① `sparse_8` / `sparse_short` 补测（各 15 块 × 3 臂，5,760 命/族，~40 s），把"三族读数"补成五族；② 或对 sparse_mid 做 h 敏感性（h=6/12/18），因为 0.57pp 可能被 h≤12 与感知 2.5 的不匹配压低
blocking: **v7 在「≥6 块且 0.05 ≤ p < 0.10」是空格**（正负两侧）→ 判决词已单源（scripts/verdict.py），补格仍待所有者裁决
last_blocks: 15
last_mde: 0.0042（sparse_mid 的 T−M）；sparse_short6 为 0.0107；sense_long 不触发
last_verdict_word: 显著优于（sparse_mid，T−M +0.0057，9 正/1 负/5 平，双侧 p=0.0215）；sense_long 判"该族不触发，机制不适用"

## 本轮（411–412）要点

- sense_long：触发命 0.045 < 0.05 → 不启用判决词；仅 294 步，负向观察无判决力
- sparse_mid：T−M **+0.0057** [+0.0016,+0.0099]，MDE 0.0042，p=0.0215 → 显著优于；M−C −0.0026、T−C +0.0031 均低于可判门
- **必须一起读**：sparse_mid 上"T 优于 M"成立，但"T 优于不干预"未测出；不得写成"深度扫描在该族有收益"
- 三族量级 1.77pp / 0.57pp / 不触发，与"感知半径越小、盲区越小"的解释一致，但不得合并成跨族平均

## 门禁凭据（2026-11-11 09:25）

- `run_all_gates.py --skip-replay` → **ALL GATES GREEN (3 checks)，退出码 0**
- registered：41,641 文件 0/0/0 INTACT（缓存命中 41,642；上次 strict 全量重算为 3711367）
- tests 100%（2 skipped）；doc numbers ALL CONSISTENT；replay **跳过**

## history（近 10 轮，一行一轮）

- 2026-11-11 00:55 docs/403–404　F175 p 值 2 倍 + 登记门禁 8.56 GB 修复　提交 e110fca
- 2026-11-11 02:40 docs/405　F178 降档 + F179 缓存绑定　提交 90a08e1
- 2026-11-11 03:50 docs/406–407　新块三臂 3,456 命　T−M +0.0104（p=0.18）　提交 98cc683
- 2026-11-11 06:40 docs/408–409　F180/181/182 同步机制　提交 3711367
- 2026-11-11 07:55 docs/410　15 块 5,760 命　T−M +0.0177（p=0.0225，显著优于）　提交 06a6018
- 2026-11-11 09:30 docs/411–412　跨族 11,520 命　sparse_mid +0.0057（显著优于）/ sense_long 不触发　本轮提交
