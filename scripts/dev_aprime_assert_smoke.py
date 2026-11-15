"""docs/62 §6 rework item ③ -- smoke test for the pure A' assertion helpers.

Reproduces the 2026-11-01 smoke spec (8 negatives + 6 positives) against
``scripts/aprime_assertions.py``. Runs with the standard library only, so it
works on any machine (no numpy / no GPU). The end-to-end CLI negatives that
need the real runner are recorded as deferred to the execution host.

Writes ``results/dev_aprime_assert_smoke/smoke_evidence.json`` and exits non-zero
if any case does not behave as expected.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.aprime_assertions import (  # noqa: E402
    reset_assertion,
    seed_assertion,
    world_assertion,
)

SMOKE_DIR = PROJECT_ROOT / "results" / "dev_aprime_assert_smoke"

# Plausible hex shas (the assertion only compares strings, so the values just
# need to be distinct where a mismatch is expected).
CLEAN_SHA = "c6fa7bbaa2910a818266f09772b69a2eeb9b2dcc5685fc0521124065fe872d67"
PDYN_SHA = "45ae09ce2bd2a805803176df2b2a2e7bf78767809df1844a18f45cbf463b3755"
PHAZ_SHA = "a12c5fb63ddaa1571a4c48d5570567fd92eaded2be61a482719f7618c8436fff"


def expect_system_exit(fn, needle: str) -> tuple[str, str]:
    try:
        fn()
    except SystemExit as exc:  # noqa: PERF203
        message = str(exc)
        outcome = "SystemExit" if needle in message else "WRONG_MESSAGE"
        return outcome, message
    return "NO_RAISE", ""


def expect_pass(fn) -> tuple[str, str]:
    try:
        fn()
    except SystemExit as exc:  # noqa: PERF203
        return "UNEXPECTED_RAISE", str(exc)
    return "pass", ""


def build_cases():
    cases = []

    # --- negatives (must raise) -------------------------------------------
    cases.append((
        "neg_reset_p_hazard_vs_p_dynamics",
        lambda: reset_assertion(320600, {"perturbation": "p_hazard"}, "p_dynamics"),
        "reset assertion: seed 320600 reset payload perturbation 'p_hazard'",
    ))
    cases.append((
        "neg_clean_field_present",
        lambda: reset_assertion(300000, {"perturbation": "p_hazard"}, None),
        "reset assertion: seed 300000 reset payload perturbation 'p_hazard'",
    ))
    cases.append((
        "neg_nonclean_field_absent",
        lambda: reset_assertion(320600, {}, "p_dynamics"),
        "reset assertion: seed 320600 reset payload perturbation None",
    ))
    cases.append((
        "neg_world_clean_cfg_declared_p_dynamics",
        lambda: world_assertion(320600, "p_dynamics", CLEAN_SHA, PDYN_SHA),
        "world assertion: seed 320600 condition 'p_dynamics' built sha",
    ))
    cases.append((
        "neg_world_p_hazard_cfg_declared_p_dynamics",
        lambda: world_assertion(320600, "p_dynamics", PHAZ_SHA, PDYN_SHA),
        "world assertion: seed 320600 condition 'p_dynamics' built sha",
    ))
    cases.append((
        "neg_seed_outside_segment",
        lambda: seed_assertion(999500, "/x/results/h1v2gen_aprime_p_dynamics", "p_dynamics"),
        "seed assertion: seed 999500 outside the segment registered for directory",
    ))
    cases.append((
        "neg_dir_condition_mismatch",
        lambda: seed_assertion(320600, "/x/results/h1v2gen_aprime_p_dynamics", "p_hazard"),
        "declares condition 'p_dynamics' but the run declares perturbation 'p_hazard'",
    ))
    cases.append((
        "neg_unknown_dir_condition",
        lambda: seed_assertion(320600, "/x/results/h1v2gen_aprime_bogus", "p_dynamics"),
        "is not a registered docs/62 condition",
    ))

    # --- positives (must pass) --------------------------------------------
    cases.append((
        "pos_reset_named",
        lambda: reset_assertion(320600, {"perturbation": "p_dynamics"}, "p_dynamics"),
        None,
    ))
    cases.append((
        "pos_reset_clean_absent",
        lambda: reset_assertion(300000, {}, None),
        None,
    ))
    cases.append((
        "pos_world_perturbed",
        lambda: world_assertion(320600, "p_dynamics", PDYN_SHA, PDYN_SHA),
        None,
    ))
    cases.append((
        "pos_world_clean",
        lambda: world_assertion(300000, "clean", CLEAN_SHA, CLEAN_SHA),
        None,
    ))
    cases.append((
        "pos_seed_in_segment",
        lambda: seed_assertion(320650, "/x/results/h1v2gen_aprime_p_dynamics", "p_dynamics"),
        None,
    ))
    cases.append((
        "pos_nonregistered_dir_noop",
        lambda: seed_assertion(320650, "/x/results/scratch_shared_dir", "p_dynamics"),
        None,
    ))
    return cases


def main() -> int:
    results = []
    failures = 0
    for name, fn, needle in build_cases():
        if needle is None:
            outcome, message = expect_pass(fn)
            ok = outcome == "pass"
        else:
            outcome, message = expect_system_exit(fn, needle)
            ok = outcome == "SystemExit"
        if not ok:
            failures += 1
        entry = {"name": name, "outcome": outcome}
        if message:
            entry["message"] = message
        results.append(entry)
        print(f"{'OK ' if ok else 'FAIL'} {name}: {outcome}")

    evidence = {
        "what": "docs/62 §6 rework ③ triple-assertion smoke evidence for scripts/aprime_assertions.py",
        "date": datetime.now(timezone.utc).astimezone().isoformat(),
        "runner": "scripts/areflect_h1v2gen_eval.py",
        "helpers": "scripts/aprime_assertions.py",
        "unit_tests": results,
        "e2e_negatives": [
            {
                "name": "deferred_remote_cli_negatives",
                "status": "deferred_to_execution_host",
                "note": "CLI end-to-end negatives invoke the real runner and need numpy+viability_agi; "
                        "the assertion logic they exercise is fully covered by the unit cases above.",
            }
        ],
        "all_pass": failures == 0,
        "failures": failures,
    }
    SMOKE_DIR.mkdir(parents=True, exist_ok=True)
    (SMOKE_DIR / "smoke_evidence.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"\n{len(results)} cases, {failures} failures -> {SMOKE_DIR / 'smoke_evidence.json'}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
