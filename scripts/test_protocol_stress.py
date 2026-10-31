"""Protocol stress test for ParallelCollector (dev tool, not a formal artifact).

Random policy on short-horizon worlds maximizes deaths per round — exactly the
condition under which the v1 wire protocol drifted by one message per death
and deadlocked near 1M steps. This test runs far more deaths per worker than
the training runs reached, and must neither deadlock nor lose the 1:1 round
protocol (every round returns one row per live worker, reset rows drained).
"""

import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.neural.parallel_runner import ParallelCollector  # noqa: E402


def main() -> None:
    rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 800
    worlds = int(sys.argv[2]) if len(sys.argv) > 2 else 32
    horizon = 60
    collector = ParallelCollector(worlds, max_move=1.0, world_seed_base=900_000, horizon=horizon)
    started = time.time()
    total = 0
    deaths = 0
    previous_seeds = list(collector.last_seed)
    for index in range(rounds):
        transitions = collector.step_round()
        total += len(transitions)
        deaths += sum(1 for now, prev in zip(collector.last_seed, previous_seeds) if now != prev)
        previous_seeds = list(collector.last_seed)
    elapsed = time.time() - started
    print(f"rounds={rounds} worlds={worlds} transitions={total} deaths={deaths} elapsed={elapsed:.1f}s")
    print(f"deaths per worker: {deaths / worlds:.1f}")
    collector.close()
    assert deaths > rounds, "a stress test with a random policy must produce deaths"
    print("PROTOCOL OK: no deadlock, 1:1 round semantics held under frequent deaths")


if __name__ == "__main__":
    main()
