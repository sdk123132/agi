"""docs/1627 contract locks for the src OUT-walk energy guard (pure function).

K1 default-off / zero wiring: OUT_ENERGY_GUARD is False and NO src file calls
   out_walk_energy_ok (definition only) => default behaviour cannot change.
K2 semantic equivalence with the scripts guard over a grid, incl. proj==margin.
K3 monotonicity: larger margin => never fewer blocks.
K4 boundary: proj == margin blocks (<=); dist == 0 => k == 0 => proj == energy.
K5 mutation: flipping <= to < must break K4.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

import pytest

from viability_agi.chain import mechanism as M

SRC = Path(M.__file__).resolve().parent


def scripts_guard_ok(energy, dist, max_move, passive, move_cost, margin):
    """Verbatim mirror of invariant_chain_agent's V-A block condition."""
    dd = dist
    kk = math.ceil(dd / max(max_move, 1e-9))
    proj = float(energy) - kk * (float(passive) + float(move_cost))
    return proj > margin          # scripts blocks when proj <= margin


# ---------------------------------------------------------------- K1 ------
def test_k1_default_off_zero_wiring():
    assert M.OUT_ENERGY_GUARD is False
    callers = []
    for f in SRC.rglob("*.py"):
        txt = f.read_text(encoding="utf-8")
        for m in re.finditer(r"out_walk_energy_ok\s*\(", txt):
            # exclude the definition line itself
            line_start = txt.rfind("\n", 0, m.start()) + 1
            line = txt[line_start:txt.find("\n", m.start())]
            if line.strip().startswith("def "):
                continue
            callers.append(f.name)
    assert callers == [], callers


# ---------------------------------------------------------------- K2 ------
def test_k2_semantic_equivalence_grid():
    for energy in (0.0, 5.0, 20.0, 50.0, 100.0):
        for dist in (0.0, 0.5, 1.0, 3.7, 10.0):
            for margin in (0.0, 10.0, 30.0):
                a = M.out_walk_energy_ok(energy, dist, 1.0, 1.0, 1.5, margin)
                b = scripts_guard_ok(energy, dist, 1.0, 1.0, 1.5, margin)
                assert a == b, (energy, dist, margin)


# ---------------------------------------------------------------- K3 ------
def test_k3_monotone_margin():
    blocks = {}
    for margin in (0.0, 10.0, 30.0, 60.0):
        n = 0
        for energy in range(0, 101, 5):
            for dist in (1.0, 3.0, 7.0):
                if not M.out_walk_energy_ok(energy, dist, 1.0, 1.0, 1.5, margin):
                    n += 1
        blocks[margin] = n
    ms = sorted(blocks)
    assert all(blocks[a] <= blocks[b] for a, b in zip(ms, ms[1:]))


# ---------------------------------------------------------------- K4 ------
def test_k4_boundary():
    # proj == margin must BLOCK (ok False): energy 20, k=2, costs 2.5 => proj 15
    assert M.out_walk_energy_ok(20.0, 2.0, 1.0, 1.0, 1.5, 15.0) is False
    assert M.out_walk_energy_ok(20.0, 2.0, 1.0, 1.0, 1.5, 14.999) is True
    # dist 0 => k 0 => proj == energy
    assert M.out_walk_energy_ok(50.0, 0.0, 1.0, 1.0, 1.5, 49.0) is True
    assert M.out_walk_energy_ok(50.0, 0.0, 1.0, 1.0, 1.5, 50.0) is False


# ---------------------------------------------------------------- K5 ------
def test_k5_mutation_detectable():
    # a "<" variant would ACCEPT proj==margin; K4's first assert catches it
    def mutated(energy, dist, max_move, passive, move_cost, margin):
        k = math.ceil(dist / max(max_move, 1e-9))
        proj = float(energy) - k * (float(passive) + float(move_cost))
        return proj >= margin
    assert mutated(20.0, 2.0, 1.0, 1.0, 1.5, 15.0) is True   # mutation accepts
    assert M.out_walk_energy_ok(20.0, 2.0, 1.0, 1.0, 1.5, 15.0) is False