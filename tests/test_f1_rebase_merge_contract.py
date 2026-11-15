"""docs/1350/1351: F1 stale-rebase merge contract (hard rule 1).

Five contracts, each asserting concrete values / containment, not "type is correct":
  1. default off keeps the historical overwrite (and thereby REPRODUCES the defect)
  2. merge=True hulls against the CURRENT interval
  3. monotonic: a later candidate never narrows an earlier accept
  4. max_width guard: refuse to widen past the cap, keep current value
  5. split branch region-uniqueness guard unchanged under both modes

Contract 1 doubles as the defect-existence witness (D5 in docs/1350): if the default
mode did NOT narrow, the defect claim would be unfounded and the fix must be withdrawn.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain.learn import Candidate, ChainLearner  # noqa: E402
from viability_agi.chain.chain import CausalChain  # noqa: E402
from viability_agi.chain.types import Claim, Effect  # noqa: E402
from viability_agi.environment import ActionType  # noqa: E402


def _learner(merge: bool) -> ChainLearner:
    lr = ChainLearner(rebase_merge=merge)
    lr.chain = CausalChain()
    lr.chain.add(Claim(id="C01", when=(), do=ActionType.FORAGE,
                       then=Effect(-1.0, -1.0, 0.0, 0.0), origin="fit"))
    return lr


def _widen(target: str, effect: Effect) -> Candidate:
    return Candidate(kind="widen", chain=CausalChain(), reason="test", trigger=None,
                     target_id=target, new_effect=effect)


def _energy(lr: ChainLearner) -> tuple[float, float]:
    eff = lr.chain.claims["C01"].then
    return (eff.energy_lo, eff.energy_hi)


def test_default_off_reproduces_stale_overwrite():
    """D5 witness: two stale widens in one round; default mode NARROWS the accept."""
    lr = _learner(merge=False)
    first = _widen("C01", Effect(-2.0, -1.0, 0.0, 0.0))   # accept: [-2, -1]
    lr.chain = lr._rebase(first)
    assert _energy(lr) == (-2.0, -1.0)
    stale = _widen("C01", Effect(-1.0, -0.5, 0.0, 0.0))   # proposed against [-1, -1]
    lr.chain = lr._rebase(stale)
    assert _energy(lr) == (-1.0, -0.5), "default mode must keep historical overwrite"
    assert -2.0 not in _energy(lr), "defect reproduced: earlier accept was narrowed away"


def test_merge_hulls_against_current():
    lr = _learner(merge=True)
    lr.chain = lr._rebase(_widen("C01", Effect(-2.0, -1.0, 0.0, 0.0)))
    assert _energy(lr) == (-2.0, -1.0)
    lr.chain = lr._rebase(_widen("C01", Effect(-1.0, -0.5, 0.0, 0.0)))
    assert _energy(lr) == (-2.0, -0.5), "merge must hull current with candidate"


def test_merge_is_monotone_never_narrows():
    lr = _learner(merge=True)
    seen = []
    for eff in (Effect(-2.0, -1.0, 0.0, 0.0),
                Effect(-1.0, -0.5, 0.0, 0.0),
                Effect(-1.2, -1.1, 0.0, 0.0)):
        lr.chain = lr._rebase(_widen("C01", eff))
        seen.append(lr.chain.claims["C01"].then)
    for earlier, later in zip(seen, seen[1:]):
        assert later.contains(earlier), "each rebase must contain the previous interval"
    assert _energy(lr) == (-2.0, -0.5)


def test_merge_respects_max_width():
    lr = ChainLearner(rebase_merge=True, max_width=1.0)
    lr.chain = CausalChain()
    lr.chain.add(Claim(id="C01", when=(), do=ActionType.FORAGE,
                       then=Effect(-1.0, -1.0, 0.0, 0.0), origin="fit"))
    lr.chain = lr._rebase(_widen("C01", Effect(-5.0, -1.0, 0.0, 0.0)))  # hull width 4 > 1
    assert _energy(lr) == (-1.0, -1.0), "over-cap widen must keep the current value"
    lr.chain = lr._rebase(_widen("C01", Effect(-1.5, -1.0, 0.0, 0.0)))  # width 0.5 <= 1
    assert _energy(lr) == (-1.5, -1.0), "within-cap widen must still apply"


def test_split_guard_unchanged_both_modes():
    for merge in (False, True):
        lr = _learner(merge=merge)
        child = Claim(id="C02", when=("有粮可见",), do=ActionType.FORAGE,
                      then=Effect(-1.0, -1.0, 0.0, 0.0), origin="refine")
        cand = Candidate(kind="split", chain=CausalChain(), reason="test", trigger=None,
                         target_id="C01", new_id="C02", new_claim=child)
        assert lr._rebase(cand) is not None, "first split on a free region must apply"
        lr.chain.add(child)
        again = Candidate(kind="split", chain=CausalChain(), reason="test", trigger=None,
                          target_id="C01", new_id="C03",
                          new_claim=Claim(id="C03", when=("有粮可见",),
                                          do=ActionType.FORAGE,
                                          then=Effect(-1.0, -1.0, 0.0, 0.0)))
        assert lr._rebase(again) is None, "occupied region must still refuse a second edge"