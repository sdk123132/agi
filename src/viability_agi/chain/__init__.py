"""A causal-chain framework where the chain is both the world model and the thing
that self-improvement edits.

Design commitments, in the order they matter:

1. Every edge is a readable sentence anchored to replayable events. No fitted weights,
   no hidden parameters, no probability in the decision path.
2. Judgment is by concrete counterexample, not by interval estimate. An error is a
   counted event you can go watch.
3. Causal inference and self-improvement are one loop: the product of inference (the
   chain) is exactly the object that revision writes to.
4. Statistics, where it appears at all, sits in the referee's chair judging the
   framework across worlds — never inside the agent choosing an action.

Disclosed limits of this version: the predicate vocabulary is hand-written; derivation
evolves the body and holds the visible scene fixed.
"""

from .active_explore import ActiveExploreAgent, analyze_tau_bounds
from .agent import ChainAgent
from .chain import CausalChain, Derivation, Prediction
from .learn import Candidate, ChainLearner, Evidence, Refutation, Score, score_chain
from .mechanism import Mechanism, Param, ParamStore, TERM_LIBRARY
from .mechlearn import MechLearner
from .mech_agent import MechAgent
from .mech_agent_v05 import MechAgentV05
from .observe import ChainObserver, transitions_from_log
from .tracking import GridConfig, ResourceTracker, TrackingSystem
from .types import Anchor, Claim, Effect, Transition

__all__ = [
    "ActiveExploreAgent",
    "Anchor",
    "Candidate",
    "CausalChain",
    "ChainAgent",
    "ChainLearner",
    "ChainObserver",
    "Claim",
    "Derivation",
    "Effect",
    "Evidence",
    "GridConfig",
    "MechAgent",
    "MechAgentV05",
    "MechLearner",
    "Mechanism",
    "Param",
    "ParamStore",
    "Prediction",
    "Refutation",
    "ResourceTracker",
    "Score",
    "TERM_LIBRARY",
    "TrackingSystem",
    "Transition",
    "analyze_tau_bounds",
    "score_chain",
    "transitions_from_log",
]