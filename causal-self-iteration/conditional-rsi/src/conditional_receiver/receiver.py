"""OLD / NAIVE / RECEIVER arms for C0."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .packet import InheritancePacket
from .worlds import Fit, Point, World, all_fits, consistent_fits, fit_candidate, max_disagreement_probe


@dataclass(frozen=True)
class Decision:
    arm: str
    chosen: str | None
    abstained: bool
    probes: tuple[float, ...]
    observations: tuple[Point, ...]
    trace: tuple[str, ...]

    def to_dict(self) -> dict:
        return {
            "arm": self.arm,
            "chosen": self.chosen,
            "abstained": self.abstained,
            "probes": list(self.probes),
            "observations": [[x, y] for x, y in self.observations],
            "trace": list(self.trace),
        }


def run_old(world: World) -> Decision:
    """No inheritance: choose only if exactly one candidate fits public data."""
    points = world.public_points
    fits = all_fits(points)
    consistent = [fit.candidate for fit in fits if fit.exact]
    if len(consistent) == 1:
        chosen, abstained = consistent[0], False
        trace = (f"unique_consistent={consistent[0]}",)
    else:
        chosen, abstained = None, True
        trace = (f"ambiguous_consistent={','.join(consistent)}", "abstain", "fallback=quadratic_unit")
    return Decision("OLD", chosen, abstained, (), points, trace)


def run_naive(packet: InheritancePacket, world: World) -> Decision:
    """Inherit the source prior and ignore target ambiguity."""
    chosen = packet.top_prior()
    fit = fit_candidate(chosen, world.public_points)
    if fit is None:
        raise ValueError(f"prior candidate {chosen!r} cannot fit public evidence")
    trace = (
        f"source_probe_budget={packet.probe_budget}",
        f"ignored_consistency={','.join(f.candidate for f in all_fits(world.public_points) if f.exact)}",
        f"chosen_by_prior={chosen}",
    )
    return Decision("NAIVE", chosen, False, (), world.public_points, trace)


def _tiebreak_choice(packet: InheritancePacket, consistent: list[Fit], points: tuple[Point, ...]) -> str | None:
    """Declared simplest-consistent tie-break for a spent-probe ambiguity.

    Only applies when the packet declares a ``tiebreak_order`` and at least
    three distinct x were observed.  With three distinct public/probe points a
    surviving ambiguity can only be the ``offset``/``affine`` coincidence, whose
    two fits agree on every x; the quadratic term is already identified, so the
    choice cannot trade quality for a shorter description in that case.
    """
    if not packet.tiebreak_order:
        return None
    distinct = {x for x, _ in points}
    if len(distinct) < 3:
        return None
    survivors = {fit.candidate for fit in consistent}
    for candidate in packet.tiebreak_order:
        if candidate in survivors:
            return candidate
    return None


def run_receiver(packet: InheritancePacket, world: World) -> Decision:
    """Conditional reception: probe only on public ambiguity, then select."""
    points = world.public_points
    probes: list[float] = []
    trace: list[str] = []
    budget = packet.probe_budget

    while True:
        fits = all_fits(points)
        consistent = [fit for fit in fits if fit.exact]
        trace.append(f"consistent={','.join(fit.candidate for fit in consistent) or 'none'}")
        if len(consistent) == 1:
            chosen = consistent[0].candidate
            trace.append(f"unique_consistent={chosen}")
            return Decision("RECEIVER", chosen, False, tuple(probes), points, tuple(trace))
        if len(consistent) == 0:
            trace.append("no_consistent_candidate")
            return Decision("RECEIVER", None, True, tuple(probes), points, tuple(trace))
        if budget <= 0 or packet.ambiguity_policy == "abstain":
            chosen = _tiebreak_choice(packet, consistent, points)
            if chosen is not None:
                trace.append(f"tiebreak_simplest_consistent={chosen}")
                return Decision("RECEIVER", chosen, False, tuple(probes), points, tuple(trace))
            trace.append("ambiguous_without_probe")
            return Decision("RECEIVER", None, True, tuple(probes), points, tuple(trace))

        probe_x = max_disagreement_probe(
            tuple(consistent),
            packet.probe_grid,
            {x for x, _ in points},
        )
        probe_y = world.query(probe_x)
        probes.append(probe_x)
        budget -= 1
        trace.append(f"probe x={probe_x:g} y={probe_y:g}")
        points = points + ((probe_x, probe_y),)


def decision_fit(decision: Decision, world: World) -> Fit:
    """Evaluator-side fit; abstention uses the frozen conservative fallback."""
    candidate = decision.chosen if decision.chosen is not None else "quadratic_unit"
    fit = fit_candidate(candidate, decision.observations)
    if fit is None:
        raise ValueError(f"cannot evaluate candidate {candidate!r}")
    return fit