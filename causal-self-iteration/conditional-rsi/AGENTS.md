# AGENTS.md — 条件承接 RSI 项目规则

> 本项目与 13 号项目**完全隔离**：独立目录、独立锁、独立门禁、独立编号。
> 不得读取、修改、占用或借用 13 号项目的 `round.lock`、`round.guard`、状态与结果。

---

## 开工顺序

1. `00_CHARTER.md`
2. `01_ARCHITECTURE.md`
3. `02_ROADMAP.md`
4. `PROGRESS.md`
5. `gates.json`
6. `auto-state.json`
7. `docs/` 编号文档

---

## 硬规则

1. **先预注册后执行**：世界、候选、探针网格、预算、判据先冻结。
2. **目标真值隔离**：承接器不得读取私有留出、目标族标签或评价器答案。
3. **三臂对照**：OLD／NAIVE／RECEIVER 必须同起点、同信息、同预算。
4. **装置判别力先行**：C0 不过不得做 C1–C4。
5. **负结果保留**：不覆盖、不改写历史判词。
6. **单写者**：只有持本项目锁的会话可以写文件或跑实验。
7. **不安装重型依赖**：标准库＋pytest；任何新依赖须 owner 批准。
8. **不改基线救正**：失败后另写预注册或降级。
9. **执行节点**：Windows 为真源；华为云 `root@1.92.100.86:/root/14_条件承接RSI` 为授权执行副本（owner 2026-12-01）。
10. **禁止把测试数、日志数、文档数当能力增长。**

---

## 运行命令

```powershell
python scripts/research_lock.py status
python scripts/research_lock.py acquire
python scripts/research_lock.py heartbeat --token <TOKEN>
python scripts/research_lock.py release --token <TOKEN>
python scripts/auto_cycle.py
```

自执行入口每轮只做一个单元。根目录有 `STOP` 时拒绝启动。

---

## 禁区

- 把负迁移反号当正迁移；
- 把永远弃权当负迁移抑制；
- 用目标真值调参；
- 用更多探针/预算制造正收益；
- 单族单次外推开放域；
- 把完整数据包当完整知识；
- 共用 13 号项目的锁或门禁。