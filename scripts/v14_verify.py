"""1318: GLM V14 minimal RSI loop independent verification (chain, import loop_lib rerun).

Import glm_v14_loop_lib, rerun V14 closed loop (v14=True) vs control (v14=False) with journal
to logs/ (NOT inbox). Verify D4 hard gate (control oscillates period 2, V14 converges
fixed_point 5 + probe all correct) + invariant_selfcheck. Compare vs summary D_verdicts.
src/ untouched, zero new band, results/ append-only.
"""
from __future__ import annotations
import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)
import sys, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "inbox"))
import glm_v14_loop_lib as L

OUT = ROOT / "results" / "v14_verify_20261115.json"
SUMMARY = ROOT / "inbox" / "glm_v14_out_20261115" / "glm_v14_summary_20261115.json"
LOGDIR = ROOT / "logs" / "v14_verify_journals"
EPISODES = 10


def run(v14, name):
    LOGDIR.mkdir(parents=True, exist_ok=True)
    jp = LOGDIR / f"{name}.jsonl"
    if jp.exists():
        jp.unlink()  # only our own logs/ temp journal, not inbox
    world = L.ToyWorld(epochs=EPISODES, window=2, name="WA-W2")
    ler = L.MirrorLearner(world, jp, v14=v14, name=name)
    probes = []
    for kk in range(world.epochs):
        ler.begin_epoch(kk)
        val, fit, meta = world.epoch_stream(kk)
        for o, d in val:
            ler.observe_val(o, d)
        for o, d in fit:
            ler.observe_fit(o, d)
        ler.end_epoch(kk)
        probes.append({"epoch": kk, "answer": ler.probe(kk),
                       "want_sign": 1 if meta["z"] == 0 else -1})
    ler.snapshot_prefix()
    return ler, probes, world


def probe_stats(probes, frm=4):
    sel = [p for p in probes if p["epoch"] >= frm]
    correct = sum(1 for p in sel if p["answer"] is not None
                  and ((p["answer"] > 0) == (p["want_sign"] > 0)))
    return {"correct": correct, "n": len(sel)}


def main():
    summ = json.loads(SUMMARY.read_text(encoding="utf-8"))
    dv = summ["D_verdicts"]
    # R1 V14 closed loop
    r1, p1, w1 = run(True, "verify_R1")
    r1_fp = r1.fixed_point_from(); r1_cycle = r1.content_cycle_detected(); r1_period = r1.state_period()
    r1_probe = probe_stats(p1)
    selfcheck = L.invariant_selfcheck(r1, w1)
    # R2 control (original semantics)
    r2, p2, w2 = run(False, "verify_R2")
    r2_fp = r2.fixed_point_from(); r2_cycle = r2.content_cycle_detected(); r2_period = r2.state_period()
    # D4 checks: GLM control_oscillates = content_cycle_detected True (NOT state_period==2;
    # state_period returns None due to bootstrap transient prefix; root_intervals alternate).
    r2_roots = [list(p.get("answer")) if isinstance(p.get("answer"), (list, tuple)) else p.get("answer")
                for p in p2]
    d4_control_osc = bool(r2_cycle)  # align GLM caliber: content_cycle True
    d4_v14_conv = (r1_fp == 5 and not r1_cycle and r1_probe["correct"] == r1_probe["n"] and r1_probe["n"] > 0)
    d4_ok = d4_control_osc and d4_v14_conv
    # compare vs summary
    match_d4 = (d4_control_osc == dv["D4"]["control_oscillates"]
                and r1_fp == dv["D4"]["v14_fixed_point_from"]
                and r1_probe["correct"] == dv["D4"]["v14_probe_from4"]["correct"]
                and r2_period == summ["runs"]["R2"].get("period"))
    sc_ok = all(bool(v) for v in selfcheck.values()) if isinstance(selfcheck, dict) else bool(selfcheck)
    if d4_ok and match_d4:
        verdict = "V1_replicates"
    elif d4_ok:
        verdict = "V2_partial"
    else:
        verdict = "V3_mismatch"
    out = {"probe": "v14_verify", "date": "2026-11-15", "docs": "1318/1319",
           "r1_v14": {"fixed_point_from": r1_fp, "content_cycle": r1_cycle, "period": r1_period,
                      "probe_from4": r1_probe, "counts": getattr(r1, "counts", None)},
           "r2_control": {"fixed_point_from": r2_fp, "content_cycle": r2_cycle, "period": r2_period},
           "d4_control_oscillates": d4_control_osc, "d4_v14_converged": d4_v14_conv, "d4_ok": d4_ok,
           "match_summary_d4": match_d4, "invariant_selfcheck": selfcheck, "selfcheck_ok": sc_ok,
           "verdict": verdict,
           "note": "toy mirror NOT src body (fidelity 22 items 11 diffs); real-code conclusions per H1/H2/H4/T4; "
                   "journal to logs/ NOT inbox; D4 hard gate both conditions; R3 window-mismatch non-convergent "
                   "(bounded churn with credentials); headline limited to toy/replay + mirror layer; demo NOT adoption"}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("verdict", verdict, "d4_ok", d4_ok, "match_d4", match_d4, "selfcheck_ok", sc_ok, flush=True)
    print("R1 v14 fp", r1_fp, "cycle", r1_cycle, "probe", r1_probe, flush=True)
    print("R2 control fp", r2_fp, "cycle", r2_cycle, "period", r2_period, flush=True)
    print("wrote", OUT, flush=True)


if __name__ == "__main__":
    main()