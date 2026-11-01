"""H1c default-path bit-identity evidence (docs/60 §4: 默认路径逐位不变).

The docs/60 change extracts ``NeuralIndividual.constrained_choice_index``'s
inline proposal dispatch into ``_proposal_index`` and adds the ``t_mem``
source. This tool produces the regression evidence: the SAME harness is run
twice on the server — once against the PRE-change code (``--record``, before
the edited ``individual.py`` is scp'd) and once against the POST-change code
(``--compare``, after) — and every trajectory must be identical.

Determinism contract: ``freeze()`` disables exploration (the per-agent RNG is
never consumed in constraint mode), the WM forward is deterministic on CPU,
memory/reflex state is identical per life, and the world construction is the
seeded ``perturbed_world``. The digest hashes per-step observation payloads
and executed actions from the event log — wall-clock timestamps (the one
field that can never repeat) are excluded by construction; everything else
(positions, energies, integrities, aliveness, visible entities, actions)
must match exactly.

Cases: the three PRE-EXISTING proposal sources (``table_reflex``, the docs/48
``memory`` source, the registered default ``neural_reflex``) over six dev
seeds of the unregistered 989000 band, horizon 120, device cpu. The new
``t_mem`` behaviour itself is covered by tests/test_tmem_proposal.py; this
tool's claim is that the default paths did not move.

Usage:
  python scripts/neval_h1c_byte_identity.py --record results/h1c_chain_byte_identity/record.json
  python scripts/neval_h1c_byte_identity.py --compare results/h1c_chain_byte_identity/record.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.episode import run_episode  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.neural.individual import NeuralIndividual  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

CHECKPOINT = "results/neural_train_mlp_v5/life.json"
SOURCES = ("table_reflex", "memory", "neural_reflex")
SEEDS = tuple(range(989_000, 989_006))  # unregistered dev band, docs/60 §2
HORIZON = 120
CONDITION = "p_hazard"


def life_digest(result, log_path: Path) -> dict:
    """Full-precision metrics + a trajectory digest for one life."""
    payload_parts: list[str] = []
    for record in JsonlEventLog(log_path).read():
        if record["event_type"] == "reset":
            obs = record["payload"]["observation"]
            payload_parts.append(json.dumps({"t": "reset", "obs": obs}, sort_keys=True))
        elif record["event_type"] == "step":
            payload = record["payload"]
            payload_parts.append(
                json.dumps(
                    {"t": "step", "obs": payload["observation"], "act": payload["action"]},
                    sort_keys=True,
                )
            )
    digest = hashlib.sha256("\n".join(payload_parts).encode("utf-8")).hexdigest()
    return {
        "steps": int(result.steps),
        "survived": bool(result.survived),
        "energy": float(result.energy),
        "integrity": float(result.integrity),
        "damage_taken": float(result.damage_taken),
        "resources_consumed": int(result.resources_consumed),
        "energy_gained": float(result.energy_gained),
        "action_counts": dict(result.action_counts),
        "trajectory_sha256": digest,
    }


def run_harness() -> dict:
    import torch

    cases: dict[str, dict] = {}
    with tempfile.TemporaryDirectory(prefix="h1c_identity_") as tmp:
        for source in SOURCES:
            agent = NeuralIndividual.load_checkpoint(
                str(PROJECT_ROOT / CHECKPOINT), device="cpu"
            )
            agent.freeze()
            agent.proposal_source = source
            if source == "memory" and not agent.use_memory:
                raise SystemExit("the memory source requires the memory component")
            per_seed = {}
            for seed in SEEDS:
                config = perturbed_world(CONDITION, seed)
                if source == "table_reflex":
                    agent.set_table_reflex(config.max_move_distance, config.interaction_radius)
                agent.reset()
                log_path = Path(tmp) / f"{CONDITION}_{source}_{seed}.jsonl"
                log = JsonlEventLog(log_path, agent_id=log_path.stem)
                result = run_episode(
                    ViabilityEnv(config), agent, HORIZON, log, perturbation=CONDITION
                )
                per_seed[str(seed)] = life_digest(result, log_path)
            cases[source] = {
                "seeds": per_seed,
                "memory_params": {
                    "tau": agent.memory.decay_tau,
                    "trip_gate": agent.memory.trip_gate,
                    "trip_margin": agent.memory.trip_margin,
                    "trip_confidence": agent.memory.trip_confidence,
                    "walk_cost_per_unit": agent.memory.walk_cost_per_unit,
                },
            }
    return {
        "cases": cases,
        "env": {
            "python": sys.version.split()[0],
            "torch": torch.__version__,
            "device": "cpu",
            "checkpoint": CHECKPOINT,
            "horizon": HORIZON,
            "condition": CONDITION,
            "seeds": list(SEEDS),
            "sources": list(SOURCES),
        },
    }


def compare(recorded: dict, fresh: dict) -> list[str]:
    failures = []
    if recorded.get("env", {}).get("checkpoint") != fresh["env"]["checkpoint"]:
        failures.append("checkpoint mismatch between record and compare")
    for source, case in recorded["cases"].items():
        if source not in fresh["cases"]:
            failures.append(f"missing case in fresh run: {source}")
            continue
        fresh_case = fresh["cases"][source]
        for seed, old_life in case["seeds"].items():
            new_life = fresh_case["seeds"].get(seed)
            if new_life is None:
                failures.append(f"{source}/seed {seed}: missing in fresh run")
                continue
            for key, old_value in old_life.items():
                if new_life.get(key) != old_value:
                    failures.append(
                        f"{source}/seed {seed}/{key}: {old_value!r} != {new_life.get(key)!r}"
                    )
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", default=None, help="write the harness output here")
    parser.add_argument("--compare", default=None, help="recorded JSON to compare against")
    args = parser.parse_args()
    if bool(args.record) == bool(args.compare):
        raise SystemExit("exactly one of --record / --compare is required")
    fresh = run_harness()
    if args.record:
        out = Path(args.record)
        out.parent.mkdir(parents=True, exist_ok=True)
        if out.exists():
            raise SystemExit(f"refusing to overwrite {out}")
        out.write_text(json.dumps(fresh, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
        n_lives = sum(len(case["seeds"]) for case in fresh["cases"].values())
        print(f"recorded {n_lives} lives -> {out}")
        return 0
    recorded = json.loads(Path(args.compare).read_text(encoding="utf-8"))
    failures = compare(recorded, fresh)
    if failures:
        print(f"BIT-IDENTITY FAILED: {len(failures)} mismatches")
        for line in failures[:40]:
            print(" ", line)
        return 1
    n_lives = sum(len(case["seeds"]) for case in recorded["cases"].values())
    print(f"BIT-IDENTITY OK: {n_lives} lives x {len(recorded['cases'])} sources — "
          "every metric and trajectory digest identical pre/post change")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
