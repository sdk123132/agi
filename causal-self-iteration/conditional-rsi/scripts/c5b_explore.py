"""Exploratory C5b parameter sweep.

This is explicitly NOT an official gate run. It writes only to an isolated
``exploratory/`` directory, uses no project lock, and never updates
gates.json or results/ used by C0-C5.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import dataclasses
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from conditional_receiver.packet import InheritancePacket, source_packet  # noqa: E402
from conditional_receiver.receiver import decision_fit, run_receiver  # noqa: E402
from conditional_receiver.worlds import fit_candidate, mae  # noqa: E402

Point = tuple[float, float]
GRID: tuple[float, ...] = (2.0, 3.0, 4.0, 5.0, 6.0)


@dataclasses.dataclass(frozen=True)
class SweepWorld:
    name: str
    public_points: tuple[Point, ...]
    heldout_points: tuple[Point, ...]
    probe_grid: tuple[float, ...]
    b: float = 0.0
    c: float = 0.0

    def truth(self, x: float) -> float:
        if self.name == "offset":
            return self.c
        if self.name == "affine":
            return self.b * x + self.c
        return x * x + self.b * x + self.c

    def query(self, x: float) -> float:
        if any(abs(x - g) <= 1e-9 for g in self.probe_grid):
            return self.truth(x)
        raise ValueError(f"illegal probe {x!r}")


def make_world(rng: random.Random) -> SweepWorld:
    kind = rng.choice(("offset", "affine", "quadratic_unit"))
    b = rng.randint(-6, 6)
    c = rng.randint(-12, 12)
    world = SweepWorld(
        name=kind,
        public_points=((0.0, 0.0), (1.0, 0.0)),
        heldout_points=tuple((float(x), 0.0) for x in (2.0, 3.0, 4.0, 5.0, 6.0)),
        probe_grid=GRID,
        b=float(b),
        c=float(c),
    )
    public = tuple((x, world.truth(x)) for x, _ in world.public_points)
    heldout = tuple((float(x), world.truth(float(x))) for x in (2.0, 3.0, 4.0, 5.0, 6.0))
    return dataclasses.replace(world, public_points=public, heldout_points=heldout)


def variants() -> list[dict]:
    priors = {
        "source": {"offset": 0.0, "affine": 3.0, "quadratic_unit": 1.0},
        "strong_affine": {"offset": 0.0, "affine": 100.0, "quadratic_unit": 0.001},
        "uniform": {"offset": 1.0, "affine": 1.0, "quadratic_unit": 1.0},
    }
    tiebreaks = {
        "none": (),
        "offset_first": ("offset", "affine", "quadratic_unit"),
        "affine_first": ("affine", "offset", "quadratic_unit"),
        "quad_first": ("quadratic_unit", "affine", "offset"),
    }
    out = []
    for budget in (0, 1, 2):
        for prior_name, prior in priors.items():
            for tb_name, tb in tiebreaks.items():
                out.append({
                    "budget": budget,
                    "prior": prior_name,
                    "tiebreak": tb_name,
                    "packet": InheritancePacket(
                        version=f"explore-b{budget}-{prior_name}-{tb_name}",
                        candidate_priors=prior,
                        probe_budget=budget,
                        tiebreak_order=tb,
                    ),
                })
    return out


VARIANTS = variants()


def run_one(task: tuple[int, dict]) -> dict:
    seed, variant = task
    rng = random.Random(seed)
    world = make_world(rng)
    decision = run_receiver(variant["packet"], world)
    fit = decision_fit(decision, world)
    error = mae(fit, world.heldout_points)
    return {
        "seed": seed,
        "truth": world.name,
        "b": world.b,
        "c": world.c,
        "budget": variant["budget"],
        "prior": variant["prior"],
        "tiebreak": variant["tiebreak"],
        "chosen": decision.chosen,
        "abstained": decision.abstained,
        "probes": list(decision.probes),
        "mae": round(error, 12),
        "failure": error > 1e-9,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--per-variant", type=int, default=500)
    parser.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 1))
    parser.add_argument("--outdir", type=Path, required=True)
    args = parser.parse_args(argv)

    if args.outdir.exists():
        raise FileExistsError(f"refusing to reuse {args.outdir}")
    args.outdir.mkdir(parents=True)

    tasks = [(seed, variant) for seed in range(args.per_variant) for variant in VARIANTS]
    started = time.time()
    results = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for row in pool.map(run_one, tasks, chunksize=32):
            results.append(row)
    elapsed = time.time() - started

    groups: dict[str, dict] = {}
    for row in results:
        key = f"{row['truth']}|b{row['budget']}|p{row['prior']}|t{row['tiebreak']}"
        g = groups.setdefault(key, {"n": 0, "failure": 0, "mae_sum": 0.0})
        g["n"] += 1
        g["failure"] += int(row["failure"])
        g["mae_sum"] += row["mae"]
    summary = {
        "kind": "exploratory_not_official",
        "generated_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "per_variant": args.per_variant,
        "variants": len(VARIANTS),
        "runs": len(results),
        "workers": args.workers,
        "elapsed_seconds": round(elapsed, 3),
        "failure_count": sum(1 for r in results if r["failure"]),
        "groups": {
            key: {
                "n": g["n"],
                "failure": g["failure"],
                "mean_mae": round(g["mae_sum"] / g["n"], 12),
            }
            for key, g in sorted(groups.items())
        },
    }
    summary_path = args.outdir / "summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")

    failures = sorted(
        (r for r in results if r["failure"]),
        key=lambda r: (-r["mae"], r["seed"], r["budget"], r["prior"], r["tiebreak"]),
    )[:100]
    fail_path = args.outdir / "top_failures.json"
    fail_path.write_text(json.dumps(failures, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    digest = hashlib.sha256(summary_path.read_bytes()).hexdigest()
    print(json.dumps({
        "summary": str(summary_path),
        "top_failures": str(fail_path),
        "runs": summary["runs"],
        "failure_count": summary["failure_count"],
        "elapsed_seconds": summary["elapsed_seconds"],
        "summary_sha256": digest,
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())