"""1290: R5c six-flag p_body migration feasibility (main line, scripts layer, agent_override).

Verify (1) interface compatibility: HazardFlagAgent runs in kb1052 p_body device via the
agent_override hook; (2) default branch not harmed: r5c_off (six flags off, certify_constraint=False
=> pure CuriosityAgent bit-identical per cert_ttl_agent docstring) vs v015 bitwise.
Feasibility subset (20 seeds/family), NOT an effect conclusion (hard rule 3 needs independent band).
Zero new band (reuse consumed 5400000), src/ untouched, results/ append-only.
"""
from __future__ import annotations
import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)
import sys, json, time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "scripts"))
import kb1052_device as KB
from hazard_flag_agent import HazardFlagAgent
from curiosity_exploration import CuriosityAgent

OUT = ROOT / "results" / "r5c_pbody_feasibility_20261114.json"
BAND = 5_400_000
FAMS = ["sparse_8", "sparse_short6"]
N_SEED = 20
V015 = KB.V015
_OFF = dict(p1_f1=False, p1_f2_snap=False, p1_f2_reject=False, p1_f3=False,
            v3_r1=False, v3_f3=False, v3_f3_mode="hi", v3_r3=False,
            v8_haz_snap=False, v8_chaos_rest=False, v3_r5=False, v3_r5_mode="clamp")
R5C = dict(_OFF, p1_f1=True, p1_f2_snap=True, p1_f2_reject=True, v3_r3=True,
           v8_haz_snap=True, v3_r5=True, v3_r5_mode="rest")
FIELDS = ["alive", "steps", "meals_total", "energy_end", "coverage_end", "discovered",
          "integrity_end", "first_meal_step", "blocks"]


def make_override(flags, certify):
    # HazardFlagAgent.__init__ hardcodes cert_ttl=TTL(3), invalidate_scope="eid",
    # drift_invalidate=True internally; do NOT pass cert_ttl again (duplicate kwarg).
    def ov(cfg0):
        return HazardFlagAgent(cfg0, **flags, certify_constraint=certify, **V015)
    return ov


def job(task):
    arm, fam, s = task
    cell = "v015_S"
    if arm == "v015":
        row = KB.run_life(fam, s, cell, band=BAND)
    elif arm == "kb3":
        row = KB.run_life(fam, s, "kb3_S", band=BAND)
    elif arm == "r5c_off":
        row = KB.run_life(fam, s, cell, band=BAND,
                          agent_override=make_override(_OFF, False))
    elif arm == "r5c":
        row = KB.run_life(fam, s, cell, band=BAND,
                          agent_override=make_override(R5C, True))
    return {"arm": arm, "family": fam, "seed": s,
            "row": {kk: row.get(kk) for kk in FIELDS}}


def main():
    t0 = time.time()
    tasks = [(arm, fam, s) for arm in ["v015", "r5c_off", "r5c", "kb3"]
             for fam in FAMS for s in range(N_SEED)]
    with ProcessPoolExecutor(max_workers=4) as ex:
        res = list(ex.map(job, tasks))
    # index
    idx = {(r["arm"], r["family"], r["seed"]): r["row"] for r in res}
    # F1 interface ok: all rows have fields, no None alive
    iface_ok = all(r["row"].get("alive") is not None for r in res)
    # F2 default branch: r5c_off vs v015 bitwise
    mism = []
    for fam in FAMS:
        for s in range(N_SEED):
            a = idx[("r5c_off", fam, s)]; b = idx[("v015", fam, s)]
            for kk in FIELDS:
                if a.get(kk) != b.get(kk):
                    mism.append({"fam": fam, "s": s, "field": kk,
                                 "r5c_off": a.get(kk), "v015": b.get(kk)})
    default_equiv = (len(mism) == 0)
    # alive point estimates (NOT conclusion)
    alive_rate = {}
    for arm in ["v015", "r5c_off", "r5c", "kb3"]:
        for fam in FAMS:
            rows = [idx[(arm, fam, s)] for s in range(N_SEED)]
            alive_rate["%s/%s" % (arm, fam)] = round(sum(r["alive"] for r in rows) / N_SEED, 4)
    if not iface_ok:
        verdict = "F4_device_error"
    elif default_equiv:
        verdict = "F2_default_branch_equiv"
    else:
        verdict = "F3_default_branch_diff"
    out = {"probe": "r5c_pbody_feasibility", "date": "2026-11-14", "docs": "1290/1291",
           "band": BAND, "n_seed": N_SEED, "families": FAMS,
           "interface_ok": iface_ok, "default_branch_equiv": default_equiv,
           "default_mismatches": mism[:20], "n_default_mismatches": len(mism),
           "alive_rate_point_estimate": alive_rate, "verdict": verdict,
           "note": "feasibility subset NOT effect conclusion (hard rule 3); r5c_off certify_constraint=False "
                   "=> pure CuriosityAgent per cert_ttl_agent docstring; r5c certify=True ttl=3 (1280 adopted cfg)",
           "elapsed_s": round(time.time() - t0, 1)}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "iface_ok", iface_ok, "default_equiv", default_equiv,
          "n_mism", len(mism), flush=True)
    print("alive_rate", json.dumps(alive_rate, ensure_ascii=False), flush=True)
    if mism:
        print("mism sample", json.dumps(mism[:5], ensure_ascii=False), flush=True)
    print("wrote", OUT, "elapsed", out["elapsed_s"], flush=True)


if __name__ == "__main__":
    main()