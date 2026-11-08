"""Snapshot and verify the project's registered artifacts.

The project has twice shipped documents that no longer matched the code or the
result files, and it now has several contributors working in parallel. This
tool freezes the set that a later change must not silently alter, and fails
loudly when it does.

Usage:
    .venv\\Scripts\\python.exe scripts\\check_registered.py --write   # (re)freeze
    .venv\\Scripts\\python.exe scripts\\check_registered.py           # verify
    .venv\\Scripts\\python.exe scripts\\check_registered.py --allow candidate.py

A file that is expected to change for a legitimate reason is listed in
``MUTABLE``; anything else in the frozen set must match its recorded hash.
When a change is legitimate, re-run ``--write`` and say so in the commit or
report that motivated it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MANIFEST = PROJECT_ROOT / "registered_artifacts.json"

# Frozen: the world contract, the registered baselines, and the registered
# results. Changing any of these invalidates every number in docs/04-docs/10.
FROZEN = (
    "src/viability_agi/environment.py",
    "src/viability_agi/episode.py",
    "src/viability_agi/event_log.py",
    "src/viability_agi/agents.py",
    "src/viability_agi/rl_agent.py",
    "src/viability_agi/world_model.py",
    "src/viability_agi/replay.py",
    "src/viability_agi/perturbations.py",
    "src/viability_agi/stats.py",
    "src/viability_agi/candidate_v1.py",
    "src/viability_agi/world_families.py",
    "src/viability_agi/vec_environment.py",
    "src/viability_agi/semantic_memory.py",
    "docs/02_阶段0实验宪章.md",
    "docs/04_阶段0基线实现与首轮结果.md",
    "docs/05_先导实验报告.md",
    "docs/06_正式比较预注册.md",
    "docs/09_阶段1扰动实验预注册.md",
    "docs/29_跨世界v4正式判决INDETERMINATE.md",
    "docs/30_跨世界v5大样本功效复制预注册.md",
    "docs/31_H2开放环境生成器v0设计.md",
    "docs/32_H1复测预注册.md",
    "docs/33_跨世界v5正式判决BENEFIT.md",
    "docs/34_H2开放性第一击预注册.md",
    "docs/35_H3跨代语义记忆v1设计.md",
    "docs/36_H1复测判决.md",
    "docs/37_跨世界v4组件消融判决.md",
    "docs/superpowers/specs/2026-10-31-episodic-v4-ablation-preregistration.md",
    "docs/superpowers/specs/2026-10-31-episodic-v41-formal-preregistration.md",
    "docs/38_相关工作定位与借鉴清单.md",
    "docs/39_下一阶段战略_可学习性关卡.md",
    "docs/40_H2第一击判决.md",
    "docs/41_跨世界v41确证判决BENEFIT.md",
    "docs/42_可学习性关卡L1预注册.md",
    "docs/43_H1a判决与H1b第一步.md",
    "docs/44_H1b第二步否决可靠性门控pilot预注册.md",
    "docs/45_月度自主研究宪章v2.md",
    "docs/46_H1b第三步信用分配账本设计草案.md",
    "docs/47_H1b第三步账本门控pilot预注册.md",
    "results/h1b3_pilot_comparisons.json",
    "results/h1b4_pilot_comparisons.json",
    "scripts/analyze_h1b4_pilot.py",
    "tests/test_proposal_sources.py",
    "docs/48_记忆寻食制导三臂pilot预注册.md",
    "docs/superpowers/specs/2026-11-01-episodic-fema-preregistration.md",
    "docs/49_FEMA对照判决_朴素基线更优.md",
    "scripts/episodic_v4_fema_merge.py",
    "scripts/episodic_v4_fema_verify_local.py",
    "scripts/fema_comp_driver.sh",
    "src/viability_agi/episodic_fema.py",
    "tests/test_episodic_fema.py",
    "results/femacomp_shards.tar.gz",
    "tests/test_veto_ledger.py",
    "scripts/analyze_h2_first_strike.py",
    "scripts/analyze_l1_gate.py",
    "scripts/analyze_h1b_step1.py",
    "results/h1_retest_analysis.json",
    "results/h2_first_strike_analysis.json",
    "results/neval_pdyn_l1/l1_gate_criteria.json",
    "results/h1b_step1_criteria.json",
    "results/h1b2_pilot_comparisons.json",
    "results/h1b2r_pilot_comparisons.json",
    "tests/test_veto_gate.py",
    "results/episodic_v41_femacomp_fema_akoff_merged",
    "results/fema_akoff_comparisons.json",
    "results/h1b5_recal_comparisons.json",
    "docs/50_对齐确认与再标定双pilot预注册.md",
    "docs/51_对齐确认与再标定双pilot判决.md",
    "docs/52_机制分支重放诊断.md",
    "results/h1b5_branch_census.json",
    "scripts/replay_branch_census.py",
    "docs/58_寻食分支改造wander记忆偏置pilot预注册.md",
    "results/wander_mem_pilot_comparisons.json",
    "results/q2w_regression_census_s979.json",
    "tests/test_wander_memory.py",
    "scripts/analyze_wander_mem_pilot.py",
    "scripts/q2w_wander_mem_s981_driver.sh",
    "scripts/h1b5_recal_s979_driver.sh",
    "scripts/analyze_h1b5_recal.py",
    "scripts/episodic_v41_fema_akoff_driver.sh",
    "docs/54_因素组合交互pilot预注册.md",
    "docs/59_wander-mem正式复现预注册.md",
    "results/wanderconf_comparisons.json",
    "results/q2w_wanderconf_s983_artifacts.tar.gz",
    "scripts/q2w_wanderconf_s983_driver.sh",
    "scripts/analyze_wanderconf.py",
    "scripts/q2w_wanderconf_smoke.sh",
    "docs/60_H1c增量链T-TW-TWF-Aprime预注册.md",
    "results/h1c_T_vs_Aprime.json",
    "docs/61_TvsAprime超越复现预注册.md",
    "docs/61_H1v2超越七条件正式复现预注册.md",
    "results/h1v2rep_comparisons.json",
    "results/h1c_chain_comparisons.json",
    "results/h1c_chain_byte_identity/record.json",
    "scripts/neval_h1c_chain_eval.py",
    "scripts/neval_h1c_compare.py",
    "scripts/neval_h1c_byte_identity.py",
    "scripts/h1c_chain_driver.sh",
    "tests/test_tmem_proposal.py",
    "docs/55_FEMA-akoff同协议A-prime配对比较预注册.md",
    "results/areflect_comparisons.json",
    "results/areflect_cross_world/summary.json",
    "scripts/areflect_cross_world_eval.py",
    "scripts/areflect_compare.py",
    "scripts/areflect_cross_world_driver.sh",
    "results/factor_combo_comparisons.json",
    "results/factor_combo_hash_audit.json",
    "docs/53_FEMA五因素拆解判决.md",
    "docs/superpowers/specs/2026-11-01-episodic-fema-factor-decomposition-preregistration.md",
    "results/fema_factor_decomp_comparisons.json",
    "results/fema_factor_decomp_verify_report.json",
    "results/factor_decomp_hash_audit.json",
    "scripts/factor_decomp_driver.sh",
    "scripts/episodic_v4_fema_factor_merge.py",
    "scripts/episodic_v4_fema_factor_verify_local.py",
    "tests/test_episodic_fema_factors.py",
    "docs/56_H1-v2快层校准配置正式评测预注册.md",
    "results/h1v2_comparisons.json",
    "scripts/analyze_h1v2.py",
    "docs/57_神经栈跨世界记忆移植pilot预注册.md",
    "results/xplant_pilot/xplant_pilot_comparisons.json",
    "results/xplant_pilot/implementation/neval_xplant_eval.py",
    "results/xplant_pilot/implementation/analyze_xplant_pilot.py",
    "results/xplant_pilot/implementation/test_neval_xplant_eval.py",
    "results/xplant_pilot/implementation/xplant_pilot_driver.sh",
)

# Frozen directories: every file inside must match (results are evidence).
FROZEN_DIRS = (
    "results/phase0_baselines",
    "results/phase1_candidate",
    "results/phase1_perturbations",
    "results/phase1_retest",
    "results/phase2_checkpoint_v1",
    "results/phase2_step_b_pilot_v1",
    "results/neval_mlp_v4",
    "results/neval_liquid_v4",
    "results/phase2_step_b_prime_pilot_v1",
    "results/factor_combo_merged/clock_recall",
    "results/factor_combo_merged/ce_recall",
    "results/factor_combo_merged/four",
    "results/factor_combo_merged/ce_mds",
    "results/neval_h1v2_ctr",
    "results/episodic_v4_formal_merged",
    "results/episodic_v5_formal_merged",
    "results/episodic_v4_ablation_clock_merged",
    "results/episodic_v4_ablation_action_key_merged",
    "results/episodic_v4_ablation_distance_band_merged",
    "results/neval_h1retest_C",
    "results/neval_h1retest_B1",
    "results/neval_h1retest_liquid",
    "results/h1retest_tauscan",
    "results/semantic_memory_v0",
    "results/semantic_memory_gen1",
    "results/neural_train_mlp_v5",
    "results/neural_train_liquid_v5",
    "results/neural_train_b1_m1",
    "results/neural_train_b1_m2",
    "results/neural_train_b1_m3",
    "results/neural_train_b1_m4",
    "results/neural_train_b1_m5",
    "results/neural_train_h2c_k0",
    "results/neural_train_h2c_k1",
    "results/neural_train_h2c_k2",
    "results/neural_train_h2t_k0",
    "results/neural_train_h2t_k1",
    "results/neural_train_h2t_k2",
    "registered_configs",
    "configs/h2_families",
    "results/episodic_v41_formal_merged",
    "results/neval_pdyn_l1",
    "results/neval_pdyn_l1_reflex",
    "results/neval_h1b_tr_neural_train_mlp_v5_clean",
    "results/neval_h1b_tr_neural_train_mlp_v5_dynamics",
    "results/neval_h1b_tr_neural_train_pdyn_l1_clean",
    "results/neval_h1b_tr_neural_train_pdyn_l1_dynamics",
    "results/neval_h2c_k0_B",
    "results/neval_h2c_k0_C",
    "results/neval_h2c_k0_ref",
    "results/neval_h2c_k1_B",
    "results/neval_h2c_k1_C",
    "results/neval_h2c_k1_ref",
    "results/neval_h2c_k2_B",
    "results/neval_h2c_k2_C",
    "results/neval_h2c_k2_ref",
    "results/neval_h2t_k0_B",
    "results/neval_h2t_k0_C",
    "results/neval_h2t_k0_ref",
    "results/neval_h2t_k1_B",
    "results/neval_h2t_k1_C",
    "results/neval_h2t_k1_ref",
    "results/neval_h2t_k2_B",
    "results/neval_h2t_k2_C",
    "results/neval_h2t_k2_ref",
    "results/neval_h1b2_mlp_v5_A",
    "results/neval_h1b2_mlp_v5_B",
    "results/neval_h1b2_mlp_v5_C0.02",
    "results/neval_h1b2_mlp_v5_C0.05",
    "results/neval_h1b2_mlp_v5_C0.1",
    "results/neval_h1b2_mlp_v5_C0.2",
    "results/neval_h1b2_pdyn_l1_A",
    "results/neval_h1b2_pdyn_l1_B",
    "results/neval_h1b2_pdyn_l1_C0.02",
    "results/neval_h1b2_pdyn_l1_C0.05",
    "results/neval_h1b2_pdyn_l1_C0.1",
    "results/neval_h1b2_pdyn_l1_C0.2",
    "results/neval_h1b2r_mlp_v5_C0.02",
    "results/neval_h1b2r_mlp_v5_C0.05",
    "results/neval_h1b2r_mlp_v5_C0.1",
    "results/neval_h1b2r_mlp_v5_C0.2",
    "results/neval_h1b2r_pdyn_l1_C0.02",
    "results/neval_h1b2r_pdyn_l1_C0.05",
    "results/neval_h1b2r_pdyn_l1_C0.1",
    "results/neval_h1b2r_pdyn_l1_C0.2",
    "results/episodic_femacomp_v41_merged",
    "results/episodic_femacomp_fema_merged",
    "results/neval_h1v2rep_ctr",
    "results/areflect_p2250",
    "docs/62_H1v2超越七条件推广预注册.md",
    "results/h1v2gen_comparisons.json",
    "results/h1v2gen_ctr_clean",
    "results/h1v2gen_ctr_p_resource_layout",
    "results/h1v2gen_ctr_p_dynamics",
    "results/h1v2gen_ctr_p_vision",
    "results/h1v2gen_ctr_p_hazard",
    "results/h1v2gen_ctr_p_body",
    "results/h1v2gen_ctr_p_scarcity",
    "results/h1v2gen_aprime_clean",
    "results/h1v2gen_aprime_p_resource_layout",
    "results/h1v2gen_aprime_p_dynamics",
    "results/h1v2gen_aprime_p_vision",
    "results/h1v2gen_aprime_p_hazard",
    "results/h1v2gen_aprime_p_body",
    "results/h1v2gen_aprime_p_scarcity",
    "scripts/h1v2gen_seven_condition_driver.sh",
    "scripts/analyze_h1v2gen.py",
    "results/h1c_chain_t",
    "results/h1c_chain_tw",
    "results/h1c_chain_aprime",
    "results/h1c_chain_twf",
)

# Expected to change: the candidate under repair, the tools, and the docs that
# receive new appendices.
MUTABLE = (
    "src/viability_agi/candidate.py",
    "docs/08_阶段1候选个体_第一版.md",
    "docs/10_阶段1扰动实验结果.md",
)


def digest(path: Path) -> str:
    """Stream the file: a 6 GB archive under results/ must not enter RAM."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


NEW = "<new: not read>"
CACHE = PROJECT_ROOT / "logs" / "digest_cache.json"
CACHE_VERSION = 2


def _manifest_sha() -> str:
    try:
        return hashlib.sha256(MANIFEST.read_bytes()).hexdigest()
    except Exception:
        return ""


def _load_cache(bind: str) -> dict:
    """Trust the cache only when it was built from THIS manifest (docs/405).

    AL121/F179: a bare (size, mtime) cache quietly becomes the trust root -
    edit it and any file reads as unchanged. Binding it to the manifest hash
    forces a rebuild whenever the registered set changes, and the run prints
    cached/computed counts so a report can say which kind of run it was.
    """
    try:
        blob = json.loads(CACHE.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if blob.get("version") != CACHE_VERSION or blob.get("manifest_sha") != bind:
        return {}
    return blob.get("entries", {})


def _save_cache(entries: dict, bind: str) -> None:
    try:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(
            json.dumps({"version": CACHE_VERSION, "manifest_sha": bind,
                        "entries": entries}),
            encoding="utf-8",
        )
    except Exception:
        pass


def collect(known: set[str] | None = None, use_cache: bool = True):
    """Hash recorded files; list unrecorded ones by name without reading them.

    docs/404: two cost fixes, both semantics-preserving (same sha256, same
    pass/fail): (1) files the manifest never recorded are listed but not read;
    (2) digests are memoised on (size, mtime_ns) in logs/digest_cache.json,
    because the manifest records 41,641 files / 8.56 GB including a 1.6 GB
    archive - re-reading all of it made this gate look hung (0 CPU inside
    read_bytes of a 6 GB file).
    """
    entries: dict[str, str] = {}
    skipped: list[tuple[str, int]] = []
    stats = {"cached": 0, "computed": 0}
    bind = _manifest_sha()
    cache = _load_cache(bind) if use_cache else {}
    fresh: dict[str, list] = {}

    def handle(rel: str, path: Path) -> None:
        if known is not None and rel not in known:
            entries[rel] = NEW
            skipped.append((rel, path.stat().st_size))
            return
        st = path.stat()
        stamp = [st.st_size, st.st_mtime_ns]
        hit = cache.get(rel)
        if isinstance(hit, list) and hit[:2] == stamp:
            entries[rel] = hit[2]
            fresh[rel] = hit
            stats["cached"] += 1
            return
        value = digest(path)
        entries[rel] = value
        fresh[rel] = stamp + [value]
        stats["computed"] += 1

    for relative in FROZEN:
        path = PROJECT_ROOT / relative
        if path.exists():
            handle(relative, path)
    for directory in FROZEN_DIRS:
        for path in sorted((PROJECT_ROOT / directory).rglob("*")):
            if path.is_file():
                handle(path.relative_to(PROJECT_ROOT).as_posix(), path)
    _save_cache(fresh, bind) if use_cache else None
    return entries, skipped, stats


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="(re)freeze the manifest")
    parser.add_argument(
        "--hash-new", action="store_true",
        help="also hash files the manifest has never recorded (slow: GBs under results/)",
    )
    parser.add_argument(
        "--no-cache", action="store_true",
        help="ignore the digest cache and recompute everything (use before publishing)",
    )
    parser.add_argument(
        "--allow", nargs="*", default=[], help="paths whose drift is expected"
    )
    args = parser.parse_args()

    recorded_pre: dict[str, str] = {}
    if MANIFEST.exists() and not args.write and not args.hash_new:
        recorded_pre = json.loads(MANIFEST.read_text(encoding="utf-8"))["frozen"]
    current, skipped, stats = collect(set(recorded_pre) if recorded_pre else None,
                                      use_cache=not (args.no_cache or
                                                     os.environ.get("CHECK_REGISTERED_NO_CACHE") == "1"))
    if skipped:
        total = sum(size for _, size in skipped)
        print(f"skipped {len(skipped)} unregistered file(s), {total / 1e9:.2f} GB not read")
    print(f"digests: {stats['cached']} cached, {stats['computed']} computed"
          f"{' (--no-cache)' if args.no_cache else ''}")
    if not args.no_cache and CACHE.exists():
        # docs/405 / F179: make "how much was actually verified" a visible number,
        # and give the cache file an identity the report can quote.
        blob = CACHE.read_bytes()
        print(f"cache {CACHE.name}: sha256 {hashlib.sha256(blob).hexdigest()[:16]}"
              f" ({len(blob) / 1e6:.2f} MB, {stats['cached']} entries reused)")
    if args.write:
        MANIFEST.write_text(
            json.dumps(
                {
                    "generated_from": "scripts/check_registered.py",
                    "mutable": list(MUTABLE),
                    "frozen": current,
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        print(f"froze {len(current)} files into {MANIFEST.name}")
        return 0

    if not MANIFEST.exists():
        print(f"no manifest at {MANIFEST}; run with --write first")
        return 1
    recorded = json.loads(MANIFEST.read_text(encoding="utf-8"))["frozen"]
    allowed = {item.replace("\\", "/") for item in args.allow}

    changed = [key for key in recorded if key in current and current[key] != recorded[key]]
    deleted = [key for key in recorded if key not in current]
    added = [key for key in current if key not in recorded]
    hard = [
        key
        for key in changed + deleted
        if key not in allowed and not any(key.endswith(item) for item in allowed)
    ]

    for key in changed:
        mark = "allowed" if key not in hard else "CHANGED"
        print(f"  {mark:>7}  {key}")
    for key in deleted:
        mark = "allowed" if key not in hard else "DELETED"
        print(f"  {mark:>7}  {key}")
    for key in added:
        print(f"  {'NEW':>7}  {key}")

    print(
        f"\n{len(recorded)} registered files checked: "
        f"{len(changed)} changed, {len(deleted)} deleted, {len(added)} new"
    )
    if hard:
        print(f"DRIFT in {len(hard)} registered file(s) — registered results are now suspect")
        return 1
    print("REGISTERED ARTIFACTS INTACT")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
