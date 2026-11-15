"""docs/101 exploration: a within-lifetime curiosity agent.

Every learner so far in this repo learned ACROSS lives (bandit value tables,
docs/93-97); within a single life nothing was ever learned. This agent is the
first within-lifetime online learner — it builds a world model while living:

* entity tracker   — per-entity EWMA position (lambda 0.3) + trust decay on
                     misses (suspect after 1, dropped after 3);
* sensor model     — sigma_hat, an online EWMA of position residuals (the
                     agent measures its OWN sensor noise, never told);
* density model    — rho_hat = discoveries / newly-observed cells: the agent
                     estimates how food-rich the world is, and its exploration
                     drive scales with it (rich world -> explore eagerly,
                     empty world -> rest and stop burning energy);
* frontier map     — observed-cell set + frontier (unobserved neighbors);
                     frontier value = new_cells_reachable x rho_hat x meal,
                     so coverage-like sweeping EMERGES from uncertainty value
                     instead of being hand-coded (docs/92's grid is gone).

Decision = argmax expected net gain over {known entities, nearest frontier
cells}, all in the same currency: meals minus travel cost. Innate parts are
minimal survival reflexes only (flee-when-critical, forage-on-contact,
hazard detour, energy ledger) — the SEARCH and TARGETING are learned.

Eval-only internals: map accuracy and density error are computed against the
environment config AFTER the episode; the agent never reads them.

Zero per-condition tuning: one agent, all seven registered worlds.

Run:
  python scripts/curiosity_exploration.py --mode smoke            # quick sanity
  python scripts/curiosity_exploration.py --mode full             # 7x80x4
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.floor_feasibility import oracle_episode  # noqa: E402
from scripts.pvision_structure import StructuralAgent  # noqa: E402
from viability_agi.agents import ReflexController  # noqa: E402
from viability_agi.environment import Action, Observation, ViabilityEnv  # noqa: E402
from viability_agi.perturbations import SEED_BANDS, perturbed_world  # noqa: E402

HORIZON = 300
N_CELLS = 400  # 20x20 world, cell size 1.0

# -- innate constants (survival reflexes only, same across all worlds) ------
CELL = 1.0
GRID_N = 20
EWMA_LAMBDA = 0.3      # entity position memory decay
FORAGE_EST = 0.6       # "I am on it" distance (interaction 1.0 minus noise)
HAZ_CLEAR = 1.5        # landing clearance around hazards
FLEE_INTEGRITY = 24.0  # flee only within 2 hits of death (damage is cheap)
MISS_SUSPECT = 1       # close-range miss count -> halve trust
MISS_DROP = 3          # close-range miss count -> treat as gone
MISS_COOLDOWN = 20     # steps before a missed entity may be chased again
TOP_K_FRONTIER = 12    # frontier cells scored per decision (nearest first)
# -- v0.2: spatial density field (cluster worlds broke the scalar rho) -------
KERNEL_SIGMA = 1.5     # evidence kernel scale ~= cluster ring radius 1.2
FIELD_SHRINK = 0.8     # blend: rho = rho_global * ((1-s) + s * E/E_mean)
FIELD_RATIO_CAP = 5.0  # one hot spot cannot dominate everything
# -- v0.7: online calibration of the agent's own optimism -------------------
CAL_PRIOR_W = 30.0     # pseudo-units of promised value at neutral alpha=1
CAL_MIN_SEG_STEPS = 3  # a segment shorter than this teaches nothing


class CuriosityAgent:
    """Within-lifetime online world-model learner (docs/101)."""

    version = "0.11"
    name = "curiosity"

    def __init__(self, config, carry: dict | None = None, plan: bool = True,
                 sweep_cutoff: float = 0.95, room_walk: bool = False,
                 marginal_pricing: bool = False, marginal_frontier: bool = False,
                 rest_floor: bool = False,
                 frontier_value_v2: bool = False,
                 frontier_horizon_mult: float = 1.0,
                 frontier_value_w: tuple | None = None,
                 commit_steps: int = 0,
                 tie_mode: str = "off",
                 meal_prior: float | None = None,
                 cost_prior: tuple | None = None,
                 rho_prior_counts: float | None = None,
                 rho_bonus: float = 0.0,
                 frontier_gate: str = "off",
                 gate_theta: float = 0.0,
                 frontier_pick: str = "value",
                 pick_margin: float = 0.10,
                 price_scale: float = 1.0,
                 self_predict_hook=None, follow_self_pred: bool = False,
                 couple_bonus: float = 0.0,
                 estimate_costs: bool = False, theta: dict | None = None,
                 self_calibrate: bool = False, probe_deplete: bool = False,
                 reach_mode: str = "lo", probe_step: float = 0.35,
                 probe_all: bool = False,
                 cal_stride: bool = False, stride_prior: float | None = None,
                 sense_prior: float | None = None, cal_sense: bool = False,
                 sense_mode: str = "bounds", sense_freeze: int = 0,
                 body_sensor: float | None = None,
                 mark_mode: str = "belief", mark_floor: float = 1.5,
                 plan_min_lo: bool = False, plan_gate: float = 0.0,
                 mark_cap_prior: bool = False,
                 mark_density_gate: float | None = None,
                 mark_gate_rho: str = "cells",
                 gate_trace: bool = False,
                 mark_gate_min_cells: int = 0,
                 mark_ratio: float = 0.0,
                 mark_ratio_dense: float = 0.0,
                 mark_ratio_sparse: float = 0.0,
                 mark_ratio_split: float = 0.04,
                 gate_after_frac: float = 0.0,
                 life_horizon: int = 0,
                 plan_full_lo: bool = False,
                 mark_extra_near: int = 0,
                 frontier_value_hook=None,
                 plan_hook=None,
                 entity_rem_buckets: int = 0,
                 stride_free_lo: bool = False, reach_free_lo: bool = False,
                 stuck_escape: bool = False, escape_k: int = 3,
                 deep_sweep: bool = False, deep_sweep_mode: str = "priced",
                 deep_sweep_h: int = 12, miss_cooldown: int = 0,
                 oracle_depart: bool = False,
                 explore_reserve: bool = False, reserve_scale: float = 1.0,
                 reserve_requires_chain: bool = False,
                 harvest_first: bool = False, explore_first: bool = False,
                 frontier_rho_field: bool = False,
                 rho_field_fallback: str = "gf",
                 frontier_rho_prior: str = "none"):
        self.cfg = config
        # docs/1016: reserve the harvest tour out of the affordable move budget
        # before paying for exploration. Off -> decision body unchanged.
        # reserve_scale exists only for the C6 mutation check (x10 / x0).
        self.explore_reserve = explore_reserve
        self.reserve_scale = float(reserve_scale)
        # docs/1017: a reservation needs an alternative to ration against. With
        # no affordable harvest option, exploring is the only action that can
        # make the world feasible, so the gate must not veto it (docs/1016 §7.4).
        self.reserve_requires_chain = reserve_requires_chain
        # docs/1018: zero-parameter limit of the reserve gate -- affordable known
        # food always wins over exploring. explore_first is its mirror image and
        # exists only as the C6 discrimination arm.
        self.harvest_first = harvest_first
        self.explore_first = explore_first
        # docs/1021: two isolated channels onto the dead density field. The flag
        # only changes the whether-channel density read; the ranking keys only
        # change the where-channel. Off -> decision body unchanged.
        self.frontier_rho_field = frontier_rho_field
        self.rho_field_fallback = str(rho_field_fallback)
        # docs/1024: "pos" gives cells WITHOUT a field entry a position-dependent
        # prior (the _deposit kernel evaluated at the candidate centre, max over
        # discoveries, blended by the same s_eff discriminator _rho_field uses),
        # so the field_cells ranking key no longer degenerates to `cells` when
        # every candidate lacks evidence. It only takes effect THROUGH the
        # field_cells / field_cells_mirror ranking keys (the where channel);
        # with frontier_pick="cells" it is inert by construction. Default
        # "none" -> the fallback lambda below is byte-identical to docs/1021.
        self.frontier_rho_prior = str(frontier_rho_prior)
        # docs/391: the switch is stored once on self; reset() only clears the
        # per-life escape state, so a restarted life keeps the arm it was built in.
        self.stuck_escape = stuck_escape
        self.escape_k = int(escape_k)
        # docs/394: value a sweep at the AFFORDABLE HORIZON instead of at the
        # first frontier cell. Off -> the decision body is unchanged.
        self.deep_sweep = deep_sweep
        # docs/396: "priced" = aim at the best affordable heading; "random" =
        # the placebo, same trigger and same one-step move with an arbitrary
        # (deterministic) heading.
        self.deep_sweep_mode = deep_sweep_mode
        # docs/415: the horizon used to price a sweep. Default 12 reproduces the
        # behaviour of docs/394-414 exactly; the grid varies it.
        self.deep_sweep_h = int(deep_sweep_h)
        # docs/452: a failed forage currently blacklists the resource for good
        # (docs/451 measured 566 entity-steps where that hid real charge, once a
        # full 100). With miss_cooldown > 0 the same event becomes a timed
        # cooldown instead. Default 0 reproduces the old behaviour exactly.
        self.miss_cooldown = int(miss_cooldown)
        # docs/456: oracle departure. When the tank cannot hold a meal and a KNOWN
        # resource still has charge, walk to it regardless of pricing - the upper
        # bound that docs/452 failed to measure with room_walk. Default off =>
        # behaviour is bit-identical to the current policy.
        self.oracle_depart = oracle_depart
        self.stride = config.max_move_distance
        self.inter = config.interaction_radius
        self.step_cost = config.passive_energy_cost + config.move_energy_cost
        self.meal = config.forage_energy_gain if meal_prior is None else float(meal_prior)
        self.sensor_r = config.sensor_radius
        # docs/136: when set, the radius used to RECORD what has been observed is
        # pinned to this body value (a body channel, not a planning belief).
        # None = legacy behaviour: marking follows self.sensor_r, as in docs/135.
        self.body_sensor_r = None if body_sensor is None else float(body_sensor)
        # docs/138: "belief" = mark with the planning radius (legacy);
        # "lo" = mark only what the body has shown (max visible distance so far).
        self.mark_mode = mark_mode
        self.mark_floor = float(mark_floor)
        self.plan_min_lo = plan_min_lo
        # docs/139: if the free bound is far below the prior (sense_lo < gate *
        # prior), it is too loose to be trusted; keep the prior instead.
        self.plan_gate = float(plan_gate)
        # docs/144: apply the safe direction to the RECORDING channel as well:
        # r_mark = min(prior, max(sense_lo, floor)). Default off -> 138-143 code.
        self.mark_cap_prior = mark_cap_prior
        # docs/146: the dual of the cap - an UPWARD permission. With a gate K,
        # the uncapped bound max(sense_lo, floor) is allowed only when the disc
        # it would record is expected to hold K resources:
        #     rho_hat * pi * r_lo**2 >= K
        # otherwise the recording radius stays capped at the prior (= cap).
        # None = legacy behaviour (138-144 path untouched).
        self.mark_density_gate = None if mark_density_gate is None \
            else float(mark_density_gate)
        # docs/147: WHICH density the gate reads. "cells" = rho_hat() (146);
        # "free" = (discovered+3)/(cells ever inside the r_lo disc + 50), so the
        # gate compares the expected contents of the SAME disc it would record.
        # rho_hat() itself is untouched (it also drives frontier value).
        self.mark_gate_rho = mark_gate_rho
        # docs/148: pure recording. When True, every gate decision appends
        # (t, r_lo, rho_gate, expect, open) to self.gate_trace. It never changes
        # a decision; default False leaves the 138-147 paths untouched.
        self.gate_trace_enabled = bool(gate_trace)
        # docs/149: minimum evidence before the gate may open (cumulative new
        # cells). 0 = 146/147/148 behaviour; the prior alone can no longer open it.
        self.mark_gate_min_cells = int(mark_gate_min_cells)
        # docs/152: geometric-only protection. >0 means: allow an upward mark
        # only when the free lower bound is at least mark_ratio x the prior.
        # 0.0 = legacy (no ratio gate). Density and counts are not consulted.
        self.mark_ratio = float(mark_ratio)
        # docs/154: adaptive geometric band. When mark_ratio_sparse > 0 the ratio
        # is chosen per step from the agent's own density estimate:
        #   rho_hat >= split -> mark_ratio_dense, else mark_ratio_sparse.
        # All defaults are 0 -> legacy behaviour.
        self.mark_ratio_dense = float(mark_ratio_dense)
        self.mark_ratio_sparse = float(mark_ratio_sparse)
        self.mark_ratio_split = float(mark_ratio_split)
        # docs/160: time-scheduled gate. When gate_after_frac > 0 and life_horizon
        # > 0, upward marking is only allowed after t >= frac * life_horizon.
        # Both default to 0 -> legacy behaviour.
        self.gate_after_frac = float(gate_after_frac)
        self.life_horizon = int(life_horizon)
        # docs/161: planning-only uncapping. When True the PLANNING radius may
        # exceed the prior (max(prior, sense_lo)); the recording radius is
        # governed independently (mark_cap_prior / gate). Default False.
        self.plan_full_lo = bool(plan_full_lo)
        # docs/162: change WHICH cells get recorded beyond the prior. When >0,
        # cells farther than the prior from the agent are only recorded if they
        # lie within mark_extra_near (Chebyshev) of a currently-visible resource.
        # 0 = legacy (record the whole disc).
        self.mark_extra_near = int(mark_extra_near)
        # docs/180: optional learnable carrier for the frontier-value term.
        # `hook(new_cells, steps, dist, agent) -> predicted meals in W steps`.
        # None = the hand-written `new_cells * rho_hat` term (legacy behaviour).
        self.frontier_value_hook = frontier_value_hook
        # docs/326: optional learnable PLAN preference. The frontier-value slot could
        # not move the action in sense_long (docs/299: carrier vs off = 0.005), so the
        # carrier is offered the chain-vs-frontier comparison itself. Hook receives
        # (chain_value, front_value, agent) and returns a logit: < 0 prefers chain,
        # >= 0 prefers frontier. None = legacy comparison, byte-identical.
        self.plan_hook = plan_hook
        # docs/375: representation granularity for entity remaining energy.
        # 0 = exact float (legacy, byte-identical); k>0 = k coarse levels in units of
        # one meal. Only DECISIONS read this; the recorded rem stays exact.
        self.entity_rem_buckets = int(entity_rem_buckets)

        # v0.11 sweep cutoff: when discovered >= sweep_cutoff * n_resources,
        # skip frontier sweep — late-life sweep carries near-zero information
        # value but still costs energy (esp. p_body @ 3.5/step vs 2.5/step).
        # World-agnostic, defaults 1.0 = OFF = preserve v0.10 baseline.
        # sweep_cutoff=0.95 gives +0.012 on 7-world total (see docs/103).
        self.sweep_cutoff = sweep_cutoff
        self.n_resources = len(config.resources)
        # v0.12 room_walk: when the tank is too full for the chain to price a
        # meal, v0.8 rests and waits for room. Resting costs 1.5/step for the
        # whole wait while MOVING burns the same room and makes progress: trace
        # p_body seed 906 spends 94 rest_hold steps (34% of its life) waiting
        # and dies at t=274 with a known 25-charge resource 20+ steps away.
        # Default False = exact v0.11 behaviour; the experiment toggles it.
        self.room_walk = room_walk
        # v0.13 experiment flags. BOTH default False = bit-identical v0.11.
        # (a) marginal_pricing: a trip's decision-relevant cost is only the
        #     move surcharge. The passive cost of those steps is paid whether
        #     the agent walks or rests, so charging step_cost (=3.5 on p_body)
        #     double-counts unavoidable time and rejects far food that would
        #     still extend life. Energy ledger (`est`) still uses real cost.
        # (b) rest_floor: add "stand still until death" as a third option in
        #     the remaining-life comparison; act only if it beats the floor.
        self.marginal_pricing = marginal_pricing
        # docs/1011 (REFUTED): extend marginal (move-surcharge) pricing to the
        # frontier sweep VALUE. The harvest chain (:1307) and gamble (:1754)
        # price trips at the move surcharge when marginal_pricing is on; this
        # flag did the same for the frontier branch (:1585). Prediction was
        # "cheaper exploration -> more discovery -> survival"; measured the
        # opposite (registered -.1375 / independent -.2500, p_body 0/80 both):
        # in high-passive worlds extra exploration burns the energy the body
        # cannot spare. Marginal pricing fits CERTAIN-payoff harvest, not
        # UNCERTAIN-payoff exploration; full frontier price is useful
        # conservatism against the optimistic new_cells*rho*meal estimate.
        # Default False keeps v0.11/v0.14 byte-identical; gate stays full cost.
        self.marginal_frontier = marginal_frontier
        # docs/528: calibrated frontier value. docs/527 measured the default formula
        # over-estimating the energy a sweep actually yields by 2.2-3.8x, and the error
        # grows with resource density because eating is cap-limited: a sweep buys about
        # ONE meal cluster whatever the disc contains. v2 replaces
        # `new_cells * rho_hat * meal` by `min(1, expected resources) * measured gain
        # per meal * measured sweep hit rate`. Both measured quantities are the agent's
        # own (no peeking). Default False keeps the old branch byte-identical.
        self.frontier_value_v2 = bool(frontier_value_v2)
        self.frontier_horizon_mult = float(frontier_horizon_mult)
        # docs/535: a value FITTED on the agent's own measurements (docs/534: out-of-block R2
        # 0.02-0.49 versus -0.44..-0.97 for the hand-written formula). The weights are fixed
        # at deployment; None keeps the old branch byte-identical.
        self.frontier_value_w = tuple(frontier_value_w) if frontier_value_w is not None else None
        # docs/549: hold a chosen target for up to commit_steps decisions. 0 = off,
        # which keeps the branch below unreachable and the old behaviour exact.
        self.commit_steps = int(commit_steps)
        self._commit_target = None
        self._commit_left = 0
        # docs/553: tie-break only inside the near-equal band. "off" keeps the old
        # comparison reachable and byte-identical.
        self.tie_mode = str(tie_mode)
        self._meal_gain_ema: float | None = None
        self._sweep_hit_ema = 0.8          # prior; docs/527 measured 0.78-0.84 at r6
        self._sweep_pending = False
        self._sweep_age = 0
        self.rest_floor = rest_floor
        # Diagnostic only: scales the counterfactual price. 1.0 is the value
        # derived from the energy ledger (move surcharge); other values exist
        # solely to test whether the gain is a tuned threshold or a principle.
        self.price_scale = price_scale
        # docs/109 §2.1: the INTERNAL predictor P. The hook is supplied by the
        # experiment script (this file carries no second research mechanism);
        # follow_self_pred is the one-line switch that makes the decision
        # actually READ the prediction (phase B). Both default off, so the
        # default branch must still reproduce v0.11 bit for bit.
        self.self_predict_hook = self_predict_hook
        self.follow_self_pred = follow_self_pred
        # docs/111 §1: candidate-style coupling strength. 0 (default) = the
        # internal prediction has no say, so the default branch is unchanged.
        self.couple_bonus = couple_bonus
        # docs/122 §1: the five decision constants become instance
        # attributes so that theta can override them. Defaults are the
        # original module constants -> bit-identical behaviour.
        self.top_k_frontier = TOP_K_FRONTIER
        self.field_ratio_cap = FIELD_RATIO_CAP
        self.cal_prior_w = CAL_PRIOR_W
        self.forage_est = FORAGE_EST
        if theta:
            self.sweep_cutoff = float(theta.get('sweep_cutoff', self.sweep_cutoff))
            self.top_k_frontier = int(theta.get('top_k_frontier', self.top_k_frontier))
            self.field_ratio_cap = float(theta.get('field_ratio_cap', self.field_ratio_cap))
            self.cal_prior_w = float(theta.get('cal_prior_w', self.cal_prior_w))
            self.forage_est = float(theta.get('forage_est', self.forage_est))
        # docs/126: PROBE-MEASURE-CORRECT for the agent's own reach. The body
        # constant that actually decides whether a forage pays out is the
        # world's interaction_radius, and the agent cannot read it (that is
        # cheating in a world whose body may differ). It can only attempt a
        # forage and observe energy_gained. reach_lo = widest attempt that
        # paid; reach_hi = narrowest attempt that failed. Default off -> the
        # v0.11 branch is untouched.
        self.self_calibrate = self_calibrate
        # docs/128: the estimator. "lo" (default, docs/126/127) uses the widest
        # CONFIRMED success and therefore always sits one notch below the truth;
        # "mid" uses the midpoint of [last success, first failure], which is the
        # bisection estimate of the threshold and is unbiased in the limit.
        self.reach_mode = reach_mode
        self.probe_step = float(probe_step)
        # docs/128: probe ANY distance not yet ruled out (d <= reach_hi) instead
        # of a narrow window above the estimate. Self-limiting: after a failure
        # at d the upper bound becomes d, so far-away waste cannot repeat.
        self.probe_all = probe_all
        # docs/130: SELF-CALIBRATION OF THE STEP LENGTH (second body constant).
        # ``stride`` is what the planner divides distances by; ``max_move_distance``
        # is the truth. With cal_stride on, the agent starts from ``stride_prior``
        # and overwrites it with a measured value. Default off -> unchanged.
        self.cal_stride = cal_stride
        self.stride_measured: float | None = None
        self._stride_lb = 0.0
        self._stride_probe_ok = False
        if stride_prior is not None:
            self.stride = float(stride_prior)
        self._stride_prior = None if stride_prior is None else float(stride_prior)
        # docs/140: free lower bound for the PLANNING stride. The body's clamp
        # reveals the true stride, but movement keeps using self.stride.
        self._stride_prior_v = (float(stride_prior) if stride_prior is not None
                                else float(config.max_move_distance))
        self.stride_free_lo = stride_free_lo
        self.stride_plan = self.stride
        # docs/140: free lower bound for reach from successful forages.
        self.reach_free_lo = reach_free_lo
        self._reach_prior_v = self.forage_est
        self._reach_lb = 0.0
        # docs/135: planning may believe a different sensing radius than the body
        # has. None = read it from the config (default, unchanged).
        if sense_prior is not None:
            self.sensor_r = float(sense_prior)
        self._sense_prior_v = float(sense_prior) if sense_prior is not None \
            else float(config.sensor_radius)
        # docs/135: SELF-CALIBRATION OF THE SENSING RADIUS (third body constant).
        # The body only ever shows what is inside its radius; the agent can read
        # that as a pair of bounds: a resource it SEES is inside (lower bound), a
        # remembered resource it does NOT see is outside (upper bound).
        self.cal_sense = cal_sense
        # docs/136: "bounds" (midpoint of max-seen / min-known-unseen) was biased
        # high in docs/135. "fit" applies the docs/128 step-function estimator to
        # visibility samples, with the tie going to the SMALLER threshold because
        # the losses are inverted (over-estimating the sensor over-values sweeps).
        self.sense_mode = sense_mode
        # docs/136: the body does not change inside a life, so re-estimating the
        # sensing radius every step only injects noise into the sweep valuation.
        # sense_freeze = freeze the estimate once this many samples exist (0 off).
        self.sense_freeze = int(sense_freeze)
        self.sense_samples: list = []
        self.sense_lo = 0.0
        self.sense_hi = float("inf")
        self.sense_vis: list = []
        self.sense_inv: list = []
        self._sense_prev = self.sensor_r
        self._sense_frozen = False
        # decomposition arm: keep the OLD bookkeeping that treats a zero-gain
        # forage as "this patch is empty". Used only to separate the value of
        # measuring the reach from the value of not abandoning a resource on a
        # distance miss.
        self.probe_deplete = probe_deplete
        self.reach_lo = self.forage_est
        self.reach_hi = float("inf")
        self.probes: list[tuple[float, float]] = []
        self.attempts: list[tuple[float, bool]] = []
        self.probe_hits = 0
        self._probe: tuple[float, str] | None = None
        self._last_forage_d: float | None = None
        # docs/117: the agent estimates its OWN body cost from the energy it
        # actually pays, and plans with that estimate instead of the frozen
        # constants in the config (reading those is cheating in a world whose
        # cost can change). Default off -> v0.11 unchanged.
        self.estimate_costs = estimate_costs
        self.passive_est = 1.0
        self.move_est = 1.5
        # docs/563: optional carried cost prior (passive, move). None = defaults,
        # so every existing branch stays byte-identical.
        if cost_prior is not None:
            self.passive_est, self.move_est = float(cost_prior[0]), float(cost_prior[1])
        self.prev_energy: float | None = None
        # docs/119: the density PRIOR is family knowledge (a pseudo-count), and
        # is the only thing about density that may be carried across worlds.
        # The counts of what THIS life has discovered are individual progress:
        # carrying them switches off exploration (sweep_cutoff fires at once)
        # and inflates the denominator of rho_hat. Default 3.0 keeps
        # rho_hat() bit-identical to v0.11.
        self.rho_prior_counts = 3.0 if rho_prior_counts is None else float(rho_prior_counts)
        # docs/567: separate the DENSITY BELIEF from the EXPLORATION BONUS.
        # rho_hat() stays the belief; rho_value() adds the bonus for planning only.
        # Default 0.0 keeps every existing branch byte-identical.
        self.rho_bonus = float(rho_bonus)
        # docs/573: a frozen small rule language for the frontier decision.
        # off = legacy; value/belief/cells compare that quantity to gate_theta and
        # skip the candidate when it falls below.
        self.frontier_gate = str(frontier_gate)
        self.gate_theta = float(gate_theta)
        # docs/575: WHICH frontier candidate to take (not whether). "value" = legacy.
        self.frontier_pick = str(frontier_pick)
        self.pick_margin = float(pick_margin)
        # v0.10 budget-aware planning is the default: it scores every option in
        # STEPS OF REMAINING LIFE (chain travel+forage+rest tail vs sweep
        # travel+promised tail), which took the 7-world total from 2.337 to
        # 3.000 and past both the tuned specialist (2.300) and the cheating
        # oracle (2.375). v0.9's fixed 60-step window is gone; --no-plan
        # reproduces the v0.8 heuristic for ablation.
        self.plan = plan
        self._carry = carry
        self.reset()

    def _rem_of(self, m) -> float:
        """Remaining energy as the planner sees it (docs/375)."""
        rem = float(m["rem"])
        k = self.entity_rem_buckets
        if k <= 0:
            return rem
        meal = max(1e-9, float(self.meal))
        level = min(k - 1, int(rem / meal))
        return (level + 0.5) * meal

    def reset(self) -> None:
        self.ents: dict[str, dict] = {}      # id -> x,y,n,rem,seen,misses
        self.hazs: dict[str, dict] = {}      # id -> x,y,n
        self.obs_cells: dict[tuple[int, int], int] = {}
        self.frontier: set[tuple[int, int]] = set()
        # docs/1014: boustrophedon coverage plan, only read when
        # frontier_pick in ("lanes", "lanes_nearest"). Built lazily per life.
        self._lane_r = None
        self._lane_plan: list = []
        self._lane_i = 0
        # docs/1016: (surplus, steps_needed) per gated step; only written when
        # explore_reserve is on.
        self.reserve_trace: list = []
        self.depleted: set[str] = set()
        self.discovered = 0
        self.new_cells_seen = 0
        self.free_cells: set[tuple[int, int]] = set()   # docs/147, only in "free"
        self.gate_trace = [] if self.gate_trace_enabled else None
        self._vis_res: list[tuple[float, float]] = []
        self.sigma = 0.4                     # self-measured sensor noise
        self.field: dict[tuple[int, int], float] = {}  # discovery evidence
        self.t = 0
        self.heading = (1.0, 0.0)
        self.prev_pos = None
        self.intended = 0.0
        self.blocked = False
        self.census: Counter = Counter()
        # docs/391: per-life state of the stuck-escape switch. While the switch
        # is off none of this is ever read and the decision path is unchanged.
        self._fallback_run = 0        # consecutive "nothing positive" rests
        self._escape_left = 0         # forced steps still owed by an escape
        self._escape_dir = None       # unit vector of the committed jump
        self._escape_cooldown = 0     # no escape within escape_k steps
        self._dir_last = [-1.0] * 8   # last step each sector gained new cells
        self.trace: list[dict] = []          # every 50 steps: model state
        self._last_forage_id: str | None = None
        # docs/126: reach state is re-learned inside each life from the prior.
        self.reach_lo = self.forage_est
        self.reach_hi = float("inf")
        self.probes = []
        self.attempts = []
        self.stride_measured = None
        self._stride_lb = 0.0
        self.stride_plan = self.stride
        self._reach_lb = 0.0
        if self.reach_free_lo:
            self.forage_est = self._reach_prior_v
        self.sense_lo = 0.0
        self.sense_hi = float("inf")
        self.sense_samples = []
        self.sense_vis = []
        self.sense_inv = []
        self._sense_prev = self.sensor_r
        self._sense_frozen = False
        if self.cal_stride and getattr(self, "_stride_prior", None) is not None:
            self.stride = self._stride_prior
        self.probe_hits = 0
        self._probe = None
        self._last_forage_d = None
        # docs/109 §2.1/§2.2: the internal predictor's guess, the event trail
        # it produced, and the focus trail. All None/empty by default.
        self.self_pred: dict | None = None
        self.self_pred_events: list[dict] = []
        self.focus_hist: list[dict] = []
        self.last_focus: dict | None = None
        # v0.7 calibration of the agent's own predictions (segment accounting)
        self.cal: dict[str, list] = {"chain": [0.0, 0.0], "frontier": [0.0, 0.0]}
        self.seg_type: str | None = None
        self.seg_start = 0
        self.seg_promised = 0.0
        self.seg_gain = 0.0
        # lifelong carry-over: the WORLD-FAMILY priors survive into the next
        # life; the map (ents/hazs/obs_cells/frontier/field/depleted) never does
        if self._carry:
            c = self._carry
            self.discovered = int(c.get("discovered", 0))
            self.new_cells_seen = int(c.get("new_cells_seen", 0))
            self.sigma = float(c.get("sigma", self.sigma))
            self.cal = {k: list(v) for k, v in c.get("cal", self.cal).items()}
            # docs/117: the body-cost estimate is family knowledge too.
            self.passive_est = float(c.get("passive_est", self.passive_est))
            self.move_est = float(c.get("move_est", self.move_est))
            self.rho_prior_counts = float(c.get("rho_prior_counts",
                                                self.rho_prior_counts))

    def export_transfer(self) -> dict:
        """docs/119: FAMILY-level knowledge only — no individual progress.

        `discovered` / `new_cells_seen` are how far THIS life got; carrying
        them disables exploration (the sweep cutoff fires immediately) and
        biases rho_hat. The density prior, the self-measured noise, the
        calibration and the body-cost estimates are family properties.
        """
        return {"rho_prior_counts": self.rho_prior_counts,
                "sigma": self.sigma,
                "cal": {k: list(v) for k, v in self.cal.items()},
                "passive_est": self.passive_est,
                "move_est": self.move_est}

    def export_carry(self) -> dict:
        """What one life teaches about the world FAMILY (not the map)."""
        return {"discovered": self.discovered,
                "new_cells_seen": self.new_cells_seen,
                "sigma": self.sigma,
                "cal": {k: list(v) for k, v in self.cal.items()},
                "passive_est": self.passive_est,
                "move_est": self.move_est}

    # -- perception ------------------------------------------------------
    def _mark_cells(self, pos: tuple[float, float]) -> None:
        _trace_row = None
        if self.mark_mode == "lo":
            # docs/138: record only the disc the body has actually shown. The
            # farthest visible resource is a lower bound on the true radius;
            # marking at that bound never creates phantom coverage. Floor 1.5:
            # 0.5 marks NOTHING (a grid centre is 0.707 from a corner position),
            # which leaves the frontier empty and the agent resting to death.
            r = self.sense_lo if self.sense_lo > self.mark_floor else self.mark_floor
            if self.mark_density_gate is not None:
                # docs/146: keep the safe cap unless this particular disc earns
                # its way: an upward mark is paid for only by expected contents.
                # docs/153: optionally ALSO require the geometric condition
                # (r_lo >= mark_ratio * prior) -- both must hold.
                _rho = self.rho_gate()
                _expect = _rho * math.pi * r * r
                _k = self.mark_ratio
                if self.mark_ratio_sparse > 0.0:
                    _k = (self.mark_ratio_dense if self.rho_hat() >= self.mark_ratio_split
                          else self.mark_ratio_sparse)
                _open = bool(r > self._sense_prior_v and _expect >= self.mark_density_gate
                             and self.new_cells_seen >= self.mark_gate_min_cells
                             and (self.gate_after_frac <= 0.0 or self.life_horizon <= 0
                                  or self.t >= self.gate_after_frac * self.life_horizon)
                             and (_k <= 0.0
                                  or r >= _k * self._sense_prior_v))
                if self.gate_trace is not None:
                    _trace_row = [self.t, r, _rho, _expect, 1 if _open else 0]
                if not _open:
                    r = min(r, self._sense_prior_v)
            elif self.mark_ratio > 0.0:
                # docs/152: purely geometric permission (r_lo >= k * prior).
                _open = bool(r > self._sense_prior_v
                             and r >= self.mark_ratio * self._sense_prior_v)
                if self.gate_trace is not None:
                    _trace_row = [self.t, r, 0.0, 0.0, 1 if _open else 0]
                if not _open:
                    r = min(r, self._sense_prior_v)
            elif self.mark_cap_prior:
                r = min(r, self._sense_prior_v)
        else:
            r = self.sensor_r if self.body_sensor_r is None else self.body_sensor_r
        if self.mark_gate_rho == "free" and self.mark_mode == "lo":
            # docs/147: count the disc the FREE LOWER BOUND covers, never the
            # capped recording disc -- numerator and denominator must share a
            # disc, otherwise the (6/4)^2 inflation opens the gate late.
            rf = self.sense_lo if self.sense_lo > self.mark_floor else self.mark_floor
            for i in range(max(0, int(pos[0] - rf)), min(GRID_N - 1, int(pos[0] + rf)) + 1):
                for j in range(max(0, int(pos[1] - rf)), min(GRID_N - 1, int(pos[1] + rf)) + 1):
                    if math.hypot(i + 0.5 - pos[0], j + 0.5 - pos[1]) <= rf:
                        self.free_cells.add((i, j))
        _added = 0
        _add_sx = 0.0                 # docs/391: where the NEW cells came from
        _add_sy = 0.0
        _restrict_extra = self.mark_extra_near > 0 and r > self._sense_prior_v
        for i in range(max(0, int(pos[0] - r)), min(GRID_N - 1, int(pos[0] + r)) + 1):
            for j in range(max(0, int(pos[1] - r)), min(GRID_N - 1, int(pos[1] + r)) + 1):
                key = (i, j)
                cx, cy = i + 0.5, j + 0.5
                if math.hypot(cx - pos[0], cy - pos[1]) > r:
                    continue
                if _restrict_extra and math.hypot(cx - pos[0], cy - pos[1]) > self._sense_prior_v:
                    if not any(max(abs(cx - vx), abs(cy - vy)) <= self.mark_extra_near
                               for vx, vy in self._vis_res):
                        continue
                if key not in self.obs_cells:
                    self.obs_cells[key] = 1
                    self.new_cells_seen += 1
                    _added += 1
                    _add_sx += cx - pos[0]
                    _add_sy += cy - pos[1]
                    self.frontier.discard(key)
                    for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nb = (i + di, j + dj)
                        if 0 <= nb[0] < GRID_N and 0 <= nb[1] < GRID_N \
                                and nb not in self.obs_cells:
                            self.frontier.add(nb)
                else:
                    self.obs_cells[key] += 1
        if self.stuck_escape and _added > 0 and (_add_sx or _add_sy):
            self._dir_last[self._sector_of(_add_sx, _add_sy)] = float(self.t)
        if _trace_row is not None:
            _trace_row.append(_added)
            self.gate_trace.append(tuple(_trace_row))

    def _build_lanes(self, r: float) -> None:
        """docs/1014: standard boustrophedon coverage plan (Choset & Pignon 1997;
        Galceran & Carreras, RAS 2013). Lane spacing 2r-1 is the conservative
        form of the disk-sampling bound sqrt(4r^2-1); zero fitted parameters."""
        spacing = max(1.0, 2.0 * r - 1.0)
        lanes: list[float] = []
        y = max(0.5, r - 2.0)
        while True:
            lanes.append(min(y, GRID_N - 0.5))
            if y + r >= GRID_N - 0.5:
                break
            y += spacing
        plan = []
        for k, ly in enumerate(lanes):
            xs = [0.5 + i for i in range(GRID_N)]
            if k % 2:
                xs.reverse()
            for cx in xs:
                disk = frozenset(
                    (i, j)
                    for i in range(max(0, int(cx - r)), min(GRID_N - 1, int(cx + r)) + 1)
                    for j in range(max(0, int(ly - r)), min(GRID_N - 1, int(ly + r)) + 1)
                    if math.hypot(i + 0.5 - cx, j + 0.5 - ly) <= r
                )
                plan.append((cx, ly, disk))
        self._lane_r = r
        self._lane_plan = plan
        self._lane_i = 0

    def _lane_points(self, pos, nearest: bool) -> list:
        """Next unfinished waypoint(s) of the coverage plan. obs_cells only
        grows, so a waypoint whose disk is fully observed is skipped forever."""
        if self._lane_r != self.sensor_r:
            self._build_lanes(self.sensor_r)
        plan = self._lane_plan
        i = self._lane_i
        while i < len(plan) and plan[i][2].issubset(self.obs_cells):
            i += 1
        self._lane_i = i
        if i >= len(plan):
            return []
        if nearest:
            rest = [p for p in plan[i:] if not p[2].issubset(self.obs_cells)]
            rest.sort(key=lambda p: math.hypot(p[0] - pos[0], p[1] - pos[1]))
            return [(p[0], p[1]) for p in rest[:self.top_k_frontier]]
        return [(plan[i][0], plan[i][1])]

    def _perceive(self, obs: Observation) -> None:
        self.t = obs.step
        pos = obs.position
        for e in obs.visible_resources:
            m = self.ents.get(e.entity_id)
            if m is None:
                self.ents[e.entity_id] = {
                    "x": e.x, "y": e.y, "n": 1,
                    "rem": float(e.remaining_energy), "seen": obs.step,
                    "misses": 0,
                }
                self.discovered += 1
                self._deposit(e.x, e.y)
            else:
                residual = math.hypot(e.x - m["x"], e.y - m["y"])
                # self-measure sensor noise from established entities only
                if m["n"] >= 2:
                    self.sigma += 0.1 * (min(residual, 2.0) - self.sigma)
                    self.sigma = min(1.5, max(0.05, self.sigma))
                m["x"] += EWMA_LAMBDA * (e.x - m["x"])
                m["y"] += EWMA_LAMBDA * (e.y - m["y"])
                m["n"] += 1
                m["rem"] = float(e.remaining_energy)
                m["seen"] = obs.step
                m["misses"] = 0
            self.depleted.discard(e.entity_id)
        for h in obs.visible_hazards:
            m = self.hazs.get(h.entity_id)
            if m is None:
                self.hazs[h.entity_id] = {"x": h.x, "y": h.y, "n": 1}
            else:
                m["x"] += EWMA_LAMBDA * (h.x - m["x"])
                m["y"] += EWMA_LAMBDA * (h.y - m["y"])
                m["n"] += 1
        if self.mark_mode == "lo":
            for e in obs.visible_resources:
                d = math.hypot(pos[0] - e.x, pos[1] - e.y)
                if d > self.sense_lo:
                    self.sense_lo = d
            if self.mark_extra_near > 0:
                self._vis_res = [(e.x, e.y) for e in obs.visible_resources]
            if self.plan_full_lo and self.sense_lo > 0:
                # docs/161: planning uses the free lower bound even above prior.
                self.sensor_r = max(self._sense_prior_v, self.sense_lo)
            elif self.plan_min_lo and self.sense_lo > 0:
                # docs/138: the body's free lower bound. Never plan with a radius
                # larger than the farthest thing actually seen (and never above
                # the prior). Over-estimating the radius is the costly direction.
                if self.plan_gate <= 0 or \
                        self.sense_lo >= self.plan_gate * self._sense_prior_v:
                    self.sensor_r = min(self._sense_prior_v, self.sense_lo)
                else:
                    self.sensor_r = self._sense_prior_v
        self._mark_cells(pos)
        if obs.step % 50 == 0:
            self.trace.append({
                "step": obs.step, "energy": obs.energy,
                "discovered": self.discovered,
                "rho_hat": self.rho_hat(), "sigma_hat": round(self.sigma, 3),
                "cells_observed": len(self.obs_cells),
                "frontier": len(self.frontier),
            })

    def rho_hat(self) -> float:
        """Learned global food density with a Bayesian prior.

        Point estimates deadlock at zero when nothing is visible yet (the
        smoke test's 50-step starvation): rho=0 -> frontier worthless -> never
        move -> never discover -> rho stays 0. The prior (pseudo-counts: 3
        discoveries in 50 cells ~= the clean world's true density) seeds
        exploration; evidence then drives it to the true rate — prior-driven
        exploration, data-driven convergence.
        """
        return (self.discovered + self.rho_prior_counts) / (self.new_cells_seen + 50.0)

    def rho_value(self) -> float:
        """docs/567: the density used in PLANNING = belief + explicit bonus.

        Keeping the two terms apart lets an experiment carry a truthful belief
        (rho_prior_counts) while holding the exploration optimism (rho_bonus)
        constant. Default rho_bonus=0.0 makes this identical to rho_hat().
        """
        return (self.discovered + self.rho_prior_counts + self.rho_bonus) / (
            self.new_cells_seen + 50.0)

    def rho_gate(self) -> float:
        """docs/147: the density the GATE reads; identical to rho_hat by default."""
        if self.mark_gate_rho == "free":
            return (self.discovered + self.rho_prior_counts) / (len(self.free_cells) + 50.0)
        return self.rho_hat()

    def _deposit(self, x: float, y: float) -> None:
        """v0.2: a discovery raises expected density AROUND the find.

        Scalar rho models 'how rich is the world'; cluster worlds need 'where
        is it rich'. Evidence is a Gaussian kernel around the discovery; the
        frontier value then reads this field instead of a flat average.
        """
        sig = KERNEL_SIGMA
        for i in range(max(0, int(x - 3 * sig)), min(GRID_N - 1, int(x + 3 * sig)) + 1):
            for j in range(max(0, int(y - 3 * sig)), min(GRID_N - 1, int(y + 3 * sig)) + 1):
                d2 = (i + 0.5 - x) ** 2 + (j + 0.5 - y) ** 2
                if d2 <= (3 * sig) ** 2:
                    self.field[(i, j)] = self.field.get((i, j), 0.0) \
                        + math.exp(-d2 / (2 * sig * sig))

    def _rho_field(self) -> dict[tuple[int, int], float]:
        """Per-cell density = global rho scaled by relative evidence.

        v0.4: the field's influence adapts to the DISCOVERIES' spatial
        dispersion. Uniform worlds (p_vision) must sweep evenly — a field
        pulled toward past finds is a wrong prior there (v0.2 regressed
        p_vision 0.613 -> 0.300). Clustered worlds (layout) need the field.
        Discriminator: mean nearest-neighbour distance D_nn of discovered
        entities vs the uniform expectation D_exp = 0.5*sqrt(A/n).
        D_nn ~= D_exp -> uniform -> field off; D_nn << D_exp -> field on.
        """
        rho_g = self.rho_hat()
        if not self.field:
            return {}
        e_mean = statistics.fmean(self.field.values())
        if e_mean <= 1e-9:
            return {}
        n = self.discovered
        s_eff = 0.0
        if n >= 2:
            pts = [(m["x"], m["y"]) for m in self.ents.values()]
            d_nn = statistics.fmean(min(
                math.hypot(p[0] - b[0], p[1] - b[1])
                for b in pts if b is not p) for p in pts)
            d_exp = 0.5 * math.sqrt(400.0 / n)
            s_eff = FIELD_SHRINK * min(1.0, max(0.0, d_exp / max(d_nn, 1e-9) - 1.0))
        s_eff *= min(1.0, n / 6.0)  # too few discoveries: don't trust the shape
        out = {}
        for cell, e in self.field.items():
            ratio = min(self.field_ratio_cap, e / e_mean)
            out[cell] = rho_g * ((1 - s_eff) + s_eff * ratio)
        return out

    def _s_eff(self) -> float:
        """docs/1024: the dispersion discriminator of _rho_field, verbatim.

        Extracted verbatim (same statements, same order) so the position prior
        can reuse it without touching the dead reader above. When n < 2 the
        field itself trusts no shape (min(1, n/6) = 0), and so does this.
        """
        n = self.discovered
        s_eff = 0.0
        if n >= 2:
            pts = [(m["x"], m["y"]) for m in self.ents.values()]
            d_nn = statistics.fmean(min(
                math.hypot(p[0] - b[0], p[1] - b[1])
                for b in pts if b is not p) for p in pts)
            d_exp = 0.5 * math.sqrt(400.0 / n)
            s_eff = FIELD_SHRINK * min(1.0, max(0.0, d_exp / max(d_nn, 1e-9) - 1.0))
        s_eff *= min(1.0, n / 6.0)
        return s_eff

    def _fit_sense(self, samples: list) -> float | None:
        """docs/136: least-misclassification step fit, tie to the SMALLER t.

        docs/128 taught that an extreme statistic ("widest success") is a biased
        estimator when the observed distance is noisy; a step fit fixed it. The
        same applies to visibility. The tie-break is inverted here because the
        losses are inverted: over-estimating the sensing radius over-values every
        sweep, while over-estimating the reach costs one 0.4 step.
        """
        if len(samples) < 6:
            return None
        best, best_err = None, None
        for t in sorted({d for d, _ in samples}):
            err = sum(1 for d, vis in samples
                      if (vis and d > t) or ((not vis) and d <= t))
            if best_err is None or err < best_err:
                best, best_err = t, err
        return best

    @staticmethod
    def _quantile(values: list, p: float) -> float:
        s = sorted(values)
        k = (len(s) - 1) * p
        f = int(k)
        c = min(f + 1, len(s) - 1)
        return s[f] + (s[c] - s[f]) * (k - f)

    def _interval_est(self) -> float | None:
        """docs/138: censored interval estimate of the sensing radius.

        The old fit took the smallest threshold on a zero-loss plateau, which is
        just the largest visible distance in the window; when the far samples
        roll out, the estimate collapses to the current food cluster. Here the
        lower bound is a high quantile of visible distances and the upper bound
        is a low quantile of FRESH invisible distances. With only one side the
        estimate is not updated at all (the radius is not identified).
        """
        if len(self.sense_vis) < 6 or len(self.sense_inv) < 6:
            return None
        lo = self._quantile(self.sense_vis, 0.90)
        hi = self._quantile(self.sense_inv, 0.10)
        return 0.5 * (lo + hi)

    def _measure_sense(self, obs: Observation) -> None:
        """docs/135/136: read the sensing radius from what the body shows."""
        if self._sense_frozen:
            return
        visible = {e.entity_id for e in obs.visible_resources}
        pos = obs.position
        for eid, m in self.ents.items():
            if m["rem"] < 0.1 or eid in self.depleted:
                continue
            d = math.hypot(pos[0] - m["x"], pos[1] - m["y"])
            vis = eid in visible
            fresh_inv = ((not vis) and d < 40.0 and d > 1.0
                         and (obs.step - m["seen"]) <= 20)
            if vis:
                if d > self.sense_lo:
                    self.sense_lo = d
                if self.sense_mode == "interval" and 0.5 < d < 25.0:
                    self.sense_vis.append(d)
            elif fresh_inv:
                # docs/135 fix: the observation lists only resources that still
                # hold energy, so a STALE memory entry looks "invisible" even
                # though it is close and empty. Only a fresh sighting whose
                # resource is no longer shown is evidence of an upper bound.
                if d < self.sense_hi:
                    self.sense_hi = d
                if self.sense_mode == "interval" and 0.5 < d < 25.0:
                    self.sense_inv.append(d)
            if 0.5 < d < 25.0 and self.sense_mode != "interval":
                self.sense_samples.append((d, vis))
        if len(self.sense_samples) > 240:
            del self.sense_samples[:-240]
        if len(self.sense_vis) > 80:
            del self.sense_vis[:-80]
        if len(self.sense_inv) > 80:
            del self.sense_inv[:-80]
        if self.sense_mode == "interval":
            est = self._interval_est()
            if est is None:
                return
            self.sensor_r = min(12.0, max(0.5, est))
            self._sense_prev = self.sensor_r
            return
        est = None
        if self.sense_mode == "fit":
            est = self._fit_sense(self.sense_samples)
        if est is None:
            if self.sense_lo > 0 and self.sense_hi != float("inf"):
                est = 0.5 * (self.sense_lo + self.sense_hi)
            elif self.sense_lo > 0:
                est = self.sense_lo
            else:
                return
        self.sensor_r = min(12.0, max(0.5, est))
        if self.sense_freeze and len(self.sense_samples) >= self.sense_freeze:
            # docs/136 step 2: take the K-th estimate, then never move again.
            self._sense_frozen = True

    def reach_value(self) -> float:
        """The distance the agent is willing to forage at, from what it measured.

        off -> the hand-written constant. "lo" -> widest confirmed success
        (never claims more than it has seen work). "mid" -> bisection midpoint
        of [confirmed success, first failure], which converges to the true
        threshold instead of stopping one probe step below it.
        """
        if not self.self_calibrate:
            return self.forage_est
        if self.reach_mode == "mid" and self.reach_hi != float("inf"):
            return 0.5 * (self.reach_lo + self.reach_hi)
        if self.reach_mode == "fit":
            # docs/128: fit the body's step function to the recorded attempts.
            # The observed distance is noisy (+-0.2), so "widest success" is a
            # biased estimator; the threshold that misclassifies the fewest
            # (distance, paid?) pairs is the right one. Ties go to the LARGER
            # threshold because over-reach costs one 0.4 step while under-reach
            # costs a whole life.
            pts = self.attempts
            if len(pts) >= 3:
                best, best_err = self.reach_lo, None
                for t in sorted({d for d, _ in pts}):
                    err = sum(1 for d, h in pts
                              if (h and d > t) or ((not h) and d <= t))
                    if best_err is None or err <= best_err:
                        best, best_err = t, err
                return float(best)
            return self.reach_lo
        return self.reach_lo

    def _trust(self, eid: str) -> float:
        return 0.5 ** self.ents[eid]["misses"]

    # -- self-calibration (v0.7) ------------------------------------------
    def _alpha(self, ttype: str) -> float:
        """How much of a promise of this kind actually turned up.

        Only the FRONTIER promise is calibrated: it is a per-trip claim
        ("this sweep will surface ~new_cells x rho meals") and the segment
        settles at the next successful meal, so promised and realized share
        one unit. The chain is not calibrated — its promise is a multi-hop
        net and the segment keeps harvesting across many decisions, so a
        ratio there mixes scales (v0.7 first cut measured alpha_chain=5.09:
        promised 49 at segment start, realized 372 over dozens of meals —
        meaningless, hence dropped).

        A sweep promising 112 energy but paying out one 25-energy meal is
        exactly the optimism this removes: the agent discounts itself.
        """
        if ttype != "frontier":
            return 1.0
        promised, realized = self.cal["frontier"]
        return (realized + self.cal_prior_w) / (promised + self.cal_prior_w)

    def _close_segment(self) -> None:
        if self.seg_type is None:
            return
        steps = self.t - self.seg_start
        # A frontier segment settles only when a meal lands (uncalibrated
        # segments that end in a switch teach nothing about the promise).
        if (self.seg_type == "frontier" and self.seg_gain > 0
                and steps >= CAL_MIN_SEG_STEPS and self.seg_promised > 0):
            self.cal["frontier"][0] += self.seg_promised
            self.cal["frontier"][1] += self.seg_gain
        self.seg_type = None
        self.seg_promised = 0.0
        self.seg_gain = 0.0

    def _open_segment(self, ttype: str, promised: float) -> None:
        self._close_segment()
        self.seg_type = ttype
        self.seg_start = self.t
        self.seg_promised = promised
        self.seg_gain = 0.0

    # -- movement --------------------------------------------------------
    def _inside_hazard(self, x: float, y: float) -> bool:
        return any(math.hypot(x - m["x"], y - m["y"]) <= HAZ_CLEAR
                   for m in self.hazs.values())

    def _move_toward(self, pos, tx, ty) -> Action:
        dx, dy = tx - pos[0], ty - pos[1]
        d = math.hypot(dx, dy)
        if d < 1e-9:
            return Action.rest()
        ux, uy = dx / d, dy / d
        step = min(self.stride, d)
        if self.cal_stride and self.stride_measured is None and self._stride_probe_ok:
            # docs/130: ask for a step LONGER than the belief. The body clamps
            # the request to its true stride, so the distance actually travelled
            # IS the stride (exact, no noise: positions are exact, unlike the
            # resource coordinates used for the reach estimate). If nothing
            # clamps, the measurement is a lower bound instead.
            step = min(d, self.stride + 0.5)
        nx, ny = pos[0] + ux * step, pos[1] + uy * step
        if self._inside_hazard(nx, ny):
            for sgn in (1.0, -1.0):
                rx, ry = -uy * sgn, ux * sgn
                bx, by = pos[0] + rx * step, pos[1] + ry * step
                if not self._inside_hazard(bx, by):
                    ux, uy, nx, ny = rx, ry, bx, by
                    break
        self.heading = (ux, uy)
        self.intended = step
        return Action.move(nx - pos[0], ny - pos[1])

    def _flee(self, pos, threat) -> Action:
        dx, dy = pos[0] - threat[0], pos[1] - threat[1]
        d = math.hypot(dx, dy) or 1.0
        ux, uy = dx / d, dy / d
        step = self.stride
        nx, ny = pos[0] + ux * step, pos[1] + uy * step
        if self._inside_hazard(nx, ny):
            for sgn in (1.0, -1.0):
                rx, ry = -uy * sgn, ux * sgn
                bx, by = pos[0] + rx * step, pos[1] + ry * step
                if not self._inside_hazard(bx, by):
                    ux, uy, nx, ny = rx, ry, bx, by
                    break
        self.heading = (ux, uy)
        self.intended = step
        return Action.move(nx - pos[0], ny - pos[1])

    # -- docs/391 stuck escape -------------------------------------------
    def _sector_of(self, dx: float, dy: float) -> int:
        """Which of the 8 compass sectors a direction falls in (0 = -x)."""
        ang = math.atan2(dy, dx)
        return int((ang + math.pi) / (math.pi / 4.0)) % 8

    def _escape_step(self, pos) -> Action | None:
        """One full stride along the committed escape direction."""
        ux, uy = self._escape_dir
        tx = pos[0] + ux * self.stride
        ty = pos[1] + uy * self.stride
        if not (0.5 <= tx <= float(self.cfg.width) - 0.5
                and 0.5 <= ty <= float(self.cfg.height) - 0.5):
            return None
        return self._move_toward(pos, tx, ty)

    def _try_escape(self, pos, energy) -> Action | None:
        """Start a jump toward the sector that has gone longest without news.

        docs/391 section 3: triggers only after escape_k consecutive fallback
        rests, needs 3 steps of fuel, commits to escape_k full strides, then
        rests on a cooldown. Sectors that would step outside the box are
        skipped in staleness order.
        """
        if self._escape_cooldown > 0 or self._escape_left > 0:
            return None
        if energy < 3.0 * self.step_cost:
            return None
        for s in sorted(range(8), key=lambda k: (self._dir_last[k], k)):
            ang = -math.pi + (s + 0.5) * (math.pi / 4.0)
            ux, uy = math.cos(ang), math.sin(ang)
            tx = pos[0] + ux * self.stride
            ty = pos[1] + uy * self.stride
            if not (0.5 <= tx <= float(self.cfg.width) - 0.5
                    and 0.5 <= ty <= float(self.cfg.height) - 0.5):
                continue
            self._escape_dir = (ux, uy)
            self._escape_left = self.escape_k - 1
            self._escape_cooldown = self.escape_k
            self.census["escape"] += 1
            self._last_forage_id = None
            return self._move_toward(pos, tx, ty)
        return None

    def _deep_sweep(self, pos, energy) -> Action | None:
        """docs/394: price a sweep at the affordable horizon, not at the rim.

        Every frontier cell sits next to observed space, so the disc around it
        is almost fully observed and its value comes out <= 0 (measured: 82.3
        percent of fallback rests, docs/393). The unobserved world lies BEYOND
        that rim, so this compares the 8 headings at the farthest affordable
        distance and walks only when the trip itself pays.
        """
        if not self.frontier:
            return None
        if self.deep_sweep_mode == "random":
            return self._random_step(pos, energy)
        h = int((energy - 0.5) / self.step_cost)
        if h < 2:
            return None
        h = min(h, self.deep_sweep_h)
        r = self.sensor_r
        rho = self.rho_hat()
        w, ht = float(self.cfg.width), float(self.cfg.height)
        best_v, best_t = 0.0, None
        for s in range(8):
            ang = -math.pi + (s + 0.5) * (math.pi / 4.0)
            ux, uy = math.cos(ang), math.sin(ang)
            d = float(h)
            while d >= 2.0:
                tx, ty = pos[0] + ux * d, pos[1] + uy * d
                if 0.5 <= tx <= w - 0.5 and 0.5 <= ty <= ht - 0.5:
                    break
                d -= 1.0
            if d < 2.0:
                continue
            tx, ty = pos[0] + ux * d, pos[1] + uy * d
            new_cells = 0
            for ii in range(max(0, int(tx - r)), min(GRID_N - 1, int(tx + r)) + 1):
                for jj in range(max(0, int(ty - r)), min(GRID_N - 1, int(ty + r)) + 1):
                    if (ii, jj) not in self.obs_cells \
                            and math.hypot(ii + 0.5 - tx, jj + 0.5 - ty) <= r:
                        new_cells += 1
            if new_cells == 0:
                continue
            steps = math.ceil(d / self.stride_plan)
            v = new_cells * rho * self.meal - steps * self.step_cost
            if v > best_v:
                best_v, best_t = v, (tx, ty)
        if best_t is None:
            return None
        if self.deep_sweep_mode == "matched_random":
            # docs/398: fire exactly where the PRICED rule would fire, but walk
            # in a heading that carries no geometry. Same trigger, same dose.
            return self._random_step(pos, energy)
        if self.deep_sweep_mode == "observed":
            # docs/419: same trigger and dose, but walk BACK toward the nearest
            # already-observed cell. If this earns what the random heading earns,
            # the gain is "any move at the branch point"; if it earns nothing,
            # the gain requires moving OUT of known space.
            return self._observed_step(pos, energy)
        return self._move_toward(pos, best_t[0], best_t[1])

    def _random_step(self, pos, energy) -> Action | None:
        """Placebo for docs/396: same one-step move, heading with no geometry.

        Deterministic from (step, position) so a life is reproducible, and
        deliberately unrelated to where the map is unobserved.
        """
        if energy < 3.0 * self.step_cost:
            return None
        h = int((self.t * 2654435761 + int(pos[0] * 100) * 40503
                 + int(pos[1] * 100) * 12289) % 360)
        w, ht = float(self.cfg.width), float(self.cfg.height)
        for k in (0, 180):
            ang = math.radians((h + k) % 360)
            tx = pos[0] + math.cos(ang) * self.stride
            ty = pos[1] + math.sin(ang) * self.stride
            if 0.5 <= tx <= w - 0.5 and 0.5 <= ty <= ht - 0.5:
                return self._move_toward(pos, tx, ty)
        return None

    def _observed_step(self, pos, energy) -> Action | None:
        """docs/419: one stride toward the nearest cell the agent has seen."""
        if energy < 3.0 * self.step_cost or not self.obs_cells:
            return None
        best = None
        for (i, j) in self.obs_cells:
            cx, cy = i + 0.5, j + 0.5
            d = math.hypot(cx - pos[0], cy - pos[1])
            if d < 0.6:
                continue
            if best is None or d < best[0]:
                best = (d, cx, cy)
        if best is None:
            return None
        return self._move_toward(pos, best[1], best[2])

    def _measure_stride(self, pos, moved: float) -> None:
        """docs/130: turn one move into a measurement of the body's stride.

        The body clamps the requested vector to ``max_move_distance`` and to the
        world box. A shortfall therefore means the stride, unless the box cut the
        move - so only measurements that end strictly inside the world count.
        """
        if moved <= 1e-6:
            return
        w = float(self.cfg.width)
        h = float(self.cfg.height)
        if not (0.02 < pos[0] < w - 0.02 and 0.02 < pos[1] < h - 0.02):
            return
        if moved < self.intended - 0.02:
            self.stride = moved
            self.stride_measured = moved
            if not self.stride_free_lo:
                # keep docs/130 behaviour: planning follows the measured stride
                self.stride_plan = self.stride
        else:
            self._stride_lb = max(self._stride_lb, moved)

    def _update_blocked(self, obs: Observation) -> None:
        if self.prev_pos is not None and self.intended > 0:
            moved = math.hypot(obs.position[0] - self.prev_pos[0],
                               obs.position[1] - self.prev_pos[1])
            self.blocked = moved < 0.5 * self.intended
            if self.stride_free_lo and moved > 1e-6 \
                    and self.intended >= self.stride - 0.02 \
                    and 0.02 < obs.position[0] < self.cfg.width - 0.02 \
                    and 0.02 < obs.position[1] < self.cfg.height - 0.02:
                # The body clamps a request longer than the true stride, so the
                # largest realized displacement is a lower bound on it. Only
                # full-stride requests count; a move cut short by a near target
                # says nothing about the stride. A shortfall at an interior
                # point IS the stride, so movement can use it too (docs/130's
                # free signal, without the explicit probe).
                self._stride_lb = max(self._stride_lb, moved)
                self.stride_plan = min(self._stride_prior_v, self._stride_lb)
                if moved < self.intended - 0.02:
                    self.stride = moved
            if self.cal_stride:
                self._measure_stride(obs.position, moved)
        else:
            self.blocked = False
        self.prev_pos = obs.position

    # -- decision --------------------------------------------------------
    def _rollout(self, pos, energy, first_eid: str, max_steps: int = 60):
        """docs/102 §6-1: N-step forward simulation on the agent's OWN map.

        The existing decision maximises NET ENERGY, but the objective is
        SURVIVAL STEPS — and in worlds where every trip barely breaks even
        (p_body: cost 3.5/step; p_dynamics: stride 0.5) those two objectives
        disagree. This replays "commit to first_eid, eat, then keep harvesting
        greedily" against the learned map and reports how many steps the life
        would actually last.

        Uses only agent-visible knowledge: entity estimates (self.ents),
        remembered charges, meal size, step costs. No environment internals.
        Returns (survived_steps, end_energy).
        """
        cur = (pos[0], pos[1])
        e = energy
        steps = 0
        rem = {eid: m["rem"] for eid, m in self.ents.items()
               if eid not in self.depleted and m["rem"] > 0}
        tid = first_eid
        step_cost = self.step_cost  # passive + move
        while steps < max_steps and e > 0:
            m = self.ents.get(tid)
            if m is None or rem.get(tid, 0.0) <= 0:
                break
            d = math.hypot(cur[0] - m["x"], cur[1] - m["y"])
            n = math.ceil(d / self.stride_plan)
            for _ in range(n):
                if steps >= max_steps or e <= 0:
                    break
                e -= step_cost
                steps += 1
                cur = (cur[0] + (m["x"] - cur[0]) / max(1, n),
                       cur[1] + (m["y"] - cur[1]) / max(1, n))
            if e <= 0 or steps >= max_steps:
                break
            # forage: one step, passive cost, capped gain
            e -= self.cfg.passive_energy_cost
            steps += 1
            gained = min(rem[tid], self.meal, self.cfg.max_energy - e)
            gained = max(0.0, gained) * self._trust(tid)
            e = min(self.cfg.max_energy, e + gained)
            rem[tid] = max(0.0, rem[tid] - gained)
            cur = (m["x"], m["y"])
            # greedily pick the next target by the same net formula
            best = None
            for eid, mm in self.ents.items():
                if eid in self.depleted or rem.get(eid, 0.0) <= 0:
                    continue
                dd = math.hypot(cur[0] - mm["x"], cur[1] - mm["y"])
                ss = math.ceil(dd / self.stride_plan)
                gain = min(rem[eid], self.meal, self.cfg.max_energy - e) * self._trust(eid)
                net = gain - ss * self.step_cost
                if net <= 0 or e - ss * self.step_cost <= 0.5:
                    continue
                if best is None or net > best[0]:
                    best = (net, eid)
            if best is None:
                break
            tid = best[1]
        return steps, e

    def _best_planned_target(self, pos, energy, k: int = 3):
        """Roll the top-k chain first hops forward; pick (eid, steps, end_energy)
        with the longest simulated life, tie-broken by energy left over."""
        best = None  # (steps, end_energy, eid)
        for eid in self._top_chain_candidates(pos, energy, k=k):
            s, e_end = self._rollout(pos, energy, eid, max_steps=60)
            if best is None or (s, e_end) > (best[0], best[1]):
                best = (s, e_end, eid)
        return None if best is None else (best[2], best[0], best[1])

    def _top_chain_candidates(self, pos, energy, k: int = 3):
        """The k best first hops by net gain — the rollouts' search set."""
        cands = []
        for eid, m in self.ents.items():
            if eid in self.depleted or m["rem"] <= 0 or self.t < m.get("cool", 0):
                continue
            d = math.hypot(pos[0] - m["x"], pos[1] - m["y"])
            steps = math.ceil(d / self.stride_plan)
            travel = steps * self.step_cost
            gain = min(self._rem_of(m), self.meal, self.cfg.max_energy - energy)
            net = gain * self._trust(eid) - travel
            if net > 0 and energy - travel > 0.5:
                cands.append((net, eid))
        cands.sort(key=lambda c: -c[0])
        return [eid for _, eid in cands[:k]]

    def _harvest_chain(self, pos, energy: float, max_hops: int = 8):
        """Greedy harvest tour over KNOWN resources (v0.6).

        A one-step myopic comparison values a lone known resource at one meal
        (~25) against a frontier sweep's paper value (new_cells x rho x meal,
        ~112), so the agent walks away from a pile of visible food and starves
        (trace, layout seed 500: sees 5-7 resources at t=1..8, never chases any,
        dead at t=29). The honest comparison is "what can I harvest if I start
        here": repeatedly take the best still-affordable known resource, pay
        its travel, add its trust-discounted gain, and continue until the net
        turns negative. No new hand constants — the same net-gain formula the
        agent already uses, applied transitively.

        Returns (total_net, first_target, steps_used, energy_end).

        v0.10 uses the last two for the budget-aware comparison: what matters
        is how many steps the whole remaining life lasts, not the net energy
        of one trip (docs/102 §2.5: a fixed 60-step window optimised "eat the
        most inside the window" and burned the rest of the life).
        """
        cur = pos
        est = energy
        total = 0.0
        steps_used = 0
        used: set[str] = set()
        first = None
        # docs/111 §1: the internal prediction's target joins this comparison
        # as one more candidate; it never overrides a branch.
        pred_tid = (self.self_pred or {}).get("target_id")
        for _ in range(max_hops):
            best = None
            for eid, m in self.ents.items():
                if eid in used or eid in self.depleted or m["rem"] <= 0:
                    continue
                if self.t < m.get("cool", 0):
                    continue
                d = math.hypot(cur[0] - m["x"], cur[1] - m["y"])
                steps = math.ceil(d / self.stride_plan)
                travel = steps * self.step_cost
                price = (steps * self.cfg.move_energy_cost * self.price_scale
                         if self.marginal_pricing else travel)
                gain = min(self._rem_of(m), self.meal, self.cfg.max_energy - est)
                trust = self._trust(eid)
                net = gain * trust - price
                # docs/111 §1: candidate-style coupling. With couple_bonus = 0
                # this line is a no-op, so the default branch stays
                # bit-identical to v0.11.
                if self.couple_bonus > 0.0 and eid == pred_tid:
                    net += self.couple_bonus * trust * self.meal
                if net <= 0 or est - travel <= 0.5:
                    continue
                if best is None or net > best[0]:
                    best = (net, eid, m["x"], m["y"], steps, gain)
            if best is None:
                break
            net, eid, tx, ty, steps, gain = best
            used.add(eid)
            total += net
            steps_used += steps + 1          # travel + one forage step
            est = min(self.cfg.max_energy, est - steps * self.step_cost + gain)
            cur = (tx, ty)
            if first is None:
                first = (tx, ty, eid)
        return total, first, steps_used, est

    def act(self, obs: Observation) -> Action:
        """Decision wrapper: records what this step focused on.

        docs/109 §2.2 needs `focus` in the event log, and the focus alphabet is
        the observable the whole G0-G4 battery is about. The bookkeeping lives
        in this wrapper rather than in the ~8 return points of the decision
        body, which is what keeps the default branch byte-identical to v0.11.
        """
        if self.frontier_value_v2 and self._sweep_pending:
            self._sweep_age += 1
            if self._sweep_age > 20:
                self._sweep_hit_ema += 0.2 * (0.0 - self._sweep_hit_ema)
                self._sweep_pending = False
        if self.stuck_escape and self.last_focus is not None \
                and self.last_focus.get("branch") != "rest":
            # docs/391: only a CONSECUTIVE run of fallback rests counts; any
            # other branch (including escape) ends the run.
            self._fallback_run = 0
        before = dict(self.census)
        action = self._act(obs)
        self._record_focus(before)
        return action

    def _act(self, obs: Observation) -> Action:
        self._perceive(obs)
        self._update_blocked(obs)
        pos, energy = obs.position, obs.energy
        if self.estimate_costs:
            # plan with what we BELIEVE the body costs, not with the truth
            # (docs/117): reading the frozen constants is cheating in a world
            # whose cost changes from generation to generation.
            self.step_cost = self.passive_est + self.move_est
        self.prev_energy = energy
        if self.stuck_escape and self._escape_cooldown > 0:
            self._escape_cooldown -= 1
        # docs/130: only probe the stride while there is fuel to spare; a probe
        # costs the same as the move it replaces, so the guard is about not
        # experimenting at the edge of starvation.
        self._stride_probe_ok = energy > 4.0 * self.step_cost

        # docs/109 §2.1: the INTERNAL predictor P runs before the decision and
        # writes its guess into the agent's own state. The hook is supplied by
        # the experiment script, so this file carries no second research
        # mechanism. Default hook is None -> the default branch is unchanged.
        if self.self_predict_hook is not None:
            self.self_pred = self.self_predict_hook(self)
            self.self_pred_events.append(self.self_pred)

        # 1) innate: flee only when near death by damage
        if obs.integrity <= FLEE_INTEGRITY:
            threat = None
            for h in obs.visible_hazards:
                m = self.hazs.get(h.entity_id)
                hx, hy = (m["x"], m["y"]) if m else (h.x, h.y)
                d = math.hypot(pos[0] - hx, pos[1] - hy)
                if d <= self.inter + self.stride and (threat is None or d < threat[0]):
                    threat = (d, hx, hy)
            if threat is not None:
                self.census["flee"] += 1
                return self._flee(pos, (threat[1], threat[2]))

        # 2) innate: forage a visible resource we are standing on
        best = None
        reach = self.reach_value()
        for e in obs.visible_resources:
            m = self.ents.get(e.entity_id)
            if m is None:
                continue
            d = math.hypot(pos[0] - m["x"], pos[1] - m["y"])
            gain = min(self._rem_of(m), self.meal, self.cfg.max_energy - energy)
            if d <= reach and gain >= 0.1 and (best is None or d < best[0]):
                best = (d, e.entity_id)
        if best is not None:
            self.intended = 0.0
            self._last_forage_id = best[1]
            self._last_forage_d = best[0]
            self.census["forage"] += 1
            return Action.forage()

        # docs/549: optional action commitment. Checked after flee and after the
        # standing-on-food forage, so safety and eating still outrank it.
        if self.commit_steps > 0 and self._commit_target is not None:
            if self._commit_left > 0:
                tx, ty = self._commit_target
                d = math.hypot(tx - pos[0], ty - pos[1])
                st = math.ceil(d / self.stride_plan)
                if d > 1e-9 and st * self.step_cost < energy - 0.5:
                    self._commit_left -= 1
                    self.census["commit_hold"] += 1
                    return self._move_toward(pos, tx, ty)
            self._commit_target = None

        # docs/456: oracle departure (opt-in). Placed after flee and after the
        # "standing on food" forage, before every priced branch.
        if self.oracle_depart:
            cap = self.cfg.max_energy - energy
            if cap < self.meal:
                best = None
                for eid, m in self.ents.items():
                    if m["rem"] <= 0:
                        continue
                    d = math.hypot(m["x"] - pos[0], m["y"] - pos[1])
                    if d <= self.inter:
                        continue
                    if best is None or d < best[0]:
                        best = (d, eid)
                if best is not None:
                    m = self.ents[best[1]]
                    self.census["oracle_depart"] += 1
                    self._last_forage_id = best[1]
                    return self._move_toward(pos, m["x"], m["y"])

        # 2a) docs/391: a committed escape outranks every priced option but
        # foraging (above) and fleeing (below in priority only because flee is
        # checked first). The jump spends K full strides in one fixed direction
        # so it can leave the pocket the priced options keep refusing.
        if self._escape_left > 0:
            step = self._escape_step(pos)
            if step is not None:
                self.census["escape"] += 1
                self._escape_left -= 1
                self._last_forage_id = None
                return step
            self._escape_left = 0

        # 2b) docs/126 self-calibration probe (default off). The agent tries a
        # forage at a distance it is NOT yet sure about. A failed probe costs
        # only the passive step (a move costs passive + move), and a successful
        # one both pays out and widens the measured reach. The only signal used
        # is attempt -> energy_gained; the config's interaction_radius is never
        # read.
        if self.self_calibrate and reach < self.reach_hi \
                and energy < self.cfg.max_energy - 1.0:
            band = self.reach_hi if self.probe_all else min(reach + self.probe_step, self.reach_hi)
            probe = None
            for e in obs.visible_resources:
                m = self.ents.get(e.entity_id)
                if m is None:
                    continue
                d = math.hypot(pos[0] - m["x"], pos[1] - m["y"])
                gain = min(self._rem_of(m), self.meal, self.cfg.max_energy - energy)
                if reach < d <= band and gain >= 0.1:
                    if probe is None or d < probe[0]:
                        probe = (d, e.entity_id)
            if probe is not None and energy > 4.0 * (self.step_cost + 1.0):
                self.intended = 0.0
                self._last_forage_id = probe[1]
                self._last_forage_d = probe[0]
                self._probe = probe
                self.census["probe"] += 1
                return Action.forage()

        # docs/109 §2.1 hard constraint (1): the decision must actually READ
        # the internal prediction, otherwise G0 can never show coupling. This
        # switch is the ONLY behavioural difference between phase A (off) and
        # phase B (on). Default off -> v0.11 unchanged.
        if self.follow_self_pred and self.self_pred is not None:
            forced = self._act_by_self_pred(pos)
            if forced is not None:
                self.census["self_pred_follow"] += 1
                return forced

        # 3+4) ONE comparison, in the same currency (energy):
        #   (a) "what can I harvest if I start here" — greedy chain over KNOWN
        #       resources (v0.6). One-step myopia valued a lone known resource
        #       at ~25 against a sweep's paper value ~112, so the agent walked
        #       away from 5-7 VISIBLE resources and starved at t=29 (trace,
        #       layout seed 500). Chaining the same net-gain formula transitively
        #       lets a nearby pile claim its true worth.
        #   (b) "what can one sweep promise" — frontier value, rho-weighted.
        # No priority hierarchy and no new hand constant: whichever claims more
        # net energy wins.
        chain_value, chain_first, chain_steps, chain_end = \
            self._harvest_chain(pos, energy)
        front_value, front_target = 0.0, None

        # v0.8 — "a full tank is not a reason to walk".
        # The chain rejects every resource the tank cannot hold (gain is capped
        # by max_energy - energy, so at a full tank net turns negative and
        # chain_first is None). The agent then spends frontier energy it will
        # need later, which is why it dies in worlds that only have enough food
        # for a *frugal* life: the drift lineage collapse (docs/102) starts
        # exactly where total supply stops covering continuous motion.
        # If food exists that WOULD be worth reaching once there is room, the
        # cheapest move is to stand still (passive only) until room appears.
        # No new constant: the same net formula, evaluated with the tank cap
        # removed, decides whether such food exists.

        # v0.11 sweep cutoff: world-agnostic "stop searching once you've found
        # almost everything". Default 1.0 = OFF (v0.10 baseline); 0.95 gives
        # +0.012 on 7-world total because late-life sweep carries near-zero
        # information value but still costs energy (docs/103 §3).
        _sweep_ok = (
            self.sweep_cutoff >= 1.0
            or self.n_resources <= 0
            or (self.discovered / self.n_resources) < self.sweep_cutoff
        )

        if _sweep_ok and self.frontier and self.rho_hat() > 0:
            # docs/1021: _rho_field is a pure read of per-life state, so computing
            # it once here is semantically identical to computing it per candidate.
            _use_field = (self.frontier_rho_field
                          or self.frontier_pick in ("field_cells", "field_cells_mirror"))
            _fld = self._rho_field() if _use_field else {}
            _rho_g = self.rho_value()
            _fb = (_rho_g if self.rho_field_fallback == "gf"
                   else min(_fld.values())) if _fld else _rho_g
            _rl = ((lambda cx, cy: _fld.get((int(cx - 0.5), int(cy - 0.5)), _fb))
                   if _fld else (lambda cx, cy: _rho_g))
            # docs/1024: position-dependent prior for cells WITHOUT a field
            # entry. K(cell) = max over discovered entities of the _deposit
            # kernel exp(-d^2 / (2*SIGMA^2)) evaluated between the candidate
            # centre and the entity EWMA position; prior = rho_g * ((1-s_eff)
            # + s_eff * K) with the verbatim _s_eff() discriminator. Zero new
            # constants (KERNEL_SIGMA, FIELD_SHRINK, the discriminator formula
            # and rho_value are all pre-existing and frozen). With s_eff = 0
            # (uniform belief, n < 2) the prior is rho_g everywhere, i.e. it
            # degenerates to the old constant fallback exactly like docs/1021.
            # Cells WITH a field entry keep the field value; only the
            # no-entry branch of _rl changes. Off -> nothing here runs.
            if self.frontier_rho_prior == "pos" and _fld and self.ents:
                _ppts = [(m["x"], m["y"]) for m in self.ents.values()]
                _ps = self._s_eff()
                _psg2 = 2.0 * KERNEL_SIGMA * KERNEL_SIGMA
                _prg = _rho_g

                def _pos_prior(cx, cy, _pp=_ppts, _ps=_ps, _pg=_psg2, _pr=_prg):
                    k = 0.0
                    for px, py in _pp:
                        d2 = (cx - px) ** 2 + (cy - py) ** 2
                        e = math.exp(-d2 / _pg)
                        if e > k:
                            k = e
                    return _pr * ((1.0 - _ps) + _ps * k)

                _rl = (lambda cx, cy, _g=_fld.get, _p=_pos_prior:
                       _g((int(cx - 0.5), int(cy - 0.5)), _p(cx, cy)))
            _cands = []
            nearest = sorted(
                self.frontier,
                key=lambda c: math.hypot(c[0] + 0.5 - pos[0], c[1] + 0.5 - pos[1]),
            )[:self.top_k_frontier]
            r = self.sensor_r
            # docs/1014: "lanes" swaps the candidate SET for a systematic
            # coverage path; every gate, price and comparison below is unchanged.
            if self.frontier_pick in ("lanes", "lanes_nearest"):
                _pts = self._lane_points(pos, self.frontier_pick == "lanes_nearest")
            else:
                _pts = [(i + 0.5, j + 0.5) for (i, j) in nearest]
            for (cx, cy) in _pts:
                d = math.hypot(cx - pos[0], cy - pos[1])
                steps = math.ceil(d / self.stride_plan)
                new_cells = sum(
                    1 for ii in range(max(0, int(cx - r)), min(GRID_N - 1, int(cx + r)) + 1)
                    for jj in range(max(0, int(cy - r)), min(GRID_N - 1, int(cy + r)) + 1)
                    if (ii, jj) not in self.obs_cells
                    and math.hypot(ii + 0.5 - cx, jj + 0.5 - cy) <= r
                )
                if self.frontier_gate != "off":
                    _g = {"value": self.rho_value(),
                          "belief": self.rho_hat(),
                          "cells": float(new_cells)}[self.frontier_gate]
                    if _g < self.gate_theta:
                        continue
                if self.frontier_value_w is not None:
                    _w = self.frontier_value_w
                    _rems = sorted(m["rem"] for eid, m in self.ents.items()
                                   if eid not in self.depleted and m["rem"] > 0)
                    _med = _rems[len(_rems) // 2] if _rems else 0.0
                    _f = (new_cells, 1.0 / max(1, steps), self.rho_hat(), float(len(_rems)),
                          _med, energy / self.cfg.max_energy, 1.0)
                    value = sum(wi * fi for wi, fi in zip(_w, _f))
                elif self.frontier_value_v2:
                    _found = min(1.0, new_cells * self.rho_hat())
                    _gain = (self._meal_gain_ema if self._meal_gain_ema is not None
                             else self.meal * 0.5)
                    _gross = _found * _gain * self._sweep_hit_ema
                elif self.frontier_value_hook is not None:
                    _gross = self.frontier_value_hook(new_cells, steps, d, self, energy) * self.meal
                else:
                    _gross = (new_cells * _rl(cx, cy) * self.meal
                              if self.frontier_rho_field
                              else new_cells * self.rho_value() * self.meal)
                # docs/532: the value is a ticket of a measured maturity (~30 steps, docs/531).
                # `frontier_horizon_mult` stretches that ticket to a longer horizon without
                # touching the cost term; 1.0 keeps every existing result bit-identical.
                # docs/535: the fitted-weight branch already returns energy units, so it must
                # not be scaled or charged again.
                if self.frontier_value_w is None:
                    _fprice = (steps * self.cfg.move_energy_cost * self.price_scale
                               if self.marginal_frontier else steps * self.step_cost)
                    value = _gross * self.frontier_horizon_mult - _fprice
                if steps * self.step_cost < energy - 0.5:
                    _cands.append((value, steps, new_cells,
                                   energy - steps * self.step_cost, cx, cy))
                    if value > front_value:
                        front_value, front_target = value, (cx, cy)
            if self.frontier_pick != "value" and _cands:
                _m = self.frontier_pick
                if _m in ("nearest", "farthest"):
                    _vmax = max(c[0] for c in _cands)
                    _thr = _vmax - self.pick_margin * max(1.0, abs(_vmax))
                    _pool = [c for c in _cands if c[0] >= _thr]
                    _best = (min(_pool, key=lambda c: c[1]) if _m == "nearest"
                             else max(_pool, key=lambda c: c[1]))
                elif _m == "cells":
                    _best = max(_cands, key=lambda c: c[2])
                elif _m == "field_cells":
                    _best = max(_cands, key=lambda c: c[2] * _rl(c[4], c[5]))
                elif _m == "field_cells_mirror":
                    _best = max(_cands,
                                key=lambda c: c[2] * max(0.0, 2.0 * _rho_g - _rl(c[4], c[5])))
                elif _m in ("lanes", "lanes_nearest"):
                    # docs/1014: plan order (committed sweep) / nearest order.
                    # _cands preserves the order _lane_points returned.
                    _best = _cands[0]
                elif _m in ("rate", "rate_rt"):
                    # docs/610 (L2, owner-approved 2026-11-17): a structural candidate
                    # with zero fitted parameters.  score = new_cells * rho_hat / (steps + 1)
                    # = cells discovered per step, priced by the measured density.  No
                    # meal constant, no step_cost weight, no threshold to fit.
                    # `rate_rt` also admits only trips it can pay for twice (out and
                    # back): 2 * steps * step_cost <= energy - 0.5, and refuses to name
                    # a frontier target when no candidate satisfies that.
                    _rho_rate = self.rho_hat()
                    _pool = _cands
                    if _m == "rate_rt":
                        _pool = [c for c in _cands
                                 if 2.0 * c[1] * self.step_cost <= energy - 0.5]
                    if _pool:
                        _best = max(_pool,
                                    key=lambda c: (c[2] * _rho_rate) / (c[1] + 1.0))
                    else:
                        _best = None
                        front_target = None
                        front_value = -1e9
                else:
                    _best = max(_cands, key=lambda c: c[3])
                if _best is not None:
                    front_value, front_target = _best[0], (_best[4], _best[5])

        # docs/1016: budget feasibility, applied AFTER pricing so no price is
        # touched (docs/1011 showed re-pricing exploration backfires). Reserve
        # the harvest tour of known food; explore only with the surplus.
        if self.explore_reserve and front_target is not None \
                and (chain_first is not None or not self.reserve_requires_chain):
            _p = max(self.cfg.passive_energy_cost, 1e-9)
            _m = max(self.cfg.move_energy_cost, 1e-9)
            _t_left = max(0, HORIZON - self.t)
            _known = 0.0
            _pts = []
            for _eid, _e in self.ents.items():
                if _eid in self.depleted or _e["rem"] <= 0 \
                        or self.t < _e.get("cool", 0):
                    continue
                _known += self._rem_of(_e)
                _pts.append((_e["x"], _e["y"]))
            _hidden = (self.rho_hat() * (GRID_N * GRID_N - len(self.obs_cells))
                       * self.meal)
            _afford = (energy + _known + _hidden - _p * _t_left) / _m
            _cx, _cy = pos
            _tour = 0.0
            while _pts:
                _k = min(range(len(_pts)),
                         key=lambda i: math.hypot(_pts[i][0] - _cx,
                                                  _pts[i][1] - _cy))
                _nx, _ny = _pts.pop(_k)
                _tour += math.ceil(math.hypot(_nx - _cx, _ny - _cy)
                                   / self.stride_plan)
                _cx, _cy = _nx, _ny
            _surplus = _afford - _tour * self.reserve_scale
            _need = math.ceil(math.hypot(front_target[0] - pos[0],
                                         front_target[1] - pos[1])
                              / self.stride_plan)
            self.reserve_trace.append((_surplus, _need))
            if _surplus < _need:
                self.census["reserve_block"] += 1
                front_target = None
                front_value = 0.0

        # docs/1018: exploit-before-explore with no constant at all. Known
        # affordable food suppresses the frontier option; the reverse arm is the
        # same suppression in the other direction, used only to show the
        # criterion can fail.
        if self.harvest_first and chain_first is not None and front_target is not None:
            self.census["harvest_first_block"] += 1
            front_target = None
            front_value = 0.0
        if self.explore_first and front_target is not None and chain_first is not None:
            self.census["explore_first_block"] += 1
            chain_first = None

        chain_eff = chain_value * self._alpha("chain")
        front_eff = front_value * self._alpha("frontier")

        # v0.10 — PLAN ON THE WHOLE REMAINING LIFE (opt-in via --plan).
        # v0.9's 60-step window optimised "eat the most inside the window", so
        # it preferred far clusters and burned the rest of the life (clean
        # 0.950 -> 0.225). Here both options are scored in STEPS OF REMAINING
        # LIFE: the chain contributes its travel+forage steps plus whatever its
        # final tank can sustain by resting (passive only, the cheapest way to
        # stay alive); a sweep contributes its travel steps plus the same tail
        # from (energy - travel + calibrated promise). Capped at the horizon,
        # so the objective is literally "how long do I live from here".
        prefer_chain = None
        if self.plan:
            passive = max(self.cfg.passive_energy_cost, 1e-9)
            cap = max(0, HORIZON - self.t)
            life_chain = chain_steps + max(0.0, chain_end) / passive
            life_front = -1.0
            if front_target is not None:
                d = math.hypot(front_target[0] - pos[0], front_target[1] - pos[1])
                st = math.ceil(d / self.stride_plan)
                e_end = energy - st * self.step_cost + front_eff
                life_front = st + max(0.0, e_end) / passive
            prefer_chain = min(life_chain, cap) >= min(life_front, cap)
            if self.tie_mode != "off" and front_target is not None and chain_first is not None:
                _lc, _lf = min(life_chain, cap), min(life_front, cap)
                if abs(_lc - _lf) <= 0.10 * max(_lc, _lf, 1.0):
                    self.census["tiebreak_trigger"] += 1
                    _stf = math.ceil(math.hypot(front_target[0] - pos[0],
                                                front_target[1] - pos[1]) / self.stride_plan)
                    _stc = math.ceil(math.hypot(chain_first[0] - pos[0],
                                                chain_first[1] - pos[1]) / self.stride_plan)
                    _ef = energy - _stf * self.step_cost
                    _ec = energy - _stc * self.step_cost
                    if self.tie_mode == "coverage":
                        _nf = sum(1 for _eid, _m in self.ents.items()
                                  if _eid not in self.depleted and _m["rem"] > 0
                                  and math.hypot(_m["x"] - front_target[0],
                                                 _m["y"] - front_target[1])
                                  * self.step_cost <= max(0.0, _ef))
                        _nc = sum(1 for _eid, _m in self.ents.items()
                                  if _eid not in self.depleted and _m["rem"] > 0
                                  and math.hypot(_m["x"] - chain_first[0],
                                                 _m["y"] - chain_first[1])
                                  * self.step_cost <= max(0.0, _ec))
                        if _nf != _nc:
                            prefer_chain = _nf < _nc
                            self.census["tiebreak_fired"] += 1
                    else:
                        prefer_chain = (hash((self.t, round(pos[0], 3),
                                              round(pos[1], 3))) & 1) == 0
                        self.census["tiebreak_fired"] += 1
            if self.plan_hook is not None and front_target is not None:
                _out = self.plan_hook(chain_value, front_value, self)
                # docs/359: hook may return None to mean "no opinion" - the hand-written
                # comparison then stands. Float return keeps the previous behaviour exactly.
                if _out is not None:
                    prefer_chain = float(_out) < 0.0
                    _k = "plan_hook_chain" if prefer_chain else "plan_hook_frontier"
                    self.census[_k] = self.census.get(_k, 0) + 1
            self.census["plan_chain" if prefer_chain else "plan_frontier"] += 1
            if self.frontier_value_v2 and not prefer_chain:
                self._sweep_pending = True
                self._sweep_age = 0

        # v0.13 (b) rest_floor: the plan above pits chain against frontier but
        # never against "stand still until death". In a knife-edge world that
        # third option can be the longest life of all, so give it a vote.
        # Flag off by default; when on this is a pure survival-step comparison.
        if self.plan and self.rest_floor:
            life_rest = min(cap, energy / passive)
            best_life = max(min(life_chain, cap), min(life_front, cap))
            if best_life <= life_rest + 1e-9:
                self.intended = 0.0
                self._last_forage_id = None
                self.census["rest_floor"] += 1
                return Action.rest()

        if chain_first is None and energy > self.cfg.max_energy - self.meal:
            # room-less tank, but is there food worth waiting for?
            wait_target = None
            for eid, m in self.ents.items():
                if eid in self.depleted or m["rem"] <= 0 or self.t < m.get("cool", 0):
                    continue
                d = math.hypot(pos[0] - m["x"], pos[1] - m["y"])
                steps = math.ceil(d / self.stride_plan)
                gain = min(self._rem_of(m), self.meal) * self._trust(eid)
                if gain - steps * self.step_cost > 0 \
                        and (wait_target is None or d < wait_target[0]):
                    wait_target = (d, eid, m["x"], m["y"])
            if wait_target is not None:
                d, eid, tx, ty = wait_target
                if self.room_walk and d > self.inter:
                    # v0.12: travel burns the same room and makes progress; the
                    # rest above just pays passive cost for the same wait.
                    self.census["move_full"] += 1
                    self._last_forage_id = eid
                    return self._move_toward(pos, tx, ty)
                self.intended = 0.0
                self._last_forage_id = None
                self.census["rest_hold"] += 1
                return Action.rest()

        take_chain = (prefer_chain if prefer_chain is not None
                      else (chain_eff >= front_eff))
        if chain_first is not None and take_chain:
            tx, ty, eid = chain_first
            self.census["target_chain"] += 1
            self._last_forage_id = eid
            if self.seg_type != "chain":
                self._open_segment("chain", chain_value)
            if self.commit_steps > 0:
                self._commit_target = (tx, ty)
                self._commit_left = self.commit_steps - 1
            return self._move_toward(pos, tx, ty)
        if front_target is not None:
            self.census["target_frontier"] += 1
            self._last_forage_id = None
            if self.seg_type != "frontier":
                self._open_segment("frontier", front_value)
            if self.commit_steps > 0:
                self._commit_target = (front_target[0], front_target[1])
                self._commit_left = self.commit_steps - 1
            return self._move_toward(pos, front_target[0], front_target[1])
        # 4.5) gamble tier: nothing affordable with a safety buffer, but with
        # rest_energy_gain=0 a positive-value trip that fits the bare tank
        # strictly dominates sitting down to die.
        gamble = []
        for eid, m in self.ents.items():
            if eid in self.depleted or m["rem"] <= 0:
                continue
            if self.t < m.get("cool", 0):
                continue
            d = math.hypot(pos[0] - m["x"], pos[1] - m["y"])
            steps = math.ceil(d / self.stride_plan)
            gain = min(self._rem_of(m), self.meal, self.cfg.max_energy - energy)
            price = (steps * self.cfg.move_energy_cost * self.price_scale
                     if self.marginal_pricing else steps * self.step_cost)
            value = gain * self._trust(eid) - price
            if value > 0 and steps * self.step_cost < energy - 0.5:
                gamble.append((value, eid, m["x"], m["y"]))
        if gamble:
            gamble.sort(key=lambda c: -c[0])
            _, eid, tx, ty = gamble[0]
            self.census["gamble_entity"] += 1
            self._last_forage_id = eid
            return self._move_toward(pos, tx, ty)

        # 5) nothing positive anywhere: rest preserves steps
        if self.deep_sweep:
            sweep = self._deep_sweep(pos, energy)
            if sweep is not None:
                self.census["deep_sweep"] += 1
                self._last_forage_id = None
                return sweep
        if self.stuck_escape:
            self._fallback_run += 1
            if self._fallback_run >= self.escape_k:
                jump = self._try_escape(pos, energy)
                if jump is not None:
                    self._fallback_run = 0
                    return jump
        self.intended = 0.0
        self._last_forage_id = None
        self.census["rest"] += 1
        return Action.rest()

    # The focus alphabet: the branch of the decision that was taken. Order is
    # fixed (docs/109 §2.2) because a step changes exactly one census key.
    FOCUS_BRANCHES = ("target_chain", "target_frontier", "flee", "forage",
                      "rest_hold", "rest_floor", "move_full", "gamble_entity",
                      "escape", "deep_sweep", "oracle_depart", "rest", "self_pred_follow")

    def _record_focus(self, before: dict) -> None:
        """Log what this step focused on (docs/109 §2.2)."""
        changed = {k for k in self.census if self.census[k] != before.get(k, 0)}
        branch = "?"
        for key in self.FOCUS_BRANCHES:
            if key in changed:
                branch = key
                break
        self.last_focus = {"branch": branch, "target_id": self._last_forage_id}
        self.focus_hist.append(self.last_focus)

    def _act_by_self_pred(self, pos) -> Action | None:
        """Follow the internal prediction (docs/109 §5.2, phase B switch).

        Returns None when the prediction names something the agent does not
        currently know, so the decision falls through to the normal path.
        """
        pred = self.self_pred or {}
        branch = pred.get("branch")
        tid = pred.get("target_id")
        if branch == "forage":
            self.intended = 0.0
            self._last_forage_id = tid
            return Action.forage()
        if branch == "target_chain" and tid in self.ents:
            m = self.ents[tid]
            self._last_forage_id = tid
            return self._move_toward(pos, m["x"], m["y"])
        if branch == "target_frontier" and self.frontier:
            cell = min(self.frontier, key=lambda c: math.hypot(
                c[0] + 0.5 - pos[0], c[1] + 0.5 - pos[1]))
            self._last_forage_id = None
            return self._move_toward(pos, cell[0] + 0.5, cell[1] + 0.5)
        if branch in ("rest", "rest_hold"):
            self.intended = 0.0
            self._last_forage_id = None
            return Action.rest()
        return None

    def learn_step(self, action: Action, info: dict, obs: Observation) -> None:
        """Post-step update from realized outcome (the loop's 后果)."""
        if self.frontier_value_v2:
            _g = float(info.get("energy_gained", 0.0) or 0.0)
            if _g > 0:
                self._meal_gain_ema = (_g if self._meal_gain_ema is None
                                       else self._meal_gain_ema + 0.2 * (_g - self._meal_gain_ema))
                if self._sweep_pending:
                    self._sweep_hit_ema += 0.2 * (1.0 - self._sweep_hit_ema)
                    self._sweep_pending = False
        # docs/126: consume the decision's distance ONCE. Any forage issued by a
        # path that does not record a distance leaves None -> no measurement,
        # instead of silently reusing the previous step's distance.
        measured_d = self._last_forage_d
        self._last_forage_d = None
        if self.cal_sense:
            self._measure_sense(obs)
        if self.estimate_costs and self.prev_energy is not None:
            # docs/117: learn what the body costs from what it actually paid.
            consumed = (self.prev_energy - obs.energy
                        - float(info.get("energy_gained", 0.0)))
            if action.kind.value == "rest":
                self.passive_est += 0.3 * (consumed - self.passive_est)
            elif action.kind.value == "move":
                self.move_est += 0.3 * (consumed - self.passive_est
                                        - self.move_est)
        if action.kind.value == "forage":
            gained = float(info["energy_gained"])
            if self.reach_free_lo and gained > 0 and measured_d is not None:
                # A paid forage at d proves reach >= d. The bound can only RAISE
                # the prior; it cannot correct an over-estimate (that needs a
                # paid failure, which is not free).
                self._reach_lb = max(self._reach_lb, measured_d)
                self.forage_est = max(self._reach_prior_v, self._reach_lb)
            # docs/126: read the measurement. Success widens the reach; failure
            # bounds it (and if the prior was too big, corrects it DOWN — the
            # mechanism is two-sided, not a ratchet). A failed probe must not
            # mark the resource depleted: it is a miss, not an empty patch.
            probe = self._probe
            self._probe = None
            if self.self_calibrate and measured_d is not None:
                d = measured_d
                paid = info.get("consumed_resource_id")
                if gained > 0.0:
                    # Only a meal that paid AT THE INTENDED target measures that
                    # target's distance. The env pays the CLOSEST resource in
                    # radius, so "I wanted the one at 1.12 and got 25" can mean
                    # a different, nearer resource fed me — that says nothing
                    # about 1.12. Contaminated successes must be discarded, or
                    # the measured reach drifts above the true radius.
                    if probe is None or paid == probe[1]:
                        self.reach_lo = max(self.reach_lo, d)
                        if probe is not None:
                            self.probe_hits += 1
                else:
                    self.reach_hi = min(self.reach_hi, d)
                    if d <= self.reach_lo:
                        self.reach_lo = max(0.0, min(self.reach_lo, d - 0.05))
                if probe is not None:
                    self.probes.append((round(d, 3), gained))
                # Every attempt whose outcome is attributable is evidence for
                # the step fit. A success paid by some OTHER resource tells us
                # nothing about d, so it is left out rather than counted as a
                # success (that is what kept "widest success" above the truth
                # in docs/126 and, once filtered, one step below it in 127).
                if gained > 0.0 and probe is not None and paid != probe[1]:
                    pass
                else:
                    self.attempts.append((float(d), gained > 0.0))
            self.seg_gain += max(0.0, gained)  # realized reward of the segment
            if gained > 0 and self.seg_type == "frontier":
                # settle the sweep claim the moment it pays out
                self._close_segment()
            if gained <= 0 and self._last_forage_id and (probe is None or self.probe_deplete):
                if self.miss_cooldown > 0:
                    m = self.ents.get(self._last_forage_id)
                    if m is not None:
                        m["cool"] = self.t + self.miss_cooldown
                else:
                    self.depleted.add(self._last_forage_id)
            elif self._last_forage_id and gained > 0:
                # A successful meal must debited from the REMEMBERED charge.
                # Without this the map keeps claiming 25 per resource after it
                # is eaten: the v0.6 chain then keeps targeting ghosts (trace,
                # layout seed 500, t=200-220: all 24 resources consumed, chain
                # still positive, 40 energy burned chasing nothing).
                m = self.ents.get(self._last_forage_id)
                if m is not None:
                    m["rem"] = max(0.0, m["rem"] - gained)
                    if m["rem"] <= 0.1:
                        self.depleted.add(self._last_forage_id)
            self._last_forage_id = None
        elif action.kind.value == "move" and self._last_forage_id:
            # arrived near the estimate but the entity is not visible: miss
            m = self.ents.get(self._last_forage_id)
            if m is not None and self._last_forage_id not in {
                e.entity_id for e in obs.visible_resources}:
                d = math.hypot(obs.position[0] - m["x"], obs.position[1] - m["y"])
                if d <= 1.2:
                    m["misses"] += 1
                    # refractory period: stop re-chasing the same noisy recall;
                    # go sweep instead — if it re-observes, n grows and the
                    # estimate sharpens on its own (docs/101 smoke fix).
                    m["cool"] = self.t + MISS_COOLDOWN
                    if m["misses"] >= MISS_DROP:
                        self.depleted.add(self._last_forage_id)


# -- evaluation harness ------------------------------------------------------
_PLAN = [True]  # --no-plan reproduces the v0.8 heuristic for ablation


def build_arm(arm: str, cfg):
    if arm == "curiosity":
        return CuriosityAgent(cfg, plan=_PLAN[0])
    if arm == "reflex":
        return ReflexController(max_move=cfg.max_move_distance,
                                interaction_radius=cfg.interaction_radius)
    if arm == "mem_scan":
        return StructuralAgent(cfg, mode="coverage", theta=10.0, name="mem_scan")
    raise ValueError(arm)


def run_episode(arm: str, condition: str, seed: int) -> dict:
    cfg = perturbed_world(condition, seed)
    env = ViabilityEnv(cfg)
    if arm == "oracle":
        out = oracle_episode(env)
        out["seed"] = seed
        return out
    agent = build_arm(arm, cfg)
    agent.reset()
    obs = env.reset()
    for _ in range(HORIZON):
        action = agent.act(obs)
        result = env.step(action)
        if arm == "curiosity":
            agent.learn_step(action, result.info, result.observation)
        obs = result.observation
        if result.done:
            break
    out = {"seed": seed, "steps": obs.step, "survived": obs.alive,
           "energy": obs.energy, "integrity": obs.integrity}
    if arm == "curiosity":
        agent._close_segment()  # settle the last pursuit so cal is complete
        true_pos = {r.entity_id: (r.x, r.y) for r in cfg.resources}
        errs = [math.hypot(m["x"] - true_pos[eid][0], m["y"] - true_pos[eid][1])
                for eid, m in agent.ents.items() if eid in true_pos]
        out.update({
            "discovered": agent.discovered,
            "n_true": len(cfg.resources),
            "cells_observed_frac": len(agent.obs_cells) / N_CELLS,
            "rho_hat": agent.rho_hat(),
            "rho_true": len(cfg.resources) / N_CELLS,
            "sigma_hat": agent.sigma,
            "map_err_mean": statistics.fmean(errs) if errs else None,
            "census": dict(agent.census),
            "cal": {k: [round(v[0], 1), round(v[1], 1)] for k, v in agent.cal.items()},
            "alpha": {k: round(agent._alpha(k), 3) for k in agent.cal},
            "trace": agent.trace,
        })
    return out


CONDITIONS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
              "p_hazard", "p_body", "p_scarcity")
ARMS = ("curiosity", "reflex", "mem_scan", "oracle")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("smoke", "full"), required=True)
    ap.add_argument("--conditions", default="",
                    help="comma list overriding the mode's condition set")
    ap.add_argument("--arms", default="",
                    help="comma list overriding the arm set (e.g. curiosity only)")
    ap.add_argument("--tag", default="", help="output filename suffix (version trail)")
    ap.add_argument("--n-seeds", type=int, default=0,
                    help="override seeds per condition (0 = mode default)")
    ap.add_argument("--no-plan", action="store_true",
                    help="disable v0.10 budget-aware planning (reproduces v0.8)")
    args = ap.parse_args()
    _PLAN[0] = not args.no_plan
    conds = CONDITIONS if args.mode == "full" \
        else ("clean", "p_resource_layout", "p_vision", "p_dynamics")
    if args.conditions:
        conds = tuple(args.conditions.split(","))
    n_seeds = 80 if args.mode == "full" else 6
    if args.n_seeds:
        n_seeds = args.n_seeds
    arms = ARMS
    if args.arms:
        arms = tuple(args.arms.split(","))

    results = {}
    for cond in conds:
        results[cond] = {}
        for arm in arms:
            rows = [run_episode(arm, cond, s)
                    for s in list(SEED_BANDS[cond])[:n_seeds]]
            surv = sum(r["survived"] for r in rows) / len(rows)
            steps = statistics.fmean(r["steps"] for r in rows)
            results[cond][arm] = {"survival": surv, "mean_steps": steps,
                                  "per_seed": rows}
            print(f"{cond:18s} {arm:10s} surv={surv:.3f} steps={steps:6.1f}",
                  flush=True)

    tag = args.tag if args.tag else ("full" if args.mode == "full" else "smoke")
    out = ROOT / "results" / f"curiosity_exploration_{tag}.json"
    out.write_text(json.dumps({"what": "docs/101 within-lifetime curiosity agent",
                               "mode": args.mode, "horizon": HORIZON,
                               "n_seeds": n_seeds, "conditions": list(conds),
                               "arms": list(arms), "results": results},
                              ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {out.name}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
