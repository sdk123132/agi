"""Step B' (docs/26 §8): does the NEURAL immune system earn anything?

The tabular Step B answered "no, exactly zero" (docs/24) — the tabular world
model had no representation space to learn the switched rule from. This
experiment reruns the same protocol shape on the neural substrate, whose
world model demonstrably can learn (docs/27: brier 0.069 → 0.016):

  * start        : the registered MLP v0.5 checkpoint (docs/26 §8);
  * arms         : C (immune system live) vs B3 (pause_updates: experience
                   flows, model frozen);
  * pairing      : same checkpoint, same episode-indexed world sequence
                   (clean 460 000+, then the registered switch to p_dynamics
                   470 000+), same agent RNG per pair (set explicitly: the
                   checkpoint does not carry an RNG stream);
  * endpoint     : frozen probe wave after the switch — p_dynamics on
                   410 000-410 079 (primary), clean 440 000-440 079 (fidelity,
                   reported not judged); per-life median; the life is the unit;
  * power first  : pilot pairs estimate sigma of the paired delta; required
                   lives at 80% power for the registered 20% effect; over the
                   cap the verdict is UNDETERMINABLE, never "no difference".
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import statistics
import sys
from pathlib import Path

import numpy as np
import torch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.environment import Action, ViabilityEnv  # noqa: E402
from viability_agi.episode import make_world, run_episode  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.neural.encoding import ACTION_DIMS, encode_observation, action_vector  # noqa: E402
from viability_agi.neural.individual import NeuralIndividual  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

START_CHECKPOINT = PROJECT_ROOT / "results" / "neural_train_mlp_v5" / "life.json"

PROBE_SEEDS = tuple(range(410_000, 410_080))
FIDELITY_SEEDS = tuple(range(440_000, 440_080))
CLEAN_BAND = 460_000
SWITCH_BAND = 470_000

HORIZON = 300
SWITCH_STEPS = 15_000
TOTAL_STEPS = 30_000
UPDATE_INTERVAL = 3_000  # v2: 20k gave C only ONE post-switch adaptation chance, structurally zeroing d_online
BUFFER_CAPACITY = 200_000
N_ACTIONS = 10


class RingBuffer:
    def __init__(self, capacity: int, obs_dims: int, hidden_dims: int):
        self.capacity = capacity
        self.obs = np.zeros((capacity, obs_dims), dtype=np.float32)
        self.next_obs = np.zeros((capacity, obs_dims), dtype=np.float32)
        self.action_vec = np.zeros((capacity, ACTION_DIMS), dtype=np.float32)
        self.action_index = np.zeros(capacity, dtype=np.int64)
        self.hidden = np.zeros((capacity, max(hidden_dims, 1)), dtype=np.float32)
        self.size = 0
        self.cursor = 0

    def add(self, obs, action_index, action_vec, next_obs, hidden) -> None:
        position = self.cursor % self.capacity
        self.obs[position] = obs
        self.action_index[position] = action_index
        self.action_vec[position] = action_vec
        self.next_obs[position] = next_obs
        self.hidden[position] = hidden
        self.cursor += 1
        self.size = min(self.size + 1, self.capacity)


def model_state(agent) -> tuple:
    """The learned state an isolation check must protect. _steps is a
    decision counter, not learning state: it advances during frozen probes
    because act() still counts decisions, exactly like the tabular body's
    proprioception keeps working after freeze()."""
    model = agent.model
    return (agent._update_version, agent.accepted, agent.rolled_back, model.signature())


def probe_wave(agent, seeds, condition: str, out: Path, tag: str) -> list[int]:
    agent.freeze()
    survivals = []
    signature_before = agent.model.signature()
    for seed in seeds:
        log = JsonlEventLog(out / f"{tag}_{condition}_{seed}.jsonl", agent_id=tag)
        config = make_world(seed) if condition == "clean" else perturbed_world(condition, seed)
        result = run_episode(
            ViabilityEnv(config), agent, HORIZON, log,
            perturbation=None if condition == "clean" else condition,
        )
        if not log.verify():
            raise SystemExit(f"probe ledger failed verification: {tag}_{condition}_{seed}")
        survivals.append(int(result.steps))
    if agent.model.signature() != signature_before:
        raise SystemExit(f"probe isolation violated for {tag}: model changed during probes")
    agent._learning_enabled = True
    return survivals


def run_life(pair_seed: int, arm: str, out: Path, device: str) -> dict:
    agent = NeuralIndividual.load_checkpoint(START_CHECKPOINT, device=device)
    agent.rng = random.Random(pair_seed)  # registered pairing: same stream per pair
    agent._learning_enabled = True
    if arm == "B3_paused":
        agent.pause_updates()
    ledger = JsonlEventLog(
        out / f"ledger_{arm}_pair{pair_seed}.jsonl", agent_id=f"step-b-prime-{arm}-{pair_seed}"
    )
    # Lineage record: the file must exist even for B3 (which should produce
    # ZERO model_update events — that emptiness is the audit evidence of the
    # pause actually holding).
    ledger.append("life_started", 0, {
        "checkpoint": str(START_CHECKPOINT.relative_to(PROJECT_ROOT)),
        "checkpoint_sha256": hashlib.sha256(START_CHECKPOINT.read_bytes()).hexdigest(),
        "arm": arm,
        "pair_seed": pair_seed,
        "mode": "pause_updates" if arm == "B3_paused" else "full",
    })
    agent.update_log = ledger

    actions = agent.actions
    action_vecs = np.asarray([action_vector(a) for a in actions], dtype=np.float32)
    hidden_dims = agent.model.hidden_size if agent.core == "liquid" else 0
    buffer = RingBuffer(BUFFER_CAPACITY, agent.model.encoder[0].in_features, hidden_dims)

    rng = np.random.default_rng(pair_seed)
    steps = 0
    clean_episode = 0
    switch_episode = 0
    exploration = 0.15
    last_update = 0
    while steps < TOTAL_STEPS:
        if steps < SWITCH_STEPS:
            config = make_world(CLEAN_BAND + clean_episode)
            clean_episode += 1
        else:
            config = perturbed_world("p_dynamics", SWITCH_BAND + switch_episode)
            switch_episode += 1
        env = ViabilityEnv(config)
        observation = env.reset()
        agent.reset()
        episode_steps = 0
        while observation.alive and episode_steps < HORIZON:
            hidden_pre = (
                agent._hidden.detach().cpu().numpy().copy()
                if agent._hidden is not None
                else np.zeros(max(hidden_dims, 1), dtype=np.float32)
            )
            vec = np.asarray(encode_observation(observation), dtype=np.float32)
            agent.memory.observe(observation)
            if agent.rng.random() < exploration:
                action_index = agent.rng.randrange(N_ACTIONS)
            else:
                action_index = agent.constrained_choice_index(observation)
            action = actions[action_index]
            result = env.step(action)
            next_vec = np.asarray(encode_observation(result.observation), dtype=np.float32)
            buffer.add(vec, action_index, action_vecs[action_index], next_vec, hidden_pre)
            agent.learn(observation, action, 0.0, result.observation, result.done)
            observation = result.observation
            episode_steps += 1
            steps += 1

        if steps - last_update >= UPDATE_INTERVAL and buffer.size >= 10_000:
            if not agent._updates_paused:
                split = int(buffer.size * 0.9)
                permutation = rng.permutation(buffer.size)
                train_idx = permutation[:split][-100_000:]
                valid_idx = permutation[split:][:10_000]
                def make_batch(index):
                    obs = torch.from_numpy(buffer.obs[index]).to(agent.device)
                    nxt = torch.from_numpy(buffer.next_obs[index]).to(agent.device)
                    batch = {
                        "obs": obs,
                        "next_obs": nxt,
                        "action": torch.from_numpy(buffer.action_vec[index]).to(agent.device),
                        "action_index": torch.from_numpy(buffer.action_index[index]).to(agent.device),
                        "hidden": (
                            torch.from_numpy(buffer.hidden[index]).to(agent.device)
                            if hidden_dims
                            else None
                        ),
                        "d_energy": nxt[:, 2] - obs[:, 2],
                        "d_integrity": nxt[:, 3] - obs[:, 3],
                        "hazard": ((nxt[:, 3] - obs[:, 3]) < -1e-9).float(),
                    }
                    return batch

                train_batch = make_batch(train_idx)
                valid_batch = make_batch(valid_idx)
                validation_before = agent.decision_relevant_error(valid_batch)
                proposal = agent.propose_update(train_batch, steps=1000)
                stash = {k: v.clone() for k, v in agent.model.state_dict().items()}
                agent.model.load_state_dict(proposal["candidate"].state_dict())
                validation_after = agent.decision_relevant_error(valid_batch)
                agent.model.load_state_dict(stash)
                decision = agent.adopt_or_rollback(proposal, validation_before, validation_after)
                print(f"pair {pair_seed} {arm} update@{steps}: {decision}", flush=True)
            last_update = steps

    tag = f"pair{pair_seed}_{arm}"
    state_before = model_state(agent)
    probe = probe_wave(agent, PROBE_SEEDS, "p_dynamics", out, tag)
    fidelity = probe_wave(agent, FIDELITY_SEEDS, "clean", out, tag)
    if model_state(agent) != state_before:
        raise SystemExit(f"model state changed across probe waves for {tag}")
    rows = [json.loads(line) for line in ledger.path.read_text(encoding="utf-8").splitlines()] if ledger.path.exists() else []
    updates = [r for r in rows if r["event_type"] == "model_update"]
    return {
        "pair_seed": pair_seed,
        "arm": arm,
        "total_steps": steps,
        "probe_median_p_dynamics": float(statistics.median(probe)),
        "probe_mean_p_dynamics": statistics.fmean(probe),
        "probe_median_clean": float(statistics.median(fidelity)),
        "probe_survivals_p_dynamics": probe,
        "update_version": agent._update_version,
        "update_decisions": [r["payload"].get("decision") for r in updates],
        "chain_verified": ledger.verify(),
    }


def required_lives(sigma: float, delta: float) -> int | None:
    z_alpha = 1.959963984540054
    z_power = 0.8416212335729143
    if delta <= 0:
        return None
    if sigma == 0.0:
        return 1
    return math.ceil((z_alpha + z_power) ** 2 * sigma * sigma / (delta * delta))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=int, default=6)
    parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    parser.add_argument("--out", default=str(PROJECT_ROOT / "results" / "phase2_step_b_prime_pilot_v1"))
    args = parser.parse_args()

    out = Path(args.out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"refusing to write into non-empty directory {out}")
    out.mkdir(parents=True, exist_ok=True)
    if not START_CHECKPOINT.exists():
        raise SystemExit(f"registered start checkpoint missing: {START_CHECKPOINT}")

    records = []
    for pair_seed in range(args.pairs):
        for arm in ("C_full", "B3_paused"):
            record = run_life(pair_seed, arm, out, args.device)
            records.append(record)
            print(
                f"pair {pair_seed} {arm}: probe_median(p_dynamics)="
                f"{record['probe_median_p_dynamics']:.1f} clean={record['probe_median_clean']:.1f} "
                f"updates={len(record['update_decisions'])}",
                flush=True,
            )

    paired = []
    for pair_seed in range(args.pairs):
        c = next(r for r in records if r["pair_seed"] == pair_seed and r["arm"] == "C_full")
        b3 = next(r for r in records if r["pair_seed"] == pair_seed and r["arm"] == "B3_paused")
        paired.append(c["probe_median_p_dynamics"] - b3["probe_median_p_dynamics"])

    b3_means = [r["probe_median_p_dynamics"] for r in records if r["arm"] == "B3_paused"]
    b3_mean = statistics.fmean(b3_means)
    effect_target = 0.20 * b3_mean
    sd_delta = statistics.stdev(paired) if len(paired) > 1 else 0.0
    mean_delta = statistics.fmean(paired)
    n_required = required_lives(sd_delta, effect_target) if effect_target > 0 else None

    summary = {
        "protocol": {
            "start_checkpoint": str(START_CHECKPOINT.relative_to(PROJECT_ROOT)),
            "start_checkpoint_sha256": hashlib.sha256(START_CHECKPOINT.read_bytes()).hexdigest(),
            "arms": ["C_full", "B3_paused"],
            "clean_band": CLEAN_BAND,
            "switch_band": SWITCH_BAND,
            "probe_seeds": [PROBE_SEEDS[0], PROBE_SEEDS[-1]],
            "fidelity_seeds": [FIDELITY_SEEDS[0], FIDELITY_SEEDS[-1]],
            "horizon": HORIZON,
            "clean_steps": SWITCH_STEPS,
            "total_steps": TOTAL_STEPS,
            "pairs": args.pairs,
            "unit": "life",
        },
        "lives": records,
        "paired_delta": {"values": paired, "mean": mean_delta, "sd": sd_delta},
        "power": {
            "b3_mean": b3_mean,
            "effect_20pct": effect_target,
            "sd_paired": sd_delta,
            "required_lives_at_80pct": n_required,
            "cap": 20,
            "over_cap_verdict": "UNDETERMINABLE (docs/20 §2.4)",
        },
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary["paired_delta"], indent=2))
    print(json.dumps(summary["power"], indent=2))


if __name__ == "__main__":
    main()
