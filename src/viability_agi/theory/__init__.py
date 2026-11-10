"""Theory layer: the parts that should hold before any experiment is run.

Everything in ``viability_agi.causal`` answers "did this hold in these lives".  This package
answers the prior questions: how precise can a claim be for a given band budget, and how much
decision-relevant information does the world actually contain.  Both are checkable against
numbers already in ``results/``.
"""

from .info import (
    decision_information_bits,
    policy_class_size,
    signature_entropy_bits,
    world_signature,
)
from .power import bands_needed, mde, se_of_estimate

__all__ = [
    "bands_needed",
    "mde",
    "se_of_estimate",
    "decision_information_bits",
    "policy_class_size",
    "signature_entropy_bits",
    "world_signature",
]
