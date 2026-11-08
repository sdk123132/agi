# auto-state-agi.md — 自动化状态

last_run: 2026-11-12 20:10
docs_cursor: 452
band_cursor: 975100（本轮探针复用 949220/300/400；下一可用从 976100 起，用前仍 grep）
running: 无
next: 预注册"限时冷却替代永久拉黑"：把 L1683/1694/1709 的 `depleted.add` 改成 `m["cool"] = t + k`（k 待定，先按 50/100 两档），15 块 × 3 臂对照。**预期是小效应**（0.26% 实体-步），若低于可判门就如实写"没测出来"并收口
blocking: 无（四条裁决已落地，见 docs/441）
last_blocks: 3（451 探针：384 命）
last_mde: 0.0475（443 登记值；451 为探针，不出判决）
last_verdict_word: 无（451 为探针）

## 本轮（451）要点

- **假空存在但少**：`depleted` 里真值仍 >0 的实体-步 **566/218,583 = 0.0026**；87/384 命至少一次；单次最大被拉黑余量 **100.0（满格）**
- **代码定位**：`curiosity_exploration.py` L1646 注释 "it is a miss, not an empty patch"；L1683/1694/1709 在三种 miss 情形 `depleted.add`；只有 L591 再次看见时 `discard`
- 后果链：一次没命中 → 永久黑名单 → 所有分支跳过（L745/1152/1181/1225/1493/1534）→ 除非再看见，永不回头
- **量级约束**：0.26% 解释不了"断链"的全部，只能解释一小部分

## 门禁凭据（2026-11-12 20:05）

- `run_all_gates.py --skip-replay` → **ALL GATES GREEN (3 checks)，退出码 0**
- registered：41,641 文件 0/0/0 INTACT（缓存命中；上次 strict 全量 3711367）
- tests 100%（2 skipped）；doc numbers ALL CONSISTENT；replay **跳过**

## history（近 10 轮，一行一轮）

- 2026-11-12 17:20 docs/448　断链点真值（分桶含误）　提交 0dcfa0e
- 2026-11-12 18:10 docs/449　断链后目标不再划算（0.029）　提交 184e30a
- 2026-11-12 19:10 docs/450　F231/F232 更正（分母与量程）　提交 d98b690
- 2026-11-12 20:10 docs/451　假空与拉黑（0.0026、单次 100）　本轮提交
