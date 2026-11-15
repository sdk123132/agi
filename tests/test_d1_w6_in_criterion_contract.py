"""docs/1369/1370 contract locks for the certification IN criterion (D1 + W6).

Locks the measured COUNTER-EVIDENCE, not just the intended fix:
  L1 default branch (both flags off) is bit-identical to the old geometry;
  L2 baseline same-place IN is already 0 -- max_dist exceeds r by ~5 ULP,
     so the "trivial same-place channel dominates" premise is FALSE;
  L3 D1 shrink ALONE manufactures the trivial channel (0 -> all same-place IN);
  L4 W6 is what actually removes it, and keeps genuinely separated streams IN;
  L5 the shrink constant is r*(1-cos(pi/n)), NOT meta.margins.m32.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from invariant_chain_agent import ConvexRegion  # noqa: E402

N = 32
R = 1.0
AP = R * math.cos(math.pi / N)
DELTA = R * (1.0 - math.cos(math.pi / N))


def build(centres, shrink):
    g = ConvexRegion((0.0, 0.0, 20.0, 20.0), N)
    a = AP - DELTA if shrink else AP
    for p in centres:
        for k in range(N):
            ang = 2.0 * math.pi * (k + 0.5) / N
            ax, ay = math.cos(ang), math.sin(ang)
            g.clip(ax, ay, ax * p[0] + ay * p[1] + a, {"kind": "test"})
            if g.empty:
                return g
    return g


def claim(centres, p, shrink, w6):
    g = build(centres, shrink)
    if g.empty or g.max_dist(p) > R:
        return False
    if w6 and not any(math.hypot(c[0] - p[0], c[1] - p[1]) > DELTA for c in centres):
        return False
    return True


def test_L1_default_geometry_unchanged():
    """Both flags off => apothem is exactly r*cos(pi/n), the old formula."""
    p = (3.0, 4.0)
    g_default = build([p], False)
    g_manual = ConvexRegion((0.0, 0.0, 20.0, 20.0), N)
    for k in range(N):
        ang = 2.0 * math.pi * (k + 0.5) / N
        ax, ay = math.cos(ang), math.sin(ang)
        g_manual.clip(ax, ay, ax * p[0] + ay * p[1] + R * math.cos(math.pi / N),
                      {"kind": "test"})
    assert g_default.poly == g_manual.poly
    assert g_default.max_dist(p) == g_manual.max_dist(p)


def test_L2_baseline_same_place_is_not_in():
    """The premise 'same-place self-certification dominates' is FALSE.

    max_dist(p) overshoots r by a few ULP, so the <= comparison already fails.
    """
    p = (2.243866, 13.006075)
    g = build([p], False)
    md = g.max_dist(p)
    assert md > R, "baseline same-place must NOT certify IN"
    assert 0 < md - R < 1e-12, "overshoot must be ULP-scale, not geometric"
    assert claim([p], p, False, False) is False


def test_L3_shrink_alone_manufactures_trivial_channel():
    """D1 alone turns same-place streams INTO certified IN -- the counter-evidence."""
    p = (2.243866, 13.006075)
    assert claim([p], p, False, False) is False   # baseline: not IN
    assert claim([p], p, True, False) is True     # shrink only: now trivially IN
    g = build([p], True)
    assert g.max_dist(p) < R                      # strictly off the boundary


def test_L4_w6_removes_trivial_and_keeps_separated():
    p = (2.243866, 13.006075)
    assert claim([p], p, True, True) is False     # W6 blocks self-certification
    far = (p[0] + 0.643143484, p[1])              # measured food-12 two-point sep
    assert claim([p, far], p, True, True) is True  # real separation survives
    near = (p[0] + DELTA * 0.5, p[1])             # below the margin: not separation
    assert claim([p, near], p, True, True) is False


def test_L5_delta_constant_is_not_meta_m32():
    """The shrink constant differs from meta.margins.m32; do not conflate them."""
    meta_m32 = 0.004838572376311356
    assert abs(DELTA - 0.004815273327803071) < 1e-15
    assert DELTA != meta_m32
    assert meta_m32 > DELTA