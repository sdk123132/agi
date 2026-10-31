"""Parallel experience collection on the *registered* world physics.

The numpy-rewrite route was rejected (docs/25 §2.1): the registered world's
random streams and float paths are its identity, and the tabular era's whole
evidence chain rests on exact replay. Instead this runner shards the ORIGINAL
`run_episode`/`ViabilityEnv` across processes — 176 Power9 cores are idle —
and batches policy inference in the parent.

Wire protocol (v2, seq-tagged): the parent tags every action with a per-slot
monotonic sequence number; the worker stamps *every* message that action
produces — its step reply and, when the episode ends, the auto-reset row —
with that same sequence. The parent drains its worker's pipe until it sees the
expected sequence. The v1 protocol had no tags: a world death injected an
extra message per worker, the rounds drifted apart by one message per death,
and after enough deaths the pipe filled and the whole population deadlocked
(both 2M-step v1 runs stalled near 1M steps for exactly this reason). The
drift also silently misaligned buffered transitions after every death, so v1
data is not reusable.

H2 injection point (docs/34 §2.2): the world constructor inside ``_worker`` and
the per-episode seed advancement are injectable. The default path is the
registered behaviour bit for bit (``ViabilityEnv(make_world(seed))``,
``seed += 1_000``, unbounded); ``--world-family`` swaps in a pure-data
``FamilyWorldFactory`` (digest-verified family JSON strings that the worker
rebuilds on its own side of the spawn boundary) with ``seed_advance=1`` and
in-band wrap-around. The config loader refuses any family whose digest does not
match the registered docs/34 §2.1 value.

L1 injection (docs/42 §3): ``--train-perturbation`` swaps in a pure-data
``PerturbationWorldFactory`` (the registered docs/09 §2 family name; the worker
rebuilds ``ViabilityEnv(perturb(name, make_world(seed)))`` on its own side of
the spawn boundary) while keeping the registered ``+1_000`` seed advance,
wrapped inside the L1 training band 735 000-757 999.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import hashlib
import json
import multiprocessing as mp
from pathlib import Path

import numpy as np

from ..episode import make_world
from ..environment import ViabilityEnv
from ..perturbations import get_family, perturbed_world
from ..world_families import build_env, family_from_json
from .encoding import action_set, encode_observation

HORIZON = 300

# -- H2 injection point (docs/34 §2.2) ----------------------------------------

# The registered pre-H2 seed advance and the family-arm training band (docs/34
# §2.2-5, §5.2). The default (no --world-family) path keeps seed_advance=1_000
# and no band, exactly as registered; family arms run seed_advance=1 with
# in-band wrap-around (docs/34 §8.1 D2).
DEFAULT_SEED_ADVANCE = 1_000
DEFAULT_TRAIN_SEED_BAND = (451_000, 453_999)

# The L1 learnability-gate training band (docs/42 §3): 735 000-757 999 was
# released by the ablation preregistration (§11.1-D1) and re-registered as this
# experiment's training domain. ``--train-perturbation`` keeps the registered
# ``+1_000`` advance and wraps inside this band at the hard upper bound.
L1_TRAIN_SEED_BAND = (735_000, 757_999)

# The registered family digests of docs/34 §2.1 (SHA-256 over each family's
# canonical JSON). The loader refuses any family whose digest does not match
# the registered value for its family_id, so a tampered or hand-edited family
# file can never enter training or evaluation (docs/34 §2.2-3, §6-3).
REGISTERED_H2_FAMILY_DIGESTS = {
    "h2-seen-s1-sparse-uniform": (
        "dc310b039cb3ce0f7d612038e969f0ce2547e388a32740b621afb09a2970a0ff"
    ),
    "h2-seen-s2-rich-clustered": (
        "73f8dc82a27f96fdd634ae22af4450e64c701ff25639b31dc21e246bb934c025"
    ),
    "h2-seen-s3-small-sharp": (
        "7076623ea5901d875da08e3789b7569d27f5aff5286ca2cddd0ae64ca60d2bab"
    ),
    "h2-seen-s4-hostile-body": (
        "1f500517d58fd73f6653039222aee47fb3b342994a2854314174b021a662c00d"
    ),
    "h2-unseen-b-clustered-oasis": (
        "5aa9b0015daaaa0ba38e480b1f1b5566c8e2782ffd553f19c9a30c9faaa1e236"
    ),
    "h2-unseen-c-wide-hostile": (
        "c57f16d78f4057cc5ceee034d9a7ab1fe35d5b3b098d579d3ca3f4b793f6c594"
    ),
    "table_world": "9b411080e57f0fa1ed1af1f856ebfe2140b7856f46ab16462f95d85c0dd54ac7",
}


def _advance_seed(seed: int, seed_advance: int, seed_band: tuple[int, int] | None) -> int:
    """One episode ended: advance the world seed (docs/34 §2.2-5).

    Applies to all three end-of-episode paths identically (world death,
    horizon exhaustion, exception rebuild). Without a band this is the
    registered pre-H2 behaviour: ``seed + seed_advance`` (default 1_000),
    unbounded. With a band the advance wraps so consumption stays strictly
    inside ``[lo, hi]``; with the family-arm defaults (advance 1, span 3 000)
    worker ``w``'s episode ``k`` runs on seed ``lo + (w + k) mod span`` — the
    deterministic timetable of docs/34 §1.3-3.
    """
    if seed_band is None:
        return seed + seed_advance
    lo, hi = seed_band
    span = hi - lo + 1
    return lo + (seed + seed_advance - lo) % span


@dataclass(frozen=True)
class FamilyWorldFactory:
    """Callable world factory for the family arms (docs/34 §2.2-1, §2.2-4).

    Instances carry ONLY pure data — canonical family JSON strings plus the
    registered digests they must hash to — so they pickle across the spawn
    boundary. Every consumer (parent here, worker after unpickling) rebuilds
    the families through ``family_from_json(verify_digest=...)``, so the
    anti-tamper contract holds on both ends. ``factory(seed)`` returns a ready
    ``ViabilityEnv`` over ``families[seed % k]`` — the ``seed_mod_k``
    assignment of docs/34 §2.2-2.
    """

    family_jsons: tuple[str, ...]
    family_digests: tuple[str, ...]

    def __post_init__(self) -> None:
        if len(self.family_jsons) != len(self.family_digests):
            raise ValueError("family_jsons and family_digests must have equal length")
        if not self.family_jsons:
            raise ValueError("a FamilyWorldFactory needs at least one family")
        self.rebuild_families()  # fail fast: refuse a tampered factory up front

    def rebuild_families(self) -> list:
        """Rebuild and digest-verify every family (worker side included)."""
        return [
            family_from_json(text, verify_digest=digest)
            for text, digest in zip(self.family_jsons, self.family_digests)
        ]

    def __call__(self, seed: int) -> ViabilityEnv:
        families = self.rebuild_families()
        return build_env(families[seed % len(families)], seed)


@dataclass(frozen=True)
class PerturbationWorldFactory:
    """Callable world factory for the L1 learnability-gate arm (docs/42 §3).

    Instances carry ONLY pure data — the registered perturbation family name —
    so they pickle across the spawn boundary trivially. ``factory(seed)``
    returns ``ViabilityEnv(perturbed_world(name, seed))``, i.e.
    ``ViabilityEnv(perturb(name, make_world(seed)))``: the registered docs/04
    §2 world for that seed, evaluated under the docs/09 §2 family. The name is
    resolved through ``get_family`` at construction (fail fast in the parent)
    and again inside every call, so the worker side rebuilds the perturbed
    world from the name alone — the same spawn-pure-data / rebuild-worker-side
    pattern as ``FamilyWorldFactory``. No extra RNG stream, no hidden state:
    ``(world_seed, name)`` rebuilds the world exactly (docs/09 replayability).
    """

    name: str

    def __post_init__(self) -> None:
        get_family(self.name)  # fail fast: refuse an unregistered name up front

    def __call__(self, seed: int) -> ViabilityEnv:
        return ViabilityEnv(perturbed_world(self.name, seed))


@dataclass(frozen=True)
class WorldFamilyFile:
    """A loaded and verified ``--world-family`` configuration file."""

    path: str
    sha256: str
    families: tuple  # tuple[WorldFamilyConfig, ...]
    family_jsons: tuple[str, ...]
    family_digests: tuple[str, ...]
    seed_band: tuple[int, int]
    seed_advance: int

    @property
    def factory(self) -> FamilyWorldFactory:
        return FamilyWorldFactory(self.family_jsons, self.family_digests)


def load_world_family_file(path: str | Path) -> WorldFamilyFile:
    """Load and verify a ``--world-family`` configuration file (docs/34 §2.2-2/3).

    Two forms are accepted:

    - the schema-v0 wrapper ``{"config_version": 1, "seed_band": [lo, hi],
      "seed_advance": 1, "families": [<canonical family JSON>, ...],
      "assignment": "seed_mod_k"}`` — band and advance are read from the file
      (this is the form the formal H2-C/H2-T arms register);
    - a bare canonical family JSON (one ``family_to_json`` string — the
      materialized per-family files of docs/34 §2.1), which defaults to the
      registered training band with ``seed_advance=1`` (docs/34 §8.1 D2).

    Every family string is rebuilt through ``family_from_json`` and checked
    against the registered digest for its family_id; any mismatch refuses
    startup (docs/34 §2.2-3). Non-``rule`` provenance is refused outright
    (docs/34 §6-2: LLM-generated families never enter this experiment).
    """
    file_path = Path(path)
    raw = file_path.read_bytes()
    sha256 = hashlib.sha256(raw).hexdigest()
    data = json.loads(raw.decode("utf-8"))
    if isinstance(data, dict) and "families" in data:
        if data.get("config_version") != 1:
            raise ValueError(f"{file_path}: config_version must be 1")
        if data.get("assignment") != "seed_mod_k":
            raise ValueError(f"{file_path}: assignment must be 'seed_mod_k'")
        family_texts = data["families"]
        if (
            not isinstance(family_texts, list)
            or not family_texts
            or not all(isinstance(text, str) for text in family_texts)
        ):
            raise ValueError(
                f"{file_path}: families must be a non-empty list of family JSON strings"
            )
        band, advance = data["seed_band"], data["seed_advance"]
    elif isinstance(data, dict) and "family_id" in data:
        family_texts = [raw.decode("utf-8")]
        band, advance = DEFAULT_TRAIN_SEED_BAND, 1
    else:
        raise ValueError(
            f"{file_path}: not a family config file (neither the schema-v0 "
            "wrapper nor a canonical family JSON)"
        )
    if not (
        isinstance(band, (list, tuple))
        and len(band) == 2
        and all(isinstance(value, int) and not isinstance(value, bool) for value in band)
        and band[0] <= band[1]
    ):
        raise ValueError(f"{file_path}: seed_band must be [lo, hi] with lo <= hi")
    if not (isinstance(advance, int) and not isinstance(advance, bool) and advance >= 1):
        raise ValueError(f"{file_path}: seed_advance must be a positive int")

    families = []
    digests = []
    for index, text in enumerate(family_texts):
        try:
            family_id = json.loads(text)["family_id"]
        except (json.JSONDecodeError, KeyError, TypeError) as error:
            raise ValueError(f"{file_path}: families[{index}] is not a family JSON: {error}") from error
        expected = REGISTERED_H2_FAMILY_DIGESTS.get(family_id)
        if expected is None:
            raise ValueError(
                f"{file_path}: families[{index}] family_id={family_id!r} is not in "
                "the registered H2 family set (docs/34 §2.1); refusing to start"
            )
        try:
            family = family_from_json(text, verify_digest=expected)
        except ValueError as error:
            raise ValueError(
                f"{file_path}: families[{index}] failed the registered-digest "
                f"check ({family_id}): {error}"
            ) from error
        if family.provenance != "rule":
            raise ValueError(
                f"{file_path}: families[{index}] provenance must be 'rule' (docs/34 §6-2)"
            )
        families.append(family)
        digests.append(expected)
    return WorldFamilyFile(
        path=str(file_path),
        sha256=sha256,
        families=tuple(families),
        family_jsons=tuple(family_texts),
        family_digests=tuple(digests),
        seed_band=(band[0], band[1]),
        seed_advance=advance,
    )


def _sensed(observation) -> tuple:
    """Compact per-step sensing payload for parent-side memory: the body's
    global position plus every visible (non-empty) resource with identity."""
    return (
        observation.position,
        tuple(
            (entity.entity_id, entity.x, entity.y, entity.remaining_energy)
            for entity in observation.visible_resources
        ),
    )


def _worker(
    pipe,
    max_move: float,
    world_seed_base: int,
    worker_id: int,
    horizon: int,
    world_factory: "FamilyWorldFactory | PerturbationWorldFactory | None" = None,
    seed_advance: int = DEFAULT_SEED_ADVANCE,
    seed_band: tuple[int, int] | None = None,
):
    """One world. Auto-resets through a deterministic seed sequence.

    The world constructor is the H2 injection point (docs/34 §2.2-1):
    ``world_factory=None`` is the registered behaviour bit for bit
    (``ViabilityEnv(make_world(seed))``); a ``FamilyWorldFactory`` swaps in
    ``build_env(families[seed % k], seed)``; a ``PerturbationWorldFactory``
    (docs/42 §3) swaps in ``ViabilityEnv(perturbed_world(name, seed))``. The
    factory is pure data and every consumer rebuilds its worlds on THIS side
    of the spawn boundary (digest-verified families per docs/34 §2.2-4, the
    registered family name per docs/42 §3). Seed advancement follows §2.2-5:
    every episode end (death / horizon exhaustion / exception rebuild — the
    same three paths as before) advances by ``seed_advance`` and wraps inside
    ``seed_band`` when one is given.
    """
    seed = world_seed_base + worker_id
    actions = action_set(max_move)
    if world_factory is None:
        def make_env(seed: int) -> ViabilityEnv:
            return ViabilityEnv(make_world(seed))
    elif isinstance(world_factory, PerturbationWorldFactory):
        def make_env(seed: int) -> ViabilityEnv:
            return world_factory(seed)
    else:
        families = world_factory.rebuild_families()

        def make_env(seed: int) -> ViabilityEnv:
            return build_env(families[seed % len(families)], seed)

    env = make_env(seed)
    obs = env.reset()
    vec = np.asarray(encode_observation(obs), dtype=np.float64)
    episode_steps = 0
    pipe.send(("ready", vec, obs.energy, obs.integrity, obs.alive, seed, _sensed(obs)))
    while True:
        message = pipe.recv()
        if message[0] == "close":
            pipe.close()
            return
        _, action_index, round_seq = message
        try:
            result = env.step(actions[action_index])
        except Exception:
            # A world that cannot be stepped is not a world worth dying for:
            # retire the seed, continue the life on the next world. The reply
            # is the reset row of THIS round's sequence.
            seed = _advance_seed(seed, seed_advance, seed_band)
            env = make_env(seed)
            obs = env.reset()
            vec = np.asarray(encode_observation(obs), dtype=np.float64)
            episode_steps = 0
            pipe.send(("step", vec, obs.energy, obs.integrity, obs.alive, False, seed, round_seq, _sensed(obs)))
            continue
        episode_steps += 1
        new_obs = result.observation
        new_vec = np.asarray(encode_observation(new_obs), dtype=np.float64)
        pipe.send((
            "step",
            new_vec,
            new_obs.energy,
            new_obs.integrity,
            new_obs.alive,
            bool(result.done),
            seed,
            round_seq,
            _sensed(new_obs),
        ))
        exhausted = episode_steps >= horizon
        if result.done or not new_obs.alive or exhausted:
            # Deterministic per-worker sequence; logged in every batch.
            seed = _advance_seed(seed, seed_advance, seed_band)
            env = make_env(seed)
            obs = env.reset()
            vec = np.asarray(encode_observation(obs), dtype=np.float64)
            episode_steps = 0
            # Same round's sequence: the parent drains this row before its
            # next reply, so the 1:1 round protocol never drifts.
            pipe.send(("step", vec, obs.energy, obs.integrity, obs.alive, False, seed, round_seq, _sensed(obs)))


class ParallelCollector:
    """Steer N registered worlds in lockstep; yield (obs, action, next_obs, hidden_pre)."""

    def __init__(
        self,
        n_worlds: int,
        max_move: float,
        world_seed_base: int = 500_000,
        horizon: int = HORIZON,
        world_factory: Callable[[int], ViabilityEnv] | None = None,
        seed_advance: int = DEFAULT_SEED_ADVANCE,
        seed_band: tuple[int, int] | None = None,
    ):
        """``world_factory`` is the H2 injection point (docs/34 §2.2-1): the
        default ``None`` (or an explicit ``make_world``) keeps the registered
        behaviour bit for bit, a ``FamilyWorldFactory`` runs the family arms,
        a ``PerturbationWorldFactory`` runs the L1 perturbed-training arm
        (docs/42 §3). ``seed_advance``/``seed_band`` drive the per-episode
        seed sequence (docs/34 §2.2-5): the defaults (1_000, no band) are the
        registered pre-H2 behaviour; family arms pass the file's advance (1)
        and band. Anything else is refused: workers receive pure data and
        rebuild their worlds on their side of the spawn boundary (digest-
        verified families per docs/34 §2.2-4, the registered family name per
        docs/42 §3), so arbitrary callables cannot cross over."""
        self.n_worlds = n_worlds
        self.horizon = horizon
        self.max_move = max_move
        self.world_seed_base = world_seed_base
        if world_factory is None or world_factory is make_world:
            factory_payload = None
        elif isinstance(world_factory, FamilyWorldFactory):
            world_factory.rebuild_families()  # fail fast in the parent (docs/34 §2.2-3)
            factory_payload = world_factory
        elif isinstance(world_factory, PerturbationWorldFactory):
            factory_payload = world_factory  # __post_init__ already failed fast
        else:
            raise TypeError(
                "world_factory must be None, make_world, a FamilyWorldFactory, "
                "or a PerturbationWorldFactory: workers receive pure data and "
                "rebuild their worlds on their side of the spawn boundary "
                "(docs/34 §2.2-4, docs/42 §3)"
            )
        self.actions = action_set(max_move)
        ctx = mp.get_context("spawn")
        self.pipes = []
        self.processes = []
        for worker_id in range(n_worlds):
            parent, child = ctx.Pipe()
            process = ctx.Process(
                target=_worker,
                args=(
                    child,
                    max_move,
                    world_seed_base,
                    worker_id,
                    horizon,
                    factory_payload,
                    seed_advance,
                    seed_band,
                ),
                daemon=True,
            )
            process.start()
            self.pipes.append(parent)
            self.processes.append(process)
        self.current = []
        self.last_seed = []
        self.expected_seq = []
        self.sensed = []
        for pipe in self.pipes:
            message = pipe.recv()
            assert message[0] == "ready"
            self.current.append(message[1:5])
            self.last_seed.append(message[5])
            self.expected_seq.append(0)
            self.sensed.append(message[6])
        self._steps = 0

    def policy_indices(self, observations: list, world_seeds: list, sensed: list) -> tuple[list[int], object]:
        """Override with a model policy. Returns (action indices, per-world
        hidden states or None). ``world_seeds`` lets a recurrent policy detect
        worker auto-resets and drop the stale hidden state; ``sensed`` carries
        each world's (position, visible resources) for parent-side memory.
        Default: random."""
        rng = np.random.default_rng()
        return [int(rng.integers(0, len(self.actions))) for _ in observations], None

    def step_round(self) -> list[tuple[np.ndarray, int, np.ndarray, object]]:
        """One vector step of every world; returns transitions
        (obs, action_index, next_obs, hidden_pre). Reset rows are drained
        inline; transitions never cross an episode boundary."""
        indices, hidden_pre = self.policy_indices(
            [row[0] for row in self.current], list(self.last_seed), list(self.sensed)
        )
        transitions: list[tuple[np.ndarray, int, np.ndarray, object]] = []
        for slot, pipe in enumerate(self.pipes):
            seq = self.expected_seq[slot]
            pipe.send(("step", indices[slot], seq))
        self._steps += 1
        for slot, pipe in enumerate(self.pipes):
            expected = self.expected_seq[slot]
            while True:
                message = pipe.recv()
                assert message[0] == "step"
                new_vec, new_energy, new_integrity, new_alive, done, seed, seq = message[1:8]
                row_sensed = message[8]
                if seq != expected:
                    # A row tagged with an older round: the tail of a world
                    # that died earlier this round-loop. Adopt its state.
                    self.current[slot] = (new_vec, new_energy, new_integrity, new_alive)
                    self.last_seed[slot] = seed
                    self.sensed[slot] = row_sensed
                    continue
                break
            if seed != self.last_seed[slot]:
                # Auto-reset row of this round: not a transition of physics.
                self.current[slot] = (new_vec, new_energy, new_integrity, new_alive)
                self.last_seed[slot] = seed
                self.sensed[slot] = row_sensed
            else:
                hidden_row = None if hidden_pre is None else hidden_pre[slot]
                transitions.append((self.current[slot][0], indices[slot], new_vec, hidden_row))
                self.current[slot] = (new_vec, new_energy, new_integrity, new_alive)
                self.sensed[slot] = row_sensed
            self.expected_seq[slot] = expected + 1
        return transitions

    def close(self):
        for pipe in self.pipes:
            try:
                pipe.send(("close",))
            except Exception:
                pass
        for process in self.processes:
            process.join(timeout=2)
            if process.is_alive():
                process.terminate()
