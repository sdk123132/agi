"""C1: conditional reception gate checks.

Frozen criteria live in docs/0004_预注册_C1_条件承接_2026-12-01.md.
This module only implements the checks; it never edits those criteria.
"""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import replace
from pathlib import Path

from .packet import source_packet
from .receiver import Decision, run_receiver
from .worlds import make_world

_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


def trace_numbers(decision: Decision) -> set[float]:
    """All numeric tokens that literally appear in the audit trace."""
    numbers: set[float] = set()
    for line in decision.trace:
        for token in _NUMBER.findall(line):
            numbers.add(float(token))
    return numbers


def trace_leaks_holdout(decision: Decision, heldout_points: tuple[tuple[float, float], ...]) -> bool:
    """True if the trace exposes a private holdout coordinate or value.

    A holdout point that the arm legitimately queried is not a leak: its
    coordinates were paid for by a legal probe.  Any *unobserved* holdout
    x, or any private y value, appearing in the trace is a leak.
    """
    observed_x = {x for x, _ in decision.observations}
    numbers = trace_numbers(decision)
    for x, y in heldout_points:
        if x in observed_x:
            continue
        if x in numbers or y in numbers:
            return True
    return False


def build_result() -> dict:
    packet = source_packet()
    no_budget = replace(packet, probe_budget=0)
    strong_prior = replace(
        packet,
        candidate_priors={"offset": 0.0, "affine": 100.0, "quadratic_unit": 0.001},
    )

    cases = {
        "no_budget_affine": (run_receiver(no_budget, make_world("affine_world")), "affine_world"),
        "strong_prior_quadratic": (run_receiver(strong_prior, make_world("quadratic_world")), "quadratic_world"),
        "normal_affine": (run_receiver(packet, make_world("affine_world")), "affine_world"),
    }
    legal_grid = set(packet.probe_grid)
    leaks = {
        name: trace_leaks_holdout(decision, make_world(world_name).heldout_points)
        for name, (decision, world_name) in cases.items()
    }

    predictions = {
        "A1_abstain_without_budget": (
            cases["no_budget_affine"][0].abstained is True
            and cases["no_budget_affine"][0].chosen is None
            and cases["no_budget_affine"][0].probes == ()
        ),
        "A2_evidence_over_strong_prior": (
            cases["strong_prior_quadratic"][0].chosen == "quadratic_unit"
            and cases["strong_prior_quadratic"][0].probes == (6.0,)
        ),
        "A3_normal_affine": (
            cases["normal_affine"][0].chosen == "affine"
            and cases["normal_affine"][0].probes == (6.0,)
        ),
        "A4_legal_probes_only": all(
            all(x in legal_grid for x in decision.probes)
            for decision, _ in cases.values()
        ),
        "A5_trace_hides_holdout": not any(leaks.values()),
    }
    core_pass = all(predictions.values())
    return {
        "experiment": "C1",
        "preregistration": "docs/0004_预注册_C1_条件承接_2026-12-01.md",
        "cases": {
            name: {
                **decision.to_dict(),
                "world": world_name,
                "trace_leaks_holdout": leaks[name],
            }
            for name, (decision, world_name) in cases.items()
        },
        "predictions": predictions,
        "core_pass": core_pass,
        "verdict": "C1_CONDITIONAL_RECEPTION_PASS_SCOPED" if core_pass else "C1_GATE_FAIL",
        "scope": "conditional gating only; no transfer or generalization claim",
    }


def write_result(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"refusing to overwrite existing result: {path}")
    text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    payload = build_result()
    write_result(args.out, payload)
    print(json.dumps({
        "out": str(args.out),
        "core_pass": payload["core_pass"],
        "verdict": payload["verdict"],
        "predictions": payload["predictions"],
    }, ensure_ascii=False, sort_keys=True))
    return 0 if payload["core_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())