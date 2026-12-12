"""Small CPU benchmark used for local-vs-cloud comparison."""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import json
import timeit


def single() -> float:
    return min(timeit.repeat("sum(x*x for x in range(1000))", number=500, repeat=5))


def _work(_: int) -> int:
    total = 0
    for i in range(2_000_000):
        total += i * i
    return total


def multi(workers: int) -> float:
    start = timeit.default_timer()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        list(pool.map(_work, range(workers * 2)))
    return timeit.default_timer() - start


if __name__ == "__main__":
    print(json.dumps({
        "single_seconds": round(single(), 6),
        "multi8_seconds": round(multi(8), 6),
    }, sort_keys=True))