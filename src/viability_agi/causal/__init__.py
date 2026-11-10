"""A small causal-chain framework for viability experiments.

The point is not to search correlations.  Physiology supplies the *sign* each link must
have (starvation lowers survival, reserves raise it); the experiment supplies the links;
specificity across worlds decides whether a mediator belongs to the effect at all.  A chain
is only reported as supported when all five gates pass, and every gate failure is written to
an append-only ledger with the numbers that produced it.
"""

from .biology import MEDIATORS, MediatorSpec, library_for
from .engine import ChainEngine
from .gates import (
    biological_sign_ok,
    cluster_robust_mean,
    controlled_slope,
    paired_contrast,
    permutation_p95,
    random_effects,
    sign_consistency,
)
from .ledger import EvidenceLedger
from .schema import Chain, Edge, LifeRecord, validate_chain
from .scm import LinearGaussianSCM

__all__ = [
    "MEDIATORS",
    "MediatorSpec",
    "library_for",
    "ChainEngine",
    "biological_sign_ok",
    "cluster_robust_mean",
    "controlled_slope",
    "paired_contrast",
    "permutation_p95",
    "random_effects",
    "sign_consistency",
    "EvidenceLedger",
    "LinearGaussianSCM",
    "Chain",
    "Edge",
    "LifeRecord",
    "validate_chain",
]
