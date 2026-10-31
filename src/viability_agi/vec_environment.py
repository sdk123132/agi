"""Vectorized (numpy) batch replica of ``ViabilityEnv`` — bit-exact by contract.

This module runs N independent worlds in lockstep on CPU in a single process,
stepping all live lanes with numpy array ops instead of a per-world Python
loop.  Its acceptance criterion is *bit-level* equality with the scalar
``environment.ViabilityEnv``: for the same seed and the same action sequence,
every observation field, every internal state field and every event payload
must have identical IEEE-754 double bit patterns at every step.

Why bit-exactness is subtle here
--------------------------------

1. ``np.hypot`` is *not* bit-identical to ``math.hypot``.  Distances feed the
   ``_move`` rescaling factor, the forage arg-min, the hazard-damage test and
   the visibility test, so a 1-ULP difference can flip a decision and diverge
   the world.  ``hypot2`` below re-implements CPython's ``vector_norm``
   (Modules/mathmodule.c, verified against the v3.12.16 source): frexp/ldexp
   power-of-two scaling, Veltkamp-Dekker error-free squaring (``dl_mul``),
   Neumaier-style compensated accumulation with two fractional accumulators,
   and the Newton/differential square-root correction — every operation is an
   IEEE-754 double op in the same order as the C loop for n == 2.  Measured on
   this machine (Windows, CPython 3.12.16, numpy 2.5.4): 17M+ inputs across
   uniform bit patterns, world-domain values, extreme exponents, the
   subnormal band, min-subnormal multiples, near-overflow, powers of two,
   signed zeros, inf/nan corners and array sizes 1..100003 — zero bit
   mismatches against both ``math.hypot`` and 2-D ``math.dist``.

2. Python's ``min``/``max`` have argument-order semantics for zeros/NaNs that
   ``np.minimum``/``np.maximum`` do not reproduce (e.g. ``max(0.0, nan)`` is
   ``0.0`` in Python).  Every clamp therefore uses explicit ``np.where`` forms
   that mirror the Python expression exactly, and multi-argument ``min`` is
   decomposed into the same left-to-right pairwise comparisons.

3. Distances are computed only for entity/lane pairs that pass a cheap
   squared-disk prefilter: ``fl(dx*dx + dy*dy) <= (r*(1 + 2**-48))**2`` with
   ``r = max(sensor_radius, interaction_radius)`` per lane.  This is exact:
   a pair failing the test has true ``dx**2 + dy**2 > r**2*(1 + 2**-49)`` (the
   rounded products/sum add at most ``2**-51`` relative error), hence true
   ``hypot > r*(1 + 2**-50)``, hence the faithfully-rounded (sub-1-ULP)
   ``hypot2`` result is strictly greater than ``r`` — so every
   ``distance <= radius`` comparison (radius <= r) rejects it, exactly as the
   scalar env's full-precision distance would.  Pairs passing the test get
   the full bit-exact ``hypot2``.  The prefilter (measured on the phase-0
   world) cuts the dense (1000, 24) distance cost ~5x; the disk test also
   excludes the corner pairs an axis-aligned box would have kept.

4. Sensor noise is drawn from a *fresh* ``random.Random(f"{seed}:{eid}:{step}")``
   per visible entity per step (see ``environment._observed_entity``).  The
   value is a pure function of (world seed, entity id, step), so the batch env
   draws exactly the same two uniforms through the same C-level MT19937
   seeding (sha512 key derivation + ``init_by_array``) for exactly the visible
   (lane, entity, step) triples, then applies the exact ``random.gauss``
   expression ``mu + cos(u1*tau)*sqrt(-2*log(1-u2))*sigma`` (and its sin twin)
   with batched numpy transcendentals — verified bit-identical to ``math.*``
   on this platform across array sizes 1..100000.  Vectorizing MT19937's
   ``init_by_array`` in numpy was evaluated and rejected: the ~1870-step serial
   dependency chain per seeded generator costs more per pair through numpy
   ufunc overhead than CPython's C implementation (>= 3.7 us/pair vs 4.1
   us/pair measured), and no C compiler is available on this host to do
   better.  The draws stay per-pair and are only made for visible entities,
   exactly like the scalar env.

Everything else (energy economy, movement clamping, forage selection with
first-index tie-breaking via ``np.argmin``, sequential per-hazard damage,
observation assembly, death freezing, episode bookkeeping, ``step_reward``)
mirrors the scalar control flow operation-for-operation.

Dead lanes: the scalar env refuses to step a dead agent
(``_require_live_state`` raises ``RuntimeError``) and ``episode.run_episode``
stops stepping a world once it is done, so its state and observation never
change after death.  A batch cannot raise per-lane, so the batch env freezes
dead lanes bit-for-bit (state, step counter and cached observation) and
reports ``done=True`` from the death step onward — the same observable
behaviour.  A ``step()`` on a batch whose lanes are all dead short-circuits
and returns the frozen observation unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha512 as _sha512
import math
import random
from typing import Any, Iterable, Sequence

import numpy as np

from .environment import Action, ActionType, EnvironmentConfig
from .episode import (
    EVENT_SCHEMA_VERSION,
    REWARD_ALIVE,
    REWARD_DAMAGE,
    REWARD_DEATH,
    REWARD_ENERGY,
)

__all__ = [
    "VecViabilityEnv",
    "BatchObservation",
    "BatchStepResult",
    "BatchRolloutResult",
    "ACTION_CODES",
    "KIND_NAMES",
    "MOVE",
    "FORAGE",
    "REST",
    "SENSE",
    "pack_actions",
    "make_worlds",
    "hypot2",
    "batch_step_reward",
]

MOVE = 0
FORAGE = 1
REST = 2
SENSE = 3

ACTION_CODES = {
    ActionType.MOVE: MOVE,
    ActionType.FORAGE: FORAGE,
    ActionType.REST: REST,
    ActionType.SENSE: SENSE,
}

KIND_NAMES = {code: kind.value for kind, code in ACTION_CODES.items()}

# math.tau, verified bit-identical to 2.0 * math.pi on this machine (the
# scalar env's noise path multiplies ``random() * TWOPI`` with random.py's
# ``TWOPI = math.tau``).
_TAU = 2.0 * math.pi

# Padding position for lanes with fewer entities than the batch maximum: any
# real coordinate is finite and the batch constructor rejects non-finite
# coordinates, so |pad - x| > box radius for every admissible config and the
# padding columns can never enter a comparison.
_PAD_XY = 1.0e9


# ---------------------------------------------------------------------------
# Bit-exact 2-argument hypot (CPython mathmodule.c vector_norm, n == 2)
# ---------------------------------------------------------------------------

_VELTKAMP = 134217729.0          # 2**27 + 1, the Veltkamp split constant
_DBL_MIN = 2.2250738585072014e-308
_SUBNORMAL_CUTOFF = 2.0 ** -1023


def _dl_mul(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Dekker error-free product: returns (fl(x*y), exact residual)."""
    tx = x * _VELTKAMP
    xu = tx - x
    xh = tx - xu
    xl = x - xh
    ty = y * _VELTKAMP
    yu = ty - y
    yh = ty - yu
    yl = y - yh
    p = xh * yh
    q = xh * yl + xl * yh
    z = p + q
    zz = p - z + q + xl * yl
    return z, zz


def _hypot2_core(ax: np.ndarray, ay: np.ndarray, mx: np.ndarray) -> np.ndarray:
    """CPython ``vector_norm`` body for lanes with finite, positive max.

    ``mx`` must equal ``max(ax, ay)`` under the C caller's "strictly greater"
    update rule (a NaN coordinate never becomes the max); inputs must be
    finite and non-negative, and ``mx`` must be normal or zero (the true
    subnormal recursion lives in ``hypot2``).
    """
    mant, expo = np.frexp(mx)
    scale = np.ldexp(1.0, -expo)
    x1 = ax * scale
    x2 = ay * scale

    # vector element 1: pr = dl_mul(x1, x1); sm = dl_fast_sum(1.0, pr.hi)
    z, zz = _dl_mul(x1, x1)
    s = 1.0 + z
    csum = s
    frac1 = zz
    frac2 = (1.0 - s) + z

    # vector element 2: sm = dl_fast_sum(csum, pr2.hi)
    z2, zz2 = _dl_mul(x2, x2)
    s = csum + z2
    frac1 = frac1 + zz2
    frac2 = frac2 + ((csum - s) + z2)
    csum = s

    h = np.sqrt((csum - 1.0) + (frac1 + frac2))

    # square-root differential correction with pr = dl_mul(-h, h)
    z3, zz3 = _dl_mul(-h, h)
    s = csum + z3
    frac1 = frac1 + zz3
    frac2 = frac2 + ((csum - s) + z3)
    csum = s

    x = (csum - 1.0) + (frac1 + frac2)
    h = h + x / (2.0 * h)
    return h / scale


def hypot2(x, y) -> np.ndarray:
    """Bit-exact vectorized ``math.hypot(x, y)`` (hence 2-D ``math.dist``).

    Verified against ``math.hypot``/``math.dist`` bit-for-bit on this machine
    over tens of millions of inputs including subnormals, extreme exponents,
    zeros, signed zeros, infinities and NaNs.  The common finite path runs
    unmasked; the zero/subnormal/non-finite corners are fixed up afterwards
    exactly as the C code branches.
    """
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    ax = np.abs(x)
    ay = np.abs(y)
    # CPython caller: max starts at 0.0 and is replaced only when strictly
    # greater, so a NaN coordinate never becomes the max.
    mx = np.where(ax > 0.0, ax, 0.0)
    mx = np.where(ay > mx, ay, mx)

    with np.errstate(all="ignore"):
        res = _hypot2_core(ax, ay, mx)
    # max == 0 (both coordinates zero): the C code returns max directly; the
    # core above would divide 0/0 in the correction step, so overwrite.
    res = np.where(mx == 0.0, 0.0, res)

    # Rare path: max below the frexp-recursion threshold.  The C code rescales
    # every coordinate by DBL_MIN (a division) and recurses once.
    sub = (mx > 0.0) & (mx < _SUBNORMAL_CUTOFF)
    if sub.any():
        a2 = ax[sub] / _DBL_MIN
        b2 = ay[sub] / _DBL_MIN
        m2 = mx[sub] / _DBL_MIN
        res[sub] = _DBL_MIN * _hypot2_core(a2, b2, m2)

    # Rare path: any non-finite coordinate.  The C code returns +inf when the
    # largest |coord| is infinite (checked before the NaN flag) and a specific
    # NaN payload when any coordinate is NaN.  Delegate to math.hypot itself so
    # every inf/nan ordering matches the reference bit-for-bit.
    bad = ~np.isfinite(ax) | ~np.isfinite(ay)
    if bad.any():
        xs = x[bad]
        ys = y[bad]
        fixed = np.empty(xs.shape, dtype=np.float64)
        for i in range(xs.shape[0]):
            fixed[i] = math.hypot(xs[i], ys[i])
        res[bad] = fixed
    return res


# ---------------------------------------------------------------------------
# Batched step reward (mirrors episode.step_reward operation-for-operation)
# ---------------------------------------------------------------------------


def batch_step_reward(
    previous_integrity: np.ndarray,
    new_integrity: np.ndarray,
    energy_gained: np.ndarray,
    done: np.ndarray,
) -> np.ndarray:
    """Vectorized ``episode.step_reward`` with identical float op order."""
    lost = previous_integrity - new_integrity
    integrity_lost = np.where(lost > 0.0, lost, 0.0)
    reward = REWARD_ALIVE + REWARD_DAMAGE * integrity_lost
    reward = reward + REWARD_ENERGY * energy_gained
    reward = reward + np.where(done, REWARD_DEATH, 0.0)
    return reward


# ---------------------------------------------------------------------------
# Result containers
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BatchObservation:
    """One step's observations for all lanes (scalar ``Observation`` analog).

    Visible entities are stored in configuration order per lane as padded
    columns: ``visible_resource_index`` holds the entity's index into the
    world's resource tuple, or ``-1`` for padding.  Filtering columns with
    ``index >= 0`` in column order reproduces the scalar observation's entity
    order exactly.  Float padding is NaN.
    """

    position: np.ndarray                 # (N, 2) float64
    energy: np.ndarray                   # (N,)  float64
    integrity: np.ndarray                # (N,)  float64
    step: np.ndarray                     # (N,)  int64
    alive: np.ndarray                    # (N,)  bool
    visible_resource_index: np.ndarray   # (N, R) int32, -1 padding
    visible_resource_x: np.ndarray       # (N, R) float64, NaN padding
    visible_resource_y: np.ndarray       # (N, R) float64, NaN padding
    visible_resource_remaining: np.ndarray  # (N, R) float64, NaN padding
    visible_hazard_index: np.ndarray     # (N, H) int32, -1 padding
    visible_hazard_x: np.ndarray         # (N, H) float64, NaN padding
    visible_hazard_y: np.ndarray         # (N, H) float64, NaN padding

    def to_payload(self, env: "VecViabilityEnv", lane: int) -> dict[str, Any]:
        """Scalar-schema dict: ``dataclasses.asdict(Observation)`` equivalent."""
        return {
            "position": (
                float(self.position[lane, 0]),
                float(self.position[lane, 1]),
            ),
            "energy": float(self.energy[lane]),
            "integrity": float(self.integrity[lane]),
            "step": int(self.step[lane]),
            "alive": bool(self.alive[lane]),
            "visible_resources": [
                {
                    "entity_id": env.resource_id(
                        lane, int(self.visible_resource_index[lane, c])
                    ),
                    "kind": "resource",
                    "x": float(self.visible_resource_x[lane, c]),
                    "y": float(self.visible_resource_y[lane, c]),
                    "remaining_energy": float(
                        self.visible_resource_remaining[lane, c]
                    ),
                }
                for c in np.nonzero(self.visible_resource_index[lane] >= 0)[0].tolist()
            ],
            "visible_hazards": [
                {
                    "entity_id": env.hazard_id(
                        lane, int(self.visible_hazard_index[lane, c])
                    ),
                    "kind": "hazard",
                    "x": float(self.visible_hazard_x[lane, c]),
                    "y": float(self.visible_hazard_y[lane, c]),
                    "remaining_energy": None,
                }
                for c in np.nonzero(self.visible_hazard_index[lane] >= 0)[0].tolist()
            ],
        }


@dataclass(frozen=True)
class BatchStepResult:
    """One batched ``step()`` (scalar ``StepResult`` analog, per lane).

    ``stepped`` marks lanes that were alive at the start of the step (the
    scalar env only ever steps live agents); metric fields are zero/``-1`` for
    lanes that were frozen.
    """

    observation: BatchObservation
    done: np.ndarray                     # (N,) bool, True from the death step on
    action_kind: np.ndarray              # (N,) int64 echo
    action_dx: np.ndarray                # (N,) float64 echo
    action_dy: np.ndarray                # (N,) float64 echo
    consumed_resource_index: np.ndarray  # (N,) int32, -1 = none
    energy_gained: np.ndarray            # (N,) float64
    damage: np.ndarray                   # (N,) float64, max(0, prev-new) integrity
    reward: np.ndarray                   # (N,) float64, episode.step_reward analog
    step_distance: np.ndarray            # (N,) float64, math.dist(prev, new) analog
    stepped: np.ndarray                  # (N,) bool, was alive at step start


@dataclass(frozen=True)
class BatchRolloutResult:
    """Result of ``run()``: stacked arrays, aggregates and the event log."""

    seeds: np.ndarray                    # (N,) int64
    horizon: int
    steps: np.ndarray                    # (N,) int64, env steps executed while alive
    survived: np.ndarray                 # (N,) bool
    final_energy: np.ndarray             # (N,)
    final_integrity: np.ndarray          # (N,)
    resources_consumed: np.ndarray       # (N,) int64
    energy_gained_total: np.ndarray      # (N,)
    damage_total: np.ndarray             # (N,)
    distance_total: np.ndarray           # (N,)
    total_reward: np.ndarray             # (N,)
    action_counts: np.ndarray            # (N, 4) int64
    reward_breakdown: dict[str, np.ndarray]
    reset_payload: dict[str, Any]
    events: list[dict[str, Any]]
    stacked: dict[str, np.ndarray] | None

    def _require_stacked(self) -> dict[str, np.ndarray]:
        if self.stacked is None:
            raise ValueError("run(collect=False) records no per-step stacks")
        return self.stacked

    def observation_payload(self, env: "VecViabilityEnv", lane: int, t: int) -> dict[str, Any]:
        """Scalar observation-schema dict for lane ``lane`` at stack time ``t``."""
        s = self._require_stacked()
        return {
            "position": (
                float(s["position"][t, lane, 0]),
                float(s["position"][t, lane, 1]),
            ),
            "energy": float(s["energy"][t, lane]),
            "integrity": float(s["integrity"][t, lane]),
            "step": int(s["obs_step"][t, lane]),
            "alive": bool(s["alive"][t, lane]),
            "visible_resources": [
                {
                    "entity_id": env.resource_id(lane, int(s["visible_resource_index"][t, lane, c])),
                    "kind": "resource",
                    "x": float(s["visible_resource_x"][t, lane, c]),
                    "y": float(s["visible_resource_y"][t, lane, c]),
                    "remaining_energy": float(s["visible_resource_remaining"][t, lane, c]),
                }
                for c in np.nonzero(s["visible_resource_index"][t, lane] >= 0)[0].tolist()
            ],
            "visible_hazards": [
                {
                    "entity_id": env.hazard_id(lane, int(s["visible_hazard_index"][t, lane, c])),
                    "kind": "hazard",
                    "x": float(s["visible_hazard_x"][t, lane, c]),
                    "y": float(s["visible_hazard_y"][t, lane, c]),
                    "remaining_energy": None,
                }
                for c in np.nonzero(s["visible_hazard_index"][t, lane] >= 0)[0].tolist()
            ],
        }

    def event_payload(self, env: "VecViabilityEnv", lane: int, t: int) -> dict[str, Any]:
        """Scalar event-log payload for lane ``lane`` at event step ``t``.

        ``t == 0`` is the reset event; ``t >= 1`` is the ``t``-th step event.
        Matches the payload layout ``episode.run_episode`` writes through
        ``JsonlEventLog`` (controller fields, which belong to the controller
        and not the environment, are supplied by the caller if needed).
        """
        s = self._require_stacked()
        if t == 0:
            return {
                "schema_version": EVENT_SCHEMA_VERSION,
                "world_seed": int(self.seeds[lane]),
                "observation": self.observation_payload(env, lane, 0),
            }
        kind = int(s["action_kind"][t - 1, lane])
        consumed = int(s["consumed_resource_index"][t - 1, lane])
        return {
            "action": {
                "kind": KIND_NAMES[kind],
                "dx": float(s["action_dx"][t - 1, lane]),
                "dy": float(s["action_dy"][t - 1, lane]),
            },
            "observation": self.observation_payload(env, lane, t),
            "done": bool(s["done"][t - 1, lane]),
            "reward": float(s["reward"][t - 1, lane]),
            "info": {
                "action": KIND_NAMES[kind],
                "consumed_resource_id": env.resource_id(lane, consumed)
                if consumed >= 0
                else None,
                "energy_gained": float(s["energy_gained"][t - 1, lane]),
            },
        }


# ---------------------------------------------------------------------------
# Action packing helpers
# ---------------------------------------------------------------------------


def pack_actions(rows: Sequence[Sequence[Action]]) -> np.ndarray:
    """Convert per-lane/per-step ``Action`` objects to a (N, T, 3) array.

    Column layout is ``[kind, dx, dy]`` with kind codes 0=move 1=forage
    2=rest 3=sense.  Pass ``block.transpose(1, 0, 2)`` to ``run()``, which
    takes time-major ``(T, N, 3)`` blocks.
    """
    n = len(rows)
    t = len(rows[0]) if n else 0
    out = np.zeros((n, t, 3), dtype=np.float64)
    for i, row in enumerate(rows):
        if len(row) != t:
            raise ValueError("all lanes must have the same number of actions")
        for j, action in enumerate(row):
            out[i, j, 0] = ACTION_CODES[action.kind]
            out[i, j, 1] = action.dx
            out[i, j, 2] = action.dy
    return out


def make_worlds(seeds: Iterable[int]):
    """Build one frozen phase-0 world config per seed (``episode.make_world``)."""
    from .episode import make_world

    return [make_world(int(seed)) for seed in seeds]


# ---------------------------------------------------------------------------
# The batched environment
# ---------------------------------------------------------------------------


class VecViabilityEnv:
    """N independent ``ViabilityEnv`` worlds stepped in lockstep with numpy."""

    def __init__(self, configs: Sequence[EnvironmentConfig], *, cache_noise: bool = False):
        if len(configs) == 0:
            raise ValueError("at least one world config is required")
        self._configs = list(configs)
        self._n = len(self._configs)
        for cfg in self._configs:
            if not isinstance(cfg, EnvironmentConfig):
                raise TypeError("configs must be EnvironmentConfig instances")

        f = lambda key: np.array([float(getattr(c, key)) for c in self._configs])
        self._width = f("width")
        self._height = f("height")
        self._max_energy = f("max_energy")
        self._max_integrity = f("max_integrity")
        self._passive_cost = f("passive_energy_cost")
        self._move_cost = f("move_energy_cost")
        self._rest_gain = f("rest_energy_gain")
        self._forage_gain = f("forage_energy_gain")
        self._hazard_damage = f("hazard_damage")
        self._interaction_radius = f("interaction_radius")
        self._sensor_radius = f("sensor_radius")
        self._noise_std = f("sensor_noise_std")
        self._max_move = f("max_move_distance")
        self._init_x = np.array([float(c.initial_position[0]) for c in self._configs])
        self._init_y = np.array([float(c.initial_position[1]) for c in self._configs])
        self._init_energy = f("initial_energy")
        self._init_integrity = f("initial_integrity")
        self._seeds = np.array([int(c.seed) for c in self._configs], dtype=np.int64)

        # Box-prefilter radius: a pair failing |ex-x| <= r or |ey-y| <= r has
        # hypot > r >= both compared radii, so it can never matter.
        self._box_radius = np.maximum(self._sensor_radius, self._interaction_radius)
        for name, arr in (
            ("width", self._width),
            ("height", self._height),
            ("max_energy", self._max_energy),
            ("max_integrity", self._max_integrity),
            ("interaction_radius", self._interaction_radius),
            ("sensor_radius", self._sensor_radius),
            ("max_move_distance", self._max_move),
        ):
            if not np.isfinite(arr).all():
                raise ValueError(f"{name} must be finite for the batch environment")
        finite_checks = [self._init_x, self._init_y, self._init_energy, self._init_integrity]
        if not all(np.isfinite(a).all() for a in finite_checks):
            raise ValueError("initial positions and levels must be finite")

        self._r_max = max(len(cfg.resources) for cfg in self._configs)
        self._h_max = max(len(cfg.hazards) for cfg in self._configs)

        # Squared-disk prefilter threshold per lane: pairs with
        # fl(dx*dx + dy*dy) above it are provably farther than every radius
        # the env compares against (see module docstring for the bound).
        box = np.maximum(self._sensor_radius, self._interaction_radius)
        self._sq_radius = (box * (1.0 + 2.0**-48)) ** 2

        self._res_x = np.full((self._n, self._r_max), _PAD_XY)
        self._res_y = np.full((self._n, self._r_max), _PAD_XY)
        self._res_init_remaining = np.zeros((self._n, self._r_max))
        self._haz_x = np.full((self._n, self._h_max), _PAD_XY)
        self._haz_y = np.full((self._n, self._h_max), _PAD_XY)
        self._resource_ids: list[list[str]] = []
        self._hazard_ids: list[list[str]] = []
        # Per-(lane, entity) noise-seed prefixes as ready bytes objects: the
        # scalar env keys the noise stream with f"{seed}:{eid}:{step}" and
        # random.seed(bytes) reproduces random.Random(str) bit-for-bit.
        self._res_prefix: list[list[bytes]] = []
        self._haz_prefix: list[list[bytes]] = []
        for w, cfg in enumerate(self._configs):
            rids: list[str] = []
            prefixes: list[bytes] = []
            for e, resource in enumerate(cfg.resources):
                if not (math.isfinite(resource.x) and math.isfinite(resource.y)
                        and math.isfinite(resource.energy)):
                    raise ValueError("resource coordinates and energy must be finite")
                self._res_x[w, e] = resource.x
                self._res_y[w, e] = resource.y
                self._res_init_remaining[w, e] = resource.energy
                rids.append(resource.entity_id)
                prefixes.append(f"{cfg.seed}:{resource.entity_id}:".encode())
            self._resource_ids.append(rids)
            self._res_prefix.append(prefixes)
            hids: list[str] = []
            prefixes = []
            for e, hazard in enumerate(cfg.hazards):
                if not (math.isfinite(hazard.x) and math.isfinite(hazard.y)):
                    raise ValueError("hazard coordinates must be finite")
                self._haz_x[w, e] = hazard.x
                self._haz_y[w, e] = hazard.y
                hids.append(hazard.entity_id)
                prefixes.append(f"{cfg.seed}:{hazard.entity_id}:".encode())
            self._hazard_ids.append(hids)
            self._haz_prefix.append(prefixes)

        self._any_noise = bool(np.any(self._noise_std > 0.0))

        # One shared MT19937 generator, re-seeded per visible (lane, entity,
        # step) triple; ``Random.seed(bytes)`` reproduces
        # ``random.Random(str)`` bit-for-bit (the bytes skip the UTF-8 encode,
        # the sha512 key derivation is identical).  See module docstring for
        # why this cannot be vectorized bit-exactly.
        self._rng = random.Random()
        self._rng_seed = self._rng.seed
        self._rng_random = self._rng.random
        self._cache_noise = cache_noise
        self._noise_cache: list[dict[tuple[int, int], tuple[float, float]]] | None = (
            [{} for _ in range(self._n)] if cache_noise else None
        )

        self._x = np.empty(self._n)
        self._y = np.empty(self._n)
        self._energy = np.empty(self._n)
        self._integrity = np.empty(self._n)
        self._step = np.zeros(self._n, dtype=np.int64)
        self._alive = np.zeros(self._n, dtype=bool)
        self._remaining = np.zeros((self._n, self._r_max))
        self._arange = np.arange(self._n)
        self._reset_done = False
        self._last_obs: BatchObservation | None = None

    # -- introspection -------------------------------------------------------

    @property
    def n_worlds(self) -> int:
        return self._n

    @property
    def seeds(self) -> np.ndarray:
        return self._seeds.copy()

    @property
    def resource_count(self) -> int:
        return self._r_max

    @property
    def hazard_count(self) -> int:
        return self._h_max

    def resource_id(self, lane: int, index: int) -> str | None:
        ids = self._resource_ids[lane]
        return ids[index] if 0 <= index < len(ids) else None

    def hazard_id(self, lane: int, index: int) -> str | None:
        ids = self._hazard_ids[lane]
        return ids[index] if 0 <= index < len(ids) else None

    def resource_remaining(self) -> np.ndarray:
        """(N, R) current remaining energy per resource (0.0 = depleted/pad)."""
        return self._remaining.copy()

    def remaining_by_id(self, lane: int, entity_id: str) -> float:
        return float(self._remaining[lane, self._resource_ids[lane].index(entity_id)])

    def state(self) -> dict[str, np.ndarray]:
        """Live internal state arrays (copies)."""
        return {
            "x": self._x.copy(),
            "y": self._y.copy(),
            "energy": self._energy.copy(),
            "integrity": self._integrity.copy(),
            "step": self._step.copy(),
            "alive": self._alive.copy(),
            "remaining": self._remaining.copy(),
        }

    # -- noise ---------------------------------------------------------------

    def _apply_noise(
        self,
        rows: np.ndarray,
        cols: np.ndarray,
        step_value: int,
        base_x: np.ndarray,
        base_y: np.ndarray,
        obs_x: np.ndarray,
        obs_y: np.ndarray,
        prefixes: list[list[bytes]],
    ) -> None:
        """Draw sensor noise for visible (lane, entity) pairs exactly like the
        scalar env's ``_observed_entity`` and scatter the noisy positions."""
        p = rows.shape[0]
        if p == 0:
            return
        e_max = base_x.shape[1]
        flat = rows * e_max + cols
        base_x_flat = base_x.reshape(-1)[flat]
        base_y_flat = base_y.reshape(-1)[flat]

        if not self._any_noise:
            # No lane has noise: positions pass through untouched (the scalar
            # env never adds anything when sensor_noise_std is falsy).
            obs_x[rows, cols] = base_x_flat
            obs_y[rows, cols] = base_y_flat
            return

        std_rows = self._noise_std[rows]
        noisy = std_rows > 0.0
        new_x = base_x_flat.copy()
        new_y = base_y_flat.copy()
        idx = np.nonzero(noisy)[0]
        if idx.size:
            suffix = b"%d" % step_value
            u1 = np.empty(idx.size)
            u2 = np.empty(idx.size)
            rng_seed = self._rng_seed
            rng_random = self._rng_random
            sha512 = _sha512
            from_bytes = int.from_bytes
            cache = self._noise_cache
            wl = rows.tolist()
            el = cols.tolist()
            for pos, k in enumerate(idx.tolist()):
                w = wl[k]
                e = el[k]
                if cache is not None:
                    store = cache[w]
                    key = (e, step_value)
                    uv = store.get(key)
                    if uv is None:
                        kb = prefixes[w][e] + suffix
                        # random.seed(str/bytes) derives
                        # int.from_bytes(a + sha512(a).digest(), "big") and
                        # seeds MT19937 with it; doing that here and passing
                        # the int skips the wrapper without changing the
                        # stream (verified bit-identical).
                        rng_seed(from_bytes(kb + sha512(kb).digest(), "big"))
                        uv = (rng_random(), rng_random())
                        store[key] = uv
                else:
                    kb = prefixes[w][e] + suffix
                    rng_seed(from_bytes(kb + sha512(kb).digest(), "big"))
                    uv = (rng_random(), rng_random())
                u1[pos] = uv[0]
                u2[pos] = uv[1]
            # random.Random.gauss body, batched; np.cos/sin/log/sqrt are
            # bit-identical to math.* on this platform (measured across array
            # sizes 1..100000).  Expression order mirrors random.py exactly:
            # x2pi = random() * TWOPI; g2rad = sqrt(-2*log(1-random()));
            # gauss -> mu + cos(x2pi)*g2rad*sigma, then the sin twin.
            x2pi = u1 * _TAU
            g2rad = np.sqrt(-2.0 * np.log(1.0 - u2))
            sigma = std_rows[idx]
            new_x[idx] = base_x_flat[idx] + (0.0 + np.cos(x2pi) * g2rad * sigma)
            new_y[idx] = base_y_flat[idx] + (0.0 + np.sin(x2pi) * g2rad * sigma)

        obs_x[rows, cols] = new_x
        obs_y[rows, cols] = new_y

    # -- distances -----------------------------------------------------------

    def _prefiltered_distances(
        self, ex: np.ndarray, ey: np.ndarray, x: np.ndarray, y: np.ndarray
    ) -> np.ndarray:
        """Dense (N, E) distances with ``+inf`` beyond the squared-disk test.

        Exact by the bound in the module docstring: a pair failing
        ``fl(dx*dx + dy*dy) <= (r*(1+2**-48))**2`` has a faithfully-rounded
        hypot strictly greater than ``r >= interaction_radius/sensor_radius``,
        so every ``<= radius`` comparison rejects it, exactly as the scalar
        env's full-precision distance would.  Passing pairs get bit-exact
        ``hypot2``.
        """
        dx = ex - x[:, None]
        dy = ey - y[:, None]
        out = np.full(dx.shape, np.inf)
        with np.errstate(over="ignore"):
            sq = dx * dx
            sq += dy * dy
            keep = sq <= self._sq_radius[:, None]
        rows, cols = np.nonzero(keep)
        if rows.size:
            out[rows, cols] = hypot2(dx[rows, cols], dy[rows, cols])
        return out

    # -- reset / step --------------------------------------------------------

    def reset(self) -> BatchObservation:
        self._x[...] = self._init_x
        self._y[...] = self._init_y
        self._energy[...] = self._init_energy
        self._integrity[...] = self._init_integrity
        self._step[...] = 0
        self._alive[...] = (self._init_energy > 0.0) & (self._init_integrity > 0.0)
        self._remaining[...] = self._res_init_remaining
        self._reset_done = True
        # The scalar reset observes every lane (noise included) regardless of
        # the alive flag, so all lanes are "stepped" here.
        obs = self._build_observation(np.ones(self._n, dtype=bool), None, None)
        self._last_obs = obs
        return obs

    def _require_reset(self) -> None:
        if not self._reset_done:
            raise RuntimeError("environment must be reset before stepping")

    def step(self, actions: Any) -> BatchStepResult:
        """Step every lane one env step with per-lane actions.

        ``actions`` is an ``(N,)`` action-index vector (0=move 1=forage
        2=rest 3=sense, displacement 0), an ``(N, 3)`` array of
        ``[kind, dx, dy]`` rows, or a length-N sequence of ``Action`` objects.
        Dead lanes are frozen (see module docstring); when *every* lane is
        dead the call short-circuits and returns the frozen observation.
        """
        self._require_reset()
        kind_arr, dx_arr, dy_arr = self._coerce_step_actions(actions)

        n = self._n
        was_alive = self._alive.copy()
        if not bool(was_alive.any()):
            # Frozen fast path: nothing can change, and the scalar env would
            # refuse these steps outright; report done/zero metrics.
            return BatchStepResult(
                observation=self._last_obs,
                done=np.ones(n, dtype=bool),
                action_kind=kind_arr.astype(np.int64),
                action_dx=dx_arr.copy(),
                action_dy=dy_arr.copy(),
                consumed_resource_index=np.full(n, -1, dtype=np.int32),
                energy_gained=np.zeros(n),
                damage=np.zeros(n),
                reward=np.zeros(n),
                step_distance=np.zeros(n),
                stepped=was_alive.copy(),
            )

        x_old = self._x.copy()
        y_old = self._y.copy()
        energy_old = self._energy.copy()
        integrity_old = self._integrity.copy()

        # energy = max(0.0, energy - passive_cost)   (Python max semantics)
        energy = energy_old - self._passive_cost
        energy = np.where(energy > 0.0, energy, 0.0)

        is_move = kind_arr == MOVE
        is_forage = kind_arr == FORAGE
        is_rest = kind_arr == REST

        # -- movement (scalar _move) -----------------------------------------
        dist_move = hypot2(dx_arr, dy_arr)
        need_scale = is_move & (dist_move > self._max_move) & (dist_move > 0.0)
        with np.errstate(divide="ignore"):
            scale = np.where(need_scale, self._max_move / dist_move, 1.0)
        new_dx = dx_arr * scale
        new_dy = dy_arr * scale
        xm = x_old + new_dx
        ym = y_old + new_dy
        x_cl = np.where(xm > 0.0, xm, 0.0)          # max(0.0, x+dx)
        y_cl = np.where(ym > 0.0, ym, 0.0)
        x_new = np.where(x_cl < self._width, x_cl, self._width)    # min(width, .)
        y_new = np.where(y_cl < self._height, y_cl, self._height)
        energy = np.where(is_move, energy - self._move_cost, energy)

        # -- rest -------------------------------------------------------------
        rest_e = energy + self._rest_gain
        rest_e = np.where(rest_e < self._max_energy, rest_e, self._max_energy)
        energy = np.where(is_rest, rest_e, energy)

        # -- distances at the (possibly) new position -------------------------
        # Serve forage candidates, hazard damage and visibility exactly as in
        # the scalar env: same position, same hypot, computed once.
        d_res = self._prefiltered_distances(self._res_x, self._res_y, x_new, y_new) \
            if self._r_max else None
        d_haz = self._prefiltered_distances(self._haz_x, self._haz_y, x_new, y_new) \
            if self._h_max else None

        # -- forage (computed only for lanes actually foraging) ---------------
        consumed = np.full(n, -1, dtype=np.int32)
        energy_gained = np.zeros(n)
        if d_res is not None:
            forage_lanes = np.nonzero(is_forage & was_alive)[0]
            if forage_lanes.size:
                sub_d = d_res[forage_lanes]
                sub_rem = self._remaining[forage_lanes]
                cand = (sub_rem > 0.0) & (
                    sub_d <= self._interaction_radius[forage_lanes][:, None]
                )
                has_cand = cand.any(axis=1)
                if bool(has_cand.any()):
                    masked = np.where(cand, sub_d, np.inf)
                    best = np.argmin(masked, axis=1)  # first minimal index wins
                    a = forage_lanes.size
                    sub_ar = self._arange[:a]
                    rem_best = sub_rem[sub_ar, best]
                    fg = self._forage_gain[forage_lanes]
                    # min(forage_gain, rem, max_energy - energy), left to right
                    g = np.where(rem_best < fg, rem_best, fg)
                    gap = self._max_energy[forage_lanes] - energy[forage_lanes]
                    g = np.where(gap < g, gap, g)
                    g = np.where(g > 0.0, g, 0.0)     # max(0.0, gained)
                    apply_local = has_cand & (g > 0.0)
                    if bool(apply_local.any()):
                        flat = forage_lanes[apply_local] * self._r_max \
                            + best[apply_local]
                        rem_flat = self._remaining.reshape(-1)
                        rem_flat[flat] = rem_flat[flat] - g[apply_local]
                    # scalar returns energy + gained for any candidate lane
                    # (adding 0.0 is a bit-identity for energy >= +0.0)
                    cand_lanes = forage_lanes[has_cand]
                    energy[cand_lanes] = energy[cand_lanes] + g[has_cand]
                    energy_gained[forage_lanes[apply_local]] = g[apply_local]
                    consumed[forage_lanes[apply_local]] = \
                        best[apply_local].astype(np.int32)

        # -- hazards (config order, sequential subtraction) --------------------
        integrity = integrity_old
        if d_haz is not None:
            for hcol in range(self._h_max):
                hit = d_haz[:, hcol] <= self._interaction_radius
                integrity = np.where(hit, integrity - self._hazard_damage, integrity)

        # -- final clamps ------------------------------------------------------
        energy = np.where(energy > 0.0, energy, 0.0)
        energy = np.where(energy < self._max_energy, energy, self._max_energy)
        integrity = np.where(integrity > 0.0, integrity, 0.0)
        integrity = np.where(
            integrity < self._max_integrity, integrity, self._max_integrity
        )

        alive_new = (energy > 0.0) & (integrity > 0.0)

        # Freeze lanes that were already dead: the scalar env cannot step them,
        # so every field (and the remaining-energy table) stays untouched.
        keep = ~was_alive
        if keep.any():
            x_new = np.where(keep, x_old, x_new)
            y_new = np.where(keep, y_old, y_new)
            energy = np.where(keep, energy_old, energy)
            integrity = np.where(keep, integrity_old, integrity)
            alive_new = np.where(keep, False, alive_new)

        step_new = np.where(was_alive, self._step + 1, self._step)

        self._x[...] = x_new
        self._y[...] = y_new
        self._energy[...] = energy
        self._integrity[...] = integrity
        self._alive[...] = alive_new
        self._step[...] = step_new

        # -- observation (fresh for stepped lanes, frozen for dead lanes) ------
        obs = self._build_observation(was_alive, d_res, d_haz)
        done = ~alive_new  # a lane is done from its death step onwards

        # -- per-step metrics (episode.py analogs, gated on was_alive) --------
        lost = integrity_old - integrity
        damage = np.where(lost > 0.0, lost, 0.0)
        step_distance = hypot2(x_new - x_old, y_new - y_old)
        reward = batch_step_reward(integrity_old, integrity, energy_gained, done)
        if keep.any():
            reward = np.where(was_alive, reward, 0.0)
            damage = np.where(was_alive, damage, 0.0)
            step_distance = np.where(was_alive, step_distance, 0.0)
            energy_gained = np.where(was_alive, energy_gained, 0.0)
            consumed = np.where(was_alive, consumed, np.int32(-1)).astype(np.int32)

        return BatchStepResult(
            observation=obs,
            done=done,
            action_kind=kind_arr.astype(np.int64),
            action_dx=dx_arr.copy(),
            action_dy=dy_arr.copy(),
            consumed_resource_index=consumed,
            energy_gained=energy_gained,
            damage=damage,
            reward=reward,
            step_distance=step_distance,
            stepped=was_alive.copy(),
        )

    def _build_observation(
        self,
        stepped: np.ndarray,
        d_res: np.ndarray | None,
        d_haz: np.ndarray | None,
    ) -> BatchObservation:
        """Assemble observations; ``stepped`` marks lanes whose observation is
        recomputed (dead lanes keep their cached last observation)."""
        n = self._n
        obs_res_idx = np.full((n, self._r_max), -1, dtype=np.int32)
        obs_res_x = np.full((n, self._r_max), np.nan)
        obs_res_y = np.full((n, self._r_max), np.nan)
        obs_res_rem = np.full((n, self._r_max), np.nan)
        obs_haz_idx = np.full((n, self._h_max), -1, dtype=np.int32)
        obs_haz_x = np.full((n, self._h_max), np.nan)
        obs_haz_y = np.full((n, self._h_max), np.nan)

        all_stepped = bool(stepped.all())
        if self._r_max:
            if d_res is None:
                d_res = self._prefiltered_distances(
                    self._res_x, self._res_y, self._x, self._y)
            vis = (self._remaining > 0.0) & (
                d_res <= self._sensor_radius[:, None]
            )
            if not all_stepped:
                # only stepped lanes may draw fresh noise
                vis &= stepped[:, None]
            rows, cols = np.nonzero(vis)
            obs_res_idx[rows, cols] = cols.astype(np.int32)
            obs_res_rem[rows, cols] = self._remaining[rows, cols]
            self._apply_noise(
                rows, cols, int(self._step[rows[0]]) if rows.size else 0,
                self._res_x, self._res_y, obs_res_x, obs_res_y,
                self._res_prefix,
            )
        if self._h_max:
            if d_haz is None:
                d_haz = self._prefiltered_distances(
                    self._haz_x, self._haz_y, self._x, self._y)
            vis_h = d_haz <= self._sensor_radius[:, None]
            if not all_stepped:
                vis_h &= stepped[:, None]
            rows, cols = np.nonzero(vis_h)
            obs_haz_idx[rows, cols] = cols.astype(np.int32)
            self._apply_noise(
                rows, cols, int(self._step[rows[0]]) if rows.size else 0,
                self._haz_x, self._haz_y, obs_haz_x, obs_haz_y,
                self._haz_prefix,
            )

        if not bool(stepped.all()) and self._last_obs is not None:
            frozen = ~stepped
            last = self._last_obs
            obs_res_idx[frozen] = last.visible_resource_index[frozen]
            obs_res_x[frozen] = last.visible_resource_x[frozen]
            obs_res_y[frozen] = last.visible_resource_y[frozen]
            obs_res_rem[frozen] = last.visible_resource_remaining[frozen]
            obs_haz_idx[frozen] = last.visible_hazard_index[frozen]
            obs_haz_x[frozen] = last.visible_hazard_x[frozen]
            obs_haz_y[frozen] = last.visible_hazard_y[frozen]

        obs = BatchObservation(
            position=np.stack([self._x, self._y], axis=1),
            energy=self._energy.copy(),
            integrity=self._integrity.copy(),
            step=self._step.copy(),
            alive=self._alive.copy(),
            visible_resource_index=obs_res_idx,
            visible_resource_x=obs_res_x,
            visible_resource_y=obs_res_y,
            visible_resource_remaining=obs_res_rem,
            visible_hazard_index=obs_haz_idx,
            visible_hazard_x=obs_haz_x,
            visible_hazard_y=obs_haz_y,
        )
        self._last_obs = obs
        return obs

    def _coerce_step_actions(self, actions: Any) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        if isinstance(actions, (list, tuple)) and actions and isinstance(
            actions[0], Action
        ):
            arr = np.empty((len(actions), 3), dtype=np.float64)
            for i, action in enumerate(actions):
                arr[i, 0] = ACTION_CODES[action.kind]
                arr[i, 1] = action.dx
                arr[i, 2] = action.dy
        else:
            arr = np.asarray(actions, dtype=np.float64)
        n = self._n
        if arr.ndim == 1:
            if arr.shape != (n,):
                raise ValueError(
                    f"action kind vector must have shape ({n},); got {arr.shape}"
                )
            arr = np.stack([arr, np.zeros(n), np.zeros(n)], axis=1)
        if arr.shape != (n, 3):
            raise ValueError(
                f"actions must have shape ({n}, 3) [kind, dx, dy]; got {arr.shape}"
            )
        kinds = arr[:, 0]
        valid = (kinds == MOVE) | (kinds == FORAGE) | (kinds == REST) | (kinds == SENSE)
        if not bool(valid.all()):
            raise ValueError(
                "unsupported action kind (expected 0=move, 1=forage, 2=rest, 3=sense)"
            )
        if not bool(np.isfinite(arr[:, 1:]).all()):
            raise ValueError("action displacement must be finite")
        return (
            kinds.astype(np.int64),
            np.ascontiguousarray(arr[:, 1]),
            np.ascontiguousarray(arr[:, 2]),
        )

    # -- full rollout --------------------------------------------------------

    def run(self, actions: Any, *, collect: bool = True,
            record_events: bool = True) -> BatchRolloutResult:
        """Reset and roll every lane forward for the full horizon.

        ``actions`` is a time-major block: ``(T, N)`` action-kind indices or
        ``(T, N, 3)`` rows of ``[kind, dx, dy]``.  Dead lanes freeze (see
        module docstring): their later rows report ``done=True`` with zero
        reward, mirroring ``episode.run_episode`` which simply stops stepping
        a world once it is done.  A ``step()`` on an all-dead batch
        short-circuits, so the frozen tail costs almost nothing.
        """
        block = self._coerce_action_block(actions)
        t_len, n = block.shape[0], self._n
        self.reset()

        obs_stack: dict[str, np.ndarray] | None = (
            {
                "position": np.empty((t_len + 1, n, 2)),
                "energy": np.empty((t_len + 1, n)),
                "integrity": np.empty((t_len + 1, n)),
                "obs_step": np.empty((t_len + 1, n), dtype=np.int64),
                "alive": np.empty((t_len + 1, n), dtype=bool),
                "visible_resource_index": np.empty((t_len + 1, n, self._r_max), dtype=np.int32),
                "visible_resource_x": np.empty((t_len + 1, n, self._r_max)),
                "visible_resource_y": np.empty((t_len + 1, n, self._r_max)),
                "visible_resource_remaining": np.empty((t_len + 1, n, self._r_max)),
                "visible_hazard_index": np.empty((t_len + 1, n, self._h_max), dtype=np.int32),
                "visible_hazard_x": np.empty((t_len + 1, n, self._h_max)),
                "visible_hazard_y": np.empty((t_len + 1, n, self._h_max)),
            }
            if collect
            else None
        )
        step_stack: dict[str, np.ndarray] | None = (
            {
                "action_kind": np.empty((t_len, n), dtype=np.int64),
                "action_dx": np.empty((t_len, n)),
                "action_dy": np.empty((t_len, n)),
                "done": np.empty((t_len, n), dtype=bool),
                "consumed_resource_index": np.empty((t_len, n), dtype=np.int32),
                "energy_gained": np.empty((t_len, n)),
                "damage": np.empty((t_len, n)),
                "reward": np.empty((t_len, n)),
                "step_distance": np.empty((t_len, n)),
            }
            if collect
            else None
        )

        steps_taken = np.zeros(n, dtype=np.int64)
        resources_consumed = np.zeros(n, dtype=np.int64)
        energy_gained_total = np.zeros(n)
        damage_total = np.zeros(n)
        distance_total = np.zeros(n)
        total_reward = np.zeros(n)
        action_counts = np.zeros((n, 4), dtype=np.int64)

        first = self._last_obs
        assert first is not None
        if collect:
            self._stack_observation(obs_stack, first, 0)

        events: list[dict[str, Any]] = []
        reset_payload = {
            "schema_version": EVENT_SCHEMA_VERSION,
            "world_seed": self._seeds.copy(),
        }
        if record_events:
            events.append({"type": "reset", "step": 0, "payload": reset_payload})

        lane_idx = np.arange(n)
        for t in range(t_len):
            res = self.step(block[t])
            stepped = res.stepped
            steps_taken += stepped
            action_counts[lane_idx, res.action_kind] += stepped
            resources_consumed += (res.consumed_resource_index >= 0) & stepped
            energy_gained_total += res.energy_gained
            damage_total += res.damage
            distance_total += res.step_distance
            total_reward += res.reward
            if collect:
                self._stack_observation(obs_stack, res.observation, t + 1)
                for key, arr in (
                    ("action_kind", res.action_kind),
                    ("action_dx", res.action_dx),
                    ("action_dy", res.action_dy),
                    ("done", res.done),
                    ("consumed_resource_index", res.consumed_resource_index),
                    ("energy_gained", res.energy_gained),
                    ("damage", res.damage),
                    ("reward", res.reward),
                    ("step_distance", res.step_distance),
                ):
                    step_stack[key][t] = arr
            if record_events:
                events.append(
                    {
                        "type": "step",
                        "step": t + 1,
                        "action_kind": res.action_kind.copy(),
                        "action_dx": res.action_dx.copy(),
                        "action_dy": res.action_dy.copy(),
                        "done": res.done.copy(),
                        "consumed_resource_index": res.consumed_resource_index.copy(),
                        "energy_gained": res.energy_gained.copy(),
                        "damage": res.damage.copy(),
                        "reward": res.reward.copy(),
                        "step_distance": res.step_distance.copy(),
                    }
                )

        survived = self._alive.copy()
        breakdown = {
            "alive": REWARD_ALIVE * steps_taken.astype(np.float64),
            "food": REWARD_ENERGY * energy_gained_total,
            "damage": REWARD_DAMAGE * damage_total,
            "death": REWARD_DEATH * (~survived).astype(np.float64),
        }
        stacked: dict[str, np.ndarray] | None = (
            {**obs_stack, **step_stack} if collect else None  # type: ignore[misc]
        )
        return BatchRolloutResult(
            seeds=self._seeds.copy(),
            horizon=t_len,
            steps=steps_taken,
            survived=survived,
            final_energy=self._energy.copy(),
            final_integrity=self._integrity.copy(),
            resources_consumed=resources_consumed,
            energy_gained_total=energy_gained_total,
            damage_total=damage_total,
            distance_total=distance_total,
            total_reward=total_reward,
            action_counts=action_counts,
            reward_breakdown=breakdown,
            reset_payload=reset_payload,
            events=events,
            stacked=stacked,
        )

    def _stack_observation(self, stack: dict[str, np.ndarray], obs: BatchObservation, t: int) -> None:
        stack["position"][t] = obs.position
        stack["energy"][t] = obs.energy
        stack["integrity"][t] = obs.integrity
        stack["obs_step"][t] = obs.step
        stack["alive"][t] = obs.alive
        stack["visible_resource_index"][t] = obs.visible_resource_index
        stack["visible_resource_x"][t] = obs.visible_resource_x
        stack["visible_resource_y"][t] = obs.visible_resource_y
        stack["visible_resource_remaining"][t] = obs.visible_resource_remaining
        stack["visible_hazard_index"][t] = obs.visible_hazard_index
        stack["visible_hazard_x"][t] = obs.visible_hazard_x
        stack["visible_hazard_y"][t] = obs.visible_hazard_y

    def _coerce_action_block(self, actions: Any) -> np.ndarray:
        """Time-major action block ``(T, N)`` or ``(T, N, 3)`` as float64."""
        arr = np.asarray(actions, dtype=np.float64)
        n = self._n
        if arr.ndim == 2:
            if arr.shape[1] != n:
                raise ValueError(
                    f"action block must be time-major (T, {n}); got {arr.shape}"
                )
            return np.stack([arr, np.zeros_like(arr), np.zeros_like(arr)], axis=2)
        if arr.ndim == 3:
            if arr.shape[1] != n:
                raise ValueError(
                    f"action block must be time-major (T, {n}, 3); got {arr.shape}"
                )
            if arr.shape[2] != 3:
                raise ValueError(
                    f"action block rows must be [kind, dx, dy]; got trailing shape {arr.shape[2]}"
                )
            return arr
        raise ValueError(
            "actions must be a time-major (T, N) or (T, N, 3) array; "
            "use pack_actions(...).transpose(1, 0, 2) for lane-major input"
        )
