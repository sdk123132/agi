"""The biological prior: what each mediator is, and which way physiology says it must point.

This module is the part that makes the framework biological rather than statistical.  For
each mediator we pre-register

* what physiological quantity it stands for,
* the sign its child-to-survival link must have according to viability theory,
* which confounders have to be controlled for the link to mean anything.

A fitted link whose sign contradicts the prior is not a discovery; it is treated as
evidence that the mediator is carrying something else (spawn luck, block difficulty, or an
accumulation artefact), and the chain is rejected with ``biological_sign_violation``.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .schema import Edge


@dataclass(frozen=True)
class MediatorSpec:
    name: str
    variable: str
    anchor: int
    quantity: str
    rationale: str
    expected_sign_to_survival: int
    confounders: tuple[str, ...] = field(default=("spawn_d", "energy0"))

    def as_dict(self) -> dict:
        return {"name": self.name, "variable": self.variable, "anchor": self.anchor,
                "quantity": self.quantity, "rationale": self.rationale,
                "expected_sign_to_survival": self.expected_sign_to_survival,
                "confounders": list(self.confounders)}


# Anchors are early on purpose: HORIZON is 300 steps, so 20/60 are inside the first fifth of
# a life and the mediator cannot accumulate because the outcome took a long time.
MEDIATORS: tuple[MediatorSpec, ...] = (
    MediatorSpec(
        name="early_reserve",
        variable="energy",
        anchor=20,
        quantity="stored energy at step 20",
        rationale="step 20 is the only anchor both arms reach in full, so a link measured "
                  "there carries no truncation selection; if the effect is a matter of "
                  "starting well, it has to show up this early",
        expected_sign_to_survival=+1,
    ),
    MediatorSpec(
        name="early_intake",
        variable="meals",
        anchor=20,
        quantity="meals eaten by step 20",
        rationale="same argument as early_reserve: a fully observed window, so an intake "
                  "link there cannot be a survivor artefact",
        expected_sign_to_survival=+1,
    ),
    MediatorSpec(
        name="reserve",
        variable="energy",
        anchor=60,
        quantity="stored energy at step 60",
        rationale="viability theory: the reserve is the buffer that absorbs variance in "
                  "intake; a larger reserve at a fixed early time must raise survival",
        expected_sign_to_survival=+1,
    ),
    MediatorSpec(
        name="stress",
        variable="e_min",
        anchor=60,
        quantity="lowest energy reached before step 60",
        rationale="the stress load already incurred predicts how close the life came to "
                  "the viability boundary; deeper dips must lower survival",
        expected_sign_to_survival=+1,
    ),
    MediatorSpec(
        name="intake",
        variable="meals",
        anchor=60,
        quantity="meals eaten by step 60",
        rationale="nutrient acquisition rate is the proximal driver of the reserve, so at "
                  "a fixed early time more meals must raise survival",
        expected_sign_to_survival=+1,
    ),
    MediatorSpec(
        name="risk",
        variable="low_e_steps",
        anchor=60,
        quantity="steps spent below 15% of the energy ceiling",
        rationale="time spent near the boundary is exposure: more such steps must lower "
                  "survival",
        expected_sign_to_survival=-1,
    ),
    MediatorSpec(
        name="information",
        variable="cov",
        anchor=60,
        quantity="distinct cells observed by step 60",
        rationale="information lowers the variance of future intake; the sign is expected "
                  "positive but is weaker than the physiological ones, so it is registered "
                  "as a secondary mediator",
        expected_sign_to_survival=+1,
    ),
    MediatorSpec(
        name="travel",
        variable="dist",
        anchor=60,
        quantity="path length walked by step 60",
        rationale="travel is a cost against a finite budget; at a fixed time more of it "
                  "must lower survival",
        expected_sign_to_survival=-1,
    ),
    # docs/718: the first round left reserve and risk indistinguishable at step 60, so two
    # late anchors enter.  They are conditional statements about lives that reach step 180,
    # and the engine now carries a selection gate so that a truncation gap cannot be read as
    # a mechanism.
    MediatorSpec(
        name="late_reserve",
        variable="energy",
        anchor=180,
        quantity="stored energy at step 180",
        rationale="if the effect is a matter of arriving at the late window with a buffer "
                  "rather than of early foraging, the reserve at 180 is where the two arms "
                  "should separate",
        expected_sign_to_survival=+1,
    ),
    MediatorSpec(
        name="late_stress",
        variable="e_min",
        anchor=180,
        quantity="lowest energy reached before step 180",
        rationale="stress accumulated up to the late window summarises every near-miss on "
                  "the boundary so far",
        expected_sign_to_survival=+1,
    ),
    MediatorSpec(
        name="turning",
        variable="turning",
        anchor=180,
        quantity="direction reversals by step 180",
        rationale="reversals are a crude proxy for re-planning; the biological prior is "
                  "deliberately left agnostic because a reversal can be either a correction "
                  "or a thrash",
        expected_sign_to_survival=0,
    ),
)


def library_for(names: list[str] | None = None) -> tuple[MediatorSpec, ...]:
    if names is None:
        return MEDIATORS
    wanted = set(names)
    missing = wanted - {m.name for m in MEDIATORS}
    if missing:
        raise KeyError(f"unknown mediator(s): {sorted(missing)}")
    return tuple(m for m in MEDIATORS if m.name in wanted)


def chain_for(spec: MediatorSpec, intervention: str = "policy") -> list[Edge]:
    """The two-edge chain: intervention -> mediator -> survival."""
    return [
        Edge(parent=intervention, child=spec.name, anchor=spec.anchor,
             rationale=f"policy changes {spec.quantity}", expected_sign=0),
        Edge(parent=spec.name, child="alive", anchor=spec.anchor,
             rationale=spec.rationale,
             expected_sign=spec.expected_sign_to_survival),
    ]
