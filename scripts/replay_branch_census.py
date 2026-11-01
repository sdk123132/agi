"""docs/52 mechanism branch census: replay an existing memory-arm eval life
by life against its own logged action sequences, counting desired_index
branches.

Diagnostic tool (docs/52 — 诊断性工具任务，不产生登记判据). For every life of
an existing neural_eval run directory (default: the h1b5 w5_g2 memory arm on
p_dynamics, seeds 979600-979679) it:

1. rebuilds the world from (condition, seed) — the perturbation families are
   pure derivations of make_world(seed) with no RNG of their own, and the
   env's sensor noise is keyed by (seed, entity, step), so the world is
   bit-identical to the original run;
2. rebuilds the agent from the same checkpoint and exactly the behavior
   parameters recorded in that run's summary protocol block (refusing to run
   on any mismatch — memory parameters are behavior, never weights);
3. re-executes the life through run_episode with a proxy controller that
   delegates every act() to the real agent and compares the returned
   action.to_dict() against the k-th logged step action — exact equality.
   ACCEPTANCE LINE (docs/52): any mismatch fails the census;
4. reads SpatialMemory's seven branch counters after the life (per-life
   state: NeuralIndividual.reset() -> SpatialMemory.clear() ->
   reset_branch_counters(), the docs/44 P0 lesson) and records them.

The counters are pure observation (integer increments beside the returns,
never read by any decision, never touching the random stream), so the
replayed behavior equals the logged behavior — that identity is the proof the
instrumentation had no behavioral effect.

Writes results/h1b5_branch_census.json: per-life branch counts + aggregate
composition with the counting semantics spelled out (口径注释).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.episode import make_world, run_episode  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.neural.individual import NeuralIndividual  # noqa: E402
from viability_agi.perturbations import get_family, perturbed_world, seed_band  # noqa: E402

# The seven docs/52 counters plus the two docs/58 wander-fallback split
# counters, in memory.py's own naming.
COUNTERS = (
    "branch_visible_food_direct",
    "branch_affordable_called",
    "branch_rejected_cost",
    "branch_rejected_confidence",
    "branch_memory_target_executed",
    "branch_rest_fallback",
    "branch_wander_fallback",
    "branch_wander_memory_guided",
    "branch_wander_blind",
)
# The four mutually exclusive outcome branches: every desired_index call
# increments exactly one of them.
OUTCOME_COUNTERS = (
    "branch_visible_food_direct",
    "branch_memory_target_executed",
    "branch_rest_fallback",
    "branch_wander_fallback",
)

# Cap the recorded mismatch details so a divergent run cannot flood the JSON.
MISMATCH_DETAIL_CAP = 20


class LifeMismatch(Exception):
    """A replayed act disagrees with the logged action sequence."""

    def __init__(self, detail: dict):
        super().__init__(f"seed {detail['seed']} step {detail['step_index']}")
        self.detail = detail


class ActionSequenceProbe:
    """Controller proxy: delegates everything to the real agent, and compares
    each act() result against the k-th logged step action (exact dict
    equality on {kind, dx, dy}). run_episode touches only act/reset/learn and
    reads .name/.version through getattr — __getattr__ delegates all of it."""

    def __init__(self, agent: NeuralIndividual, logged_actions: list[dict], seed: int):
        self._agent = agent
        self._logged = logged_actions
        self._seed = seed
        self._index = 0

    def __getattr__(self, name: str):
        return getattr(self._agent, name)

    def reset(self) -> None:
        self._index = 0
        self._agent.reset()

    def act(self, observation):
        action = self._agent.act(observation)
        k = self._index
        self._index += 1
        if k >= len(self._logged):
            raise LifeMismatch({
                "seed": self._seed,
                "step_index": k,
                "expected": None,
                "actual": action.to_dict(),
                "reason": "replay produced more acts than the log has steps",
            })
        actual = action.to_dict()
        if actual != self._logged[k]:
            raise LifeMismatch({
                "seed": self._seed,
                "step_index": k,
                "expected": self._logged[k],
                "actual": actual,
                "reason": "action differs from the logged action at this step",
            })
        return action


def read_counters(memory) -> dict[str, int]:
    return {name: int(getattr(memory, name)) for name in COUNTERS}


def load_logged_life(log_path: Path, seed: int) -> tuple[list[dict], bool]:
    """Verify the log's hash chain and return (ordered step actions, final
    alive flag) — the replay's comparison target."""
    log = JsonlEventLog(log_path)
    if not log.verify():
        raise SystemExit(f"log hash chain verification failed: {log_path}")
    records = log.read()
    resets = [r for r in records if r["event_type"] == "reset"]
    steps = [r for r in records if r["event_type"] == "step"]
    if len(resets) != 1 or resets[0]["payload"].get("world_seed") != seed:
        raise SystemExit(f"unexpected reset payload in {log_path}")
    if not steps:
        raise SystemExit(f"no step events in {log_path}")
    return [r["payload"]["action"] for r in steps], bool(steps[-1]["payload"]["observation"]["alive"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--eval-dir", default="results/neval_h1b5_w5_g2_s979000")
    parser.add_argument("--checkpoint", default=None, help="default: the checkpoint recorded in the eval summary protocol")
    parser.add_argument("--condition", default="p_dynamics")
    parser.add_argument("--device", default="cuda:2", help="default: the device the original run used (cuda:2)")
    parser.add_argument("--out", default="results/h1b5_branch_census.json")
    parser.add_argument("--limit", type=int, default=None, help="smoke: only the first N lives (full band otherwise)")
    args = parser.parse_args()

    eval_dir = Path(args.eval_dir)
    summary_path = eval_dir / "summary.json"
    if not summary_path.exists():
        raise SystemExit(f"missing eval summary: {summary_path}")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    protocol = summary["protocol"]

    # -- refuse to replay anything but the recorded protocol --------------
    if protocol["proposal_source"] != "memory":
        raise SystemExit(f"census targets the memory arm, not {protocol['proposal_source']!r}")
    if protocol["conditions"] != [args.condition]:
        raise SystemExit(f"protocol conditions {protocol['conditions']} != [{args.condition!r}]")
    if protocol["policy"] != "constraint" or protocol.get("no_memory"):
        raise SystemExit("census requires the registered constraint veto path")
    if protocol.get("veto_gate_threshold") is not None or protocol.get("bucket_gate_ratio") is not None:
        raise SystemExit("census requires the registered always-veto state (no gates)")
    memory_params = protocol["memory"]
    checkpoint = args.checkpoint or protocol["checkpoint"]
    n = protocol["n_per_condition"]
    horizon = protocol["horizon"]
    offset = protocol["seed_offset"]

    get_family(args.condition)  # refuse unknown conditions before anything runs
    band = list(seed_band(args.condition))[:n]
    seeds = [seed + offset for seed in band]
    if args.limit is not None:
        seeds = seeds[: args.limit]

    # -- rebuild the agent exactly as neural_eval.main did ----------------
    agent = NeuralIndividual.load_checkpoint(
        checkpoint,
        device=args.device,
        memory_tau=memory_params["tau"],
        trip_gate=memory_params["trip_gate"],
        trip_margin=memory_params["trip_margin"],
        trip_confidence=memory_params["trip_confidence"],
        walk_cost_per_unit=memory_params["walk_cost_per_unit"],
    )
    agent.freeze()
    agent.proposal_source = "memory"
    agent.veto_enabled = True
    agent.veto_gate_threshold = None
    agent.bucket_gate_ratio = None
    # docs/58 (queue 2): the wander-memory arm records its switch in the
    # protocol block; arm it exactly as neural_eval.main did, so the replay
    # reproduces the logged behavior. Absent key = registered flag-off default.
    if protocol.get("wander_memory"):
        agent.memory.wander_memory = True
    if agent.act_mode != "constraint" or not agent.use_memory:
        raise SystemExit(f"checkpoint state unusable for the census: act_mode={agent.act_mode!r} use_memory={agent.use_memory}")
    # The reconstruction is only valid if the memory behavior parameters the
    # checkpoint loader produced equal the protocol's recorded values.
    for name, value in (
        ("decay_tau", memory_params["tau"]),
        ("trip_gate", memory_params["trip_gate"]),
        ("trip_margin", memory_params["trip_margin"]),
        ("trip_confidence", memory_params["trip_confidence"]),
        ("walk_cost_per_unit", memory_params["walk_cost_per_unit"]),
    ):
        actual = getattr(agent.memory, name)
        if actual != value:
            raise SystemExit(f"memory parameter mismatch: {name} {actual} != protocol {value}")

    checkpoint_sha = hashlib.sha256(Path(checkpoint).read_bytes()).hexdigest()

    per_life = []
    mismatches: list[dict] = []
    lives_matched = 0
    lives_consistent = 0  # steps + survival also agree with the log
    acts_compared = 0
    for seed in seeds:
        log_path = eval_dir / f"{args.condition}_{seed}.jsonl"
        if not log_path.exists():
            raise SystemExit(f"missing life log: {log_path}")
        logged_actions, logged_final_alive = load_logged_life(log_path, seed)
        if args.condition == "clean":
            config = make_world(seed)
        else:
            config = perturbed_world(args.condition, seed)
        probe = ActionSequenceProbe(agent, logged_actions, seed)
        life = {
            "seed": seed,
            "logged_steps": len(logged_actions),
            "actions_matched": False,
            "steps_survival_matched": False,
            "branch_counts": None,
        }
        try:
            result = run_episode(
                ViabilityEnv(config), probe, horizon, None, perturbation=args.condition
            )
        except LifeMismatch as exc:
            mismatches.append(exc.detail)
            life["mismatch"] = exc.detail
            per_life.append(life)
            print(f"seed {seed}: ACTION MISMATCH at step {exc.detail['step_index']}", flush=True)
            continue
        # Episode-level identity beyond per-act actions: same length, same fate.
        length_ok = result.steps == len(logged_actions)
        fate_ok = bool(result.survived) == logged_final_alive
        life["steps_survival_matched"] = bool(length_ok and fate_ok)
        if not length_ok:
            mismatches.append({
                "seed": seed, "step_index": None,
                "expected_steps": len(logged_actions), "actual_steps": result.steps,
                "reason": "episode length differs from the log",
            })
        if not fate_ok:
            mismatches.append({
                "seed": seed, "step_index": None,
                "expected_survived": logged_final_alive, "actual_survived": bool(result.survived),
                "reason": "survival outcome differs from the log",
            })
        if length_ok and fate_ok:
            lives_consistent += 1
        acts_compared += result.steps
        # Branch counters: per-life state wiped by the per-life reset inside
        # run_episode (docs/44 P0), so the values now are THIS life's counts.
        counts = read_counters(agent.memory)
        # Census-integrity invariants (docs/44 P0 detector): if a counter
        # leaked across lives these would fail — outcome branches are mutually
        # exclusive and cover every desired_index call, and every
        # affordable_meal call ends in one of the three non-visible outcomes.
        outcome_sum = sum(counts[name] for name in OUTCOME_COUNTERS)
        if outcome_sum != result.steps:
            raise SystemExit(
                f"census integrity failure at seed {seed}: outcome branches sum "
                f"to {outcome_sum} != {result.steps} acts (counter reset leak?)"
            )
        if counts["branch_affordable_called"] != (
            counts["branch_memory_target_executed"]
            + counts["branch_rest_fallback"]
            + counts["branch_wander_fallback"]
        ):
            raise SystemExit(
                f"census integrity failure at seed {seed}: branch_affordable_called "
                f"!= memory_target + rest + wander"
            )
        if protocol.get("wander_memory") and counts["branch_wander_memory_guided"] + counts[
            "branch_wander_blind"
        ] != counts["branch_wander_fallback"]:
            raise SystemExit(
                f"census integrity failure at seed {seed}: guided + blind != "
                f"wander_fallback (docs/58 partition invariant)"
            )
        life["actions_matched"] = True
        life["steps"] = result.steps
        life["survived"] = bool(result.survived)
        life["branch_counts"] = counts
        lives_matched += 1
        per_life.append(life)
        print(
            f"seed {seed}: {result.steps} acts matched, "
            f"visible={counts['branch_visible_food_direct']} "
            f"affordable_called={counts['branch_affordable_called']}",
            flush=True,
        )

    totals = {name: sum(life["branch_counts"][name] for life in per_life if life["branch_counts"]) for name in COUNTERS}
    desired_index_calls = sum(totals[name] for name in OUTCOME_COUNTERS)
    shares = (
        {name: totals[name] / desired_index_calls for name in OUTCOME_COUNTERS}
        if desired_index_calls
        else {}
    )
    all_match = lives_matched == len(seeds) and not mismatches

    original_condition = next(
        (c for c in summary["conditions"] if c["condition"] == args.condition), None
    )
    census = {
        "census": "h1b5_branch_census (docs/52 机制分支重放诊断 — 诊断性工具任务，不产生登记判据)",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "methodology": {
            "acceptance_criterion": (
                "逐位行为不变：重放的每一步动作 action.to_dict() 与既有日志第 k 个 "
                "step 事件的 payload.action 精确相等（kind 字符串 + dx/dy 浮点全等），"
                "且每条生命的步数与存活结局与日志一致；任何不一致即失败"
            ),
            "counting_semantics": {
                "outcome_branches": (
                    "branch_visible_food_direct / branch_memory_target_executed / "
                    "branch_rest_fallback / branch_wander_fallback 互斥，每次 "
                    "desired_index 调用恰好落入其一（每调用一次计数）"
                ),
                "branch_affordable_called": (
                    "desired_index 到达 affordable_meal 的调用次数 = "
                    "memory_target_executed + rest_fallback + wander_fallback"
                ),
                "branch_rejected_cost": (
                    "affordable_meal 内逐候选的非互斥原因计数：remaining > "
                    "trip_gate*trip_cost + trip_margin 不成立的被评估候选数；"
                    "一个候选可同时计入 cost 与 confidence 两侧；因 "
                    "nearest-so-far 排序被 continue 跳过的候选未评估、不计数"
                ),
                "branch_rejected_confidence": (
                    "affordable_meal 内逐候选的非互斥原因计数：confidence >= "
                    "trip_confidence 不成立的被评估候选数"
                ),
                "per_life_unit": (
                    "每生命独立计数：run_episode 开头的 controller.reset() -> "
                    "SpatialMemory.clear() -> reset_branch_counters() 清零 "
                    "(docs/44 P0 教训——新状态必须进 reset)，生命结束时读取即该生命计数"
                ),
                "non_behavior_proof": (
                    "计数器为纯整数自增，不进入任何决策读路径、不触碰随机流；"
                    "无行为影响的证据 = 本文件 acceptance 块的逐位动作一致"
                ),
            },
            "device": args.device,
            "world_reconstruction": (
                "perturbed_world(condition, seed)（纯派生，无独立 RNG）；传感器噪声按 "
                "(seed, entity, step) 键控，episode 逐位可复现"
            ),
        },
        "source": {
            "eval_dir": str(eval_dir),
            "checkpoint": checkpoint,
            "checkpoint_sha256": checkpoint_sha,
            "condition": args.condition,
            "seed_offset": offset,
            "seed_band": [seeds[0], seeds[-1]] if seeds else [],
            "n_lives": len(seeds),
            "horizon": horizon,
            "memory_params": memory_params,
            "original_summary_condition": original_condition,
        },
        "acceptance": {
            "criterion": "per-act action.to_dict() exact equality vs logged JSONL step events (+ per-life steps & survival)",
            "lives_total": len(seeds),
            "lives_matched": lives_matched,
            "lives_steps_survival_consistent": lives_consistent,
            "acts_compared": acts_compared,
            "all_match": all_match,
            "mismatches": mismatches[:MISMATCH_DETAIL_CAP],
        },
        "per_life": per_life,
        "aggregate": {
            "desired_index_calls": desired_index_calls,
            "branch_counts": totals,
            "shares_of_calls": shares,
            "replayed_survived": sum(1 for life in per_life if life.get("survived")),
            "affordable_diagnostics": {
                "called": totals["branch_affordable_called"],
                "share_of_calls": (
                    totals["branch_affordable_called"] / desired_index_calls
                    if desired_index_calls else 0.0
                ),
                "rejected_cost": totals["branch_rejected_cost"],
                "rejected_confidence": totals["branch_rejected_confidence"],
                "note": "rejected_* 为候选级非互斥原因计数，不与 called 同单位",
            },
        },
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(census, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"census written: {out_path} — lives {lives_matched}/{len(seeds)} matched, "
        f"acts {acts_compared}, visible_food share {shares.get('branch_visible_food_direct')}",
        flush=True,
    )
    if not all_match:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
