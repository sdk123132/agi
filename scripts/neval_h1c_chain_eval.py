"""docs/60 H1c incremental chain four-arm formal comparison: T / TW / TWF / A'.

Registered protocol (docs/60_H1c增量链T-TW-TWF-Aprime预注册.md, status 已登记
正式比较). Neural individual, checkpoint v0.5, WM veto on, memory on, all
lives horizon 300.

Arms (docs/60 §1):

* ``--arm t``      — pure ``table_reflex`` proposals + WM veto (the calibrated
  fast layer; the docs/57 BASE configuration, no new code).
* ``--arm tw``     — ``t_mem`` proposals (docs/60 §4-1): observation
  ``visible_resources`` empty AND ``memory.wander_heading(P)`` not None →
  memory sector move (the docs/58 guided-wander heading); otherwise
  ``table_reflex.act``. The WM veto is unchanged.
* ``--arm twf``    — TW + cross-world FEMA-rel veto (exact ``EpisodeKey``
  match + ``damage_ge_safe``, coordinate-free — docs/53 §裁决 compliance).
  Two modes: ``--mode train`` runs the TWF arm's OWN behaviour (t_mem, FEMA
  hook inert) in the TRAINING worlds (seeds 986000-986899, horizon 300,
  JSONL archived) and mines damage-family atoms; ``--mode target`` runs the
  paired target lives (seeds 988000-988899) under the FEMA-rel vetoer built
  from those atoms. Vetoed proposal → REST (v1 fallback, docs/57 §2).
* ``--arm aprime`` — the zero-learning ``ReflexController`` (agents.py,
  frozen) on the SAME target worlds: the A′ runner mirror of
  ``scripts/areflect_cross_world_eval.py`` (construction verbatim; chain
  verify + replay per life; no neural stack, no memory).

World construction (docs/60 §4, the probe mirror): ``ViabilityEnv(
perturbed_world("p_hazard", seed))`` — the exact target-path construction of
``scripts/episodic_cross_world_v4_ablation.py::run_life_ablated``. Training
worlds use the same constructor with the training seed band.

Seeds (docs/60 §2, registered bands): train 986000-986899 (TWF training
lives only), target 988000-988899 (all arms, 900 worlds paired per seed).
Any ``--seed-start``/``--train-seed-start`` override that overlaps a
registered band without being exactly that band is refused (zero-consumption
discipline); dev smoke must use the unregistered 989000+ band.

The atom mining / atom serialization / FEMA-rel vetoer code is imported from
the audited docs/57 pilot implementation (``scripts/neval_xplant_eval.py`` —
``mine_atoms``/``write_atom_files``/``load_atom_payload``/``build_vetoer``/
``body_key_for``/``load_memory_config``), never re-implemented here.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.episodic_action_engagement_probe import damage_event_count  # noqa: E402
from scripts.episodic_cross_world_v4_ablation import (  # noqa: E402
    perturbed_world as probe_perturbed_world,
)
from scripts.neval_xplant_eval import (  # noqa: E402
    CONDITION as XPLANT_CONDITION,
    FEMA_VETO_RULE,
    body_key_for,
    build_vetoer,
    load_atom_payload,
    load_memory_config,
    mine_atoms,
    write_atom_files,
)
from viability_agi.agents import ReflexController  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.episodic_projector import _nearest  # noqa: E402
from viability_agi.episode import run_episode  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.neural.encoding import encode_observation  # noqa: E402
from viability_agi.neural.individual import NeuralIndividual  # noqa: E402
from viability_agi.neural.reflex import REST_INDEX  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402
from viability_agi.replay import replay  # noqa: E402

CONDITION = "p_hazard"
if CONDITION != XPLANT_CONDITION:
    raise SystemExit("condition drift vs the imported xplant atom code")

TRAIN_SEED_BASE = 986_000
TARGET_SEED_BASE = 988_000
TRAIN_SEED_END = 986_899  # registered band, docs/60 §2
TARGET_SEED_END = 988_899
DEFAULT_CHECKPOINT = "results/neural_train_mlp_v5/life.json"
ARMS = ("t", "tw", "twf", "aprime")
NEURAL_ARMS = ("t", "tw", "twf")
ARM_PROPOSAL_SOURCES = {"t": "table_reflex", "tw": "t_mem", "twf": "t_mem"}
ARM_IDS = {"t": "h1c_chain_t", "tw": "h1c_chain_tw", "twf": "h1c_chain_twf", "aprime": "h1c_chain_aprime"}


def check_seed_band(seed_start: int, count: int, label: str) -> None:
    """docs/60 §2 zero-consumption discipline: a seed range may touch a
    registered band only by being exactly that band (the formal runs); dev
    overrides must stay outside both registered bands entirely."""
    end = seed_start + count - 1
    for lo, hi in ((TRAIN_SEED_BASE, TRAIN_SEED_END), (TARGET_SEED_BASE, TARGET_SEED_END)):
        if seed_start <= hi and end >= lo:
            if (seed_start, end) != (lo, hi):
                raise SystemExit(
                    f"{label} seed range {seed_start}-{end} overlaps the registered "
                    f"docs/60 band {lo}-{hi} without being exactly it — refused "
                    "(zero-consumption discipline, docs/60 §2)"
                )


class ChainAgent(NeuralIndividual):
    """``NeuralIndividual`` + the docs/60 TWF cross-world FEMA-rel hook.

    With ``fema_vetoer is None`` the override defers to the frozen method
    before touching any state — bit-for-bit ``NeuralIndividual`` (the T and
    TW arms, and the TWF training lives, run exactly the frozen dispatch).
    With a vetoer armed, the ``proposal_source`` proposal is computed exactly
    once per step (memoized: the ``ReflexController`` is stateful and the
    memory read is per-step state — both must see each observation exactly
    once), the FEMA query/vote runs when a hazard is visible (no visible
    hazard → the memory abstains entirely, the frozen FemaActionAdapter
    convention), and a vetoed proposal returns REST without consulting the WM
    (docs/57 §2 v1 fallback); a non-vetoed step continues through the frozen
    method on the same memoized proposal."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fema_vetoer = None
        self.fema_veto_events: tuple[dict, ...] = ()
        self.fema_query_count = 0
        self._proposal_memo: int | None = None
        self._proposal_memo_active = False

    def _proposal_index(self, observation, encoded) -> int:
        if self._proposal_memo_active:
            return self._proposal_memo
        return super()._proposal_index(observation, encoded)

    def constrained_choice_index(self, observation) -> int:
        if self.fema_vetoer is None:
            return super().constrained_choice_index(observation)
        encoded = np.asarray(encode_observation(observation))
        self._proposal_memo = super()._proposal_index(observation, encoded)
        self._proposal_memo_active = True
        try:
            hazard = _nearest(observation, observation.visible_hazards)
            if hazard is not None:
                self.fema_query_count += 1
                vetoed, info = self.fema_vetoer.decide(
                    observation, self.actions[self._proposal_memo], hazard
                )
                if vetoed:
                    self.fema_veto_events = (
                        *self.fema_veto_events,
                        {"step": int(observation.step), **info},
                    )
                    return REST_INDEX
            return super().constrained_choice_index(observation)
        finally:
            self._proposal_memo_active = False


# ---------------------------------------------------------------------------
# Neural arms (t / tw / twf)
# ---------------------------------------------------------------------------


def run_neural_lives(
    agent: ChainAgent,
    mode: str,
    arm: str,
    seeds: list[int],
    seed_start: int,
    train_seed_start: int,
    out: Path,
    atoms_dir: Path | None,
    horizon: int,
    memory_config,
) -> list[dict]:
    out.mkdir(parents=True, exist_ok=True)
    lines: list[dict] = []
    veto_lines: list[dict] = []
    for index, seed in enumerate(seeds):
        config = perturbed_world(CONDITION, seed)
        agent.set_table_reflex(config.max_move_distance, config.interaction_radius)
        vetoer = None
        train_seed = None
        if mode == "target" and arm == "twf":
            train_seed = train_seed_start + (seed - seed_start)
            payload = load_atom_payload(atoms_dir, "rel", train_seed)
            vetoer = build_vetoer("rel", payload, body_key_for(config), memory_config)
        agent.fema_vetoer = vetoer
        agent.fema_veto_events = ()
        agent.fema_query_count = 0
        log_path = out / f"{CONDITION}_{seed}.jsonl"
        log = JsonlEventLog(log_path, agent_id=log_path.stem)
        result = run_episode(ViabilityEnv(config), agent, horizon, log, perturbation=CONDITION)
        if not log.verify():
            raise SystemExit(f"ledger failed verification: {log_path}")
        line = {
            "arm": arm,
            "mode": mode,
            "seed": seed,
            "condition": CONDITION,
            "steps": int(result.steps),
            "survived": bool(result.survived),
            "damage_taken": float(result.damage_taken),
            "energy": float(result.energy),
            "integrity": float(result.integrity),
            "resources_consumed": int(result.resources_consumed),
            "action_counts": dict(result.action_counts),
            "veto_count": len(agent.fema_veto_events),
            "fema_queries": agent.fema_query_count,
        }
        if train_seed is not None:
            line["train_seed"] = train_seed
        if mode == "train":
            life_body = body_key_for(config)
            line["atoms"] = write_atom_files(
                atoms_dir, seed, mine_atoms(log_path, life_body, memory_config), life_body, memory_config
            )
        lines.append(line)
        for event in agent.fema_veto_events:
            veto_lines.append({"target_seed": seed, "train_seed": train_seed, **event})
        agent.fema_vetoer = None
        agent.fema_veto_events = ()
        agent.fema_query_count = 0
        print(
            f"[{index + 1}/{len(seeds)}] seed {seed}: steps {line['steps']} "
            f"survived {line['survived']} vetoes {line['veto_count']}",
            flush=True,
        )
    with (out / "summary_lines.jsonl").open("w", encoding="utf-8") as handle:
        for line in lines:
            handle.write(json.dumps(line, ensure_ascii=False) + "\n")
    with (out / "vetoes.jsonl").open("w", encoding="utf-8") as handle:
        for event in veto_lines:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
    return lines


# ---------------------------------------------------------------------------
# A' arm (zero-learning ReflexController; areflect runner mirror)
# ---------------------------------------------------------------------------


def world_config_sha256(config) -> str:
    payload = json.dumps(dataclasses.asdict(config), ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def run_aprime_life(target_seed: int, horizon: int, out: Path) -> dict:
    """One A' life on target world ``target_seed`` — the areflect runner
    mirror: verbatim probe target construction, verbatim
    ``build_controller("reflex", config)`` controller construction, chain
    verification + replay per life (the docs/55 §4 hard gate)."""
    config = perturbed_world(CONDITION, target_seed)
    if world_config_sha256(config) != world_config_sha256(probe_perturbed_world(CONDITION, target_seed)):
        raise SystemExit(
            "A' world construction drifted from the probe's own imports "
            f"(seed {target_seed})"
        )
    env = ViabilityEnv(config)
    controller = ReflexController(
        max_move=config.max_move_distance,
        interaction_radius=config.interaction_radius,
    )
    path = out / f"{CONDITION}_{target_seed}.jsonl"
    log = JsonlEventLog(path, agent_id=path.stem)
    episode = run_episode(env, controller, horizon, log=log, perturbation=CONDITION)
    if not log.verify():
        raise SystemExit(f"ledger failed verification: {path}")
    replay_report = replay(path)
    if replay_report["mismatches"]:
        raise SystemExit(f"replay mismatches on {path}: {replay_report['mismatches']}")
    records = log.read()
    return {
        "arm": "aprime",
        "mode": "target",
        "seed": target_seed,
        "condition": CONDITION,
        "steps": int(episode.steps),
        "survived": bool(episode.survived),
        "damage_taken": float(episode.damage_taken),
        "energy": float(episode.energy),
        "integrity": float(episode.integrity),
        "resources_consumed": int(episode.resources_consumed),
        "action_counts": dict(episode.action_counts),
        "veto_count": 0,
        "fema_queries": 0,
        "damage_events": damage_event_count(records),
        "world_config_sha256": world_config_sha256(config),
        "controller": controller.name,
        "replayed": bool(replay_report["replayed"]),
    }


def run_aprime_lives(seeds: list[int], horizon: int, out: Path) -> list[dict]:
    out.mkdir(parents=True, exist_ok=True)
    lines = []
    for index, seed in enumerate(seeds):
        line = run_aprime_life(seed, horizon, out)
        lines.append(line)
        print(
            f"[{index + 1}/{len(seeds)}] seed {seed}: steps {line['steps']} "
            f"survived {line['survived']} replayed {line['replayed']}",
            flush=True,
        )
    with (out / "summary_lines.jsonl").open("w", encoding="utf-8") as handle:
        for line in lines:
            handle.write(json.dumps(line, ensure_ascii=False) + "\n")
    (out / "vetoes.jsonl").write_text("", encoding="utf-8")
    return lines


# ---------------------------------------------------------------------------
# Entry
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm", choices=ARMS, required=True)
    parser.add_argument("--mode", choices=["train", "target"], default=None,
                        help="TWF only: train = TWF behaviour in the training "
                        "band + atom mining; target = FEMA-rel vetoed lives")
    parser.add_argument("--seed-start", type=int, default=None,
                        help="override the seed base (dev smoke only; see "
                        "check_seed_band for the registered-band discipline)")
    parser.add_argument("--train-seed-start", type=int, default=None,
                        help="TWF target only: override the training-seed base")
    parser.add_argument("--seed-count", type=int, default=900)
    parser.add_argument("--atoms-dir", default="results/h1c_chain_atoms")
    parser.add_argument("--checkpoint", default=DEFAULT_CHECKPOINT)
    parser.add_argument("--horizon", type=int, default=300)
    parser.add_argument("--device", default="cuda" if __import__("torch").cuda.is_available() else "cpu")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    arm = args.arm
    mode = args.mode
    if arm == "twf":
        if mode not in ("train", "target"):
            raise SystemExit("--arm twf requires --mode train|target")
    else:
        if mode is not None:
            raise SystemExit("--mode is only valid for --arm twf")
        mode = "target"

    seed_start = args.seed_start
    if seed_start is None:
        seed_start = TRAIN_SEED_BASE if (arm == "twf" and mode == "train") else TARGET_SEED_BASE
    check_seed_band(seed_start, args.seed_count, f"arm {arm} {mode}")
    train_seed_start = args.train_seed_start
    if train_seed_start is None:
        train_seed_start = TRAIN_SEED_BASE
    else:
        check_seed_band(train_seed_start, args.seed_count, "train seeds")
    if mode == "target" and arm == "twf" and train_seed_start != seed_start - 2000:
        print(
            f"note: TWF pairing maps target seed s -> train seed "
            f"{train_seed_start} + (s - {seed_start}) (dev override)",
            flush=True,
        )

    seeds = list(range(seed_start, seed_start + args.seed_count))
    out = Path(args.out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"refusing to write into non-empty directory {out}")
    out.mkdir(parents=True, exist_ok=True)
    atoms_dir = Path(args.atoms_dir)

    memory_config = load_memory_config()
    if arm == "aprime":
        lines = run_aprime_lives(seeds, args.horizon, out)
        summary = {
            "protocol": {
                "registration": "docs/60_H1c增量链T-TW-TWF-Aprime预注册.md §1-§2 (正式比较)",
                "arm": "aprime",
                "arm_description": "zero-learning ReflexController (agents.py, frozen), "
                "no memory, no neural stack; areflect runner mirror with per-life "
                "chain verification and replay",
                "mode": "target",
                "condition": CONDITION,
                "seed_start": seed_start,
                "seed_count": args.seed_count,
                "seeds": [seeds[0], seeds[-1]],
                "horizon": args.horizon,
                "world_construction": "ViabilityEnv(perturbed_world('p_hazard', seed)) — "
                "probe target-path mirror, sha-checked per life against "
                "scripts.episodic_cross_world_v4_ablation's own perturbed_world",
                "controller_construction": "ReflexController(max_move=config.max_move_distance, "
                "interaction_radius=config.interaction_radius) — build_controller('reflex') path",
                "geometric_hazard_veto": False,
            },
            "lines": lines,
        }
    else:
        checkpoint_path = PROJECT_ROOT / args.checkpoint
        if not checkpoint_path.exists():
            raise SystemExit(f"checkpoint not found: {checkpoint_path}")
        checkpoint_sha = hashlib.sha256(checkpoint_path.read_bytes()).hexdigest()
        agent = ChainAgent.load_checkpoint(str(checkpoint_path), device=args.device)
        agent.freeze()
        agent.proposal_source = ARM_PROPOSAL_SOURCES[arm]
        if arm == "tw" and agent.fema_vetoer is not None:
            raise SystemExit("tw must run with the FEMA hook inert")
        lines = run_neural_lives(
            agent, mode, arm, seeds, seed_start, train_seed_start,
            out, atoms_dir if arm == "twf" else None, args.horizon, memory_config,
        )
        summary = {
            "protocol": {
                "registration": "docs/60_H1c增量链T-TW-TWF-Aprime预注册.md §1-§2 (正式比较)",
                "arm": arm,
                "mode": mode,
                "checkpoint": str(checkpoint_path.relative_to(PROJECT_ROOT)),
                "checkpoint_sha256": checkpoint_sha,
                "condition": CONDITION,
                "seed_start": seed_start,
                "seed_count": args.seed_count,
                "seeds": [seeds[0], seeds[-1]],
                "train_seed_start": train_seed_start if mode == "target" and arm == "twf" else None,
                "horizon": args.horizon,
                "device": args.device,
                "proposal_source": ARM_PROPOSAL_SOURCES[arm],
                "wm_veto_enabled": True,
                "veto_gate_threshold": None,
                "bucket_gate_ratio": None,
                "memory": {
                    "tau": agent.memory.decay_tau,
                    "trip_gate": agent.memory.trip_gate,
                    "trip_margin": agent.memory.trip_margin,
                    "trip_confidence": agent.memory.trip_confidence,
                    "walk_cost_per_unit": agent.memory.walk_cost_per_unit,
                },
                "fema": {
                    "armed": mode == "target" and arm == "twf",
                    "recall": "exact_episode_key" if (mode == "target" and arm == "twf") else None,
                    "veto_rule": FEMA_VETO_RULE,
                    "fallback": "REST (proposal vetoed -> REST, WM not consulted; docs/57 §2 v1)",
                    "memory_config": "configs/episodic_action_v1.json (imported via "
                    "scripts.neval_xplant_eval.load_memory_config)",
                    "atoms_dir": str(atoms_dir) if arm == "twf" else None,
                },
            },
            "model_signature": agent.model.signature(),
            "model_signature_end": None,
            "lines": lines,
        }
        summary["model_signature_end"] = agent.model.signature()
        if summary["model_signature"] != summary["model_signature_end"]:
            raise SystemExit("model signature drifted across the run (probe-isolation docs/32 §2.1)")
        if mode == "target" and arm == "twf":
            veto_total = sum(line["veto_count"] for line in lines)
            summary["veto_stats"] = {
                "total_vetoes": veto_total,
                "lives_with_vetoes": sum(1 for line in lines if line["veto_count"] > 0),
                "lives": len(lines),
                "rest_fallbacks": veto_total,  # 1:1 by construction (each veto -> REST)
                "total_queries": sum(line["fema_queries"] for line in lines),
            }
    (out / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"wrote {out / 'summary.json'}", flush=True)


if __name__ == "__main__":
    main()
