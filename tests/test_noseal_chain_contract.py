"""docs/1332: NoSealChain contract tests (headroom_noseal adoption, hard rule 1).

C1 contract: (1) NoSealChain.seal()==[]; (2) copy() preserves NoSealChain type;
(3) _propose/_rebase via copy do not drop seal override; (4) default CausalChain
seal/copy unchanged. scripts-layer subclass, src/ untouched.

Importing seal_repair_experiment pulls fine_grain_bin_experiment, which injects extra
predicates into the global REGISTRY at module load. To avoid polluting other tests
(e.g. test_chain_framework vocabulary equality), we import SR INSIDE a context manager
that snapshots REGISTRY before import and restores it on exit -- never at module level.
"""
import sys
import contextlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))
from viability_agi.chain import predicates as P
from viability_agi.chain.chain import CausalChain
from viability_agi.chain.types import Claim, Effect
from viability_agi.environment import ActionType


@contextlib.contextmanager
def sr_module():
    """Import seal_repair_experiment with REGISTRY snapshot/restore (no global pollution)."""
    snapshot = dict(P.REGISTRY)
    try:
        import seal_repair_experiment as SR
        yield SR
    finally:
        P.REGISTRY.clear()
        P.REGISTRY.update(snapshot)


def _mk_chain(cls):
    ch = cls()
    c1 = Claim(id="c1", when=(), do=ActionType.FORAGE, then=Effect.exact(1.0, 0.0),
               origin="fit")
    ch.add(c1)
    return ch


def test_noseal_seal_empty():
    with sr_module() as SR:
        ch = _mk_chain(SR.NoSealChain)
        assert ch.seal() == [], "NoSealChain.seal must return []"


def test_noseal_copy_preserves_type():
    with sr_module() as SR:
        ch = SR.NoSealChain()
        cp = ch.copy()
        assert isinstance(cp, SR.NoSealChain), "copy must preserve NoSealChain type"
        assert cp.seal() == [], "copied NoSealChain.seal must still be []"


def test_noseal_candidate_keeps_override():
    with sr_module() as SR:
        ch = _mk_chain(SR.NoSealChain)
        cp = SR._copy_as(ch, SR.NoSealChain)
        assert isinstance(cp, SR.NoSealChain)
        assert cp.seal() == []
        assert len(cp.claims) == len(ch.claims), "copy must preserve claims"


def test_default_causalchain_unchanged():
    ch = CausalChain()
    cp = ch.copy()
    assert type(cp) is CausalChain, "default copy returns CausalChain"
    assert isinstance(ch.seal(), list), "default seal returns list"