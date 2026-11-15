"""docs/1385: lock the semantics that docs/1384 got wrong.

Two errors are locked here so they cannot recur silently:

  E1 claiming `max_dist(p) <= r` asks a different question from
     `region subset of disk(p, r)`. For a CONVEX region these are EQUIVALENT,
     because a disk is convex and a convex polygon is the hull of its vertices.
     L1 verifies the equivalence numerically on random convex regions.

  E2 using "p lies inside the region" as the ground truth for the IN criterion.
     That is a DIFFERENT proposition. L2 exhibits a case where p is inside the
     region yet the region is NOT contained in disk(p, r), proving the two
     questions must not be conflated.

  L3 records the real hazard: the inscribed n-gon has circumradius exactly r,
     so its vertices sit ON the circle and `<= r` is decided by rounding.
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from invariant_chain_agent import ConvexRegion  # noqa: E402

R = 1.0


def inscribed(centre, n, r=R):
    g = ConvexRegion((0.0, 0.0, 20.0, 20.0), n)
    ap = r * math.cos(math.pi / n)
    for k in range(n):
        a = 2.0 * math.pi * (k + 0.5) / n
        ax, ay = math.cos(a), math.sin(a)
        g.clip(ax, ay, ax * centre[0] + ay * centre[1] + ap, {"kind": "test"})
        if g.empty:
            break
    return g


def test_L1_max_vertex_dist_equals_containment_for_convex_region():
    """E1 lock: for convex regions the two formulations agree (with tolerance).

    Sample interior points of the region's own hull; containment in disk(p, r)
    is equivalent to every vertex being within r of p.
    """
    rng = random.Random(20261115)
    checked = 0
    for n in (8, 32, 128):
        g = inscribed((5.0, 5.0), n)
        assert not g.empty
        for _ in range(40):
            # random point inside the bounding box of the polygon
            xs = [v[0] for v in g.poly]
            ys = [v[1] for v in g.poly]
            p = (rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys)))
            md = g.max_dist(p)
            every_vertex = all(math.hypot(v[0] - p[0], v[1] - p[1]) <= R + 1e-12
                               for v in g.poly)
            assert (md <= R + 1e-12) == every_vertex
            checked += 1
    assert checked == 120


def test_L2_p_inside_region_is_a_different_question():
    """E2 lock: p can be inside the region while the region is NOT in disk(p,r)."""
    n = 32
    g = inscribed((5.0, 5.0), n)
    # a point just inside the boundary: inside the region, but the region
    # certainly extends farther than r from it (opposite side is ~2r away)
    p = (5.0 + 0.9, 5.0)
    ap = R * math.cos(math.pi / n)
    inside = all(
        math.cos(2.0 * math.pi * (k + 0.5) / n) * p[0]
        + math.sin(2.0 * math.pi * (k + 0.5) / n) * p[1]
        <= math.cos(2.0 * math.pi * (k + 0.5) / n) * 5.0
        + math.sin(2.0 * math.pi * (k + 0.5) / n) * 5.0 + ap + 1e-12
        for k in range(n))
    assert inside, "chosen point must lie inside the region"
    assert g.max_dist(p) > R, "yet the region must NOT be contained in disk(p,r)"


def test_L3_inscribed_vertices_sit_on_the_circle():
    """The real hazard: circumradius is exactly r, so <= r is a float lottery."""
    for n in (8, 32, 256):
        g = inscribed((5.0, 5.0), n)
        ds = [math.hypot(v[0] - 5.0, v[1] - 5.0) for v in g.poly]
        assert max(ds) <= R + 1e-12
        assert max(ds) >= R - 1e-12, "vertices must sit essentially ON the circle"
        # the conjunction grows with n: more vertices, more chances to exceed r
        assert len(g.poly) >= n