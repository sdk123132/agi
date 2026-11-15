"""docs/1358/1359: mutation check -- do the new contract locks actually catch B1/B2/B3?

A test that stays GREEN on the buggy implementation locks nothing (docs/1358 gap 2,
institutional patch 3: the mutation set must not be uniformly conservative).

Method: copy the gate into a session temp dir, revert ONE defect at a time in the COPY,
load it as a module, re-point its ROOT/paths at the real repo, and re-run the matching
lock assertion. The real scripts/prereg_criterion_gate.py is never modified -- its
SHA-256 is recorded before and after and must be identical.

Temp copies are left in the system temp area (session scratch); nothing is deleted.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)
_k.SetPriorityClass(_k.GetCurrentProcess(), 0x00004000)

import hashlib
import importlib.util
import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "scripts" / "prereg_criterion_gate.py"
OUT = ROOT / "results" / "prereg_gate_mutation_check_20261115.json"
SCHEMA_REL = "configs/prereg_criteria_1356_dogfood.json"

VARIANTS = {
    # B1: judged overblocking on "not GREEN" instead of the frozen wording "RED"
    "B1_red_vs_not_green": (
        '        if a["healthy_any_red"]:\n            return "gate_overblocking"',
        '        if not a["healthy_all_green"]:\n            return "gate_overblocking"',
        "L4",
    ),
    # B3: regression criteria applied unconditionally, incl. external schemas
    "B3_regression_applied_externally": (
        '    if regression:\n',
        '    if True:\n',
        "L5",
    ),
    # B2: relative --schema crashes in relative_to()
    "B2_relative_schema_crash": (
        '    src = (Path(args.schema) if args.schema else CASES_PATH).resolve()',
        '    src = (Path(args.schema) if args.schema else CASES_PATH)',
        "L7",
    ),
}


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    mod.ROOT = ROOT
    mod.CASES_PATH = ROOT / "inbox" / "glm_h8_cases_20261115.json"
    mod.DETECTOR_PATH = ROOT / "inbox" / "glm_h8_criterion_detector.py"
    return mod


def lock_l4(mod) -> bool:
    a = {"mutations_all_caught": True, "pathological_all_red": True,
         "healthy_any_red": False, "healthy_all_green": False,
         "all_matched": True, "n_pathological": 1}
    return mod.verdict_of(a, True, regression=True) == "gate_built_advisory_only"


def lock_l5(mod) -> bool:
    a = {"mutations_all_caught": True, "pathological_all_red": False,
         "healthy_any_red": False, "healthy_all_green": True,
         "all_matched": True, "n_pathological": 0}
    return mod.verdict_of(a, True, regression=False) == "criteria_screened_advisory"


def lock_l7(mod, tmp_out: Path) -> bool:
    argv = sys.argv
    try:
        sys.argv = ["gate", "--schema", SCHEMA_REL, "--out", str(tmp_out)]
        mod.main()
        return tmp_out.exists()
    except Exception:
        return False
    finally:
        sys.argv = argv


LOCKS = {"L4": lock_l4, "L5": lock_l5}


def main() -> None:
    t0 = time.time()
    dest = Path(sys.argv[sys.argv.index("--out") + 1]).resolve() if "--out" in sys.argv else OUT
    if dest.exists():
        raise SystemExit(f"refuse to overwrite existing product: {dest}")
    sha_before = hashlib.sha256(GATE.read_bytes()).hexdigest()
    original = GATE.read_text(encoding="utf-8")
    tmp = Path(tempfile.mkdtemp(prefix="prereg_gate_mut_"))

    baseline = load_module(GATE, "gate_baseline")
    base_ok = {"L4": lock_l4(baseline), "L5": lock_l5(baseline),
               "L7": lock_l7(baseline, tmp / "base_out.json")}

    rows = []
    for name, (old, new, lock) in VARIANTS.items():
        if old not in original:
            rows.append({"variant": name, "lock": lock, "patched": False,
                         "caught": None, "note": "anchor text not found -- variant not constructed"})
            continue
        vp = tmp / f"{name}.py"
        vp.write_text(original.replace(old, new, 1), encoding="utf-8")
        mod = load_module(vp, f"gate_{name}")
        ok = LOCKS[lock](mod) if lock in LOCKS else lock_l7(mod, tmp / f"{name}_out.json")
        rows.append({"variant": name, "lock": lock, "patched": True,
                     "lock_still_green": ok, "caught": (not ok)})

    sha_after = hashlib.sha256(GATE.read_bytes()).hexdigest()
    constructed = [r for r in rows if r.get("patched")]
    all_caught = bool(constructed) and all(r["caught"] for r in constructed)
    all_constructed = len(constructed) == len(VARIANTS)
    baseline_green = all(base_ok.values())

    if not baseline_green:
        verdict = "test_or_impl_defect"
    elif not all_constructed:
        verdict = "variant_not_constructed"
    elif not all_caught:
        verdict = "tests_vacuous_for_that_bug"
    elif sha_before != sha_after:
        verdict = "real_script_modified_abort"
    else:
        verdict = "contract_locked_mutations_effective"

    out = {"probe": "prereg_gate_mutation_check", "date": "2026-11-15", "docs": "1358/1359",
           "baseline_locks_green": base_ok, "variants": rows,
           "all_variants_constructed": all_constructed, "all_mutants_caught": all_caught,
           "real_script_sha256_before": sha_before, "real_script_sha256_after": sha_after,
           "real_script_unchanged": sha_before == sha_after,
           "temp_copies_dir": str(tmp), "verdict": verdict,
           "note": "copies only; the real gate is never patched. Temp copies left in system temp, nothing deleted. "
                   "Locks cover the three KNOWN bugs plus design rules, NOT exhaustive.",
           "elapsed_s": round(time.time() - t0, 1)}
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("baseline", base_ok, flush=True)
    for r in rows:
        print(" ", r["variant"], "lock", r["lock"], "caught", r.get("caught"), flush=True)
    print("verdict", verdict, "| real script unchanged", sha_before == sha_after, flush=True)
    print("wrote", dest.name, "elapsed", out["elapsed_s"], flush=True)


if __name__ == "__main__":
    main()