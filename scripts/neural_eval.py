"""Evaluate a neural individual on the registered evaluation worlds.

Same protocol shape as the tabular suite (docs/09): clean + six perturbation
families, n worlds per condition, horizon 300, per-episode JSONL event logs.
The summary columns match the tabular suite's so both substrates can be read
off one table.

NOTE on replay: the neural controller is reconstructed from its checkpoint;
the generic replay tool does not yet know this builder, so replay verification
for neural logs goes through --replay-self (rebuilds each episode from the log
against the checkpoint's own policy and compares survival).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.ctr_approach_gate import ApproachGateController  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.episode import make_world, run_episode  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.neural.b1 import B1Planner  # noqa: E402
from viability_agi.neural.individual import NeuralIndividual  # noqa: E402
from viability_agi.neural.parallel_runner import load_world_family_file  # noqa: E402
from viability_agi.neural.reflex import reflex_action  # noqa: E402
from viability_agi.perturbations import get_family, perturbed_world, seed_band  # noqa: E402
from viability_agi.semantic_memory import (  # noqa: E402
    RETRIEVAL_WEIGHTS,
    TIER_THRESHOLDS,
    TRIP_MARGIN_BY_TIER,
    SemanticPriorInjector,
    family_summary_from_family,
)
from viability_agi.world_families import (  # noqa: E402
    TABLE_WORLD_FAMILY,
    family_digest,
    generate_world,
)
from viability_agi.neural.encoding import encode_observation as _encode  # noqa: E402


def accumulate_ledger_telemetry(agent, telemetry: dict) -> None:
    """H1b step 3 (docs/47): fold one finished life's per-life ledger into
    the condition-level telemetry dict.

    The ledger itself resets every life (each life is an independent unit,
    docs/47 §1-4); this aggregate is what the protocol block reports — per
    bucket: veto count, redeemed vetoes and the summed damage_w30 flags, plus
    the number of lives the bucket ended in abstention — alongside the
    life-cumulative baseline damage totals (baseline damage rate across the
    eval = baseline_damage / baseline_steps)."""
    telemetry["lives"] += 1
    base_dmg, base_n = agent.ledger["damage_rate_base"]
    telemetry["baseline_damage"] += base_dmg
    telemetry["baseline_steps"] += base_n
    buckets = telemetry["buckets"]
    for bucket in agent.abstained_buckets:
        entry = buckets.setdefault(
            bucket, {"vetoes": 0, "redeemed": 0, "damage_w30": 0, "activated_lives": 0}
        )
        entry["activated_lives"] += 1
    for veto in agent.ledger["vetoes"]:
        entry = buckets.setdefault(
            veto["bucket"], {"vetoes": 0, "redeemed": 0, "damage_w30": 0, "activated_lives": 0}
        )
        entry["vetoes"] += 1
        entry["damage_w30"] += veto["damage_w30"]
        if veto["damage_w30"] > 0:
            entry["redeemed"] += 1


def run_condition(agent, condition: str, seeds, out: Path, horizon: int, world_family=None, semantic: SemanticPriorInjector | None = None, ledger_telemetry: dict | None = None, approach_gate: bool = False, approach_gate_mode: str = "forage", approach_gate_energy_frac: float = 0.3) -> dict:
    family = None if world_family is not None else get_family(condition)
    records = []
    for seed in seeds:
        family_fields = {}
        if world_family is not None:
            # H2 family condition (docs/34 §2.2-6): the world is
            # generate_world(families[seed % k], seed); no perturbation family
            # applies, so the reset event carries no perturbation field. The
            # reset payload also records the registered family triple (docs/34
            # §2.2-6) so replay rebuilds the world from the log alone: the
            # canonical JSON string is the very one the loader digest-verified
            # (world_family.family_jsons), alongside its registered digest.
            index = seed % len(world_family.families)
            family = world_family.families[index]
            config = generate_world(family, seed)
            family_fields = {
                "family_json": world_family.family_jsons[index],
                "family_digest": world_family.family_digests[index],
                "family_id": family.family_id,
            }
            perturbation = None
        else:
            family = TABLE_WORLD_FAMILY
            config = make_world(seed) if condition == "clean" else perturbed_world(condition, seed)
            perturbation = None if condition == "clean" else condition
        if semantic is not None:
            # H3 semantic memory (docs/35 §3.1/§3.3, D1/D3 rulings): one
            # retrieval at life start; the mapped trip_margin tier is a
            # behavior parameter (memory.py:50-54 contract) — never a weight,
            # never a reward change. Recorded per life in the protocol block.
            prior = semantic.life_start(
                condition,
                seed,
                family.family_id,
                family_digest(family),
                family_summary_from_family(family),
            )
            agent.memory.trip_margin = prior["trip_margin"]
        if getattr(agent, "proposal_source", "neural_reflex") == "table_reflex":
            # H1b step 1 (docs/43): refresh the calibrated fast layer for this
            # world — p_body changes body parameters per seed.
            agent.set_table_reflex(
                config.max_move_distance, config.interaction_radius
            )
        log_path = out / f"{condition}_{seed}.jsonl"
        log = JsonlEventLog(log_path, agent_id=log_path.stem)
        controller = agent
        if approach_gate:
            # docs/64 draft: deterministic action post-processor; the C-TR
            # weights / proposal / veto are untouched, only the forage call is
            # gated on being within interaction radius (else move toward it).
            fallback = None
            if approach_gate_mode == "reflex_fallback":
                fallback = lambda o: agent.actions[reflex_action(_encode(o))]  # noqa: E731
            controller = ApproachGateController(
                agent, config.interaction_radius, config.max_move_distance,
                mode=approach_gate_mode,
                max_energy=config.max_energy,
                energy_frac=approach_gate_energy_frac,
                fallback_act=fallback,
            )
        result = run_episode(
            ViabilityEnv(config), controller, horizon, log,
            perturbation=perturbation, **family_fields,
        )
        if not log.verify():
            raise SystemExit(f"ledger failed verification: {log_path}")
        records.append({
            "seed": seed,
            "steps": int(result.steps),
            "survived": bool(result.survived),
        })
        if ledger_telemetry is not None and getattr(agent, "bucket_gate_ratio", None) is not None:
            # H1b step 3 (docs/47): the per-life ledger dies with the life
            # (reset at the next life's start), so the telemetry is folded in
            # here, per finished episode, and read into the protocol at the
            # end of the eval.
            accumulate_ledger_telemetry(agent, ledger_telemetry)
    steps = [r["steps"] for r in records]
    return {
        "condition": condition,
        "episodes": len(records),
        "survived": sum(1 for r in records if r["survived"]),
        "mean_steps": round(statistics.fmean(steps), 3),
        "median_steps": float(statistics.median(steps)),
        "sd_steps": round(statistics.stdev(steps), 3) if len(steps) > 1 else 0.0,
        "min_steps": min(steps),
        "max_steps": max(steps),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", default=None, help="required unless --policy b1 (the B1 arm loads member checkpoints from --ensemble-dir)")
    parser.add_argument("--conditions", default="clean,p_resource_layout,p_hazard,p_body,p_scarcity,p_dynamics,p_vision")
    parser.add_argument("--n", type=int, default=80)
    parser.add_argument("--seed-offset", type=int, default=0, help="0 = registered bands")
    parser.add_argument(
        "--world-family",
        default=None,
        help="path to a registered H2 family config JSON (docs/34 §2.1/§2.2): "
        "evaluate generate_world(family, seed) worlds; every family digest is "
        "verified against docs/34 §2.1 before anything runs. Omit for the "
        "registered table-world behaviour (bit for bit)",
    )
    parser.add_argument(
        "--eval-band",
        type=int,
        nargs=2,
        metavar=("START", "END"),
        default=None,
        help="with --world-family: the registered evaluation seed band; the "
        "seeds are the first --n of [START, END], ascending, no repeats "
        "(docs/34 §2.2-6). Required with --world-family",
    )
    parser.add_argument("--horizon", type=int, default=300)
    parser.add_argument("--device", default="cuda" if __import__("torch").cuda.is_available() else "cpu")
    parser.add_argument("--policy", choices=["constraint", "plan", "reflex", "random", "b1"], default="constraint")
    parser.add_argument(
        "--approach-gate",
        action="store_true",
        help="docs/64 draft (C-TR+AG arm): wrap the C-TR action so forage is only "
        "taken when the nearest visible resource is within interaction radius, "
        "otherwise move toward it. Default off = bit-for-bit the registered C-TR.",
    )
    parser.add_argument(
        "--approach-gate-mode",
        choices=("forage", "always", "path", "reflex_fallback"),
        default="forage",
        help="docs/64/69/71: 'forage' = AG (only when the agent wants to forage); "
        "'always' = move toward a visible out-of-range resource regardless of the "
        "agent action, except when a visible hazard is within 2*radius; "
        "'reflex_fallback' = AG targeting + hand control to the calibrated reflex "
        "when energy < frac*max and no resource is visible.",
    )
    parser.add_argument(
        "--approach-gate-energy-frac",
        type=float,
        default=0.3,
        help="reflex_fallback mode: fall back to the reflex when energy < frac * max_energy.",
    )
    parser.add_argument("--no-memory", action="store_true", help="ablation: memoryless desired action")
    parser.add_argument("--plan-depth", type=int, default=None)
    parser.add_argument(
        "--memory-tau",
        type=float,
        default=150.0,
        help="spatial-memory decay tau in steps (docs/32 §4 grid: 150/400/800); behavior parameter, not a checkpoint weight",
    )
    parser.add_argument(
        "--trip-gate",
        type=float,
        default=2.0,
        help="trip-gating multiplier in 'remaining > gate * trip_cost + margin' (docs/32 §4 fixes 2.0)",
    )
    parser.add_argument(
        "--walk-cost-per-unit",
        type=float,
        default=None,
        help="docs/48 §5 H1c candidate: per-unit-distance walking cost in "
        "SpatialMemory's trip economics (default 2.5 = the registered "
        "table-world calibration, docs/03); behavior parameter, not a "
        "checkpoint weight — recalibrate to the target world's movement cost "
        "so memory-guided trips price the world they actually walk",
    )
    parser.add_argument(
        "--wander-memory",
        action="store_true",
        help="docs/58 (charter queue 2): redirect the wander fallback's "
        "heading to the most confident believed resource (remaining > 0, "
        "confidence >= trip_confidence; nearest breaks ties) instead of the "
        "deterministic blind walk; the trip economics and every other branch "
        "stay untouched. Omit for the registered default (bit for bit)",
    )
    parser.add_argument(
        "--proposal-source",
        choices=["neural_reflex", "table_reflex", "memory"],
        default="neural_reflex",
        help="H1b step 1 (docs/43): expected-action source. 'table_reflex' "
        "swaps the calibrated ReflexController (docs/04) in as the proposal "
        "source under the constraint veto; 'memory' (docs/48 arm C) proposes "
        "memory.desired_index directly — the spatial-memory foraging guidance "
        "with the trip-gating economics, WM veto unchanged. Default keeps the "
        "registered behaviour bit for bit",
    )
    parser.add_argument(
        "--no-veto",
        action="store_true",
        help="H1b step 2 arm B (docs/44): pure proposal source, the world "
        "model is never consulted",
    )
    parser.add_argument(
        "--veto-gate-threshold",
        type=float,
        default=None,
        help="H1b step 2 arm C (docs/44): rolling next_obs MAE EMA above "
        "which the WM abstains and the proposal source drives un-vetoed; "
        "omit for the registered always-veto state",
    )
    parser.add_argument(
        "--bucket-gate-ratio",
        type=float,
        default=None,
        help="H1b step 3 arm C (docs/47): per-veto damage-ledger bucket "
        "gating — a bucket with >=3 veto samples whose damage rate exceeds "
        "r × the life-cumulative baseline damage rate abstains (the veto "
        "passes through to the proposal source) for the rest of the life; "
        "omit for the registered always-veto state (bit for bit)",
    )
    parser.add_argument(
        "--semantic-memory",
        default=None,
        help="H3 v1 (docs/35 §3.4): SemanticMemoryStore directory; one "
        "life-start retrieval per life maps the top-k prior to a trip_margin "
        "tier (CAUTIOUS 10.0 / NEUTRAL 5.0 / BOLD 2.5, docs/35 §11 D1), "
        "recorded per life in the summary protocol block. Omit for the "
        "registered off state (bit for bit)",
    )
    parser.add_argument(
        "--semantic-k",
        type=int,
        default=3,
        help="top-k retrieved entries per life (docs/35 §2.3 default 3); "
        "requires --semantic-memory",
    )
    parser.add_argument(
        "--trip-margin-override",
        type=float,
        choices=[10.0, 5.0, 2.5],
        default=None,
        help="force one of the three registered trip_margin tier values for "
        "EVERY life without retrieval (docs/35 §10 D7: no continuous scan); "
        "mutually exclusive with --semantic-memory",
    )
    parser.add_argument(
        "--ensemble-dir",
        default=None,
        help="B1 arm: parent directory holding the member checkpoint directories (m1..m5, members counted by directory)",
    )
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    if args.policy != "b1" and not args.checkpoint:
        raise SystemExit("--checkpoint is required unless --policy b1")
    if args.policy == "b1" and not args.ensemble_dir:
        raise SystemExit("--policy b1 requires --ensemble-dir (parent of the member checkpoint directories)")
    if args.semantic_memory is None and args.semantic_k != 3:
        raise SystemExit("--semantic-k requires --semantic-memory")
    if args.semantic_memory is not None and args.trip_margin_override is not None:
        raise SystemExit(
            "--semantic-memory and --trip-margin-override are mutually "
            "exclusive (docs/35 §10 D7: the override is the no-retrieval "
            "calibration entry, the store is the retrieval arm)"
        )

    # H2 injection (docs/34 §2.2-6): load + digest-verify the family file
    # BEFORE anything is written; a bad file refuses startup cleanly. The
    # default path (no --world-family) is untouched bit for bit.
    world_family_file = None
    if args.world_family is not None:
        world_family_file = load_world_family_file(args.world_family)
        if args.eval_band is None:
            raise SystemExit(
                "--world-family requires --eval-band START END (docs/34 §2.2-6: "
                "the seeds are the first --n of the registered band, ascending, no repeats)"
            )
        if args.seed_offset != 0:
            raise SystemExit(
                "--seed-offset does not apply with --world-family: family seeds "
                "come from --eval-band (docs/34 §6-7)"
            )

    # H3 semantic memory (docs/35 §3.4): load the store fail-closed BEFORE
    # anything is written. The default path (no --semantic-memory) is
    # untouched bit for bit.
    semantic = None
    if args.semantic_memory is not None:
        semantic = SemanticPriorInjector(args.semantic_memory, k=args.semantic_k)

    # D1 ruling: trip_margin is a behavior parameter (memory.py:50-54) — it
    # reaches SpatialMemory through the constructor/CLI only, never a weight.
    margin_kwargs = (
        {} if args.trip_margin_override is None else {"trip_margin": args.trip_margin_override}
    )
    # docs/48 §5 H1c candidate: same contract for walk_cost_per_unit — a
    # behavior parameter through the constructor/CLI only, never a weight,
    # never a new cross-life state. None keeps the registered 2.5 bit for bit.
    if args.walk_cost_per_unit is not None and args.walk_cost_per_unit <= 0:
        raise SystemExit("--walk-cost-per-unit must be > 0")
    cost_kwargs = (
        {} if args.walk_cost_per_unit is None else {"walk_cost_per_unit": args.walk_cost_per_unit}
    )

    out = Path(args.out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"refusing to write into non-empty directory {out}")
    out.mkdir(parents=True, exist_ok=True)

    b1_planner = None
    if args.policy == "b1":
        # The B1 arm (docs/32 §1.3-2) runs K same-capacity world-model members;
        # no candidate checkpoint is involved. The carrier agent borrows the
        # members' shared architecture; its own weights are never consulted.
        b1_planner = B1Planner.from_directory(args.ensemble_dir, device=args.device)
        core, latent, liquid_mode, max_move = b1_planner.architecture
        agent = NeuralIndividual(
            max_move=max_move,
            device=args.device,
            core=core,
            latent=latent,
            liquid_mode=liquid_mode,
            memory_tau=args.memory_tau,
            trip_gate=args.trip_gate,
            **margin_kwargs,
            **cost_kwargs,
        )
        agent.attach_b1(b1_planner)
    else:
        agent = NeuralIndividual.load_checkpoint(
            args.checkpoint,
            device=args.device,
            memory_tau=args.memory_tau,
            trip_gate=args.trip_gate,
            **margin_kwargs,
            **cost_kwargs,
        )
    agent.freeze()
    agent.proposal_source = args.proposal_source
    if args.wander_memory:
        # docs/58 (queue 2): arm the wander-fallback memory guidance on the
        # body's own SpatialMemory. A behavior switch through the CLI only,
        # same contract as the trip parameters — never a checkpoint weight.
        agent.memory.wander_memory = True
    agent.veto_enabled = not args.no_veto
    agent.veto_gate_threshold = args.veto_gate_threshold
    agent.bucket_gate_ratio = args.bucket_gate_ratio
    if args.plan_depth is not None:
        agent.plan_depth = args.plan_depth
    if args.policy == "plan":
        agent.act_mode = "plan"
    if args.no_memory:
        agent.use_memory = False
    if args.policy == "reflex":
        original_act = agent.act
        agent.act = lambda observation: agent.actions[reflex_action(_encode(observation))]
    elif args.policy == "random":
        import random as _random
        rng = _random.Random(0)
        agent.act = lambda observation: agent.actions[rng.randrange(len(agent.actions))]

    conditions = args.conditions.split(",")
    family_seeds = None
    band_start, band_end = None, None
    if world_family_file is not None:
        if len(conditions) != 1:
            raise SystemExit(
                "--world-family evaluates one family condition per run; pass "
                "exactly one --conditions name (used as the record label)"
            )
        band_start, band_end = args.eval_band
        if band_start > band_end:
            raise SystemExit(f"--eval-band must be START END with START <= END, got {args.eval_band}")
        family_seeds = list(range(band_start, band_end + 1))[: args.n]
        if len(family_seeds) < args.n:
            raise SystemExit(
                f"--eval-band [{band_start}, {band_end}] holds {len(family_seeds)} "
                f"seeds < n={args.n} (docs/34 §2.2-6: first n of the band)"
            )
    # H1b step 3 (docs/47): the ledger telemetry aggregates every finished
    # life's per-life ledger; the dict is handed to run_condition by
    # reference, mutated as episodes finish, and read into the protocol block
    # when the summary is written at eval end. All zeros when the gate is off.
    ledger_telemetry = {
        "lives": 0,
        "baseline_damage": 0.0,
        "baseline_steps": 0,
        "buckets": {},
    }
    summary = {
        "protocol": {
            "checkpoint": args.checkpoint,
            "n_per_condition": args.n,
            "horizon": args.horizon,
            "seed_offset": args.seed_offset,
            "conditions": conditions,
            "plan_depth": agent.plan_depth,
            "policy": args.policy,
            "proposal_source": getattr(agent, "proposal_source", "neural_reflex"),
            "veto_enabled": bool(getattr(agent, "veto_enabled", True)),
            "veto_gate_threshold": getattr(agent, "veto_gate_threshold", None),
            "gate_stats": getattr(agent, "gate_stats", None),
            "no_memory": bool(args.no_memory),
            "memory_enabled": bool(agent.use_memory and agent.act_mode != "b1"),
            "core": agent.core,
            "memory": {
                "tau": agent.memory.decay_tau,
                "trip_gate": agent.memory.trip_gate,
                "trip_margin": agent.memory.trip_margin,
                "trip_confidence": agent.memory.trip_confidence,
                "walk_cost_per_unit": agent.memory.walk_cost_per_unit,
            },
        },
        "model_version": agent.version,
        "model_signature": agent.model.signature(),
        "conditions": [],
    }
    if b1_planner is not None:
        summary["protocol"]["ensemble_dir"] = args.ensemble_dir
        summary["protocol"]["b1_member_count"] = len(b1_planner.members)
        summary["protocol"]["b1_members"] = [
            {"path": str(path), "sha256": sha}
            for path, sha in zip(b1_planner.member_paths, b1_planner.member_sha256)
        ]
    if world_family_file is not None:
        summary["protocol"]["world_family"] = {
            "path": world_family_file.path,
            "sha256": world_family_file.sha256,
            "families": [
                {"family_id": family.family_id, "digest": digest}
                for family, digest in zip(world_family_file.families, world_family_file.family_digests)
            ],
            "eval_band": [band_start, band_end],
        }
    if args.trip_margin_override is not None:
        summary["protocol"]["trip_margin_override"] = args.trip_margin_override
    if args.walk_cost_per_unit is not None:
        # docs/48 §5 recalibration pilot: the effective value is already
        # recorded in protocol.memory.walk_cost_per_unit; the override key
        # marks the run as a recalibration arm (default path stays byte-identical).
        summary["protocol"]["walk_cost_per_unit_override"] = args.walk_cost_per_unit
    if args.wander_memory:
        # docs/58 (queue 2): recorded only when armed — the default path's
        # protocol block stays byte-identical.
        summary["protocol"]["wander_memory"] = True
    if args.bucket_gate_ratio is not None:
        # H1b step 3 (docs/47): recorded only when the gate is armed — the
        # default path's protocol block stays byte-identical. The ledger dict
        # is the same object run_condition mutates, so the values read here
        # are the eval-end aggregates.
        summary["protocol"]["bucket_gate_ratio"] = args.bucket_gate_ratio
        summary["protocol"]["ledger"] = ledger_telemetry
    if semantic is not None:
        store_sha = hashlib.sha256(semantic.store.store_path.read_bytes()).hexdigest()
        manifest_sha = (
            hashlib.sha256(semantic.store.manifest_path.read_bytes()).hexdigest()
            if semantic.store.manifest_path.exists()
            else None
        )
        # docs/35 §3.4: the protocol block records what was retrieved, with
        # what parameters, and what tier took effect — per life (lives is the
        # injector's live list, filled during the runs below).
        summary["protocol"]["semantic_memory"] = {
            "store": args.semantic_memory,
            "store_sha256": store_sha,
            "manifest_sha256": manifest_sha,
            "n_entries": len(semantic.store),
            "k": args.semantic_k,
            "weights": RETRIEVAL_WEIGHTS,
            "tier_thresholds": TIER_THRESHOLDS,
            "trip_margin_by_tier": TRIP_MARGIN_BY_TIER,
            "lives": semantic.lives,
        }
    for condition in conditions:
        if world_family_file is not None:
            record = run_condition(agent, condition, family_seeds, out, args.horizon, world_family=world_family_file, semantic=semantic, ledger_telemetry=ledger_telemetry, approach_gate=args.approach_gate, approach_gate_mode=args.approach_gate_mode, approach_gate_energy_frac=args.approach_gate_energy_frac)
        else:
            get_family(condition)  # refuse unknown conditions before any episode runs
            # docs/61 replication: n may exceed the registered 80-seed band. The
            # seeds are then the band's registered start extended upward
            # (band_start .. band_start + n - 1, plus --seed-offset), e.g.
            # offset 210000 + p_hazard band start 800 -> seeds 210800-213049 at
            # n 2250. For n <= band length this is bit-for-bit the registered
            # behaviour: every registered band is a contiguous 80-seed range,
            # so list(band)[:n] is exactly band_start .. band_start + n - 1.
            band_start = 0 if condition == "clean" else seed_band(condition).start
            seeds = [band_start + index + args.seed_offset for index in range(args.n)]
            record = run_condition(agent, condition, seeds, out, args.horizon, semantic=semantic, ledger_telemetry=ledger_telemetry, approach_gate=args.approach_gate, approach_gate_mode=args.approach_gate_mode, approach_gate_energy_frac=args.approach_gate_energy_frac)
        summary["conditions"].append(record)
        print(
            f"{condition}: survived {record['survived']}/{record['episodes']}"
            f" mean {record['mean_steps']} median {record['median_steps']}",
            flush=True,
        )
    if semantic is not None:
        tiers: dict[str, int] = {}
        for life in semantic.lives:
            tiers[life["tier"]] = tiers.get(life["tier"], 0) + 1
        print(
            f"semantic memory: {len(semantic.lives)} lives retrieved, tiers {tiers}",
            flush=True,
        )
    # docs/32 §2.1: the probe-isolation assertion — the model signature is
    # recorded at the start and re-recorded after the last episode; the
    # analysis refuses any pair that differs.
    summary["protocol"]["approach_gate"] = bool(getattr(args, "approach_gate", False))
    summary["protocol"]["approach_gate_mode"] = getattr(args, "approach_gate_mode", "forage")
    summary["protocol"]["approach_gate_energy_frac"] = getattr(args, "approach_gate_energy_frac", 0.3)
    summary["model_signature_end"] = agent.model.signature()
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
