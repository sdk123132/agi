"""docs/1078 Stage3c spatial certification predicates (scripts-layer, no src/ change).

The chain learner's predicate vocabulary (src/viability_agi/chain/predicates.py)
has distance/energy bins but NO certification IN/OUT predicate (docs/1057 s6.2
gap #2).  This module extends the vocabulary AT RUNTIME by adding two predicates
to predicates.REGISTRY (the src file bytes are NOT modified):

  认证IN  : the agent's OWN certification claims the nearest visible resource is
            IN (bite would land) at the current step.
  认证OUT : the agent's OWN certification claims it is OUT (bite would miss).

These read ONLY the agent's certification state (a scripts-layer context set per
step by the runner), never world truth.  The context maps the current observation
to the agent's claim about the nearest resource.  When no certification is
available the predicates are False (the chain must find that the certified region
is where forage pays).

Injection is a runtime monkey-patch of predicates.REGISTRY / ENTAILS / EXCLUSIVE;
importing this module and calling install() is the only side effect.  src/ is
read-only throughout.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import predicates as P  # noqa: E402

# scripts-layer per-step context: id(observation) -> "in"|"out"|"amb"
_CERT_CTX: dict[int, str] = {}


def set_cert(obs, claim: str) -> None:
    """Runner sets the agent's certification claim for this observation."""
    _CERT_CTX[id(obs)] = claim


def clear_cert() -> None:
    _CERT_CTX.clear()


def _cert_of(obs) -> str:
    return _CERT_CTX.get(id(obs), "amb")


def _cert_in(obs) -> bool:
    return _cert_of(obs) == "in"


def _cert_out(obs) -> bool:
    return _cert_of(obs) == "out"


INSTALLED = False


def install() -> tuple[str, ...]:
    """Add certification predicates to the runtime registry.  Idempotent."""
    global INSTALLED
    P.REGISTRY["认证IN"] = _cert_in
    P.REGISTRY["认证OUT"] = _cert_out
    # 认证IN / 认证OUT are mutually exclusive (one claim per nearest resource).
    if ("认证IN", "认证OUT") not in P.EXCLUSIVE:
        P.EXCLUSIVE = P.EXCLUSIVE + (("认证IN", "认证OUT"),)
    # entailment: certified IN implies a resource is visible.
    P.ENTAILS["认证IN"] = ("有粮可见",)
    P.ENTAILS["认证OUT"] = ("有粮可见",)
    INSTALLED = True
    return ("认证IN", "认证OUT")


def vocabulary_with_cert(base: str = "full") -> tuple[str, ...]:
    """Base vocabulary plus the two certification predicates."""
    install()
    return tuple(sorted(set(P.VOCABULARIES[base]) | {"认证IN", "认证OUT"}))