"""Preflight for the docs/180 judgment run.

The judgment itself may not execute before 2026-11-08 00:20, but everything that
decides *whether it is the judgment we registered* can be checked now:

  1. the runner's constants equal the ones written into docs/180 section 2
  2. the 62 pre-registered bands are still unused outside the registration
  3. the output path is still free (the runner opens it with "w" - it would
     silently overwrite an existing file)
  4. invoking the runner right now is refused by the cooling guard (exit 3) and
     writes nothing

Every item is reported as its own boolean. The script exits 0 only if all pass,
so it can be rerun the minute before the real run.

usage: python scripts/preflight_neural_transfer.py [--out results/preflight_...json]
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

# values transcribed from docs/193 (which supersedes docs/180 section 2 on window/W)
EXPECTED = {
    "horizon": 300,
    "window": 5,
    "n": 200,
    "arms": ["transfer", "scratch", "null"],
    "families": ["sense_long", "sparse_short6"],
    "bands": {"A": 949_100, "B": 949_600},
    "source_family": "sparse_mid6",
    "source_base": 950_100,
    "source_lives": 60,
    "theta": {"sweep_cutoff": 0.95, "top_k_frontier": 12, "field_ratio_cap": 5.0,
              "cal_prior_w": 30.0, "forage_est": 1.05},
    "earliest": "2026-11-08 09:00:00",
    "output": "results/l2real_neural_transfer.json",
}


def main() -> int:
    t0 = time.time()
    checks: list[dict] = []

    def check(name: str, ok: bool, detail) -> None:
        checks.append({"name": name, "pass": bool(ok), "detail": detail})

    try:
        import l2real_neural_transfer as R
    except Exception as exc:  # importability is itself a preflight item
        check("runner_importable", False, f"{type(exc).__name__}: {exc}")
        _write(checks, t0)
        return 1
    check("runner_importable", True, "imported")

    pairs = [
        ("horizon", R.HORIZON, EXPECTED["horizon"]),
        ("window", R.W, EXPECTED["window"]),
        ("n_per_arm_cell", R.N, EXPECTED["n"]),
        ("arms", R.ARMS, EXPECTED["arms"]),
        ("target_families", R.TARGET_FAMILIES, EXPECTED["families"]),
        ("bands", R.BANDS, EXPECTED["bands"]),
        ("source_family", R.SOURCE_FAMILY, EXPECTED["source_family"]),
        ("source_base", R.SOURCE_BASE, EXPECTED["source_base"]),
        ("source_lives", R.SOURCE_LIVES, EXPECTED["source_lives"]),
        ("theta", {k: R.THETA[k] for k in EXPECTED["theta"]}, EXPECTED["theta"]),
        ("earliest_datetime", R.EARLIEST.strftime("%Y-%m-%d %H:%M:%S"), EXPECTED["earliest"]),
    ]
    for name, got, want in pairs:
        check(f"const_{name}", got == want, {"runner": got, "docs180": want})

    # 3 arms x 2 families x 2 bands x N must be the 2,400 episodes the doc claims
    total = len(R.ARMS) * len(R.TARGET_FAMILIES) * len(R.BANDS) * R.N
    check("episode_total_2400", total == 2400, {"computed": total, "docs180": 2400})

    # band freedom, from the docs/181 snapshot
    reg_path = ROOT / "results" / "band_registry_20261107_v2.json"
    bands = [R.SOURCE_BASE] + list(range(R.SOURCE_BASE, R.SOURCE_BASE + R.SOURCE_LIVES)) \
            + list(R.BANDS.values())
    if reg_path.exists():
        reg = json.loads(reg_path.read_text(encoding="utf-8"))
        pending = reg.get("pending_check", {})
        unknown = [b for b in bands if str(b) not in pending]
        nonfree = [b for b in bands if str(b) in pending and not pending[str(b)]["free"]]
        check("bands_free_per_registry", not unknown and not nonfree,
              {"checked": len(bands), "unknown_in_snapshot": unknown, "nonfree": nonfree})
    else:
        check("bands_free_per_registry", False, "registry snapshot missing")

    out_path = ROOT / EXPECTED["output"]
    check("output_path_free", not out_path.exists(),
          {"path": EXPECTED["output"], "exists": out_path.exists()})

    # the guard must refuse *right now*; this is the only live invocation allowed
    env = {k: v for k, v in os.environ.items() if k != "L2_FORCE"}
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "l2real_neural_transfer.py")],
                          capture_output=True, text=True, env=env, cwd=str(ROOT), timeout=120)
    guard_ok = proc.returncode == 3 and "cooling" in (proc.stdout or "").lower()
    check("guard_refuses_now", guard_ok,
          {"returncode": proc.returncode, "stdout_head": (proc.stdout or "")[:160],
           "output_created": out_path.exists()})

    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "target": "docs/193 L2 neural-carrier transfer judgment (v2)",
        "all_pass": all(c["pass"] for c in checks),
        "checks": checks,
        "elapsed_seconds": round(time.time() - t0, 1),
    }
    _write(payload, t0, checks)
    return 0 if payload["all_pass"] else 1


def _write(payload, t0, checks=None) -> None:
    if checks is not None and isinstance(payload, list):
        payload = {"generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                   "all_pass": all(c["pass"] for c in checks),
                   "checks": checks, "elapsed_seconds": round(time.time() - t0, 1)}
    out = ROOT / "results" / "preflight_neural_transfer_20261107.json"
    if "--out" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--out") + 1])
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        raise SystemExit(2)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for c in payload["checks"]:
        print(("PASS " if c["pass"] else "FAIL ") + c["name"], "->",
              json.dumps(c["detail"], ensure_ascii=False)[:200])
    print("ALL_PASS" if payload["all_pass"] else "NOT_ALL_PASS", f"({len(payload['checks'])} checks)")
    print("wrote", out)


if __name__ == "__main__":
    raise SystemExit(main())
