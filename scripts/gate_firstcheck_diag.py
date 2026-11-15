"""docs/1426: why is the FIRST gate check (pytest) itself minutes long, and does
`python -u` actually make print land in a redirected file in real time?

Two things, kept separate:

H-nested  pytest nests real gate-script runs (contract tests exercise the gates),
          so "check 1 of 8" legitimately takes minutes.  Count the references and
          check whether those tests really spawn subprocesses rather than mocking
          everything.

buffer    docs/1425 recommended `python -u` but could not verify it, because the
          probe used the WHOLE gate pipeline whose first item takes minutes --
          a probe design problem, not evidence about -u.  Here the mechanism is
          tested in isolation: a tiny script that only prints three times, one
          second apart, redirected to a file, sampled mid-flight.
          buffered  -> expect 0 bytes mid-flight
          unbuffered-> expect >0 bytes mid-flight

The tiny script is NOT a gate.  It verifies the buffering mechanism only; the
end-to-end question (is the real gate log observable now?) is reported separately
as P1/P0 and is NOT claimed from the tiny probe.

Read-only w.r.t. the repo: no script modified, no process killed, no life run,
no full-corpus re-hash.  Zero new band, zero new world.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)
_k.SetPriorityClass(_k.GetCurrentProcess(), 0x00004000)

import io
import json
import re
import subprocess
import sys
import time
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "gate_firstcheck_diag_1426.json"
TMP = ROOT / "results" / "_bufprobe_1426"

GATE_SCRIPTS = ("avoidable_gap_check", "prereg_gate_sweep",
                "prereg_criterion_gate", "run_all_gates", "check_registered")


def h_nested():
    rows = []
    total = 0
    real_spawn_files = 0
    for p in sorted((ROOT / "tests").glob("*.py")):
        s = p.read_text(encoding="utf-8", errors="replace")
        hits = re.findall(r"(" + "|".join(GATE_SCRIPTS) + r")\.py", s)
        if not hits:
            continue
        total += len(hits)
        # does this file actually spawn, or only monkeypatch?
        spawns = bool(re.search(r"subprocess\.(run|Popen|check_output|check_call)", s))
        imports_runner = bool(re.search(r"from scripts import .*run_all_gates"
                                        r"|import run_all_gates", s))
        calls_run = bool(re.search(r"run_all_gates\.run\(|\brun\(\s*\[", s))
        mocks = "monkeypatch" in s
        real = spawns or (imports_runner and calls_run)
        if real:
            real_spawn_files += 1
        rows.append({"file": p.name, "n_refs": len(hits),
                     "scripts": sorted(set(hits)),
                     "spawns_subprocess": spawns,
                     "imports_runner": imports_runner,
                     "calls_runner_run": calls_run,
                     "uses_monkeypatch": mocks,
                     "counts_as_real_run": real})
    return {"n_test_files": len(list((ROOT / "tests").glob("test_*.py"))),
            "n_files_referencing_gates": len(rows),
            "total_references": total,
            "n_files_with_real_run": real_spawn_files,
            "files": rows}


def buffer_probe():
    """Tiny 3-print script, sampled mid-flight in both modes."""
    TMP.mkdir(parents=True, exist_ok=True)
    tiny = TMP / "tiny_print.py"
    tiny.write_text(
        "import time\n"
        "for i in range(3):\n"
        "    print('line', i, flush=False)\n"
        "    time.sleep(1.0)\n",
        encoding="utf-8")
    res = {}
    for mode, flags in (("buffered", []), ("unbuffered", ["-u"])):
        log = TMP / f"{mode}.txt"
        with log.open("w", encoding="utf-8") as fh:
            proc = subprocess.Popen([sys.executable, *flags, str(tiny)],
                                    stdout=fh, stderr=subprocess.DEVNULL,
                                    cwd=str(ROOT))
            time.sleep(1.6)                      # after print#1, before exit
            mid = log.stat().st_size
            proc.wait(timeout=30)
        final = log.stat().st_size
        res[mode] = {"mid_bytes": mid, "final_bytes": final,
                     "returncode": proc.returncode}
    b, u = res["buffered"], res["unbuffered"]
    res["mechanism_confirmed"] = (b["mid_bytes"] == 0 and u["mid_bytes"] > 0
                                  and b["final_bytes"] > 0
                                  and u["final_bytes"] > 0)
    res["both_nonzero_mid"] = (b["mid_bytes"] > 0 and u["mid_bytes"] > 0)
    return res


def b1_endtoend():
    log = ROOT / "logs" / "gates_B1_probe_1425.txt"
    if not log.exists():
        return {"exists": False, "state": "P0_still_pending"}
    n = log.stat().st_size
    return {"exists": True, "bytes": n,
            "mtime": time.strftime("%H:%M:%S", time.localtime(log.stat().st_mtime)),
            "state": "P1_first_print_seen" if n > 0 else "P0_still_pending"}


def main():
    t0 = time.time()
    nested = h_nested()
    buf = buffer_probe()
    e2e = b1_endtoend()

    h_nested_ok = nested["n_files_with_real_run"] > 0
    mech = buf["mechanism_confirmed"]

    if nested["n_files_referencing_gates"] == 0 or buf["both_nonzero_mid"]:
        verdict = "F4_inconclusive"
    elif h_nested_ok and mech:
        verdict = "F1_nested_and_buffer_confirmed"
    elif h_nested_ok and not mech:
        verdict = "F2_nested_only"
    elif mech and not h_nested_ok:
        verdict = "F3_buffer_only"
    else:
        verdict = "F4_inconclusive"

    payload = {
        "prereg": "docs/1426",
        "verdict": verdict,
        "H_nested": h_nested_ok,
        "buffer_mechanism_confirmed": mech,
        "limits": "read-only wrt repo; tiny probe is NOT a gate and verifies "
                  "buffering only; end-to-end reported separately; no script "
                  "modified; no process killed; zero new band/world/life; "
                  "engineering fact, NOT an AGI capability reading",
        "nested_detail": nested,
        "buffer_probe": buf,
        "b1_end_to_end": e2e,
        "b1_recommendation_status": (
            "supported_by_mechanism" if mech else
            "WITHDRAW_per_docs_1426_F2" if verdict == "F2_nested_only" else
            "undetermined"),
        "elapsed_s": round(time.time() - t0, 3),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict, "| H_nested:", h_nested_ok,
          "| buffer mechanism:", mech)
    print("  tests:", nested["n_test_files"], "files,",
          nested["n_files_referencing_gates"], "reference gates,",
          nested["total_references"], "refs,",
          nested["n_files_with_real_run"], "really run them")
    print("  buffer:", json.dumps({k: v for k, v in buf.items()},
                                  ensure_ascii=False))
    print("  B1 end-to-end:", json.dumps(e2e, ensure_ascii=False))
    print("  B1 recommendation:", payload["b1_recommendation_status"])
    print("elapsed", payload["elapsed_s"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())