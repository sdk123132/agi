"""docs/1428: the gate snapshot finally landed -- and a FOURTH cause I had missed.

Fact A: logs/gates_1423.txt is now 2394 bytes (mtime 20:52:13, started 20:24:05).
        Four rounds of "snapshot not obtained" end here.  The snapshot belongs to
        THAT run, not to a fresh one this round.

Fact B: every non-empty log starts with ff fe -- UTF-16 LE, because Windows
        PowerShell's `>` redirection writes UTF-16 by default.  I had been reading
        them with encoding='utf-8', errors='replace', which turns real content into
        \\u0000-riddled garbage.  So even when a log HAD content, I misread it.
        docs/1425 and docs/1427 explained the 0-byte case correctly (buffering,
        full re-hash, nested pytest) but missed this fourth layer.

Read-only: decodes committed logs, counts encodings, compares the four reds
against the items AGENTS.md already records as awaiting the owner.  Does not
modify any script, kill any process, re-run the full suite, or run any life.
Zero new band, zero new world.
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
# docs/1430: default moved to the corrected-run path.  The first run (docs/1428)
# was overwritten because this default was left pointing at 1428 -- a violation
# of the append-only rule for results/, disclosed in docs/1430.
OUT = ROOT / "results" / "gate_snapshot_1429.json"

LOGS = ("gates_1417.txt", "gates_1417_noreplay.txt", "gates_1420.txt",
        "gates_1423.txt", "gates_B1_probe_1425.txt",
        "docnum_1427.txt", "prereg_1427.txt")

# AGENTS.md records these four as diagnosed and awaiting the owner.
KNOWN_REDS = {
    "registered artifacts": "docs/859 CRLF line endings in perturbations.py",
    "axis-A identity": "docs/861 anchor vocabulary gap (anchor=50)",
    "avoidable gaps": "historical docs missing gaps_considered lines",
    "strict digests": "cascade of the registered-artifacts failure",
}


# Print-label -> authoritative name, confirmed from source, not guessed.
LABEL_ALIAS = {"strict": "strict digests"}


def parse_summary(text: str):
    """docs/1429 s2: authoritative red list comes from the runner's own summary."""
    for line in text.splitlines():
        s = line.strip()
        if "ALL GATES GREEN" in s:
            return [], True, True
        m = re.search(r"\d+\s+gate\(s\) failed:\s*(.+)$", s)
        if m:
            names = [x.strip() for x in m.group(1).split(",") if x.strip()]
            return names, False, True
    return [], False, False


def decode_by_bom(b: bytes):
    if b.startswith(b"\xff\xfe") or b.startswith(b"\xfe\xff"):
        return b.decode("utf-16"), "utf-16"
    if b.startswith(b"\xef\xbb\xbf"):
        return b.decode("utf-8-sig"), "utf-8-sig"
    return b.decode("utf-8", errors="replace"), "utf-8"


def n1_n2_n5():
    rows = []
    nonempty = 0
    utf16 = 0
    for name in LOGS:
        p = ROOT / "logs" / name
        if not p.exists():
            rows.append({"log": name, "exists": False})
            continue
        b = p.read_bytes()
        st = p.stat()
        row = {"log": name, "exists": True, "bytes": len(b),
               "bom_hex": b[:4].hex(),
               "mtime": time.strftime("%H:%M:%S", time.localtime(st.st_mtime))}
        if b:
            nonempty += 1
            text, enc = decode_by_bom(b)
            row["decoded_as"] = enc
            row["is_utf16"] = enc == "utf-16"
            if enc == "utf-16":
                utf16 += 1
            # N5: what my old utf-8 reading produced
            wrong = b.decode("utf-8", errors="replace")
            row["nul_count_if_read_as_utf8"] = wrong.count("\x00")
            row["readable_lines_utf8"] = sum(
                1 for l in wrong.splitlines()
                if l.strip() and "\x00" not in l)
        rows.append(row)
    return rows, nonempty, utf16


def n3_snapshot():
    p = ROOT / "logs" / "gates_1423.txt"
    if not p.exists() or p.stat().st_size == 0:
        return None
    text, enc = decode_by_bom(p.read_bytes())
    passes, fails = [], []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("[PASS]"):
            passes.append(s)
        elif s.startswith("[FAIL]"):
            fails.append(s)
    tail = [l.strip() for l in text.splitlines()
            if re.search(r"gate\(s\) failed|ALL GATES GREEN", l)]
    labels = []
    for f in fails:
        m = re.match(r"\[FAIL\]\s+([^:]+):", f)
        if m:
            labels.append(m.group(1).strip())
    # docs/1429: the SUMMARY line is authoritative.  It carries the names the
    # runner itself put into `results`; the [FAIL] label is only print text.
    # run_all_gates.py:119-123 prints "strict" but appends "strict digests".
    names, green, has_summary = parse_summary(text)
    alias = [{"fail_label": l, "authoritative": a}
             for l, a in ((l, LABEL_ALIAS.get(l)) for l in labels) if a]
    label_only = [l for l in labels
                  if l not in names and l not in LABEL_ALIAS]
    return {"decoded_as": enc, "n_pass": len(passes), "n_fail": len(fails),
            "pass_lines": passes, "fail_lines": fails,
            "fail_labels_PRINT_ONLY": labels,
            "authoritative_red_names": names,
            "summary_lines": tail, "summary_found": has_summary,
            "all_green": green,
            "label_alias_mapping": alias,
            "labels_not_in_summary": label_only,
            "alias_source": "scripts/run_all_gates.py:119-123 "
                            "(print 'strict' / append 'strict digests')"}


def mutations():
    """docs/1429 s4: V2 is the key one -- a real new red must still be caught."""
    base = ("[PASS] tests: x\n[PASS] doc numbers: x\n[PASS] block vectors: x\n"
            "[PASS] symbols: x\n[PASS] prereg criteria: x\n"
            "[FAIL] registered artifacts: x\n[FAIL] axis-A identity: x\n"
            "[FAIL] avoidable gaps: x\n[FAIL] strict: x\n")
    cases = [
        {"id": "V1_known_four",
         "text": base + "4 gate(s) failed: registered artifacts, "
                        "axis-A identity, avoidable gaps, strict digests\n",
         "expect_unknown": [], "expect_green": False, "expect_summary": True},
        {"id": "V2_real_new_red",
         "text": base + "5 gate(s) failed: registered artifacts, "
                        "axis-A identity, avoidable gaps, strict digests, "
                        "brand new gate\n",
         "expect_unknown": ["brand new gate"], "expect_green": False,
         "expect_summary": True},
        {"id": "V3_all_green",
         "text": "[PASS] tests: x\nALL GATES GREEN (9 checks)\n",
         "expect_unknown": [], "expect_green": True, "expect_summary": True},
        {"id": "V4_no_summary", "text": "[PASS] tests: x\n",
         "expect_unknown": [], "expect_green": False, "expect_summary": False},
    ]
    for c in cases:
        names, green, has = parse_summary(c["text"])
        unk = [n for n in names if n not in KNOWN_REDS]
        c["got_red_names"] = names
        c["got_unknown"] = unk
        c["got_green"] = green
        c["got_summary"] = has
        c["pass"] = (unk == c["expect_unknown"] and green == c["expect_green"]
                     and has == c["expect_summary"])
    return cases


def main():
    t0 = time.time()
    rows, nonempty, utf16 = n1_n2_n5()
    snap = n3_snapshot()

    b1 = ROOT / "logs" / "gates_B1_probe_1425.txt"
    b1_bytes = b1.stat().st_size if b1.exists() else None
    b1_state = ("P1_first_print_seen" if (b1_bytes or 0) > 0
                else "P0_still_pending")

    h_utf16 = (nonempty > 0 and utf16 == nonempty)
    if snap is None or not snap["summary_found"]:
        verdict = "S4_inconclusive"
        h_snapshot = None
        unknown = []
        matched = {}
    else:
        # docs/1429: compare the AUTHORITATIVE names, not the print labels.
        reds = snap["authoritative_red_names"]
        unknown = [n for n in reds if n not in KNOWN_REDS]
        matched = {n: KNOWN_REDS[n] for n in reds if n in KNOWN_REDS}
        h_snapshot = (snap["n_pass"] == 5 and len(reds) == 4 and not unknown)
        if h_utf16 and h_snapshot:
            verdict = "S1_snapshot_and_encoding_confirmed"
        elif h_snapshot and not h_utf16:
            verdict = "S2_snapshot_only"
        elif unknown:
            verdict = "S3_new_red_found"
        else:
            verdict = "S4_inconclusive"

    mut = mutations()
    mut_ok = all(c["pass"] for c in mut)
    if not mut_ok and verdict == "S1_snapshot_and_encoding_confirmed":
        verdict = "S4_inconclusive"   # parser not trustworthy => do not claim S1

    payload = {
        "prereg": "docs/1428 + docs/1429 (authoritative summary names)",
        "verdict": verdict,
        "mutations": mut, "mutations_all_pass": mut_ok,
        "H_utf16": h_utf16, "H_snapshot": h_snapshot,
        "snapshot_ownership": "logs/gates_1423.txt is the run started 20:24:05 "
                              "and flushed 20:52:13; NOT a fresh run this round",
        "limits": "read-only; no script modified; no process killed; full suite "
                  "NOT re-run; zero new band/world/life; engineering fact, NOT "
                  "an AGI capability reading",
        "N1_N2_N5_logs": rows,
        "n_nonempty_logs": nonempty, "n_utf16_logs": utf16,
        "N3_snapshot": snap,
        "N4_known_red_mapping": matched,
        "unknown_reds": unknown,
        "N6_b1_end_to_end": {"bytes": b1_bytes, "state": b1_state},
        "reading_discipline_next_round": "check BOM before choosing encoding; "
                                         "ff fe => utf-16, never assume utf-8",
        "elapsed_s": round(time.time() - t0, 3),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict, "| H_utf16:", h_utf16, "| H_snapshot:", h_snapshot)
    print("  nonempty logs:", nonempty, "| utf16:", utf16)
    for r in rows:
        if r.get("bytes"):
            print(f"   {r['log']:28s} {r['bytes']:6d}B bom={r['bom_hex']} "
                  f"enc={r.get('decoded_as')} "
                  f"NULs_if_utf8={r.get('nul_count_if_read_as_utf8')}")
    if snap:
        print("  snapshot:", snap["n_pass"], "PASS /", snap["n_fail"], "FAIL")
        for l in snap["pass_lines"]:
            print("   ", l[:110])
        for l in snap["fail_lines"]:
            print("   ", l[:150])
        print("  authoritative reds:", snap["authoritative_red_names"])
        print("  print-label aliases:", snap["label_alias_mapping"])
        print("  unknown reds:", unknown)
    for c in mut:
        print(f"  MUT {c['id']:18s} unknown={c['got_unknown']} "
              f"green={c['got_green']} {'PASS' if c['pass'] else 'FAIL'}")
    print("  B1:", b1_state, b1_bytes)
    print("elapsed", payload["elapsed_s"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())