"""docs/91: p_vision structural arms — recovering the perception tax by
structure, not by data.

Four arms, all zero-learning, on the registered p_vision band (700-780,
docs/09 §4), horizon 300:

* reflex     — A′ (frozen ReflexController, no memory);
* mem_greedy — spatial memory (per-entity_id noise averaging over time) +
               targeting known resources, reflex-style wander otherwise;
* mem_scan   — same memory + systematic grid-frontier coverage search;
* oracle     — the registered cheating upper bound (scripts.floor_feasibility,
               docs/90), reused verbatim so the ceiling is the SAME code.

The structural arms read ONLY legal observations: exact self-position,
entity_id, noisy entity coordinates, visible remaining energy. Resources are
static in p_vision (the perturbation touches only the sensor), so averaging
the same entity across steps is denoising: sigma 0.6 -> 0.6/sqrt(n).

All controller constants are derived from world geometry (docs/91 §2.4) —
nothing is tuned on data, which is what makes the verdict "structure, not
data" rather than "tuned parameters beat more seeds".

Usage:
  python scripts/pvision_structure.py --mode dev     # smoke, band 992700-09
  python scripts/pvision_structure.py --mode formal  # registered band, once
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.episodic_action_probe import paired_bootstrap_ci  # noqa: E402
from scripts.floor_feasibility import oracle_episode  # noqa: E402
from viability_agi.agents import ReflexController  # noqa: E402
from viability_agi.environment import Action, Observation, ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

CONDITION = "p_vision"
FORMAL_BAND = range(700, 780)   # registered band, docs/09 §4
DEV_BAND = range(992700, 992710)  # inside the registered dev segment 992600-992899
HORIZON = 300
ARMS = ("reflex", "mem_greedy", "mem_scan", "oracle")

# docs/90 sanity gate: the registered oracle on the formal band. Same code,
# same seeds -> the survival count must reproduce EXACTLY or something drifted.
ORACLE_EXPECTED_SURVIVED = 61  # docs/90: 76.2% (61/80)

# -- controller constants (docs/91 §2.4: all derived from world geometry) ---
FORAGE_EST_DIST = 0.6   # interaction 1.0 minus averaged-noise radius ~0.4
HAZARD_CLEAR = 1.5      # interaction 1.0 + 0.5 safety margin
DEPLETED_LOOK_DIST = 1.5  # was visible, now not, we stand here -> depleted
MIN_GAIN = 0.1          # forage whenever gain > 0 (any positive energy)
CELL = 2.5              # coverage grid = p_vision sensor radius
ENERGY_BUFFER = 1.0     # reachability: travel cost must leave this much
# Damage is a cheap resource vs starvation: the oracle takes hits (integrity
# 60->36 on seed 992705) and survives, while panic-fleeing every hazard starves
# the agent (42 flee steps = ~2 meals of energy). Flee only when integrity is
# within 2 hits of death (2 x hazard_damage = 24). docs/91 amendment.
INTEGRITY_FLEE = 24.0


def _dist(ax: float, ay: float, bx: float, by: float) -> float:
    return math.hypot(bx - ax, by - ay)


class StructuralAgent:
    """Zero-learning spatial-memory controller (docs/91 §2.2-2.3).

    Memory is a running mean of each observed entity's noisy coordinates,
    keyed by entity_id. Because resources are static in p_vision, the mean
    converges to the true position: the map is denoised by time, not by
    training. ``coverage`` switches the fallback from reflex wander to
    grid-frontier search (the MEM-SCAN vs MEM-GREEDY ablation axis).
    """

    version = "1.1"

    def __init__(self, config, mode: str, theta: float, name: str):
        # docs/93: mode/theta are the LEARNED axes (search fallback +
        # return-radius). (coverage, 10.0) reproduces docs/92 mem_scan and
        # (wander, 10.0) reproduces mem_greedy exactly — the geometric
        # default theta = forage_gain / step_cost * max_move = 10.0.
        self.name = name
        self.cfg = config
        self.mode = mode  # "wander" | "coverage"
        self.theta = theta
        self.max_move = config.max_move_distance
        self.interaction = config.interaction_radius
        self.step_cost = config.passive_energy_cost + config.move_energy_cost
        self.reset()

    def reset(self) -> None:
        # id -> [x_hat, y_hat, n, last_remaining]
        self.resources: dict[str, list] = {}
        # id -> [x_hat, y_hat, n]
        self.hazards: dict[str, list] = {}
        self.depleted: set[str] = set()
        self.last_visible: set[str] = set()
        self.visited: set[tuple[int, int]] = set()
        self.heading = (1.0, 0.0)
        self.prev_pos: tuple[float, float] | None = None
        self.intended = 0.0
        self.blocked = False
        self.census: Counter = Counter()

    # -- memory ---------------------------------------------------------
    def _update_memory(self, obs: Observation) -> None:
        pos = obs.position
        visible: set[str] = set()
        for e in obs.visible_resources:
            visible.add(e.entity_id)
            m = self.resources.get(e.entity_id)
            if m is None:
                self.resources[e.entity_id] = [e.x, e.y, 1, float(e.remaining_energy)]
            else:
                n = m[2]
                m[0] += (e.x - m[0]) / (n + 1)
                m[1] += (e.y - m[1]) / (n + 1)
                m[2] = n + 1
                m[3] = float(e.remaining_energy)
            self.depleted.discard(e.entity_id)
        for e in obs.visible_hazards:
            m = self.hazards.get(e.entity_id)
            if m is None:
                self.hazards[e.entity_id] = [e.x, e.y, 1]
            else:
                n = m[2]
                m[0] += (e.x - m[0]) / (n + 1)
                m[1] += (e.y - m[1]) / (n + 1)
                m[2] = n + 1
        # A resource that was visible last step, is not visible now, and we
        # are standing next to its estimate: it emptied (the env drops
        # remaining<=0 entities from the visible list).
        for rid in self.last_visible - visible:
            m = self.resources.get(rid)
            if m is not None and _dist(pos[0], pos[1], m[0], m[1]) <= DEPLETED_LOOK_DIST:
                self.depleted.add(rid)
        self.last_visible = visible
        if self.mode == "coverage":
            self.visited.add(self._cell(pos))

    @staticmethod
    def _cell(pos: tuple[float, float]) -> tuple[int, int]:
        return (min(int(pos[0] / CELL), int(20.0 / CELL) - 1),
                min(int(pos[1] / CELL), int(20.0 / CELL) - 1))

    # -- hazard-aware movement -------------------------------------------
    def _inside_hazard(self, x: float, y: float) -> bool:
        return any(_dist(x, y, m[0], m[1]) <= HAZARD_CLEAR for m in self.hazards.values())

    def _move_toward(self, pos: tuple[float, float], tx: float, ty: float) -> Action:
        dx, dy = tx - pos[0], ty - pos[1]
        distance = math.hypot(dx, dy)
        if distance < 1e-9:
            return Action.rest()
        ux, uy = dx / distance, dy / distance
        step = min(self.max_move, distance)
        nx, ny = pos[0] + ux * step, pos[1] + uy * step
        if self._inside_hazard(nx, ny):
            for sgn in (1.0, -1.0):  # try +-90 deg detours
                rx, ry = -uy * sgn, ux * sgn
                bx, by = pos[0] + rx * step, pos[1] + ry * step
                if not self._inside_hazard(bx, by):
                    ux, uy, nx, ny = rx, ry, bx, by
                    break
        self.heading = (ux, uy)
        self.intended = step
        return Action.move(nx - pos[0], ny - pos[1])

    def _flee(self, pos: tuple[float, float], threat: tuple[float, float]) -> Action:
        dx, dy = pos[0] - threat[0], pos[1] - threat[1]
        distance = math.hypot(dx, dy) or 1.0
        ux, uy = dx / distance, dy / distance
        step = self.max_move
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

    # -- decision branches ------------------------------------------------
    def _update_blocked(self, obs: Observation) -> None:
        if self.prev_pos is not None and self.intended > 0:
            moved = _dist(self.prev_pos[0], self.prev_pos[1],
                          obs.position[0], obs.position[1])
            self.blocked = moved < 0.5 * self.intended
        else:
            self.blocked = False
        self.prev_pos = obs.position

    def _wander(self, pos: tuple[float, float]) -> Action:
        if self.blocked:
            self.heading = (-self.heading[1], self.heading[0])
        ux, uy = self.heading
        step = self.max_move
        nx = min(20.0, max(0.0, pos[0] + ux * step))
        ny = min(20.0, max(0.0, pos[1] + uy * step))
        self.intended = step
        self.census["wander_move"] += 1
        return Action.move(nx - pos[0], ny - pos[1])

    def _frontier_target(self, pos: tuple[float, float]) -> tuple[float, float] | None:
        best = None
        cols = int(20.0 / CELL)
        for i in range(cols):
            for j in range(cols):
                if (i, j) in self.visited:
                    continue
                cx, cy = i * CELL + CELL / 2.0, j * CELL + CELL / 2.0
                d = _dist(pos[0], pos[1], cx, cy)
                if best is None or d < best[0]:
                    best = (d, cx, cy)
        return None if best is None else (best[1], best[2])

    def act(self, obs: Observation) -> Action:
        self._update_memory(obs)
        self._update_blocked(obs)
        pos = obs.position
        energy = obs.energy

        # 1) flee a VISIBLE hazard ONLY when integrity is critical
        #    (damage is cheap vs starvation; docs/91 amendment). Normal hazard
        #    avoidance is handled by the movement detour's landing check.
        if obs.integrity <= INTEGRITY_FLEE:
            threat = None
            for e in obs.visible_hazards:
                m = self.hazards.get(e.entity_id)
                hx, hy = (m[0], m[1]) if m is not None else (e.x, e.y)
                d = _dist(pos[0], pos[1], hx, hy)
                if d <= self.interaction + self.max_move and (
                        threat is None or d < threat[0]):
                    threat = (d, hx, hy)
            if threat is not None:
                self.census["flee"] += 1
                return self._flee(pos, (threat[1], threat[2]))

        # 2) forage a visible resource whose estimate says we are on it
        best_forage = None
        for e in obs.visible_resources:
            m = self.resources.get(e.entity_id)
            if m is None:
                continue
            d = _dist(pos[0], pos[1], m[0], m[1])
            gain = min(m[3], self.cfg.forage_energy_gain, self.cfg.max_energy - energy)
            if d <= FORAGE_EST_DIST and gain >= MIN_GAIN:
                if best_forage is None or d < best_forage[0]:
                    best_forage = (d, e.entity_id)
        if best_forage is not None:
            self.intended = 0.0
            self.census["forage_visible"] += 1
            return Action.forage()

        # 3) travel to the best known resource (net gain minus travel cost)
        candidates = []
        for rid, m in self.resources.items():
            if rid in self.depleted:
                continue
            d = _dist(pos[0], pos[1], m[0], m[1])
            steps = math.ceil(d / self.max_move)
            gain = min(m[3], self.cfg.forage_energy_gain, self.cfg.max_energy - energy)
            value = gain - steps * self.step_cost
            if value > 0 and steps * self.step_cost < energy - ENERGY_BUFFER:
                candidates.append((-value, d, rid))
        if candidates:
            candidates.sort()
            rid = candidates[0][2]
            m = self.resources[rid]
            if rid in self.last_visible:
                self.census["target_visible"] += 1
            else:
                self.census["target_memory"] += 1  # the fire gate
            return self._move_toward(pos, m[0], m[1])

        # 3.5) tank is full but there is known food within the return radius
        #      theta: resting (1.0/step) is cheaper than exploring (2.5/step).
        #      theta is one of the two axes the docs/93 learner can choose.
        for rid, m in self.resources.items():
            if rid in self.depleted:
                continue
            d = _dist(pos[0], pos[1], m[0], m[1])
            if d <= self.theta:
                self.intended = 0.0
                self.census["rest"] += 1
                return Action.rest()

        # 4) no reachable food to return to: search for new resources.
        #    Exploration must leave enough energy to reach the frontier AND
        #    return to the nearest known food, or it strands the agent.
        nearest_food_d = min(
            (_dist(pos[0], pos[1], m[0], m[1])
             for rid, m in self.resources.items() if rid not in self.depleted),
            default=None,
        )
        if self.mode == "coverage":
            target = self._frontier_target(pos)
            if target is not None:
                steps = math.ceil(_dist(pos[0], pos[1], target[0], target[1]) / self.max_move)
                cost = steps * self.step_cost
                back = (nearest_food_d / self.max_move) * self.step_cost if nearest_food_d else 0.0
                if cost + back < energy - ENERGY_BUFFER:
                    self.census["coverage_move"] += 1
                    return self._move_toward(pos, target[0], target[1])
        else:
            return self._wander(pos)

        # 5) nothing worth reaching and nothing affordable to explore: rest
        self.intended = 0.0
        self.census["rest"] += 1
        return Action.rest()


def build_arm(arm: str, config):
    if arm == "reflex":
        return ReflexController(max_move=config.max_move_distance,
                                interaction_radius=config.interaction_radius)
    if arm == "mem_greedy":
        return StructuralAgent(config, mode="wander", theta=10.0, name="mem_greedy")
    if arm == "mem_scan":
        return StructuralAgent(config, mode="coverage", theta=10.0, name="mem_scan")
    raise ValueError(f"unknown structural arm: {arm}")


def run_structural(mode: str, theta: float, seed: int) -> dict:
    """docs/93: run one structural agent with an explicit (mode, theta) arm."""
    cfg = perturbed_world(CONDITION, seed)
    env = ViabilityEnv(cfg)
    agent = StructuralAgent(cfg, mode=mode, theta=theta, name=f"{mode}_{theta:g}")
    agent.reset()
    obs = env.reset()
    for _ in range(HORIZON):
        action = agent.act(obs)
        result = env.step(action)
        obs = result.observation
        if result.done:
            break
    return {"seed": seed, "steps": obs.step, "survived": obs.alive,
            "energy": obs.energy, "integrity": obs.integrity}


def run_arm(arm: str, seed: int) -> dict:
    cfg = perturbed_world(CONDITION, seed)
    env = ViabilityEnv(cfg)
    if arm == "oracle":
        out = oracle_episode(env)  # registered cheating ceiling (docs/90)
        out["seed"] = seed
        return out
    agent = build_arm(arm, cfg)
    agent.reset()
    obs = env.reset()
    for _ in range(HORIZON):
        action = agent.act(obs)
        result = env.step(action)
        obs = result.observation
        if result.done:
            break
    out = {"seed": seed, "steps": obs.step, "survived": obs.alive,
           "energy": obs.energy, "integrity": obs.integrity}
    if isinstance(agent, StructuralAgent):
        out["known_resources"] = len(agent.resources)
        out["known_hazards"] = len(agent.hazards)
        out["cells_visited"] = len(agent.visited) if agent.mode == "coverage" else None
        out["census"] = dict(agent.census)
    return out


def three_state(ci: tuple[float, float]) -> str:
    if ci[0] > 0:
        return "pass"
    if ci[1] < 0:
        return "confirmed_failure"
    return "indeterminate"


def paired_cell(a: list[float], b: list[float]) -> dict:
    diffs = [x - y for x, y in zip(a, b)]
    ci = paired_bootstrap_ci(diffs)
    return {"mean_diff": statistics.fmean(diffs), "ci95": [ci[0], ci[1]],
            "sd": statistics.stdev(diffs) if len(diffs) > 1 else 0.0,
            "three_state": three_state(ci)}


def analyse(results: dict[str, list[dict]]) -> dict:
    steps = {arm: [r["steps"] for r in results[arm]] for arm in ARMS}
    surv = {arm: [1.0 if r["survived"] else 0.0 for r in results[arm]] for arm in ARMS}
    comparisons = {}
    for hi, lo in (("mem_scan", "reflex"), ("mem_greedy", "reflex"),
                   ("mem_scan", "mem_greedy"), ("oracle", "mem_scan")):
        comparisons[f"{hi}_vs_{lo}"] = {
            "steps": paired_cell(steps[hi], steps[lo]),
            "survived": paired_cell(surv[hi], surv[lo]),
        }
    s_or = statistics.fmean(surv["oracle"])
    s_rf = statistics.fmean(surv["reflex"])
    s_sc = statistics.fmean(surv["mem_scan"])
    denom = s_or - s_rf
    if denom < 0.1:
        recovery = {"value": None, "band": "undefined (denominator < 0.1)"}
    else:
        r = (s_sc - s_rf) / denom
        band = ("majority (>=0.5)" if r >= 0.5
                else "partial (0.2-0.5)" if r >= 0.2
                else "insufficient (<0.2)")
        recovery = {"value": r, "band": band}
    step_state = comparisons["mem_scan_vs_reflex"]["steps"]["three_state"]
    surv_state = comparisons["mem_scan_vs_reflex"]["survived"]["three_state"]
    headline = (step_state == "pass"
                and surv_state in ("pass", "indeterminate")
                and (recovery["value"] is not None and recovery["value"] >= 0.2))
    return {"survival": {arm: statistics.fmean(surv[arm]) for arm in ARMS},
            "mean_steps": {arm: statistics.fmean(steps[arm]) for arm in ARMS},
            "max_steps": {arm: max(steps[arm]) for arm in ARMS},
            "comparisons": comparisons,
            "recovery_fraction": recovery,
            "headline_structure_beats_data": bool(headline)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("dev", "formal"), required=True)
    args = ap.parse_args()
    band = list(DEV_BAND if args.mode == "dev" else FORMAL_BAND)

    results: dict[str, list[dict]] = {}
    for arm in ARMS:
        results[arm] = [run_arm(arm, seed) for seed in band]
        surv = sum(r["survived"] for r in results[arm])
        mean = statistics.fmean(r["steps"] for r in results[arm])
        print(f"=== {arm} === surv={surv}/{len(band)} "
              f"({surv / len(band):.3f}) steps={mean:.1f}", flush=True)

    fire = {arm: sum(r.get("census", {}).get("target_memory", 0) for r in results[arm])
            for arm in ("mem_greedy", "mem_scan")}
    print(f"fire gate target_memory: {fire}", flush=True)

    if args.mode == "formal":
        oracle_surv = sum(r["survived"] for r in results["oracle"])
        assert oracle_surv == ORACLE_EXPECTED_SURVIVED, (
            f"oracle drifted: {oracle_surv} != {ORACLE_EXPECTED_SURVIVED} "
            "(docs/90 registered ceiling) — stop, do not interpret")
        assert all(v > 0 for v in fire.values()), f"fire gate failed: {fire}"

    report = {"what": f"docs/91 p_vision structural arms ({args.mode} band)",
              "mode": args.mode, "condition": CONDITION, "horizon": HORIZON,
              "seed_band": [band[0], band[-1]], "n": len(band),
              "summary": analyse(results),
              "per_seed": {arm: results[arm] for arm in ARMS}}
    out = RESULTS_DIR / (f"pvision_structure_{args.mode}.json")
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    print(f"wrote {out.name}")
    if args.mode == "formal":
        s = report["summary"]
        print(json.dumps({"survival": s["survival"],
                          "recovery": s["recovery_fraction"],
                          "headline": s["headline_structure_beats_data"]},
                         ensure_ascii=False, indent=2))
    return 0


RESULTS_DIR = ROOT / "results"

if __name__ == "__main__":
    raise SystemExit(main())
