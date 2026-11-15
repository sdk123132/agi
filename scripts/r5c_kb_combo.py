"""1338: R5c+KBTrigger multi-inheritance combo feasibility test (main line, scripts layer).

Read-code confirmed Combo(HazardFlagAgent,KBTriggerAgent) MRO: learn_step=CertTTLAgent
(KBTrigger.learn_step shadowed) + __init__=HazardFlagAgent (KBTrigger.__init__ shadowed).
Test consequence: Combo alive bitwise vs R5c + trigger count (Combo expected 0/missing).
Reuse consumed band 6400100, 40 seeds/family. Mechanism verification NOT gain conclusion.
src/ untouched, zero new band, results/ append-only.
"""
from __future__ import annotations
import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)
import argparse, json, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "scripts"))
import kb1052_device as KB
from hazard_flag_agent import HazardFlagAgent
from kb1052_device import KBTriggerAgent

OUT = ROOT / "results" / "r5c_kb_combo_20261115.json"
BAND = 6_400_100
FAMS = ["sparse_8", "sparse_short6"]
N = 40
V015 = KB.V015
_OFF = dict(p1_f1=False, p1_f2_snap=False, p1_f2_reject=False, p1_f3=False,
            v3_r1=False, v3_f3=False, v3_f3_mode="hi", v3_r3=False,
            v8_haz_snap=False, v8_chaos_rest=False, v3_r5=False, v3_r5_mode="clamp")
R5C = dict(_OFF, p1_f1=True, p1_f2_snap=True, p1_f2_reject=True, v3_r3=True,
           v8_haz_snap=True, v3_r5=True, v3_r5_mode="rest")


class Combo(HazardFlagAgent, KBTriggerAgent):
    pass


def make_combo(cfg0):
    # naive multi-inheritance: HF.__init__ runs (KB.__init__ shadowed); pass both param sets
    return Combo(cfg0, **R5C, certify_constraint=True,
                 memory_reset_trigger=KB.TRIGGER_NAME, k_b=3, **V015)


def make_r5c(cfg0):
    return HazardFlagAgent(cfg0, **R5C, certify_constraint=True, **V015)


def job(task):
    arm, fam, s = task
    err = None
    trig = None
    try:
        if arm == "r5c":
            row = KB.run_life(fam, s, "v015_S", band=BAND, agent_override=make_r5c)
        elif arm == "kb3":
            row = KB.run_life(fam, s, "kb3_S", band=BAND)
            trig = row.get("trig_fired_total", 0)
        elif arm == "combo":
            row = KB.run_life(fam, s, "v015_S", band=BAND, agent_override=make_combo)
            # combo trigger ledger (expected missing/0 due to init shadowing)
            trig = row.get("trig_fired_total", None)
        alive = row["alive"]
    except Exception as e:
        alive = None
        err = f"{type(e).__name__}: {str(e)[:120]}"
    return {"arm": arm, "family": fam, "seed": s, "alive": alive, "trig": trig, "err": err}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    if OUT.exists():
        print("REFUSING to overwrite", OUT); return 2
    t0 = time.time()
    tasks = [(arm, fam, s) for arm in ["r5c", "kb3", "combo"] for fam in FAMS for s in range(N)]
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        res = list(ex.map(job, tasks))
    res.sort(key=lambda r: (r["arm"], r["family"], r["seed"]))
    idx = {(r["arm"], r["family"], r["seed"]): r for r in res}
    combo_errs = [r["err"] for r in res if r["arm"] == "combo" and r["err"]]
    combo_construct_ok = (len(combo_errs) == 0)
    # Combo vs R5c bitwise alive
    mism = []
    for fam in FAMS:
        for s in range(N):
            c = idx[("combo", fam, s)]; r = idx[("r5c", fam, s)]
            if c["alive"] != r["alive"]:
                mism.append({"fam": fam, "s": s, "combo": c["alive"], "r5c": r["alive"]})
    combo_eq_r5c = (len(mism) == 0 and combo_construct_ok)
    combo_trig = [idx[("combo", fam, s)]["trig"] for fam in FAMS for s in range(N)]
    kb3_trig = [idx[("kb3", fam, s)]["trig"] for fam in FAMS for s in range(N)]
    combo_trig_zero = all((t is None or t == 0) for t in combo_trig)
    kb3_has_trig = any((t or 0) > 0 for t in kb3_trig)
    alive_sum = {arm: sum(idx[(arm, fam, s)]["alive"] or 0 for fam in FAMS for s in range(N))
                 for arm in ["r5c", "kb3", "combo"]}
    if not combo_construct_ok:
        verdict = "M2_combo_construct_fails"
    elif combo_eq_r5c and combo_trig_zero:
        verdict = "M1_combo_degenerates_r5c"
    else:
        verdict = "M3_combo_differs"
    out = {"probe": "r5c_kb_combo", "date": "2026-11-15", "docs": "1338/1339",
           "band": BAND, "n_per_family": N, "combo_construct_ok": combo_construct_ok,
           "combo_construct_errors": combo_errs[:5], "combo_eq_r5c_bitwise": combo_eq_r5c,
           "combo_vs_r5c_mismatches": mism[:10], "n_mismatches": len(mism),
           "combo_trigger_zero_or_missing": combo_trig_zero, "kb3_has_trigger": kb3_has_trig,
           "alive_sum": alive_sum, "verdict": verdict,
           "mro": "Combo.learn_step=CertTTLAgent (KBTrigger.learn_step shadowed); "
                  "Combo.__init__=HazardFlagAgent (KBTrigger.__init__ shadowed)",
           "note": "mechanism verification NOT gain conclusion; naive multi-inheritance loses forgetting "
                   "(learn_step shadowed) + trigger init (__init__ shadowed); combo requires explicit "
                   "learn_step+init coordination (new mechanism design, 1303 option 3); NOT adoption/integration (owner)",
           "elapsed_s": round(time.time() - t0, 1)}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "construct_ok", combo_construct_ok, "eq_r5c", combo_eq_r5c,
          "trig_zero", combo_trig_zero, "kb3_trig", kb3_has_trig, flush=True)
    print("alive_sum", alive_sum, "n_mism", len(mism), flush=True)
    if combo_errs:
        print("combo errors", combo_errs[:3], flush=True)
    print("wrote", OUT, "elapsed", out["elapsed_s"], flush=True)


if __name__ == "__main__":
    main()