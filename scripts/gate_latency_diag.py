"""docs/1424: why did three rounds of `run_all_gates --strict` yield no snapshot?

Read-only diagnosis.  Two hypotheses, both stated before measuring:

H-buffer   run() uses subprocess capture_output and the runner's print() has no
           flush, so when stdout is REDIRECTED TO A FILE it is fully buffered:
           the log stays 0 bytes until the process exits.  "0 bytes" therefore
           does NOT mean "hung".

H-nocache  --strict sets CHECK_REGISTERED_NO_CACHE=1, which makes collect() use
           use_cache=False, so EVERY frozen artifact is re-hashed.  Quantify how
           many bytes that is.  Note also that _save_cache is skipped in that
           mode, so a strict run does not even leave a cache for the next one.

H-notstuck the process tree keeps spawning new children => it is progressing.

Does NOT modify any script (check_registered.py is itself in the frozen
manifest), does NOT kill any process, does NOT re-hash the corpus just to time
it, and runs ZERO lives.  Zero new band, zero new world.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)
_k.SetPriorityClass(_k.GetCurrentProcess(), 0x00004000)

import io
import json
import re
import sys
import time
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "gate_latency_diag_1424.json"


def m1_m2_frozen():
    p = ROOT / "registered_artifacts.json"
    if not p.exists():
        return None, None
    d = json.loads(p.read_text(encoding="utf-8"))
    frozen = d.get("frozen") or {}
    total = 0
    exist = 0
    missing = 0
    sizes = []
    for rel in frozen:
        f = ROOT / rel
        if f.exists():
            s = f.stat().st_size
            total += s
            exist += 1
            sizes.append((rel, s))
        else:
            missing += 1
    sizes.sort(key=lambda x: -x[1])
    return {
        "n_entries": len(frozen), "n_existing": exist, "n_missing": missing,
        "total_bytes": total, "total_GB": round(total / 1024 ** 3, 4),
        "mutable": d.get("mutable"),
        "check_registered_in_frozen": "scripts/check_registered.py" in frozen,
        "run_all_gates_in_frozen": "scripts/run_all_gates.py" in frozen,
    }, [{"path": r, "MB": round(s / 1024 ** 2, 2)} for r, s in sizes[:5]]


def m3_cache():
    p = ROOT / "logs" / "digest_cache.json"
    if not p.exists():
        return {"exists": False, "n_entries": None, "bytes": None}
    blob = p.read_bytes()
    try:
        d = json.loads(blob.decode("utf-8"))
        entries = d.get("entries", d)
        n = len(entries) if hasattr(entries, "__len__") else None
    except Exception:
        n = None
    return {"exists": True, "n_entries": n, "bytes": len(blob)}


def m4_m5_source():
    runner = ROOT / "scripts" / "run_all_gates.py"
    checker = ROOT / "scripts" / "check_registered.py"
    if not runner.exists() or not checker.exists():
        return None
    rs = runner.read_text(encoding="utf-8", errors="replace")
    cs = checker.read_text(encoding="utf-8", errors="replace")
    print_lines = [l.strip() for l in rs.splitlines()
                   if re.match(r"\s*print\(", l)]
    return {
        "M4_capture_output": "capture_output=True" in rs,
        "M4_n_print_calls": len(print_lines),
        "M4_prints_with_flush": sum(1 for l in print_lines if "flush" in l),
        "M4_sets_unbuffered": ("PYTHONUNBUFFERED" in rs
                               or "sys.stdout.reconfigure" in rs),
        "M4_runner_has_flush_anywhere": "flush=True" in rs,
        "M5_strict_sets_env": 'os.environ["CHECK_REGISTERED_NO_CACHE"] = "1"' in rs,
        "M5_strict_only_for_registered": 'label == "registered artifacts"' in rs,
        "M5_checker_honours_env": 'CHECK_REGISTERED_NO_CACHE' in cs,
        "M5_use_cache_expr_present": "use_cache=not (args.no_cache or" in cs,
        "M5_save_cache_skipped_when_no_cache":
            "_save_cache(fresh, bind) if use_cache else None" in cs,
    }


def m7_logs():
    out = []
    for name in ("gates_1417.txt", "gates_1417_noreplay.txt",
                 "gates_1420.txt", "gates_1423.txt"):
        p = ROOT / "logs" / name
        if p.exists():
            st = p.stat()
            out.append({"log": name, "bytes": st.st_size,
                        "mtime": time.strftime("%Y-%m-%d %H:%M:%S",
                                               time.localtime(st.st_mtime))})
        else:
            out.append({"log": name, "bytes": None, "mtime": None})
    return out


def main():
    t0 = time.time()
    frozen, largest = m1_m2_frozen()
    cache = m3_cache()
    src = m4_m5_source()
    logs = m7_logs()

    if frozen is None or src is None:
        verdict = "D4_inconclusive"
        h_buffer = h_nocache = None
    else:
        h_buffer = (src["M4_capture_output"]
                    and src["M4_prints_with_flush"] == 0
                    and not src["M4_sets_unbuffered"])
        h_nocache = (src["M5_strict_sets_env"]
                     and src["M5_checker_honours_env"]
                     and src["M5_use_cache_expr_present"]
                     and frozen["total_GB"] > 1.0)
        if h_buffer and h_nocache:
            verdict = "D1_both_confirmed"
        elif h_nocache:
            verdict = "D2_nocache_only"
        elif h_buffer:
            verdict = "D3_buffer_only"
        else:
            verdict = "D4_inconclusive"

    payload = {
        "prereg": "docs/1424",
        "verdict": verdict,
        "H_buffer": h_buffer, "H_nocache": h_nocache,
        "limits": "read-only diagnosis; no script modified; no process killed; "
                  "corpus NOT re-hashed to time it; zero new band/world/life; "
                  "engineering fact, NOT an AGI capability reading",
        "M1_frozen": frozen, "M2_largest": largest,
        "M3_cache": cache, "M4_M5_source": src, "M7_logs": logs,
        "recommendations": {
            "B1_use_python_u": "agent may adopt next round; changes buffering "
                               "only, no verdict semantics, no file edited",
            "B2_flush_in_runner": "owner approval suggested (runner is NOT "
                                  "frozen, but it is a gate tool)",
            "B3_non_strict_routine": "owner decision (discipline scope)",
            "B4_large_file_in_manifest": "owner decision (trust root)",
        },
        "elapsed_s": round(time.time() - t0, 3),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict, "| H_buffer:", h_buffer, "| H_nocache:", h_nocache)
    if frozen:
        print("  frozen:", frozen["n_entries"], "entries,",
              frozen["n_existing"], "existing,", frozen["total_GB"], "GB")
        print("  check_registered frozen:", frozen["check_registered_in_frozen"],
              "| run_all_gates frozen:", frozen["run_all_gates_in_frozen"])
    print("  cache:", cache)
    if src:
        print("  source:", json.dumps(src, ensure_ascii=False))
    for l in logs:
        print("  log:", l)
    print("elapsed", payload["elapsed_s"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())