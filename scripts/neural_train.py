"""Neural individual v0 training driver (docs/25).

One continuous life: the parallel collector feeds transitions from the
registered world physics, the world model learns to predict internal deltas,
and the immune system proposes / validates / adopts-or-rolls-back updates on a
decision-relevant metric. Every accepted or rolled-back update lands in the
hash-chained ledger; checkpoints carry manifest + lineage.

Run on the AC922 with CUDA_VISIBLE_DEVICES selecting one V100:
    CUDA_VISIBLE_DEVICES=5 ./venv_std/bin/python scripts/neural_train.py \
        --steps 2000000 --out results/neural_dev
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.event_log import JsonlEventLog  # noqa: E402
ACTION_DIMS = 6   # action-vector encoding width (one-hot kind + displacement)
N_ACTIONS = 10   # the action set: 8 sector moves + forage + rest
from viability_agi.neural.individual import NeuralIndividual  # noqa: E402
from viability_agi.neural.memory import SpatialMemory  # noqa: E402
from viability_agi.neural.parallel_runner import (  # noqa: E402
    DEFAULT_SEED_ADVANCE,
    L1_TRAIN_SEED_BAND,
    ParallelCollector,
    PerturbationWorldFactory,
    load_world_family_file,
)
from viability_agi.neural.reflex import reflex_action  # noqa: E402

BUFFER_CAPACITY = 400_000


class RingBuffer:
    def __init__(self, capacity: int, obs_dims: int, hidden_dims: int = 0, action_vectors: np.ndarray | None = None):
        self.capacity = capacity
        self.obs = np.zeros((capacity, obs_dims), dtype=np.float32)
        self.next_obs = np.zeros((capacity, obs_dims), dtype=np.float32)
        self.action_index = np.zeros(capacity, dtype=np.int64)
        # The model is conditioned on the same action-vector encoding the
        # policy uses (docs/25 §2.2) — never a one-hot of the index.
        self.action_vectors = action_vectors
        self.hidden = (
            np.zeros((capacity, hidden_dims), dtype=np.float32) if hidden_dims > 0 else None
        )
        self.size = 0
        self.cursor = 0

    def add(self, transitions) -> None:
        for obs, action_index, next_obs, hidden in transitions:
            position = self.cursor % self.capacity
            self.obs[position] = obs
            self.next_obs[position] = next_obs
            self.action_index[position] = action_index
            if self.hidden is not None and hidden is not None:
                self.hidden[position] = hidden
            self.cursor += 1
        self.size = min(self.size + len(transitions), self.capacity)

    def sample(self, batch: int, rng: np.random.Generator) -> dict[str, torch.Tensor]:
        indices = rng.integers(0, self.size, size=batch)
        obs = torch.from_numpy(self.obs[indices])
        next_obs = torch.from_numpy(self.next_obs[indices])
        action_vecs = (
            torch.from_numpy(self.action_vectors[self.action_index[indices]])
            if self.action_vectors is not None
            else torch.nn.functional.one_hot(
                torch.from_numpy(self.action_index[indices]), num_classes=N_ACTIONS
            ).float()
        )
        return {
            "obs": obs,
            "next_obs": next_obs,
            "action_index": torch.from_numpy(self.action_index[indices].copy()),
            "action": action_vecs,
            "hidden": torch.from_numpy(self.hidden[indices]) if self.hidden is not None else None,
            "d_energy": next_obs[:, 2] - obs[:, 2],
            "d_integrity": next_obs[:, 3] - obs[:, 3],
            "hazard": ((next_obs[:, 3] - obs[:, 3]) < -1e-9).float(),
        }


def make_batched_policy(agent: NeuralIndividual, exploration: float, reflex_mix: float = 0.0, n_actions: int = 10):
    """Batched act() for the collector — the same constraint-on-reflex
    semantics the individual uses at evaluation (docs/25 §6): the innate
    desired action is kept unless the model vetoes it, so the buffer reflects
    the behavior the body will actually live by. Free-form argmax during
    collection was measured lethal and poisoned the buffer with degenerate
    trajectories.
    """
    actions_matrix = agent.action_matrix
    recurrent = agent.core == "liquid"
    hidden_state: torch.Tensor | None = None

    previous_seeds: list | None = None
    previous_actions: list | None = None
    # The collector's memories take the SAME behavioral parameters as the
    # agent's own memory (docs/32 §4 pipeline): tau and the trip gate are
    # collection behavior, not weights.
    memory_params = dict(
        decay_tau=agent.memory.decay_tau,
        trip_gate=agent.memory.trip_gate,
        trip_margin=agent.memory.trip_margin,
        trip_confidence=agent.memory.trip_confidence,
        walk_cost_per_unit=agent.memory.walk_cost_per_unit,
    )
    memories = [SpatialMemory(**memory_params) for _ in range(4096)]

    def policy(observations: list[np.ndarray], world_seeds: list, sensed: list) -> tuple[list[int], np.ndarray | None]:
        nonlocal hidden_state, previous_seeds, previous_actions
        obs = torch.tensor(np.stack(observations), dtype=torch.float32, device=agent.device)
        n = obs.size(0)
        h = hidden_state
        if recurrent:
            if h is None or h.size(0) != n:
                h = agent.model.init_state(n)
            if previous_seeds is not None:
                # A worker's world auto-reset between rounds: its hidden state
                # and its memory belong to the dead episode.
                for slot, (now, before) in enumerate(zip(world_seeds, previous_seeds)):
                    if now != before:
                        h[slot] = 0.0
                        memories[slot].clear()
        previous_seeds = list(world_seeds)
        desired = torch.empty(n, dtype=torch.long)
        for slot in range(n):
            position, resources = sensed[slot]
            vec = observations[slot]
            step_hint = int(round(float(vec[36]) * 300))
            if previous_actions is not None and previous_actions[slot] == 8:
                # The body just foraged here: clear beliefs at this cell.
                memories[slot].consume_near(position)
            memories[slot].observe_sensed(position, resources, step=step_hint)
            desired[slot] = memories[slot].desired_index(vec, position)
        desired = desired.to(agent.device)
        with torch.no_grad():
            expanded = obs.unsqueeze(1).expand(-1, n_actions, -1).reshape(n * n_actions, -1)
            flat_actions = actions_matrix.unsqueeze(0).expand(n, -1, -1).reshape(n * n_actions, -1)
            flat_hidden = (
                h.unsqueeze(1).expand(-1, n_actions, -1).reshape(n * n_actions, -1)
                if recurrent
                else None
            )
            predictions = agent.model(expanded, flat_actions, flat_hidden)
            margins = torch.minimum(
                expanded[:, 2].view(n, n_actions)[:, :1]
                + predictions["d_energy"].view(n, n_actions),
                expanded[:, 3].view(n, n_actions)[:, :1]
                + predictions["d_integrity"].view(n, n_actions),
            )
            hazards = torch.sigmoid(predictions["hazard_logit"]).view(n, n_actions)
            indices = torch.empty(n, dtype=torch.long)
            for row in range(n):
                alive = (margins[row] > 0.0).nonzero().flatten().tolist()
                if not alive:
                    indices[row] = int(margins[row].argmax().item())
                    continue
                undamaged = [
                    index for index in alive if hazards[row, index].item() < agent.scorer.damage_threshold
                ]
                allowed = undamaged or alive
                d = int(desired[row].item())
                if d in allowed:
                    indices[row] = d
                else:
                    indices[row] = int(max(allowed, key=lambda index: margins[row, index].item()))
        chosen = indices.tolist()
        if exploration > 0.0:
            rng = np.random.default_rng()
            mask = rng.random(n) < exploration
            chosen = [
                int(rng.integers(0, n_actions)) if explore else index
                for explore, index in zip(mask, chosen)
            ]
        previous_actions = list(chosen)
        if recurrent:
            # The hidden state follows the *executed* action, exploration included.
            h_next = predictions["hidden"].view(n, n_actions, -1)[
                torch.arange(n, device=agent.device), torch.tensor(chosen, device=agent.device)
            ]
            hidden_state = h_next.detach()
            return chosen, h.detach().cpu().numpy()
        return chosen, None

    return policy


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--steps", type=int, default=2_000_000, help="env steps to collect")
    parser.add_argument("--worlds", type=int, default=96, help="parallel worlds")
    parser.add_argument("--update-interval", type=int, default=20_000)
    parser.add_argument("--validation-split", type=float, default=0.1)
    parser.add_argument("--batch", type=int, default=512)
    parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    parser.add_argument("--exploration", type=float, default=0.15)
    parser.add_argument("--reflex-mix", type=float, default=0.4, help="fraction of collection steps driven by the innate taxis reflex")
    parser.add_argument("--core", choices=["mlp", "liquid"], default="mlp")
    parser.add_argument("--liquid-mode", choices=["default", "pure", "no_gate"], default="default")
    parser.add_argument(
        "--seed-base",
        type=int,
        default=None,
        help="first world seed; default 500 000 on the registered path, "
        "451 000 (the H2 training band, docs/34 §2.2) when --world-family is given",
    )
    parser.add_argument(
        "--world-family",
        default=None,
        help="path to a registered H2 family config JSON (docs/34 §2.1/§2.2): "
        "a bare canonical family JSON or the schema-v0 wrapper "
        "{'config_version':1,'seed_band':[lo,hi],'seed_advance':1,'families':[...],"
        "'assignment':'seed_mod_k'}; every family digest is verified against "
        "docs/34 §2.1 before anything runs. Omit for the registered table-world "
        "behaviour (bit for bit)",
    )
    parser.add_argument(
        "--train-perturbation",
        default=None,
        metavar="NAME",
        help="collect inside a registered docs/09 §2 perturbation family: the "
        "training worlds are ViabilityEnv(perturb(NAME, make_world(seed))) "
        "instead of the clean make_world(seed) (docs/42 §3). The seed sequence "
        "keeps the registered +1 000 advance, wrapped inside the L1 training "
        "band 735 000-757 999 (docs/42 §3). Omit for the registered "
        "clean-world behaviour (bit for bit)",
    )
    parser.add_argument(
        "--memory-tau",
        type=float,
        default=150.0,
        help="spatial-memory decay tau in steps; the registered candidates train at 150 (docs/32 §4)",
    )
    parser.add_argument(
        "--trip-gate",
        type=float,
        default=2.0,
        help="trip-gating multiplier in 'remaining > gate * trip_cost + margin'; registered value 2.0",
    )
    parser.add_argument("--out", default=str(PROJECT_ROOT / "results" / "neural_dev"))
    parser.add_argument("--checkpoint-interval", type=int, default=200_000)
    args = parser.parse_args()

    # The two world-swap injections are mutually exclusive: both replace the
    # collection-world constructor, so a run must pick exactly one.
    if args.train_perturbation is not None and args.world_family is not None:
        raise SystemExit(
            "--train-perturbation and --world-family both swap the training "
            "world; pass exactly one"
        )

    # H2 injection (docs/34 §2.2): load + digest-verify the family file BEFORE
    # anything is written, so a bad file refuses startup cleanly. The default
    # path (no --world-family) is untouched: registered behaviour bit for bit.
    world_family_file = None
    if args.world_family is not None:
        world_family_file = load_world_family_file(args.world_family)
    # L1 injection (docs/42 §3): resolve the perturbation family name the same
    # way — fail fast on an unregistered name before anything is written.
    perturbation_factory = None
    if args.train_perturbation is not None:
        perturbation_factory = PerturbationWorldFactory(args.train_perturbation)
    if args.seed_base is None:
        args.seed_base = (
            451_000 if world_family_file is not None
            else 735_000 if perturbation_factory is not None
            else 500_000
        )

    out = Path(args.out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"refusing to write into non-empty directory {out}")
    out.mkdir(parents=True, exist_ok=True)
    ledger = JsonlEventLog(out / "model_updates.jsonl", agent_id="neural-individual")

    agent = NeuralIndividual(
        max_move=1.0,
        device=args.device,
        exploration=0.0,
        core=args.core,
        liquid_mode=args.liquid_mode,
        memory_tau=args.memory_tau,
        trip_gate=args.trip_gate,
    )
    agent.update_log = ledger
    buffer = RingBuffer(
        BUFFER_CAPACITY,
        agent.model.encoder[0].in_features,
        agent.model.hidden_size if agent.core == "liquid" else 0,
        action_vectors=agent.action_matrix.cpu().numpy(),
    )
    rng = np.random.default_rng(0)
    policy = make_batched_policy(agent, args.exploration, reflex_mix=args.reflex_mix)  # reflex_mix kept for ablation; constraint mode already defaults to the reflex

    if world_family_file is not None:
        collector = ParallelCollector(
            args.worlds,
            max_move=1.0,
            world_seed_base=args.seed_base,
            world_factory=world_family_file.factory,
            seed_advance=world_family_file.seed_advance,
            seed_band=world_family_file.seed_band,
        )
    elif perturbation_factory is not None:
        # docs/42 §3: the perturbed-collection arm keeps the registered +1 000
        # advance and wraps inside the L1 training band at its hard upper bound.
        collector = ParallelCollector(
            args.worlds,
            max_move=1.0,
            world_seed_base=args.seed_base,
            world_factory=perturbation_factory,
            seed_advance=DEFAULT_SEED_ADVANCE,
            seed_band=L1_TRAIN_SEED_BAND,
        )
    else:
        collector = ParallelCollector(args.worlds, max_move=1.0, world_seed_base=args.seed_base)
    collector.policy_indices = policy

    report = {
        "protocol": {
            "steps_target": args.steps,
            "worlds": args.worlds,
            "update_interval": args.update_interval,
            "exploration": args.exploration,
            "reflex_mix": args.reflex_mix,
            "seed_base": args.seed_base,
            "device": args.device,
            "core": args.core,
            "liquid_mode": args.liquid_mode,
            "memory_tau": args.memory_tau,
            "trip_gate": args.trip_gate,
            "params": agent.model.parameter_count(),
        },
        "updates": [],
        "throughput_samples": [],
    }
    if world_family_file is not None:
        # Protocol block required by docs/34 §2.3: the family file path and its
        # SHA-256, every family digest, the seed band and the seed advance.
        # Only added on the family path — the registered default summary keeps
        # its exact previous shape.
        report["protocol"]["world_family"] = {
            "path": world_family_file.path,
            "sha256": world_family_file.sha256,
            "families": [
                {"family_id": family.family_id, "digest": digest}
                for family, digest in zip(world_family_file.families, world_family_file.family_digests)
            ],
            "seed_band": list(world_family_file.seed_band),
            "seed_advance": world_family_file.seed_advance,
        }
    if perturbation_factory is not None:
        # docs/42 §3: the perturbed-collection arm records the registered
        # family name. Only added on the perturbation path — the registered
        # default summary keeps its exact previous shape (no new fields).
        report["protocol"]["train_perturbation"] = perturbation_factory.name
    started = time.time()
    last_report = started
    next_update = 10_000  # the buffer needs 10k rows before the first proposal
    last_checkpoint = 0
    steps = 0
    while steps < args.steps:
        transitions = collector.step_round()
        buffer.add(transitions)
        steps += len(transitions)

        now = time.time()
        if now - last_report > 30:
            rate = steps / (now - started)
            print(f"steps={steps} rate={rate:.0f}/s buffer={buffer.size} version={agent.version}", flush=True)
            report["throughput_samples"].append({"steps": steps, "rate": rate})
            last_report = now

        if steps >= next_update and buffer.size >= 10_000:
            split = int(buffer.size * (1.0 - args.validation_split))
            permutation = rng.permutation(buffer.size)
            # Cap the update working sets: the ranking term expands rows ×10,
            # and this box's GPUs carry ghost contexts from the inference
            # services, so headroom is scarcer than the spec sheet suggests.
            train_idx = permutation[:split][-100_000:]
            valid_idx = permutation[split:][:10_000]
            raw = {
                "obs": buffer.obs,
                "next_obs": buffer.next_obs,
                "action_index": buffer.action_index,
            }
            obs_t = torch.from_numpy(raw["obs"][train_idx]).to(agent.device)
            next_t = torch.from_numpy(raw["next_obs"][train_idx]).to(agent.device)
            act_t = agent.action_matrix[
                torch.from_numpy(raw["action_index"][train_idx].copy()).to(agent.device)
            ]
            train_batch = {
                "obs": obs_t, "next_obs": next_t, "action": act_t,
                "action_index": torch.from_numpy(raw["action_index"][train_idx].copy()).to(agent.device),
                "d_energy": next_t[:, 2] - obs_t[:, 2],
                "d_integrity": next_t[:, 3] - obs_t[:, 3],
                "hazard": ((next_t[:, 3] - obs_t[:, 3]) < -1e-9).float(),
            }
            if buffer.hidden is not None:
                train_batch["hidden"] = torch.from_numpy(buffer.hidden[train_idx]).to(agent.device)
            valid_obs = torch.from_numpy(raw["obs"][valid_idx]).to(agent.device)
            valid_next = torch.from_numpy(raw["next_obs"][valid_idx]).to(agent.device)
            valid_act = agent.action_matrix[
                torch.from_numpy(raw["action_index"][valid_idx].copy()).to(agent.device)
            ]
            valid_batch = {
                "obs": valid_obs, "action": valid_act,
                "action_index": torch.from_numpy(raw["action_index"][valid_idx].copy()).to(agent.device),
                "d_energy": valid_next[:, 2] - valid_obs[:, 2],
                "d_integrity": valid_next[:, 3] - valid_obs[:, 3],
                "hazard": ((valid_next[:, 3] - valid_obs[:, 3]) < -1e-9).float(),
            }
            if buffer.hidden is not None:
                valid_batch["hidden"] = torch.from_numpy(buffer.hidden[valid_idx]).to(agent.device)

            if not agent._updates_paused and agent._learning_enabled:
                validation_before = agent.decision_relevant_error(valid_batch)
                proposal = agent.propose_update(train_batch, steps=1000)
                stash = {k: v.clone() for k, v in agent.model.state_dict().items()}
                agent.model.load_state_dict(proposal["candidate"].state_dict())
                validation_after = agent.decision_relevant_error(valid_batch)
                agent.model.load_state_dict(stash)
                decision = agent.adopt_or_rollback(proposal, validation_before, validation_after)
                report["updates"].append({
                    "at_step": steps,
                    "decision": decision,
                    "error_before": validation_before,
                    "error_after": validation_after,
                    "version": agent.version,
                })
                print(
                    f"UPDATE at {steps}: {decision} "
                    f"delta {validation_before['delta_error']:.5f} -> {validation_after['delta_error']:.5f} "
                    f"brier {validation_before['hazard_brier']:.4f} -> {validation_after['hazard_brier']:.4f} "
                    f"rank {validation_before['rank_gap']:.4f} -> {validation_after['rank_gap']:.4f} "
                    f"version={agent.version}",
                    flush=True,
                )
            next_update = steps + args.update_interval

            if steps - last_checkpoint >= args.checkpoint_interval:
                agent.save_checkpoint(out / "life.json", training={"collected_steps": steps}, life_id="life-1")
                last_checkpoint = steps

    agent.save_checkpoint(out / "life.json", training={"collected_steps": steps}, life_id="life-1")
    report["final"] = {
        "steps": steps,
        "elapsed_s": time.time() - started,
        "version": agent.version,
        "accepted": agent.accepted,
        "rolled_back": agent.rolled_back,
    }
    (out / "summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    collector.close()
    print(json.dumps(report["final"], indent=2))


if __name__ == "__main__":
    main()
