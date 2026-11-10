"""How much decision-relevant information does this world contain?

This is the layer that decides whether scaling a model can possibly pay off, and it can be
measured rather than argued:

* ``policy_class_size`` counts the poses the selector can actually take.  The number is small
  by construction, so the decision the agent faces carries only a few bits.
* ``signature_entropy_bits`` measures how varied the worlds are, by hashing each generated
  world and taking the empirical entropy of the hashes over a sample of seeds.

A model whose capacity is astronomically larger than the number of distinguishable decisions
is not going to help by growing; the binding quantity is the entropy on the right-hand side.
"""

from __future__ import annotations

import hashlib
import math
from collections import Counter

POLICY_HORIZONS = (1.0, 1.5, 2.0)
POLICY_MARGINS = (0.10, 0.20, 0.30)
MARGIN_FREE_PICKS = ("cells", "value", "rate", "rate_rt")
MARGIN_PICKS = ("nearest", "farthest")


def policy_class_size() -> int:
    """Number of distinct selector poses, counted from the grid rather than quoted."""
    return len(MARGIN_FREE_PICKS) * len(POLICY_HORIZONS) + \
        len(MARGIN_PICKS) * len(POLICY_MARGINS) * len(POLICY_HORIZONS)


def decision_information_bits(n_policies: int | None = None) -> float:
    n = n_policies if n_policies is not None else policy_class_size()
    return math.log2(n) if n > 1 else 0.0


def world_signature(cfg) -> str:
    """Canonical hash of a world: resource and hazard geometry plus energy."""
    parts = []
    for r in getattr(cfg, "resources", ()):
        parts.append("%.3f,%.3f,%.3f" % (r.x, r.y, r.energy))
    for h in getattr(cfg, "hazards", ()):
        parts.append("%.3f,%.3f" % (h.x, h.y))
    blob = "|".join(parts).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:16]


def signature_entropy_bits(signatures) -> dict:
    """Empirical entropy of the observed world signatures.

    Reported as bits, with the collision count so the reader can see whether the sample was
    large enough to have found duplicates at all.
    """
    counts = Counter(signatures)
    n = sum(counts.values())
    if n == 0:
        return {"n": 0, "distinct": 0, "entropy_bits": 0.0, "duplicates": 0}
    h = -sum((c / n) * math.log2(c / n) for c in counts.values())
    return {"n": n, "distinct": len(counts), "entropy_bits": round(h, 4),
            "duplicates": n - len(counts),
            "max_possible_bits": round(math.log2(n), 4)}
