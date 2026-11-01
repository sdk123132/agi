"""The neural individual (docs/25): a Controller-protocol agent whose world
model, viability planning and self-update immune system live on differentiable
parameters.

Contract mirrors kept from the tabular era (they are load-bearing semantics,
not ceremony):

* ``freeze()``    — evaluation: no updates, no exploration.
* ``pause_updates()`` — the A2-arm semantics: experience keeps flowing, refit
  decisions stop (docs/20 §5).
* ``reset()``     — per-episode body state; nothing episodic leaks across worlds.
* Checkpoints carry manifest + lineage + protected digest, and refuse to load
  when the file no longer matches its registered hash.
"""

from __future__ import annotations

import hashlib
import json
import math
import pathlib
import random

import numpy as np
import torch

from ..environment import Action, ActionType, Observation
from .encoding import (
    ACTION_DIMS,
    VEC_DIMS,
    action_set,
    action_vector,
    encode_observation,
)
from .reflex import FORAGE_INDEX, REST_INDEX, reflex_action
from .memory import (
    DECAY_TAU,
    TRIP_CONFIDENCE,
    TRIP_GATE,
    TRIP_MARGIN,
    WALK_COST_PER_UNIT,
    SpatialMemory,
)
from .world_model import ViabilityScorer, make_world_model

GENESIS_HASH = "0" * 64

# H1b step 3 (docs/47 §2) ledger constants. W = damage window in steps after a
# veto; the quality band cuts are EMA/median-ratio thresholds, symmetric in log
# space (1.25 vs its reciprocal 0.8) — docs/47 §1-1 fixes the band AXIS (high/
# mid/low), these constants are the registered implementation of the cuts.
LEDGER_WINDOW = 30
LEDGER_QUALITY_BAND_HIGH = 1.25
LEDGER_QUALITY_BAND_LOW = 0.8


class NeuralIndividual:
    def __init__(
        self,
        max_move: float,
        seed: int = 0,
        device: str = "cpu",
        plan_depth: int = 2,
        exploration: float = 0.05,
        damage_threshold: float = 0.02,
        latent: int = 256,
        core: str = "mlp",
        liquid_mode: str = "default",
        memory_tau: float = DECAY_TAU,
        trip_gate: float = TRIP_GATE,
        trip_margin: float = TRIP_MARGIN,
        trip_confidence: float = TRIP_CONFIDENCE,
        walk_cost_per_unit: float = WALK_COST_PER_UNIT,
    ):
        self.name = "neural-individual"
        self.max_move = max_move
        self.device = torch.device(device)
        self.core = core
        self.liquid_mode = liquid_mode
        self.model = make_world_model(core=core, latent=latent, mode=liquid_mode).to(self.device)
        self.scorer = ViabilityScorer(damage_threshold=damage_threshold)
        self.actions = action_set(max_move)
        self.action_matrix = torch.tensor(
            [action_vector(action) for action in self.actions],
            dtype=torch.float32,
            device=self.device,
        )
        self.rng = random.Random(seed)
        self.plan_depth = plan_depth
        self.act_mode = "constraint"  # "plan" = free-form latent argmax (measured lethal); "b1" = pure-predictor ensemble arm (docs/32 §1.3-2)
        self.exploration = exploration
        self._learning_enabled = True
        self._updates_paused = False
        self._steps = 0
        # The liquid core carries a hidden state across steps; it is episodic
        # body state exactly like the tabular candidate's stride measurement —
        # reset() wipes it, freeze()/pause_updates() do not.
        self._hidden: torch.Tensor | None = None
        # Spatial memory with its behavioral parameters (docs/32 §4): memory
        # parameters are behavior, not weights — they never enter a checkpoint.
        self.memory = SpatialMemory(
            decay_tau=memory_tau,
            trip_gate=trip_gate,
            trip_margin=trip_margin,
            trip_confidence=trip_confidence,
            walk_cost_per_unit=walk_cost_per_unit,
        )
        self.use_consumption_feedback = True
        # H1b step 1 (docs/43): the expected-action source. "neural_reflex" is
        # the registered behaviour; "table_reflex" swaps in the calibrated
        # ReflexController (docs/04) as the proposal source — the WM keeps its
        # veto role, so this isolates the fast-layer quality gap measured in
        # the L1 gate (neural reflex 67.8 vs table reflex 154.0 on
        # p_dynamics). Injected per world via set_table_reflex(). H1c (docs/60
        # §4-1) adds "t_mem": the memory-arbitration hybrid over table_reflex
        # (see _proposal_index).
        self.proposal_source = "neural_reflex"
        self.table_reflex = None
        # H1b step 2 (docs/44): veto-reliability gating machinery. Defaults
        # keep the registered behaviour bit for bit (veto on, gate off).
        self.veto_enabled = True
        self.veto_gate_threshold = None
        self.veto_quality_ema = None
        self._last_predicted_obs = None
        self.gate_stats = {"abstained": 0, "ema_sum": 0.0, "ema_n": 0}
        # H1b step 3 (docs/47): the per-veto damage ledger and bucket gating.
        # bucket_gate_ratio=None keeps the registered behaviour bit for bit:
        # nothing is recorded, no carryover runs, no bucket abstains. The
        # ledger and every piece of gate state below are PER-LIFE state
        # (docs/47 §1-4 — the docs/44 P0 lesson applied before writing a line
        # of state): reset() wipes them; gate_stats stays cumulative as
        # condition-level telemetry only.
        self.bucket_gate_ratio = None  # None = gate off (registered behaviour)
        self.ledger = {"vetoes": [], "damage_rate_base": (0.0, 0)}
        self.abstained_buckets = set()
        self._prev_integrity = None
        self._ema_history = []
        # Ablation switch (docs/19 §3 discipline): with use_memory=False the
        # desired action is the memoryless innate reflex — no writes, no reads.
        self.use_memory = True
        # The B1 comparison arm's planner (docs/32 §1.3-2), attached by
        # attach_b1(); act() refuses to run in "b1" mode without one.
        self.b1_planner: "object | None" = None
        self.update_log = None
        self._update_version = 1
        self.accepted = 0
        self.rolled_back = 0

    @property
    def version(self) -> str:
        """String policy version for the event log's reset payload — the
        replay tool requires a non-empty string, and an int would make every
        neural episode log fail replay verification."""
        return f"neural-v{self._update_version}"

    # -- sensor/planner --------------------------------------------------
    def _tensor(self, observation: Observation) -> torch.Tensor:
        return torch.tensor(encode_observation(observation), dtype=torch.float32, device=self.device).unsqueeze(0)

    @torch.no_grad()
    def plan(self, observation: Observation, depth: int | None = None) -> tuple[int, dict]:
        """Roll the world model forward and pick the safest action.

        Score = minimum predicted margin over the planned depth, minus a hazard
        penalty. Depth 1 = evaluate every action once; depth ≥ 2 chains the
        predicted next observation through the top-K first actions.
        """
        depth = self.plan_depth if depth is None else depth
        obs = self._tensor(observation)
        # The encoding normalises energy by MAX_ENERGY_NORM=200 and integrity by
        # 100; margins live in that normalised space, and "margin > 0" scales
        # linearly, so the tabular veto semantics carry over unchanged.
        energy_n = obs[:, 2]
        integrity_n = obs[:, 3]
        action_matrix = self.action_matrix
        n = len(self.actions)
        hidden = self._expanded_hidden(self._hidden, n)

        predictions = self.model(obs.expand(n, -1), action_matrix, hidden)
        per_row = {k: v.unsqueeze(0) for k, v in predictions.items()}
        scores = self.scorer.rank(per_row, energy_n, integrity_n).squeeze(0)
        margin = scores  # (n_actions,)
        if depth >= 2:
            beam = torch.topk(scores, k=min(4, n)).indices
            for first in beam.tolist():
                next_obs = predictions["next_obs"][first].unsqueeze(0)
                next_hidden = (
                    predictions["hidden"][first].unsqueeze(0) if "hidden" in predictions else None
                )
                chain = self.model(
                    next_obs.expand(n, -1),
                    action_matrix,
                    self._expanded_hidden(next_hidden, n),
                )
                chain_scores = self.scorer.rank(
                    {k: v.unsqueeze(0) for k, v in chain.items()},
                    next_obs[:, 2],
                    next_obs[:, 3],
                ).squeeze(0)
                # The value of taking `first` is the WORST that can happen after.
                margin[first] = torch.minimum(margin[first], chain_scores.min())
        index = int(torch.argmax(margin).item())
        # Commit the hidden-state transition of the chosen action.
        if "hidden" in predictions:
            self._hidden = predictions["hidden"][index].detach().unsqueeze(0)
        return index, {
            "margin": margin.detach().cpu().tolist(),
        }

    def _expanded_hidden(self, hidden: torch.Tensor | None, n: int) -> torch.Tensor | None:
        if hidden is None:
            return None
        if hidden.size(0) == 1:
            return hidden.expand(n, -1)
        return hidden

    # -- Controller protocol ---------------------------------------------
    def act(self, observation: Observation) -> Action:
        # H1b step 2 (docs/44): rolling one-step prediction-quality EMA. The
        # prediction stored at the previous act() targeted exactly this
        # observation, so the comparison is the per-step next_obs MAE — the
        # direct measurement the external review asked for (pre/post-switch
        # prediction error). Death states are skipped (the margins/veto path
        # already owns death).
        if self._last_predicted_obs is not None and observation.alive:
            actual = torch.tensor(
                encode_observation(observation), dtype=torch.float32, device=self._last_predicted_obs.device
            )
            err = float((self._last_predicted_obs - actual).abs().mean().item())
            self.veto_quality_ema = (
                err if self.veto_quality_ema is None
                else 0.9 * self.veto_quality_ema + 0.1 * err
            )
            self.gate_stats["ema_sum"] += err
            self.gate_stats["ema_n"] += 1
            self._ema_history.append(self.veto_quality_ema)
            self._last_predicted_obs = None
        # H1b step 3 (docs/47 §2): per-step ledger carryover. Sits at the top
        # of act() so _prev_integrity advances every step (before the dead-body
        # early return); the episode loop stops calling act() once the body is
        # dead, so a terminal death step is never attributed — the same
        # convention as the episode counter's damage_taken.
        self._ledger_step(observation)
        if not observation.alive:
            return self.actions[8]  # rest; the world ignores a dead body anyway
        # Memory is policy state, not learning (docs/08 §4): it updates even
        # frozen, and clears per episode via reset(). The ablation arm neither
        # writes nor reads it; the registered B1 arm (docs/32 §1.3-2) has no
        # spatial memory at all — even a hand re-armed use_memory writes
        # nothing here, the b1 dispatch routes around it.
        if self.use_memory and self.act_mode != "b1":
            self.memory.observe(observation)
        if self._learning_enabled and self.exploration > 0.0 and self.rng.random() < self.exploration:
            index = self.rng.randrange(len(self.actions))
        elif self.act_mode == "b1":
            index = self.b1_action_index(observation)
        elif self.act_mode == "constraint":
            # The tabular v2 architecture, carried over (docs/24 §3): an innate
            # desired behavior filtered by model-predicted viability vetoes that
            # *abstain* when they have nothing to say. Free-form argmax over
            # counterfactual predictions was measured lethal (mean 21 steps vs
            # the reflex's 146): the model is a veto, not a driver.
            index = self.constrained_choice_index(observation)
        else:
            index, _ = self.plan(observation)
        self._steps += 1
        return self.actions[index]

    def attach_b1(self, planner) -> None:
        """Arm the B1 comparison arm (docs/32 §1.3-2): a K-member ensemble of
        same-capacity world models driving pure prediction-uncertainty argmin —
        no viability scorer, no veto, no spatial memory, no exploration. The
        registered arm semantics are enforced here AND in act()/learn(), so the
        memory cannot be fed by accident: use_memory re-armed by hand still
        writes nothing in "b1" mode. Requires freeze() for the deterministic
        evaluation the registration describes."""
        self.b1_planner = planner
        self.act_mode = "b1"
        self.use_memory = False
        self.use_consumption_feedback = False
        self.exploration = 0.0

    @torch.no_grad()
    def b1_action_index(self, observation: Observation) -> int:
        """The B1 arm's action (docs/32 §1.3-2): argmin over the ten canonical
        actions of the mean cross-member prediction standard deviation (next_obs
        per-dimension std averaged over dimensions, plus the d_energy and
        d_integrity stds, averaged in thirds); ties resolve to the first
        canonical action index. No scorer, no veto, no memory, no exploration.
        Commits the carried hidden state following member 0 — the same
        convention as the single-model planner — for a recurrent ensemble; the
        registered MLP members carry no hidden state."""
        if self.b1_planner is None:
            raise RuntimeError("act_mode 'b1' requires attach_b1() first")
        encoded = self._tensor(observation)
        index, next_hidden = self.b1_planner.action_index(encoded, self._hidden)
        if next_hidden is not None:
            self._hidden = next_hidden
        return index

    @torch.no_grad()
    def set_table_reflex(self, max_move: float, interaction_radius: float) -> None:
        """Refresh the table-reflex proposal source for the current world.

        p_body changes body parameters per world, so the eval driver calls
        this once per episode with that world's config."""
        from ..agents import ReflexController

        self.table_reflex = ReflexController(
            max_move=max_move, interaction_radius=interaction_radius
        )

    def _table_reflex_index(self, observation: Observation) -> int:
        if self.table_reflex is None:
            raise SystemExit(
                "proposal_source='table_reflex' requires set_table_reflex() "
                "for the current world"
            )
        action = self.table_reflex.act(observation)
        if action.kind == ActionType.FORAGE:
            return FORAGE_INDEX
        if action.kind == ActionType.REST:
            return REST_INDEX
        # Canonical moves sit at 2*pi*k/8; the table reflex emits the same
        # geometry through its own heading math, so the angle bucket is the
        # index. The env clamps magnitudes (environment.py), so only the
        # direction has to match.
        sector = int(round(math.atan2(action.dy, action.dx) / (math.pi / 4.0))) % 8
        return sector

    def _proposal_index(self, observation: Observation, encoded: np.ndarray) -> int:
        """The desired action per ``proposal_source``, before the WM veto.

        This is the exact if/elif chain that used to sit inline in
        constrained_choice_index (docs/48), extracted verbatim so the H1c
        "t_mem" source (docs/60 §4-1) slots into the same dispatch AND can be
        memoized by the cross-world FEMA hook (scripts/neval_h1c_chain_eval.py)
        without re-advancing the stateful table reflex. Existing sources
        return exactly what the inline chain returned — same comparisons, same
        order, same refusals."""
        if self.proposal_source == "table_reflex":
            return self._table_reflex_index(observation)
        if self.proposal_source == "t_mem":
            # docs/60 §4-1, the TW/TWF arm's hybrid proposal: the memory fills
            # ONLY the no-visible-resource gap. With food visible the
            # observation is directly credible and outranks any belief, so the
            # calibrated table reflex owns the body; with nothing visible, a
            # confident believed meal (memory.wander_heading — the docs/58
            # filters: remaining > 0 and confidence >= trip_confidence — no new
            # parameters) steers the wander as a reflex sector; with no
            # qualifying belief the table reflex's own fallback runs. The WM
            # veto below is unchanged: t_mem changes the proposal, never the
            # veto.
            if not self.use_memory:
                # Same fool-proofing as the "memory" source (docs/48): without
                # the memory component t_mem would silently degrade to plain
                # table_reflex — refuse loudly instead.
                raise SystemExit(
                    "proposal_source='t_mem' requires use_memory=True "
                    "(--no-memory is incompatible with --proposal-source t_mem)"
                )
            if not observation.visible_resources:
                heading = self.memory.wander_heading(observation.position)
                if heading is not None:
                    return heading
            return self._table_reflex_index(observation)
        if self.proposal_source == "memory" and self.use_memory:
            # docs/48 arm C: the memory-guided proposal source, spelled out so
            # the CLI choice is visible in dispatch — the same destination as
            # the use_memory=True else path below (memory.desired_index), so
            # the veto and its ledger treat both identically.
            return self.memory.desired_index(encoded, observation.position)
        if not self.use_memory:
            if self.proposal_source == "memory":
                # docs/48 fool-proofing: the memory source without the memory
                # component has nothing to propose — refuse loudly instead of
                # silently degrading to the innate reflex.
                raise SystemExit(
                    "proposal_source='memory' requires use_memory=True "
                    "(--no-memory is incompatible with --proposal-source memory)"
                )
            from .reflex import reflex_action

            return reflex_action(encoded)
        return self.memory.desired_index(encoded, observation.position)

    def constrained_choice_index(self, observation: Observation) -> int:
        """Public veto path: the desired action (per proposal_source — see
        _proposal_index: the calibrated table reflex, the docs/60 t_mem
        memory-arbitration hybrid, the explicit memory-guided source, the
        innate reflex when the memory component is off, else the memory-guided
        default) filtered by model-predicted viability. Commits the
        hidden-state transition of the executed action. Callers that drive the
        body without act() (Step B' continuation) use this plus their own
        memory.observe()."""
        encoded = np.asarray(encode_observation(observation))
        desired = self._proposal_index(observation, encoded)
        if not self.veto_enabled:
            # Arm B (docs/44): pure proposal source, the world model is not
            # consulted at all — no forward, no hidden transition.
            return desired
        obs = self._tensor(observation)
        n = len(self.actions)
        predictions = self.model(
            obs.expand(n, -1),
            self.action_matrix,
            self._expanded_hidden(self._hidden, n),
        )
        energy_n = obs[:, 2].expand(n)
        integrity_n = obs[:, 3].expand(n)
        margins = torch.minimum(
            energy_n + predictions["d_energy"], integrity_n + predictions["d_integrity"]
        )
        hazards = torch.sigmoid(predictions["hazard_logit"])
        if (
            self.bucket_gate_ratio is not None
            and self.abstained_buckets
            and self._bucket_key(observation, predictions, desired) in self.abstained_buckets
        ):
            # H1b step 3 (docs/47): the desired action's bucket is in
            # abstention — the veto passes through to the proposal source with
            # the docs/44 abstention semantics: the forward still runs (it
            # doubles as the quality probe), the executed action's prediction
            # is remembered, the hidden state commits along it, and the
            # abstention count lands in gate_stats (the cumulative telemetry
            # channel, docs/47 §1-4). Sits before the veto judgment, so
            # abstained steps record no ledger entry.
            self.gate_stats["abstained"] += 1
            self._remember_prediction(predictions, desired)
            if "hidden" in predictions:
                self._hidden = predictions["hidden"][desired].detach().unsqueeze(0)
            return desired
        if (
            self.veto_gate_threshold is not None
            and self.veto_quality_ema is not None
            and self.veto_quality_ema > self.veto_gate_threshold
        ):
            # Arm C gate (docs/44): rolling prediction quality below the pilot
            # threshold — the WM abstains and the calibrated proposal source
            # drives the body un-vetoed. The executed action's forward doubles
            # as the quality probe, so the EMA keeps flowing while abstained.
            self.gate_stats["abstained"] += 1
            self._remember_prediction(predictions, desired)
            if "hidden" in predictions:
                self._hidden = predictions["hidden"][desired].detach().unsqueeze(0)
            return desired
        alive = (margins > 0.0).nonzero().flatten().tolist()
        if not alive:
            self._remember_prediction(predictions, int(torch.argmax(margins).item()))
            return int(torch.argmax(margins).item())
        undamaged = [
            index for index in alive if hazards[index].item() < self.scorer.damage_threshold
        ]
        allowed = undamaged or alive
        if desired in allowed:
            # Commit the hidden transition of the *executed* (desired) action.
            self._remember_prediction(predictions, desired)
            if "hidden" in predictions:
                self._hidden = predictions["hidden"][desired].detach().unsqueeze(0)
            return desired
        fallback = int(max(allowed, key=lambda index: margins[index].item()))
        if self.bucket_gate_ratio is not None:
            # H1b step 3 (docs/47 §2): the veto is recorded into the per-life
            # ledger as (bucket, step) with an unresolved damage_w30 counter —
            # _ledger_step credits damages landing within W steps. The bucket's
            # hazard tier is the FALLBACK action's predicted hazard (the veto's
            # own forced action, docs/47 §1-1); the all-actions-lethal branch
            # above is a different failure mode and records nothing.
            self.ledger["vetoes"].append({
                "bucket": self._bucket_key(observation, predictions, desired, fallback),
                "step": observation.step,
                "damage_w30": 0,
            })
        self._remember_prediction(predictions, fallback)
        if "hidden" in predictions:
            self._hidden = predictions["hidden"][fallback].detach().unsqueeze(0)
        return fallback

    def _remember_prediction(self, predictions, index: int) -> None:
        """Store the executed action's predicted next observation — the EMA
        update in act() compares it against what actually came in (docs/44)."""
        if "next_obs" in predictions:
            self._last_predicted_obs = predictions["next_obs"][index].detach()

    # -- H1b step 3: damage ledger + bucket gating (docs/47 §1-§2) --------
    def _bucket_key(
        self,
        observation: Observation,
        predictions,
        desired_index: int,
        fallback_index: int | None = None,
    ) -> str:
        """The veto bucket key (docs/47 §1-1): quality band × hazard tier.

        Quality band — the current veto_quality_ema against the life-to-date
        EMA median (self._ema_history, wiped by reset like everything else):
        ratio >= LEDGER_QUALITY_BAND_HIGH is "H" (prediction error above the
        life median), <= LEDGER_QUALITY_BAND_LOW is "L", else "M"; a life
        with no EMA yet (the naive start) maps to the neutral "M".

        Hazard tier — the predicted hazard (sigmoid of hazard_logit) of the
        action that characterises the situation: the fallback at veto
        recording time (the veto's own forced action, docs/47 §1-1), the
        desired action at the abstention check (no fallback exists before
        the veto judgment). >= scorer.damage_threshold is "highhaz".

        ``observation`` is carried in the signature for the registered axis
        definition; both bands are life-internal, so no cross-life quantity
        enters a key (docs/47 §1-4).
        """
        band = "M"
        if self.veto_quality_ema is not None and self._ema_history:
            ratio = self.veto_quality_ema / float(np.median(self._ema_history))
            if ratio >= LEDGER_QUALITY_BAND_HIGH:
                band = "H"
            elif ratio <= LEDGER_QUALITY_BAND_LOW:
                band = "L"
        tier_index = fallback_index if fallback_index is not None else desired_index
        hazard = float(torch.sigmoid(predictions["hazard_logit"][tier_index]).item())
        tier = "highhaz" if hazard >= self.scorer.damage_threshold else "lowhaz"
        return f"{band}-{tier}"

    def _ledger_step(self, observation: Observation) -> None:
        """Per-step ledger carryover (docs/47 §2), called from the top of
        act() every step.

        A damage event is the observed integrity dropping against the
        previous step's. Each damage credits every *unresolved* veto entry
        within the W=LEDGER_WINDOW-step window (an entry settles on its
        first redemption — 兑现 is binary per veto). The baseline
        damage_rate_base = (damage events, steps elapsed) is the
        life-to-date per-step damage rate: base_n advances EVERY step (the
        carryover is per-step), base_dmg on damage steps — the alternative
        reading (both advancing only on damage) collapses the baseline rate
        to a constant 1.0 and makes the registered activation rule
        unsatisfiable for the whole r grid, so the rate reading is the one
        implemented (disclosed in the pilot report). The activation rule is
        state-based (docs/47 §2) and therefore re-checked every step:
        >=3 veto samples and bucket damage rate > r × the current baseline
        rate puts the bucket into abstention for the rest of the life (v1:
        no recovery, disclosed as such). Inert unless the gate is armed."""
        previous = self._prev_integrity
        self._prev_integrity = observation.integrity
        if self.bucket_gate_ratio is None:
            return
        base_dmg, base_n = self.ledger["damage_rate_base"]
        base_n += 1
        if previous is not None and observation.integrity < previous:
            base_dmg += 1.0
            step = observation.step
            for entry in self.ledger["vetoes"]:
                if entry["damage_w30"] == 0 and abs(step - entry["step"]) <= LEDGER_WINDOW:
                    entry["damage_w30"] += 1
        self.ledger["damage_rate_base"] = (base_dmg, base_n)
        baseline = base_dmg / base_n
        totals: dict = {}
        for entry in self.ledger["vetoes"]:
            total = totals.setdefault(entry["bucket"], [0, 0])
            total[0] += entry["damage_w30"]
            total[1] += 1
        for bucket, (damage, samples) in totals.items():
            if samples >= 3 and damage / samples > self.bucket_gate_ratio * baseline:
                self.abstained_buckets.add(bucket)

    def learn(self, previous, action, reward, observation, done) -> None:
        """Experience flows through the collector, not through this hook. The
        neural life's learning is batched (docs/25 §2.1); the protocol hook
        exists so run_episode can drive the body unchanged — and to feed the
        memory its consumption feedback (a foraged cell is an empty cell).
        The B1 arm has no spatial memory (docs/32 §1.3-2): its dispatch never
        feeds this either, re-armed or not."""
        if (
            self.use_consumption_feedback
            and self.act_mode != "b1"
            and action.kind is ActionType.FORAGE
        ):
            if observation.energy - previous.energy > 0.0:
                self.memory.consume_near(previous.position)

    def reset(self) -> None:
        self._hidden = None
        self._last_predicted_obs = None
        # H1b step 2 revision (docs/44 §6, P0 fix): the reliability EMA is
        # PER-LIFE state. The external audit caught it surviving reset(),
        # which made C_t arms order-dependent across the 80 lives an eval
        # reuses this agent for. Chosen semantics: each life is an independent
        # unit — the gate starts naive every life and adapts within it.
        # gate_stats stays cumulative (condition-level telemetry, never an
        # independent-unit claim).
        self.veto_quality_ema = None
        # H1b step 3 (docs/47 §1-4, the docs/44 P0 lesson applied before any
        # state was written): the ledger, the abstention set, the EMA history
        # and the previous-integrity register are ALL per-life state — each
        # life is an independent unit. gate_stats stays cumulative
        # (condition-level telemetry, never an independent-unit claim).
        self.ledger = {"vetoes": [], "damage_rate_base": (0.0, 0)}
        self.abstained_buckets = set()
        self._ema_history = []
        self._prev_integrity = None
        self.memory.clear()

    def freeze(self) -> None:
        self._learning_enabled = False
        self.exploration = 0.0

    def pause_updates(self) -> None:
        self._updates_paused = True

    def resume_updates(self) -> None:
        self._updates_paused = False

    # -- immune system (docs/25 §2.4) -------------------------------------
    def decision_relevant_error(self, batch: dict[str, "torch.Tensor"]) -> dict[str, float]:
        """Validation metric, reported in three parts (docs/27 §5, v0.3):

        ``delta_error`` — internal-delta prediction accuracy on held-out
        transitions. This is what the veto actually consumes (margins are
        energy + Δenergy), so it is the acceptance quantity.
        ``rank_gap`` — mean gap between the model's top-scored action and the
        action that was actually taken. Recorded alongside, but NOT in the
        acceptance quantity: the buffer's actions were chosen by the *old*
        model, so a better-fitting model drifts away from recorded behavior
        and this term punishes exactly the improvement the immune system
        exists to admit (v0.2 measured candidates improving fit yet failing
        acceptance purely through this term).
        ``total`` — the v0.1/v0.2 combined value, kept for continuity.
        """
        n = len(self.actions)
        with torch.no_grad():
            taken_predictions = self.model(batch["obs"], batch["action"], batch.get("hidden"))
            delta_error = (
                (taken_predictions["d_energy"] - batch["d_energy"]).abs().mean()
                + (taken_predictions["d_integrity"] - batch["d_integrity"]).abs().mean()
            ).item()
            hazard_brier = torch.nn.functional.binary_cross_entropy_with_logits(
                taken_predictions["hazard_logit"], batch["hazard"]
            ).item()
            size = batch["obs"].size(0)
            expanded_obs = batch["obs"].unsqueeze(1).expand(-1, n, -1).reshape(size * n, -1)
            expanded_actions = self.action_matrix.unsqueeze(0).expand(size, -1, -1).reshape(size * n, -1)
            hidden = batch.get("hidden")
            expanded_hidden = (
                hidden.unsqueeze(1).expand(-1, n, -1).reshape(size * n, -1) if hidden is not None else None
            )
            all_predictions = self.model(expanded_obs, expanded_actions, expanded_hidden)
            per_state = {
                "d_energy": all_predictions["d_energy"].view(size, n),
                "d_integrity": all_predictions["d_integrity"].view(size, n),
                "hazard_logit": all_predictions["hazard_logit"].view(size, n),
            }
            scores = self.scorer.rank(per_state, batch["obs"][:, 2], batch["obs"][:, 3])
            taken = scores.gather(1, batch["action_index"].unsqueeze(1)).squeeze(1)
            rank_gap = (scores.max(dim=1).values - taken).mean().item()
            return {
                "delta_error": delta_error,
                "hazard_brier": hazard_brier,
                "rank_gap": rank_gap,
                "total": delta_error + 0.5 * rank_gap,
            }

    def accept_decision(self, before: dict[str, float], after: dict[str, float]) -> bool:
        """v0.4 rule (registered before any v0.4 data was seen, docs/27 §5).

        Accept iff OUTCOME ACCURACY improves: the internal-delta error plus
        the hazard calibration — exactly the two quantities the viability
        veto consumes. The rank-gap against recorded behavior is telemetry,
        not a verdict: it measures how much the model would *change* the
        policy, and v0.3 measured it exploding (0.006→0.036) precisely when
        margin accuracy improved 5× (0.082→0.015). Whether the changed
        behavior is BETTER is the external probe's question, not the
        validator's (docs/24: the tabular validator failed by being
        insensitive, not by lacking a behavioral term)."""
        after_accuracy = after["delta_error"] + after["hazard_brier"]
        before_accuracy = before["delta_error"] + before["hazard_brier"]
        return after_accuracy < before_accuracy

    def propose_update(
        self,
        train_batch: dict[str, "torch.Tensor"],
        steps: int = 1000,
        batch_size: int = 1024,
        lr: float = 1e-4,
    ) -> dict:
        """Candidate fine-tuning on a throwaway copy; caller validates.

        v0.1 used 200 full-batch AdamW steps at lr 3e-4: from a converged
        incumbent that overshoots the minimum, so nearly every candidate came
        back *worse* and the immune system (correctly) rejected it — 99/100
        rejections, plasticity collapsed to zero (docs/27 §2). v0.2 does
        ordinary mini-batch fine-tuning: the candidate must actually converge
        on the new experience before it deserves a validation vote.
        """
        candidate = make_world_model(core=self.core, latent=self.model.hidden_size, mode=self.liquid_mode).to(self.device)
        candidate.load_state_dict(self.model.state_dict())
        optim = torch.optim.AdamW(candidate.parameters(), lr=lr)
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optim, T_max=steps)
        size = train_batch["obs"].size(0)
        generator = torch.Generator().manual_seed(int(self._steps))
        losses = []
        for _ in range(steps):
            indices = torch.randint(0, size, (min(batch_size, size),), generator=generator)
            indices = indices.to(train_batch["obs"].device)
            batch = {key: value[indices] for key, value in train_batch.items() if value is not None}
            predictions = candidate(batch["obs"], batch["action"], batch.get("hidden"))
            loss = (
                (predictions["d_energy"] - batch["d_energy"]).pow(2).mean()
                + (predictions["d_integrity"] - batch["d_integrity"]).pow(2).mean()
                + 0.25 * (predictions["next_obs"] - batch["next_obs"]).pow(2).mean()
                + 0.25 * torch.nn.functional.binary_cross_entropy_with_logits(
                    predictions["hazard_logit"], batch["hazard"]
                )
            )
            optim.zero_grad(set_to_none=True)
            loss.backward()
            optim.step()
            scheduler.step()
            losses.append(loss.item())
        return {"candidate": candidate, "train_loss_tail": losses[-1]}

    def adopt_or_rollback(self, proposal: dict, validation_before: dict, validation_after: dict) -> str:
        if self.accept_decision(validation_before, validation_after):
            self.model.load_state_dict(proposal["candidate"].state_dict())
            self._update_version += 1
            self.accepted += 1
            decision = "accepted"
        else:
            self.rolled_back += 1
            decision = "rolled_back"
        if self.update_log is not None:
            self.update_log.append(
                "model_update",
                self._steps,
                {
                    "decision": decision,
                    "signature_changed": True,  # gradient steps move every weight
                    "error_before": validation_before,
                    "error_after": validation_after,
                    "model_version": self.version,
                    "model_signature": self.model.signature(),
                    "train_loss_tail": proposal["train_loss_tail"],
                },
            )
        return decision

    # -- checkpoints (docs/17 §13 discipline, neural edition) --------------
    def save_checkpoint(self, path, *, training: dict | None = None, life_id: str = "", arm_id: str = "") -> dict:
        import tempfile

        target = pathlib.Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        torch.save(self.model.state_dict(), target)
        config = {
            "max_move": self.max_move,
            "latent": self.model.hidden_size,
            "plan_depth": self.plan_depth,
            "damage_threshold": self.scorer.damage_threshold,
            "core": self.core,
            "liquid_mode": self.liquid_mode,
            "act_mode": self.act_mode,
        }
        payload = {
            "checkpoint_version": 1,
            "kind": "neural-individual",
            "config": config,
            "model_signature": self.model.signature(),
            "version": self._update_version,
            "accepted": self.accepted,
            "rolled_back": self.rolled_back,
            "steps": self._steps,
            "exploration": self.exploration,
            "lineage": {"life_id": life_id, "arm_id": arm_id},
            "hidden_state": None if self._hidden is None else self._hidden.detach().cpu().tolist()[0],
            "training": training or {},
        }
        protected = {k: v for k, v in payload.items() if k != "integrity"}
        digest = hashlib.sha256(
            json.dumps(protected, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        payload["integrity"] = {"protected_digest": digest}
        sidecar = target.with_name(target.name + ".manifest.json")
        manifest = {
            "checkpoint": target.name,
            "checkpoint_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
            "protected_digest": digest,
            "model_signature": payload["model_signature"],
            "model_version": self.version,
        }
        sidecar.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
        target.with_name(target.name + ".meta.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8"
        )
        return payload

    @classmethod
    def load_checkpoint(
        cls,
        path,
        device: str = "cpu",
        memory_tau: float = DECAY_TAU,
        trip_gate: float = TRIP_GATE,
        trip_margin: float = TRIP_MARGIN,
        trip_confidence: float = TRIP_CONFIDENCE,
        walk_cost_per_unit: float = WALK_COST_PER_UNIT,
    ) -> "NeuralIndividual":
        target = pathlib.Path(path)
        meta = json.loads(target.with_name(target.name + ".meta.json").read_text(encoding="utf-8"))
        manifest_path = target.with_name(target.name + ".manifest.json")
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            actual = hashlib.sha256(target.read_bytes()).hexdigest()
            if manifest.get("checkpoint_sha256") != actual:
                raise ValueError("checkpoint no longer matches its registered manifest")
        protected = {k: v for k, v in meta.items() if k != "integrity"}
        digest = hashlib.sha256(
            json.dumps(protected, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        if meta["integrity"]["protected_digest"] != digest:
            raise ValueError("checkpoint metadata edited after it was saved")
        config = meta["config"]
        # Memory parameters arrive as call-site arguments, never from the
        # checkpoint: they are behavior (docs/32 §4), not weights.
        agent = cls(
            max_move=config["max_move"],
            device=device,
            plan_depth=config["plan_depth"],
            damage_threshold=config["damage_threshold"],
            latent=config["latent"],
            core=config.get("core", "mlp"),
            liquid_mode=config.get("liquid_mode", "default"),
            memory_tau=memory_tau,
            trip_gate=trip_gate,
            trip_margin=trip_margin,
            trip_confidence=trip_confidence,
            walk_cost_per_unit=walk_cost_per_unit,
        )
        agent.act_mode = config.get("act_mode", "constraint")
        agent.model.load_state_dict(torch.load(target, map_location=agent.device))
        agent._update_version = meta["version"]
        agent.accepted = meta["accepted"]
        agent.rolled_back = meta["rolled_back"]
        agent._steps = meta["steps"]
        saved_hidden = meta.get("hidden_state")
        if saved_hidden is not None:
            agent._hidden = torch.tensor(saved_hidden, dtype=torch.float32, device=agent.device).unsqueeze(0)
        return agent
