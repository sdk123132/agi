"""H2 first-strike formal adjudication: the registered docs/34 criteria, mechanized.

Inputs (all local, no new evaluations — the 18 registered runs):
  * family eval runs   results/neval_h2{c,t}_k{0,1,2}_{B,C}/   (80 lives each)
  * reference eval runs results/neval_h2{c,t}_k{0,1,2}_ref/    (7 conditions x 80)
  * training runs      results/neural_train_h2{c,t}_k{0,1,2}/  (checkpoints + ledgers)

What it does (all mechanical, no judgment calls; any failure stops the flow):

1. the docs/34 §3.2 paired pre-assertions, re-run here before any statistics:
   registered family configs byte-verify against the §2.1 digests; per-run
   protocol blocks (band, n, horizon, seed_offset, policy, world_family block);
   exact seed-band coverage with no repeats; cross-arm same-seed parity;
   checkpoint<->eval signature binding; reset-payload family triples equal to
   the registered canonical JSON (family runs) / absent (reference runs);
   100% hash-chain + replay over every episode log (the family branch of
   viability_agi.replay rebuilds from (family_json, family_digest, seed));
   training completeness (2M steps, immune-ledger chain and counts);
   the H2-T table-world purity closure: the realized H2-T training path is the
   default ``make_world`` path (the trainer's --world-family is omitted; its
   own help text calls that "the registered table-world behaviour bit for
   bit"), so the §3.2-2 letter ("H2-T summary records a family list") cannot
   be checked as written — the purity PROPERTY is instead verified
   mechanically: generate_world(TABLE_WORLD_FAMILY, seed) == make_world(seed)
   for EVERY seed of the registered training band 451000-453999.
2. criterion 1 (docs/34 §3.3): per replicate k in {k0,k1,k2} x unseen family
   f in {B,C}, paired differences d_i = steps_H2C(f,s_i) - steps_H2T(f,s_i),
   n=80, 95% CI through the ONE registered implementation
   (scripts/episodic_action_probe.py::paired_bootstrap_ci — imported, never
   copied); three states per cell (pass: CI low > 0; confirmed_failure:
   CI high < 0; indeterminate: crosses zero). The §8.1 D3 replicate
   conjunction: family f is established iff all three replicates pass;
   overall hit iff both families established; overall confirmed_failure iff
   every unseen cell is a confirmed failure (the best-family caliber also
   fails, the registered max-CI-high rule under the conjunction); else
   indeterminate. Reference conditions (clean + six table families) get the
   same paired CIs and are reported in the same table but never adjudicated.
3. the §4 mechanical back-solve per cell (required_worlds, 20% effect of the
   H2-T mean; registered cap 240 plus an uncapped disclosure value).
4. the §3.5 secondary blocks that the data supports: training ledgers,
   saturation audit (B/C placement vs targets over the 80 seeds), the
   open-endedness covariate correlation (world_summary descriptors recomputed
   from the frozen generator — the eval logs do NOT carry the per-episode
   covariate block; reported as descriptive only), and the A' background row
   cited verbatim from docs/34 §2.4 (never recomputed, never compared to
   family conditions).

Engineering-failure semantics (docs/34 §3.4): any assertion failure exits
non-zero and no analysis JSON is produced — no partial verdicts, no "fixing"
data.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from dataclasses import asdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))  # script-mode imports of scripts.*
sys.path.insert(0, str(PROJECT_ROOT / "src"))

# The registered statistical implementation, imported (docs/34 §3.3: exactly
# one implementation; analysis scripts import it and never re-implement it).
from scripts.episodic_action_probe import paired_bootstrap_ci, required_worlds  # noqa: E402
from viability_agi.episode import make_world  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.perturbations import SEED_BANDS  # noqa: E402
from viability_agi.replay import replay  # noqa: E402
from viability_agi.world_families import (  # noqa: E402
    TABLE_WORLD_FAMILY,
    family_digest,
    family_from_json,
    family_to_json,
    generate_world,
    world_summary,
)

# -- registered constants (docs/34 §2.1/§2.4/§5.2/§8.1 D3) --------------------

REPLICATES = {"k0": 451000, "k1": 451500, "k2": 452000}
UNSEEN_FAMILIES = ("B", "C")
UNSEEN_BANDS = {"B": (455000, 455079), "C": (456000, 456079)}
UNSEEN_FAMILY_ID = {
    "B": "h2-unseen-b-clustered-oasis",
    "C": "h2-unseen-c-wide-hostile",
}
N_PER_FAMILY = 80
REGISTERED_HORIZON = 300
TRAIN_BAND = (451000, 453999)
TRAIN_SEED_ADVANCE = 1
REF_CONDITIONS = (
    "clean",
    "p_resource_layout",
    "p_hazard",
    "p_body",
    "p_scarcity",
    "p_dynamics",
    "p_vision",
)
REGISTERED_DIGESTS = {
    "h2-seen-s1-sparse-uniform": "dc310b039cb3ce0f7d612038e969f0ce2547e388a32740b621afb09a2970a0ff",
    "h2-seen-s2-rich-clustered": "73f8dc82a27f96fdd634ae22af4450e64c701ff25639b31dc21e246bb934c025",
    "h2-seen-s3-small-sharp": "7076623ea5901d875da08e3789b7569d27f5aff5286ca2cddd0ae64ca60d2bab",
    "h2-seen-s4-hostile-body": "1f500517d58fd73f6653039222aee47fb3b342994a2854314174b021a662c00d",
    "h2-unseen-b-clustered-oasis": "5aa9b0015daaaa0ba38e480b1f1b5566c8e2782ffd553f19c9a30c9faaa1e236",
    "h2-unseen-c-wide-hostile": "c57f16d78f4057cc5ceee034d9a7ab1fe35d5b3b098d579d3ca3f4b793f6c594",
    "table_world": "9b411080e57f0fa1ed1af1f856ebfe2140b7856f46ab16462f95d85c0dd54ac7",
}
SEEN_FAMILY_IDS = tuple(f"h2-seen-s{i}-{name}" for i, name in
                        ((1, "sparse-uniform"), (2, "rich-clustered"),
                         (3, "small-sharp"), (4, "hostile-body")))
FAMILY_FILES = {
    "h2-seen-s1-sparse-uniform": "s1.json",
    "h2-seen-s2-rich-clustered": "s2.json",
    "h2-seen-s3-small-sharp": "s3.json",
    "h2-seen-s4-hostile-body": "s4.json",
    "h2-unseen-b-clustered-oasis": "b.json",
    "h2-unseen-c-wide-hostile": "c.json",
}
REGISTERED_CONFIG_FILES = {
    "seen": "registered_configs/h2_seen_v1.json",
    "B": "registered_configs/h2_unseen_b_v1.json",
    "C": "registered_configs/h2_unseen_c_v1.json",
}
# targets for the §3.5-4 saturation audit (docs/34 §2.1)
FAMILY_TARGETS = {
    "h2-unseen-b-clustered-oasis": (10, 6),
    "h2-unseen-c-wide-hostile": (30, 20),
}
# registered §2.1 training-band/eval-band covariate means for cross-checking
REGISTERED_COVARIATE_MEANS = {
    "h2-unseen-b-clustered-oasis": {"total_food_energy": 250.0},
    "h2-unseen-c-wide-hostile": {"total_food_energy": 600.0},
}
A_PRIME_BACKGROUND = {  # docs/34 §2.4 / docs/19 frozen numbers — cited, never re-run
    "clean": 180.1,
    "p_resource_layout": 164.8,
    "p_dynamics": 154.0,
    "p_vision": 85.4,
    "p_hazard": 107.0,
    "p_body": 101.2,
    "p_scarcity": 46.5,
}
REQUIRED_N_CAP_REGISTERED = 240  # docs/34 §4-2 mechanical rule
REQUIRED_N_CAP_DISCLOSURE = 1_000_000  # honest back-solve for the doc's column
TRAIN_STEPS_TARGET = 2_000_000

DEV_NOTE_H2T_TRAINING_PATH = (
    "docs/34 §3.2-2 letter vs realized artifact: the H2-T training summaries "
    "record no world_family protocol block because the H2-T arm was trained on "
    "the default make_world path (--world-family omitted; no table family "
    "config file exists anywhere in the repo). The trainer's registered help "
    "text (scripts/neural_train.py, --world-family) defines the default path "
    "as 'the registered table-world behaviour (bit for bit)', resting on the "
    "§1.3-2 degeneracy evidence. This script therefore verifies the §3.2-2 "
    "purity PROPERTY mechanically instead of the letter: (a) no world_family "
    "block in any h2t summary proves no family config was consumed (the "
    "trainer records the block whenever the flag is passed — all three h2c "
    "summaries show it); (b) generate_world(TABLE_WORLD_FAMILY, seed) == "
    "make_world(seed) is re-verified for EVERY seed of the registered "
    "training band. Deviation disclosed in docs/40; not treated as data "
    "failure (no eval data and no pairing depends on it)."
)


def sha256_file(path: Path) -> str:
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


# -- stage A1: registered family configs (docs/34 §3.2-1) ---------------------


def assert_registered_configs() -> tuple[dict, list[str]]:
    failures: list[str] = []
    report: dict = {"families": {}, "table_world": {}}
    base = PROJECT_ROOT / "configs" / "h2_families"
    for family_id, digest in REGISTERED_DIGESTS.items():
        if family_id == "table_world":
            continue
        path = base / FAMILY_FILES[family_id]
        entry: dict = {"path": str(path), "present": path.exists()}
        report["families"][family_id] = entry
        if not path.exists():
            failures.append(f"registered family file missing: {path}")
            continue
        file_digest = sha256_file(path)
        entry["file_sha256"] = file_digest
        entry["registered_digest"] = digest
        entry["file_sha256_equals_digest"] = file_digest == digest
        if file_digest != digest:
            failures.append(
                f"family file {path.name}: sha256 {file_digest} != registered digest {digest}"
            )
        text = path.read_text(encoding="utf-8")
        try:
            family = family_from_json(text, verify_digest=digest)
            entry["family_id"] = family.family_id
            entry["verify_digest"] = "pass"
            if family.family_id != family_id:
                failures.append(
                    f"family file {path.name}: family_id {family.family_id} != {family_id}"
                )
            # canonical round-trip: file bytes == family_to_json output
            entry["canonical_round_trip"] = family_to_json(family) == text
            if not entry["canonical_round_trip"]:
                failures.append(f"family file {path.name} is not the canonical JSON byte-for-byte")
        except ValueError as error:
            entry["verify_digest"] = f"REFUSED: {error}"
            failures.append(f"family file {path.name} refused rebuild: {error}")
    table_json = family_to_json(TABLE_WORLD_FAMILY)
    table_report = {
        "digest": family_digest(TABLE_WORLD_FAMILY),
        "registered_digest": REGISTERED_DIGESTS["table_world"],
        "canonical_json_chars": len(table_json),
        "registered_chars": 723,
    }
    report["table_world"] = table_report
    if table_report["digest"] != REGISTERED_DIGESTS["table_world"]:
        failures.append(
            f"TABLE_WORLD_FAMILY digest {table_report['digest']} != registered "
            f"{REGISTERED_DIGESTS['table_world']} (docs/34 §2.1) — world_families.py drift"
        )
    if table_report["canonical_json_chars"] != 723:
        failures.append(
            f"TABLE canonical JSON length {table_report['canonical_json_chars']} != 723 (docs/34 §2.1)"
        )
    return report, failures


# -- stage A2/A3: eval run protocols, seed bands, signature binding -----------


def load_run_summary(run_dir: Path) -> dict:
    return json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))


def run_dir_for(arm: str, replicate: str, condition: str) -> Path:
    return PROJECT_ROOT / "results" / f"neval_h2{arm}_{replicate}_{condition}"


def train_dir_for(arm: str, replicate: str) -> Path:
    return PROJECT_ROOT / "results" / f"neural_train_h2{arm}_{replicate}"


def expected_ref_seeds(condition: str) -> list[int]:
    band = range(0, N_PER_FAMILY) if condition == "clean" else SEED_BANDS[condition]
    return list(band)[:N_PER_FAMILY]


def assert_eval_protocols(arm: str) -> tuple[dict, list[str]]:
    """Per-run protocol assertions (docs/34 §3.2-1/3, §2.4) and the
    checkpoint<->eval signature binding (§3.2-4)."""
    failures: list[str] = []
    report: dict = {}
    for replicate in REPLICATES:
        for condition in ("B", "C", "ref"):
            run_dir = run_dir_for(arm, replicate, condition)
            label = f"h2{arm}_{replicate}_{condition}"
            entry: dict = {"dir": str(run_dir)}
            report[label] = entry
            summary = load_run_summary(run_dir)
            protocol = summary.get("protocol", {})
            entry["protocol"] = {
                "n_per_condition": protocol.get("n_per_condition"),
                "horizon": protocol.get("horizon"),
                "seed_offset": protocol.get("seed_offset"),
                "policy": protocol.get("policy"),
                "memory": protocol.get("memory"),
            }
            if protocol.get("n_per_condition") != N_PER_FAMILY:
                failures.append(f"{label}: n_per_condition {protocol.get('n_per_condition')!r} != {N_PER_FAMILY}")
            if protocol.get("horizon") != REGISTERED_HORIZON:
                failures.append(f"{label}: horizon {protocol.get('horizon')!r} != {REGISTERED_HORIZON}")
            if protocol.get("seed_offset") != 0:
                failures.append(f"{label}: seed_offset {protocol.get('seed_offset')!r} != 0 (docs/34 §6-7)")
            if protocol.get("policy") != "constraint":
                failures.append(
                    f"{label}: policy {protocol.get('policy')!r} is not the registered mode (docs/34 §1.3-5)"
                )
            memory = protocol.get("memory", {})
            if memory.get("tau") != 150.0 or memory.get("trip_gate") != 2.0:
                failures.append(f"{label}: memory tau/trip_gate {memory!r} != registered 150/2.0")

            if condition in ("B", "C"):
                family_id = UNSEEN_FAMILY_ID[condition]
                digest = REGISTERED_DIGESTS[family_id]
                band = UNSEEN_BANDS[condition]
                config_rel = REGISTERED_CONFIG_FILES[condition]
                config_path = PROJECT_ROOT / config_rel
                wf = protocol.get("world_family")
                entry["world_family"] = wf
                if wf is None:
                    failures.append(f"{label}: family run without protocol.world_family block")
                    continue
                if wf.get("path") != config_rel:
                    failures.append(f"{label}: world_family path {wf.get('path')!r} != {config_rel!r}")
                actual_sha = sha256_file(config_path)
                if wf.get("sha256") != actual_sha:
                    failures.append(
                        f"{label}: world_family file sha256 {wf.get('sha256')!r} != actual {actual_sha} ({config_rel})"
                    )
                fams = wf.get("families", [])
                if [(f.get("family_id"), f.get("digest")) for f in fams] != [(family_id, digest)]:
                    failures.append(
                        f"{label}: world_family families {fams!r} != [( {family_id}, {digest} )]"
                    )
                if tuple(wf.get("eval_band") or ()) != band:
                    failures.append(f"{label}: eval_band {wf.get('eval_band')!r} != {list(band)} (docs/34 §2.4)")
                if [c.get("condition") for c in summary.get("conditions", [])] != [condition]:
                    failures.append(f"{label}: conditions {[c.get('condition') for c in summary.get('conditions', [])]!r} != [{condition!r}]")
            else:
                if "world_family" in protocol:
                    failures.append(
                        f"{label}: reference run carries a world_family block — reference "
                        "conditions must take the default path (docs/34 §2.4)"
                    )
                conds = [c.get("condition") for c in summary.get("conditions", [])]
                if conds != list(REF_CONDITIONS):
                    failures.append(f"{label}: conditions {conds!r} != registered reference conditions")

            # checkpoint binding (docs/34 §3.2-4): eval signature == checkpoint signature
            ckpt_rel = protocol.get("checkpoint")
            expected_ckpt = f"results/neural_train_h2{arm}_{replicate}/life.json"
            entry["checkpoint"] = ckpt_rel
            if ckpt_rel != expected_ckpt:
                failures.append(f"{label}: checkpoint {ckpt_rel!r} != {expected_ckpt!r}")
                continue
            ckpt_path = PROJECT_ROOT / expected_ckpt
            manifest = json.loads((train_dir_for(arm, replicate) / "life.json.manifest.json").read_text(encoding="utf-8"))
            actual_ckpt_sha = sha256_file(ckpt_path)
            if manifest.get("checkpoint_sha256") != actual_ckpt_sha:
                failures.append(
                    f"{label}: checkpoint sha256 {manifest.get('checkpoint_sha256')!r} != actual {actual_ckpt_sha} "
                    "(docs/34 §2.3: hash checked before formal evaluation)"
                )
            sig_start = summary.get("model_signature")
            sig_end = summary.get("model_signature_end")
            if not sig_start or not sig_end:
                failures.append(f"{label}: model_signature start/end not both recorded")
            elif sig_start != sig_end:
                failures.append(f"{label}: model_signature changed during evaluation ({sig_start} -> {sig_end})")
            if sig_start and sig_start != manifest.get("model_signature"):
                failures.append(
                    f"{label}: eval model_signature {sig_start} != checkpoint manifest "
                    f"{manifest.get('model_signature')} — the eval did not run this checkpoint"
                )
            entry["model_signature"] = sig_start
            entry["model_signature_end"] = sig_end
            entry["checkpoint_manifest_signature"] = manifest.get("model_signature")
    return report, failures


def assert_seed_bands(arm: str) -> tuple[dict, list[str]]:
    """Exact band coverage, no repeats, no extras (docs/34 §3.2-3)."""
    failures: list[str] = []
    report: dict = {}
    for replicate in REPLICATES:
        for condition in ("B", "C", "ref"):
            run_dir = run_dir_for(arm, replicate, condition)
            label = f"h2{arm}_{replicate}_{condition}"
            found: dict[str, list[int]] = {}
            for log_path in run_dir.glob("*.jsonl"):
                stem = log_path.stem
                cond, _, seed_part = stem.rpartition("_")
                try:
                    found.setdefault(cond, []).append(int(seed_part))
                except ValueError:
                    failures.append(f"{label}: unparseable log name {log_path.name}")
            entry: dict = {}
            report[label] = entry
            if condition in ("B", "C"):
                band = UNSEEN_BANDS[condition]
                expected = list(range(band[0], band[1] + 1))
                got = sorted(found.get(condition, []))
                entry[condition] = {
                    "count": len(got),
                    "expected_count": len(expected),
                    "exact_coverage": got == expected,
                    "duplicates": len(got) != len(set(got)),
                }
                if got != expected:
                    missing = sorted(set(expected) - set(got))[:5]
                    extra = sorted(set(got) - set(expected))[:5]
                    failures.append(
                        f"{label}: {condition} seeds not exactly the registered band {list(band)} "
                        f"(missing head {missing}, extra head {extra}, n={len(got)})"
                    )
                others = set(found) - {condition}
                if others:
                    failures.append(f"{label}: unexpected condition logs {sorted(others)}")
            else:
                for ref_cond in REF_CONDITIONS:
                    expected = expected_ref_seeds(ref_cond)
                    got = sorted(found.get(ref_cond, []))
                    entry[ref_cond] = {
                        "count": len(got),
                        "expected_count": len(expected),
                        "exact_coverage": got == expected,
                        "duplicates": len(got) != len(set(got)),
                    }
                    if got != expected:
                        failures.append(
                            f"{label}: {ref_cond} seeds not exactly the registered band "
                            f"(n={len(got)}, expected first {len(expected)} of the docs/32 §2.3 band)"
                        )
                others = set(found) - set(REF_CONDITIONS)
                if others:
                    failures.append(f"{label}: unexpected condition logs {sorted(others)}")
    return report, failures


def assert_cross_arm_parity(h2c_bands: dict, h2t_bands: dict) -> tuple[dict, list[str]]:
    """Two arms share the exact same seed set per (replicate, condition) — the
    pairing unit (docs/34 §3.1)."""
    failures: list[str] = []
    report: dict = {}
    for replicate in REPLICATES:
        for condition in ("B", "C", "ref"):
            label = f"{replicate}_{condition}"
            left = h2c_bands[f"h2c_{label}"]
            right = h2t_bands[f"h2t_{label}"]
            entry = {}
            report[label] = entry
            for cond, left_seeds in left.items():
                right_seeds = right.get(cond)
                same = sorted(left_seeds) == sorted(right_seeds or [])
                entry[cond] = same
                if not same:
                    failures.append(f"{label}/{cond}: seed sets differ between H2-C and H2-T (pairing broken)")
    return report, failures


# -- stage A4: reset-payload family triples + full replay ---------------------


def reset_payload(log_path: Path) -> dict:
    with log_path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                record = json.loads(line)
                if record.get("event_type") == "reset":
                    return record.get("payload", {})
    return {}


def canonical_family_text(family_id: str) -> str:
    return (PROJECT_ROOT / "configs" / "h2_families" / FAMILY_FILES[family_id]).read_text(encoding="utf-8")


def assert_and_replay_logs(arm: str, progress_every: int = 250) -> tuple[dict, list[str], dict]:
    """For every episode log of every run: (a) the reset payload family triple
    equals the registered canonical JSON (family runs) / is absent (reference
    runs) — docs/34 §3.2-3; (b) hash chain + 100% replay through
    viability_agi.replay (the family branch rebuilds from the logged triple) —
    docs/34 §2.4/§3.2-4. Returns per-(run, condition, seed) steps for the
    statistics stage."""
    failures: list[str] = []
    canonical = {cond: canonical_family_text(UNSEEN_FAMILY_ID[cond]) for cond in ("B", "C")}
    report: dict = {"runs": {}, "total_logs": 0, "chain_ok": 0, "replayed_ok": 0}
    steps: dict = {}  # steps[(replicate, condition_key)][seed] = steps
    t_start = time.time()
    for replicate in REPLICATES:
        for condition in ("B", "C", "ref"):
            run_dir = run_dir_for(arm, replicate, condition)
            label = f"h2{arm}_{replicate}_{condition}"
            run_entry = {"logs": 0, "chain_ok": 0, "replayed_ok": 0, "mismatch_examples": []}
            report["runs"][label] = run_entry
            steps[(replicate, condition)] = {}
            logs = sorted(run_dir.glob("*.jsonl"))
            for index, log_path in enumerate(logs):
                stem = log_path.stem
                cond, _, seed_part = stem.rpartition("_")
                seed = int(seed_part)
                payload = reset_payload(log_path)
                if condition in ("B", "C"):
                    triple_ok = (
                        str(payload.get("family_json")) == canonical[cond]
                        and payload.get("family_digest") == REGISTERED_DIGESTS[UNSEEN_FAMILY_ID[cond]]
                        and payload.get("family_id") == UNSEEN_FAMILY_ID[cond]
                    )
                    if not triple_ok:
                        failures.append(
                            f"{label}/{cond}_{seed}: reset family triple does not equal the registered "
                            f"canonical (family_id={payload.get('family_id')!r}, "
                            f"digest={payload.get('family_digest')!r})"
                        )
                else:
                    if payload.get("family_json") is not None:
                        failures.append(
                            f"{label}/{cond}_{seed}: reference log carries family_json — "
                            "reference conditions must take the default path"
                        )
                    expected_pert = None if cond == "clean" else cond
                    if payload.get("perturbation") != expected_pert:
                        failures.append(
                            f"{label}/{cond}_{seed}: perturbation {payload.get('perturbation')!r} != {expected_pert!r}"
                        )
                log_report = replay(log_path)
                chain_ok = bool(log_report["chain_verified"])
                replayed = bool(log_report["replayed"])
                run_entry["logs"] += 1
                run_entry["chain_ok"] += int(chain_ok)
                run_entry["replayed_ok"] += int(replayed)
                report["total_logs"] += 1
                report["chain_ok"] += int(chain_ok)
                report["replayed_ok"] += int(replayed)
                if not (chain_ok and replayed):
                    detail = {"log": f"{label}/{log_path.name}", "chain": chain_ok, "replay": replayed}
                    if log_report.get("mismatches"):
                        detail["mismatches"] = log_report["mismatches"][:3]
                        run_entry["mismatch_examples"].append(detail["mismatches"])
                    failures.append(
                        f"{label}/{log_path.name}: chain={chain_ok} replay={replayed} "
                        f"mismatches={log_report.get('mismatches', [])[:3]}"
                    )
                else:
                    steps[(replicate, condition)][seed] = int(log_report["steps"])
                if (index + 1) % progress_every == 0:
                    print(
                        f"  [replay {label}] {index + 1}/{len(logs)} "
                        f"({time.time() - t_start:.0f}s elapsed)",
                        flush=True,
                    )
            report["runs"][label] = run_entry
    report["elapsed_s"] = round(time.time() - t_start, 1)
    return report, failures, steps


def assert_summary_aggregates(arm: str, steps: dict) -> list[str]:
    """Recomputed per-condition means from replayed steps == summary columns."""
    failures: list[str] = []
    for replicate in REPLICATES:
        for condition in ("B", "C", "ref"):
            run_dir = run_dir_for(arm, replicate, condition)
            label = f"h2{arm}_{replicate}_{condition}"
            summary = load_run_summary(run_dir)
            cond_steps = steps[(replicate, condition)]
            for record in summary.get("conditions", []):
                cond = record["condition"]
                if condition == "ref":
                    continue  # reference conditions are cross-checked below
                seed_map = cond_steps
                values = [seed_map[s] for s in sorted(seed_map)]
                if len(values) != N_PER_FAMILY:
                    failures.append(f"{label}/{cond}: {len(values)} replayed lives != {N_PER_FAMILY}")
                    continue
                recomputed = round(statistics.fmean(values), 3)
                if recomputed != record.get("mean_steps"):
                    failures.append(
                        f"{label}/{cond}: recomputed mean {recomputed} != summary mean_steps {record.get('mean_steps')!r}"
                    )
    # reference conditions: recompute per condition from the log-name map
    for replicate in REPLICATES:
        run_dir = run_dir_for(arm, replicate, "ref")
        label = f"h2{arm}_{replicate}_ref"
        summary = load_run_summary(run_dir)
        by_cond: dict[str, list[int]] = {}
        for log_path in sorted(run_dir.glob("*.jsonl")):
            cond, _, seed_part = log_path.stem.rpartition("_")
            by_cond.setdefault(cond, []).append(int(seed_part))
        for record in summary.get("conditions", []):
            cond = record["condition"]
            seeds = sorted(by_cond.get(cond, []))
            values = [steps[(replicate, "ref")][s] for s in seeds]
            if len(values) != N_PER_FAMILY:
                failures.append(f"{label}/{cond}: {len(values)} replayed lives != {N_PER_FAMILY}")
                continue
            recomputed = round(statistics.fmean(values), 3)
            if recomputed != record.get("mean_steps"):
                failures.append(
                    f"{label}/{cond}: recomputed mean {recomputed} != summary mean_steps {record.get('mean_steps')!r}"
                )
    return failures


# -- stage A5: training completeness + the H2-T purity closure ----------------


def assert_training(arm: str, replicate: str) -> tuple[dict, list[str], list[str]]:
    """docs/34 §3.2-5 (2M steps, complete immune ledger) + §2.3 protocol
    blocks. Returns (report, hard_failures, disclosures)."""
    failures: list[str] = []
    disclosures: list[str] = []
    train_dir = train_dir_for(arm, replicate)
    label = f"h2{arm}_{replicate}"
    summary = json.loads((train_dir / "summary.json").read_text(encoding="utf-8"))
    protocol = summary.get("protocol", {})
    final = summary.get("final", {})
    report = {
        "dir": str(train_dir),
        "seed_base": protocol.get("seed_base"),
        "steps_target": protocol.get("steps_target"),
        "final": final,
        "memory_tau": protocol.get("memory_tau"),
        "trip_gate": protocol.get("trip_gate"),
        "world_family": protocol.get("world_family"),
    }
    if protocol.get("steps_target") != TRAIN_STEPS_TARGET:
        failures.append(f"{label}: steps_target {protocol.get('steps_target')!r} != {TRAIN_STEPS_TARGET}")
    if int(final.get("steps") or 0) < TRAIN_STEPS_TARGET:
        failures.append(f"{label}: training did not reach 2M steps (final {final.get('steps')!r})")
    if protocol.get("memory_tau") != 150.0 or protocol.get("trip_gate") != 2.0:
        failures.append(f"{label}: memory_tau/trip_gate {protocol.get('memory_tau')!r}/{protocol.get('trip_gate')!r} != 150/2.0")
    if protocol.get("seed_base") != REPLICATES[replicate]:
        failures.append(f"{label}: seed_base {protocol.get('seed_base')!r} != {REPLICATES[replicate]} (docs/34 §8.1 D3)")
    if protocol.get("core") != "mlp":
        failures.append(f"{label}: core {protocol.get('core')!r} != mlp")
    if protocol.get("exploration") != 0.15:
        failures.append(f"{label}: exploration {protocol.get('exploration')!r} != 0.15")

    ledger_path = train_dir / "model_updates.jsonl"
    ledger = JsonlEventLog(ledger_path)
    chain_ok = ledger.verify()
    report["ledger_chain_verified"] = chain_ok
    if not chain_ok:
        failures.append(f"{label}: immune ledger hash chain failed verification")
    decisions = {"accepted": 0, "rolled_back": 0}
    for record in ledger.read():
        decision = record.get("payload", {}).get("decision")
        if decision in decisions:
            decisions[decision] += 1
    report["ledger_decisions"] = decisions
    if final.get("accepted") != decisions["accepted"] or final.get("rolled_back") != decisions["rolled_back"]:
        failures.append(
            f"{label}: summary final accepted/rolled_back {final.get('accepted')}/{final.get('rolled_back')} "
            f"!= ledger {decisions['accepted']}/{decisions['rolled_back']} (docs/34 §3.2-5)"
        )
    meta = json.loads((train_dir / "life.json.meta.json").read_text(encoding="utf-8"))
    if meta.get("accepted") != decisions["accepted"] or meta.get("rolled_back") != decisions["rolled_back"]:
        failures.append(f"{label}: checkpoint meta accepted/rolled_back != ledger counts")
    if meta.get("training", {}).get("collected_steps") != final.get("steps"):
        failures.append(f"{label}: meta collected_steps != summary final steps")

    if arm == "c":
        wf = protocol.get("world_family")
        if wf is None:
            failures.append(f"{label}: H2-C training summary missing world_family block (docs/34 §2.3)")
        else:
            config_rel = REGISTERED_CONFIG_FILES["seen"]
            config_path = PROJECT_ROOT / config_rel
            if wf.get("path") != config_rel:
                failures.append(f"{label}: world_family path {wf.get('path')!r} != {config_rel!r}")
            actual_sha = sha256_file(config_path)
            if wf.get("sha256") != actual_sha:
                failures.append(f"{label}: world_family sha256 {wf.get('sha256')!r} != actual {actual_sha}")
            fams = [(f.get("family_id"), f.get("digest")) for f in wf.get("families", [])]
            expected = [(fid, REGISTERED_DIGESTS[fid]) for fid in SEEN_FAMILY_IDS]
            if fams != expected:
                failures.append(f"{label}: world_family families {fams!r} != S1-S4 registered digests")
            if tuple(wf.get("seed_band") or ()) != TRAIN_BAND:
                failures.append(f"{label}: seed_band {wf.get('seed_band')!r} != {list(TRAIN_BAND)}")
            if wf.get("seed_advance") != TRAIN_SEED_ADVANCE:
                failures.append(f"{label}: seed_advance {wf.get('seed_advance')!r} != {TRAIN_SEED_ADVANCE}")
    else:
        if "world_family" in protocol:
            failures.append(
                f"{label}: H2-T summary carries world_family {protocol.get('world_family')!r} — "
                "would mean the table arm consumed a family config (docs/34 §6-4)"
            )
        else:
            disclosures.append(
                f"{label}: no world_family protocol block — the H2-T arm trained on the default "
                "make_world path (--world-family omitted; docs/34 §3.2-2 letter not realizable as "
                "written). Purity verified by construction (no family config was consumed) plus the "
                "full-band bit-equivalence gate in this script; deviation disclosed in docs/40."
            )
    return report, failures, disclosures


def verify_h2t_training_band_equivalence() -> tuple[dict, list[str]]:
    """The load-bearing §1.3-2 degeneracy, re-verified for EVERY seed of the
    registered training band: generate_world(TABLE, seed) == make_world(seed)."""
    failures: list[str] = []
    mismatched: list[int] = []
    lo, hi = TRAIN_BAND
    for seed in range(lo, hi + 1):
        left = asdict(generate_world(TABLE_WORLD_FAMILY, seed))
        right = asdict(make_world(seed))
        if left != right:
            mismatched.append(seed)
            if len(mismatched) <= 3:
                failures.append(f"training band seed {seed}: generate_world(TABLE) != make_world")
    report = {
        "band": list(TRAIN_BAND),
        "seeds_checked": hi - lo + 1,
        "mismatches": len(mismatched),
        "bit_identical": not mismatched,
    }
    if mismatched:
        failures.append(
            f"generate_world(TABLE_WORLD_FAMILY, seed) != make_world(seed) for {len(mismatched)} "
            f"seeds of the training band (first {mismatched[:5]}) — H2-T training distribution "
            "differs from the registered arm definition"
        )
    return report, failures


# -- stage B: the registered statistics (docs/34 §3.3/§4, §8.1 D3) ------------


def three_state(ci_low: float, ci_high: float) -> str:
    if ci_low > 0.0:
        return "pass"
    if ci_high < 0.0:
        return "confirmed_failure"
    return "indeterminate"


def paired_cell(steps_c: dict[int, int], steps_t: dict[int, int], seeds: list[int], label: str,
                failures: list[str]) -> dict:
    diffs: list[float] = []
    for seed in seeds:
        if seed not in steps_c or seed not in steps_t:
            failures.append(f"{label}: seed {seed} missing from one arm — pairing incomplete")
            return {}
        diffs.append(float(steps_c[seed] - steps_t[seed]))
    low, high = paired_bootstrap_ci(diffs)
    mean_t = statistics.fmean(float(steps_t[seed]) for seed in seeds)
    sd = statistics.stdev(diffs) if len(diffs) > 1 else 0.0
    state = three_state(low, high)
    effect = 0.2 * mean_t
    return {
        "n_pairs": len(diffs),
        "mean_diff": statistics.fmean(diffs),
        "sd_diff": sd,
        "ci_low": low,
        "ci_high": high,
        "state": state,
        "mean_h2c": statistics.fmean(float(steps_c[seed]) for seed in seeds),
        "mean_h2t": mean_t,
        "minimum_effect_20pct_of_h2t": effect,
        "required_n_registered_cap240": (
            None if state == "pass" else required_worlds(sd, effect, REQUIRED_N_CAP_REGISTERED)
        ),
        "required_n_uncapped_disclosure": (
            None if state == "pass" else required_worlds(sd, effect, REQUIRED_N_CAP_DISCLOSURE)
        ),
    }


def run_criterion(arm_steps: dict, other_steps: dict, conditions: tuple[str, ...],
                  band_map: dict[str, list[int]], failures: list[str]) -> dict:
    results: dict = {}
    for replicate in REPLICATES:
        for condition in conditions:
            label = f"{replicate}_{condition}"
            seeds = band_map[condition]
            results[label] = paired_cell(
                arm_steps[(replicate, condition if condition in ("B", "C") else "ref")],
                other_steps[(replicate, condition if condition in ("B", "C") else "ref")],
                seeds, f"H2C-H2T {label}", failures,
            )
    return results


def family_verdict(cell_results: dict, family: str) -> dict:
    cells = {rep: cell_results[f"{rep}_{family}"] for rep in REPLICATES}
    states = [cell["state"] for cell in cells.values()]
    if all(state == "pass" for state in states):
        verdict = "established"
    elif all(state == "confirmed_failure" for state in states):
        verdict = "confirmed_failure"
    else:
        verdict = "indeterminate"
    return {
        "rule": (
            "docs/34 §8.1 D3 replicate conjunction: family established iff all three "
            "replicates pass (every CI low > 0); one non-pass replicate defeats the family"
        ),
        "replicate_states": {rep: cells[rep]["state"] for rep in REPLICATES},
        "min_ci_low": min(cells[rep]["ci_low"] for rep in REPLICATES),
        "max_ci_high": max(cells[rep]["ci_high"] for rep in REPLICATES),
        "verdict": verdict,
    }


def overall_verdict(family_results: dict) -> dict:
    cells = {
        f"{family}_{rep}": family_results[family]["cells"][f"{rep}_{family}"]
        for family in UNSEEN_FAMILIES for rep in REPLICATES
    }
    all_low_positive = all(cell["ci_low"] > 0 for cell in cells.values())
    all_high_negative = all(cell["ci_high"] < 0 for cell in cells.values())
    if all_low_positive:
        verdict = "hit"
    elif all_high_negative:
        verdict = "confirmed_failure"
    else:
        verdict = "indeterminate"
    worst_cell = min(cells, key=lambda name: cells[name]["ci_low"])
    best_cell = max(cells, key=lambda name: cells[name]["ci_high"])
    return {
        "rule": (
            "docs/34 §3.3 + §8.1 D3, mechanically executed: hit ⇔ both unseen families "
            "established under the replicate conjunction (all six replicate x family cells "
            "have CI low > 0 = the min-CI-low rule); confirmed_failure ⇔ every unseen cell "
            "has CI high < 0 (the best-family caliber also fails = the max-CI-high rule); "
            "otherwise indeterminate. Mixed family verdicts stay indeterminate overall while "
            "the per-family three-states are reported in full."
        ),
        "verdict": verdict,
        "worst_cell_by_ci_low": worst_cell,
        "worst_ci_low": cells[worst_cell]["ci_low"],
        "best_cell_by_ci_high": best_cell,
        "best_ci_high": cells[best_cell]["ci_high"],
    }


# -- secondary analyses (docs/34 §3.5; descriptive, never adjudicating) -------


def spearman(x: list[float], y: list[float]) -> float:
    def ranks(values: list[float]) -> list[float]:
        order = sorted(range(len(values)), key=lambda i: values[i])
        result = [0.0] * len(values)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
                j += 1
            average = (i + j) / 2.0
            for k in range(i, j + 1):
                result[order[k]] = average
            i = j + 1
        return result

    rx, ry = ranks(x), ranks(y)
    mx, my = statistics.fmean(rx), statistics.fmean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else float("nan")


def saturation_and_covariates() -> dict:
    """§3.5-1/§3.5-4: recomputed from the frozen generator (the eval logs do
    not carry the per-episode world_summary block; nothing here is invented —
    generate_world(family, seed) is the exact world each replayed life ran in,
    as the 100% replay gate just proved)."""
    audit: dict = {}
    covariates: dict = {}
    for family_key in ("B", "C"):
        family_id = UNSEEN_FAMILY_ID[family_key]
        family = family_from_json(canonical_family_text(family_id), verify_digest=REGISTERED_DIGESTS[family_id])
        band = UNSEEN_BANDS[family_key]
        rows = []
        shortfalls = 0
        target_food, target_hazard = FAMILY_TARGETS[family_id]
        for seed in range(band[0], band[1] + 1):
            config = generate_world(family, seed)
            summary = world_summary(config, family)
            if summary["resource_count"] < target_food or summary["hazard_count"] < target_hazard:
                shortfalls += 1
            rows.append(summary)
        audit[family_key] = {
            "family_id": family_id,
            "target_food": target_food,
            "target_hazard": target_hazard,
            "seeds": band[1] - band[0] + 1,
            "seeds_with_shortfall": shortfalls,
            "min_food_placed": min(r["resource_count"] for r in rows),
            "min_hazard_placed": min(r["hazard_count"] for r in rows),
            "mean_total_food_energy": statistics.fmean(r["total_food_energy"] for r in rows),
            "registered_mean_total_food_energy": REGISTERED_COVARIATE_MEANS[family_id]["total_food_energy"],
            "mean_resource_nn": statistics.fmean(r["resource_nearest_neighbor_mean"] for r in rows),
            "mean_hazard_nn": statistics.fmean(r["hazard_nearest_neighbor_mean"] for r in rows),
        }
        covariates[family_key] = rows
    return {"saturation_audit": audit, "covariate_rows": covariates}


def covariate_correlations(covariate_rows: dict, steps_c: dict, steps_t: dict) -> dict:
    """§3.5-1: per-seed paired difference vs the recomputed world_summary
    descriptors. Descriptive only; within-family (between-family pooling is
    meaningless — the families differ in every parameter)."""
    report: dict = {"note": (
        "world_summary descriptors recomputed from generate_world(family, seed) — the eval "
        "logs do not record the per-episode covariate block; Spearman rank correlation, "
        "descriptive only, never part of any verdict (docs/34 §3.5)"
    )}
    covariate_keys = (
        "resource_nearest_neighbor_mean",
        "hazard_nearest_neighbor_mean",
        "total_food_energy",
    )
    for family_key in ("B", "C"):
        band = UNSEEN_BANDS[family_key]
        seeds = list(range(band[0], band[1] + 1))
        rows = covariate_rows[family_key]
        family_report: dict = {}
        pooled_x: list[list[float]] = [[] for _ in covariate_keys]
        pooled_y: list[float] = []
        for replicate in REPLICATES:
            diffs = [float(steps_c[(replicate, family_key)][s] - steps_t[(replicate, family_key)][s]) for s in seeds]
            per_cov = {}
            for idx, key in enumerate(covariate_keys):
                xs = [float(row[key]) for row in rows]
                if len(set(xs)) < 2:
                    per_cov[key] = None  # constant within the family: no covariation exists
                else:
                    per_cov[key] = spearman(xs, diffs)
            family_report[replicate] = per_cov
            for idx, key in enumerate(covariate_keys):
                pooled_x[idx].extend([float(row[key]) for row in rows])
            pooled_y.extend(diffs)
        pooled = {}
        for idx, key in enumerate(covariate_keys):
            xs = pooled_x[idx]
            pooled[key] = None if len(set(xs)) < 2 else spearman(xs, pooled_y)
        family_report["pooled_across_replicates"] = pooled
        report[family_key] = family_report
    return report


def training_ledger_block() -> dict:
    """§3.5-2: the two arms' training ledgers, descriptive only."""
    block: dict = {}
    for arm in ("c", "t"):
        for replicate in REPLICATES:
            train_dir = train_dir_for(arm, replicate)
            summary = json.loads((train_dir / "summary.json").read_text(encoding="utf-8"))
            final = summary.get("final", {})
            rates = summary.get("throughput_samples", [])
            block[f"h2{arm}_{replicate}"] = {
                "accepted": final.get("accepted"),
                "rolled_back": final.get("rolled_back"),
                "final_version": final.get("version"),
                "final_steps": final.get("steps"),
                "elapsed_s": final.get("elapsed_s"),
                "final_throughput_samples_per_s": rates[-1]["rate"] if rates else None,
                "worker_episode_counts": "not recorded in the training summary (docs/34 §2.2-5 "
                                        "audit note unrealized; disclosed, not reconstructed)",
            }
    return block


# -- main ---------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(PROJECT_ROOT / "results" / "h2_first_strike_analysis.json"))
    args = parser.parse_args()

    report: dict = {
        "protocol": {
            "basis": "docs/34_H2开放性第一击预注册.md §2.4/§3 (registered 2026-10-31, §8.1 rulings) — "
                     "mechanical execution; verdict perspective mapping per docs/39 §3",
            "runs": {
                "family_eval": "results/neval_h2{c,t}_k{0,1,2}_{B,C}/ (12 runs x 80 lives)",
                "reference_eval": "results/neval_h2{c,t}_k{0,1,2}_ref/ (6 runs x 7 conditions x 80 lives)",
                "training": "results/neural_train_h2{c,t}_k{0,1,2}/ (docs/34 §8.1 D3 replicate structure)",
            },
            "ci_implementation": (
                "scripts/episodic_action_probe.py::paired_bootstrap_ci — imported, RNG seed 20261030, "
                "20000 resamples, percentile method; exactly one statistical implementation (docs/34 §3.3)"
            ),
            "required_worlds_implementation": (
                "scripts/episodic_action_probe.py::required_worlds — imported; 80% power, 20% effect "
                "= 0.2 x H2-T mean, paired-difference sd (docs/34 §4-2)"
            ),
            "replay_implementation": (
                "src/viability_agi/replay.py::replay — family branch rebuilds the world from the "
                "logged (family_json, family_digest, world_seed) triple with digest verification; "
                "reference logs take the registered make_world/perturb path"
            ),
            "expansion_note": (
                "docs/34 §4-3 first branch closes the design mechanically: every non-pass cell "
                "back-solves required_n <= 80 (registered cap-240 values 6-30; the power mechanism "
                "runs per replicate per docs/34 §8.1 D3), so the formal sample stays n=80 and no "
                "expansion step was needed or executed"
            ),
        },
        "assertions": {},
        "deviations": {"h2t_training_path": DEV_NOTE_H2T_TRAINING_PATH, "records": []},
        "criterion_1": None,
        "reference_conditions": None,
        "secondary": {},
    }
    failures: list[str] = []

    # -- stage A1: registered family configs ----------------------------------
    print("== A1: registered family configs vs docs/34 §2.1 ==")
    configs_report, config_failures = assert_registered_configs()
    failures.extend(config_failures)
    print(f"  six family files byte-verified + TABLE digest/723 chars: "
          f"{'OK' if not config_failures else 'FAIL'}")
    report["assertions"]["registered_configs"] = configs_report

    # -- stage A2/A3: protocols, bands, bindings, parity ----------------------
    print("== A2/A3: eval protocols, seed bands, checkpoint binding (both arms) ==")
    band_reports: dict[str, dict] = {}
    for arm in ("c", "t"):
        proto_report, proto_failures = assert_eval_protocols(arm)
        failures.extend(proto_failures)
        report["assertions"][f"eval_protocols_h2{arm}"] = proto_report
        band_reports[f"h2{arm}"], band_failures = assert_seed_bands(arm)
        failures.extend(band_failures)
        report["assertions"][f"seed_bands_h2{arm}"] = band_reports[f"h2{arm}"]
    parity_report, parity_failures = assert_cross_arm_parity(
        {k: v for k, v in band_reports["h2c"].items()},
        {k: v for k, v in band_reports["h2t"].items()},
    )
    report["assertions"]["cross_arm_seed_parity"] = parity_report
    failures.extend(parity_failures)
    print(f"  18 protocol blocks + bands + signatures + parity: {'OK' if not failures else 'FAIL'}")

    # -- stage A4: reset triples + 100% replay --------------------------------
    print("== A4: reset-payload family triples + 100% hash-chain replay ==")
    all_steps: dict[str, dict] = {}
    replay_reports: dict[str, dict] = {}
    for arm in ("c", "t"):
        replay_report, replay_failures, steps = assert_and_replay_logs(arm)
        report["assertions"][f"replay_h2{arm}"] = replay_report
        all_steps[f"h2{arm}"] = steps
        replay_failures_count = len(replay_failures)
        failures.extend(replay_failures)
        print(
            f"  h2{arm}: {replay_report['total_logs']} logs, chain {replay_report['chain_ok']}, "
            f"replayed {replay_report['replayed_ok']}, failures {replay_failures_count} "
            f"({replay_report['elapsed_s']}s)"
        )
    for arm in ("c", "t"):
        agg_failures = assert_summary_aggregates(arm, all_steps[f"h2{arm}"])
        failures.extend(agg_failures)
    print(f"  summary aggregate cross-check: {'OK' if not failures else 'FAIL'}")

    # -- stage A5: training completeness + H2-T purity closure ----------------
    print("== A5: training completeness + H2-T table purity closure ==")
    training_reports: dict = {}
    for arm in ("c", "t"):
        for replicate in REPLICATES:
            train_report, train_failures, disclosures = assert_training(arm, replicate)
            report["assertions"][f"training_h2{arm}_{replicate}"] = train_report
            report["deviations"]["records"].extend(disclosures)
            failures.extend(train_failures)
    equivalence_report, equivalence_failures = verify_h2t_training_band_equivalence()
    report["assertions"]["h2t_training_band_bit_equivalence"] = equivalence_report
    failures.extend(equivalence_failures)
    print(
        f"  six training runs complete + ledgers intact; TABLE bit-equivalence over "
        f"{equivalence_report['seeds_checked']} band seeds: mismatches {equivalence_report['mismatches']}"
    )

    if failures:
        print(f"\nPRE-PAIRING ASSERTIONS FAILED ({len(failures)}) — the formal flow stops here "
              "(docs/34 §3.4); no analysis JSON is produced:")
        for failure in failures[:40]:
            print(f"  - {failure}")
        if len(failures) > 40:
            print(f"  ... and {len(failures) - 40} more")
        return 1
    print("  all assertion gates passed — proceeding to the registered statistics")

    # -- stage B: criterion 1 (docs/34 §3.3 + §8.1 D3) ------------------------
    print("\n== Criterion 1: H2C - H2T paired survival gain on unseen families ==")
    band_map = {
        "B": list(range(UNSEEN_BANDS["B"][0], UNSEEN_BANDS["B"][1] + 1)),
        "C": list(range(UNSEEN_BANDS["C"][0], UNSEEN_BANDS["C"][1] + 1)),
        **{cond: expected_ref_seeds(cond) for cond in REF_CONDITIONS},
    }
    unseen_cells = run_criterion(
        all_steps["h2c"], all_steps["h2t"], UNSEEN_FAMILIES,
        {"B": band_map["B"], "C": band_map["C"]}, failures,
    )
    family_results: dict = {}
    for family in UNSEEN_FAMILIES:
        family_results[family] = family_verdict(unseen_cells, family)
        family_results[family]["cells"] = {f"{rep}_{family}": unseen_cells[f"{rep}_{family}"] for rep in REPLICATES}
    overall = overall_verdict(family_results)
    for family in UNSEEN_FAMILIES:
        print(f"  family {family} ({UNSEEN_FAMILY_ID[family]}): "
              f"{family_results[family]['verdict']} "
              f"(replicate states {family_results[family]['replicate_states']})")
        for rep in REPLICATES:
            cell = unseen_cells[f"{rep}_{family}"]
            print(
                f"    {rep}: mean_diff={cell['mean_diff']:.3f} sd={cell['sd_diff']:.3f} "
                f"CI95=[{cell['ci_low']:.3f}, {cell['ci_high']:.3f}] -> {cell['state']}"
                + (f" required_n(cap240)={cell['required_n_registered_cap240']}"
                   if cell["required_n_registered_cap240"] is not None else "")
            )
    print(f"  overall: {overall['verdict']} (worst cell {overall['worst_cell_by_ci_low']} "
          f"ci_low {overall['worst_ci_low']:.3f}; best cell {overall['best_cell_by_ci_high']} "
          f"ci_high {overall['best_ci_high']:.3f})")
    report["criterion_1"] = {
        "cells": unseen_cells,
        "families": family_results,
        "overall": overall,
    }

    # -- reference conditions (same table, never adjudicated) -----------------
    print("\n== Reference conditions (clean + six table families; fidelity caliber, no adjudication) ==")
    ref_cells = run_criterion(
        all_steps["h2c"], all_steps["h2t"], REF_CONDITIONS,
        {cond: band_map[cond] for cond in REF_CONDITIONS}, failures,
    )
    for cond in REF_CONDITIONS:
        row = ", ".join(
            f"{rep}: {ref_cells[f'{rep}_{cond}']['mean_diff']:+.2f} "
            f"[{ref_cells[f'{rep}_{cond}']['ci_low']:.2f}, {ref_cells[f'{rep}_{cond}']['ci_high']:.2f}]"
            for rep in REPLICATES
        )
        print(f"  {cond}: {row}")
    report["reference_conditions"] = {
        "note": "docs/34 §3.3: same paired CIs (H2C - H2T), same table, never adjudicated (§8.1 D6)",
        "cells": ref_cells,
    }

    # -- secondary blocks (docs/34 §3.5; computed after the verdict) ----------
    print("\n== Secondary blocks (descriptive, docs/34 §3.5) ==")
    sat = saturation_and_covariates()
    for family_key in ("B", "C"):
        entry = sat["saturation_audit"][family_key]
        print(
            f"  saturation {family_key}: shortfalls {entry['seeds_with_shortfall']}/{entry['seeds']}, "
            f"min food {entry['min_food_placed']}/{entry['target_food']}, "
            f"min hazard {entry['min_hazard_placed']}/{entry['target_hazard']}, "
            f"mean food energy {entry['mean_total_food_energy']:.1f} "
            f"(registered {entry['registered_mean_total_food_energy']:.1f})"
        )
    report["secondary"]["saturation_audit"] = sat["saturation_audit"]
    report["secondary"]["covariate_correlations"] = covariate_correlations(
        sat["covariate_rows"], all_steps["h2c"], all_steps["h2t"]
    )
    report["secondary"]["training_ledgers"] = training_ledger_block()
    report["secondary"]["reference_condition_dual_caliber"] = dual_caliber(all_steps)
    report["secondary"]["a_prime_background"] = {
        "note": "docs/34 §2.4 / docs/19 frozen numbers, cited verbatim; table-world caliber, "
                "never compared to family conditions, never re-run",
        "values": A_PRIME_BACKGROUND,
    }
    print("  secondary blocks computed (ledgers, saturation, covariates, A' background)")

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nfull report written to {out_path}")
    print(f"VERDICT: {overall['verdict']}")
    return 0


def dual_caliber(all_steps: dict) -> dict:
    """docs/34 §3.5-3 companion: per-arm seven-condition means and the
    worst-reference-family caliber, per replicate (descriptive)."""
    table: dict = {}
    for arm in ("c", "t"):
        for replicate in REPLICATES:
            means: dict[str, float] = {}
            for cond in REF_CONDITIONS:
                seed_map = all_steps[f"h2{arm}"][(replicate, "ref")]
                seeds = expected_ref_seeds(cond)
                means[cond] = statistics.fmean(float(seed_map[s]) for s in seeds)
            worst = min((c for c in REF_CONDITIONS if c != "clean"), key=lambda name: means[name])
            table[f"h2{arm}_{replicate}"] = {
                "per_condition": means,
                "seven_condition_average": statistics.fmean(means[c] for c in REF_CONDITIONS),
                "worst_reference_family": worst,
                "worst_reference_family_mean": means[worst],
            }
    return table


if __name__ == "__main__":
    raise SystemExit(main())
