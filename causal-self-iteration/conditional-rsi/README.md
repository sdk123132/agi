# 14_条件承接RSI

研究“跨世界遗产包 + 条件承接器”能否把负迁移转为非负或正迁移。

## 最小运行

```bash
python -m pytest -q
python -m conditional_receiver.experiment_c0 --out results/C0_apparatus_run1.json
```

`PYTHONPATH=src` 或安装为本地包后运行。自执行入口：

```bash
python scripts/auto_cycle.py
```

## 当前状态

- 当前门：C0 判别力
- C1–C4 未启动
- 结果只追加到 `results/`
- 独立锁：`logs/automation/round.lock`