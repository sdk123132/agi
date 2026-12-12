# AUTOMATION — 条件承接 RSI 自执行协议

> 本项目拥有独立锁与门禁，不使用 13 号项目的任何锁、状态或脚本。
> 根目录 `STOP` 存在时，任何新单元不得开始。

---

## 0. 执行拓扑

- **Windows**：源文件编辑与主控端。
- **华为云**：`root@1.92.100.86:/root/14_条件承接RSI`，授权执行副本（owner 2026-12-01）。云端结果只追加，不反向覆盖 Windows 真源。
- **单写者**：同一时刻只有一个会话持锁执行。
- **锁路径**：`logs/automation/round.lock`。
- **门禁**：`gates.json`。

---

## 1. 一轮生命週期

```text
status → acquire → 读 auto-state → 只做一个最小单元
      → 契约测试先红后绿
      → 运行实验 / 审计
      → 写结果（只追加）
      → 更新 gates.json
      → 写 iteration
      → heartbeat 或 release
```

### 命令

```bash
python scripts/research_lock.py status
python scripts/research_lock.py acquire
python scripts/research_lock.py heartbeat --token <TOKEN>
python scripts/research_lock.py release --token <TOKEN>
python scripts/auto_cycle.py --token <TOKEN>
python scripts/auto_cycle.py --token <TOKEN> --advance --max-rounds 8
```

`auto_cycle.py` 不带 token 时会自行取锁并释放；锁被占用时零写入退出。

`--advance` 为**单次取锁内的进程内连续推进**：按 `auto-state.json` 的 `current_unit` 逐个执行最小单元，直到出现 STOP、无 runner（NOOP）、单元无状态推进（stalled）、或路线走完（`C4 完成`）。它不是定时任务，不创建重复调度；每个单元仍只追加、仍共用同一把锁、仍先测后跑。默认 `--max-rounds 8`。

---

## 2. 门禁规则

1. `C0` 只有在三臂轨迹和双跑结果满足冻结预测后，才可由 `gate.py` 标 `PASS`。
2. `C1` 未通过前，不得创建 C2 结果或宣称负迁移抑制。
3. `C2` 未通过前，不得启动 C3 正迁移。
4. `C3` 未通过前，不得启动 C4。
5. `APPARATUS_FAIL`、`ZERO_GAIN`、`NEGATIVE` 都保留；不得覆盖成 PASS。

---

## 3. 文件即记忆

| 文件 | 作用 |
|---|---|
| `00_CHARTER.md` | 最高纲领 |
| `01_ARCHITECTURE.md` | 承接结构与信任边界 |
| `02_ROADMAP.md` | C0–C4 门序 |
| `gates.json` | 机器可读门禁 |
| `auto-state.json` | 当前/下一单元 |
| `PROGRESS.md` | 人工进度索引 |
| `docs/` | 预注册、结果、审计 |
| `results/` | 只追加实验产物 |
| `logs/automation/iterations.jsonl` | 单轮记录 |

---

## 4. 资源与安全

- 纯标准库＋pytest；不装重型依赖。
- 单进程实验优先。
- 承接器不得读取私有留出、目标标签、评价器内部状态。
- 不结束或修改其他项目的进程。
- 不改写其他项目的锁、状态或结果。

---

## 5. 失败处置

- 装置失败：记 `APPARATUS_FAIL`，修装置，不得评价机制。
- 测试先绿后红：保留日志，回到红态要求。
- 结果与预测不符：按预注册判负，不现场改判据。
- 双跑不一致：先查确定性与序列化，不进入下一门。