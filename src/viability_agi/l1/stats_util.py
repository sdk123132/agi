"""AL8 stats_util.py：配对 bootstrap CI（镜像全仓登记协议）。

[ALGO-LAB 探索] 无 scipy，用标准库实现。协议镜像
scripts/episodic_action_probe.py 的登记 bootstrap（固定 RNG 种子、
20000 重采样、percentile 区间），RNG 种子换成本任务登记的 20261106。
"""
from __future__ import annotations

import random

VAL_RNG_SEED = 20261106      # 预注册：验证器统计推断的固定 RNG
N_RESAMPLES = 20_000         # 预注册：重采样次数（同全仓登记协议）
ALPHA = 0.05                 # 预注册：95% CI


def paired_bootstrap_ci(diffs: list[float],
                        n_resamples: int = N_RESAMPLES,
                        rng_seed: int = VAL_RNG_SEED,
                        alpha: float = ALPHA) -> tuple[float, float]:
    """逐种子配对差的 bootstrap 95% percentile 区间。"""
    n = len(diffs)
    if n == 0:
        raise ValueError("no diffs")
    rng = random.Random(rng_seed)
    means = []
    for _ in range(n_resamples):
        s = 0.0
        for _ in range(n):
            s += diffs[rng.randrange(n)]
        means.append(s / n)
    means.sort()
    lo = means[max(0, int(alpha / 2 * n_resamples))]
    hi = means[min(n_resamples - 1, int((1 - alpha / 2) * n_resamples) - 1)]
    return float(lo), float(hi)
