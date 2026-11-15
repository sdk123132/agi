"""docs/1045 P0.11 zero-drift anchors + default-branch triple check + oracle
faithfulness for the THIRD ARBITRATION BAND of the dual-signal trigger.

Copied from scripts/blind1043_c0.py (which is a copy of multitrig1039_c0.py
discipline); the original scripts are NOT modified.  Only the output path,
registry name and prereg name change - the checks themselves are identical:
  C0a/C0b/C0c  three anchors bitwise (v0.14 57/16=3.5625, v0.15 77/20=3.8500,
               v0.11 241/80=3.0125 on the registered SEED_BANDS, zero new band);
  C0d  default-branch bitwise TRIPLE check (L6d convention):
       (a) TriggerAgent(memory_reset_trigger="none") == CuriosityAgent,
           in-process bitwise, 10 seeds/family on the consumed 1033 band;
       (b) this device v015_S == memtrig1035_device v015_S bitwise
           (1033 registered band 2170000, s in [0,10) x 2 families);
       (c) same vs s2hp1033_device (strips the digest_all key this device
           adds, docs/1035 s13 reading);
  C0e  oracle faithfulness 4/4 via multitrig1039_device.oracle_faithfulness()
       (rerun of consumed 1039-band phase-0 seeds, zero new band).
The device itself is reused VERBATIM (sha256 asserted here against the
docs/1039 s3 anchor); no flag is added this round (docs/1045 s2 statement).

output: results/arb1045_c0.json
usage: .venv/Scripts/python.exe scripts/arb1045_c0.py
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from fractions import Fraction
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.hf_adop1022_run import run as hf_run, ARMS, CONDS  # noqa: E402  (sets _PLAN[0]=True)
from scripts.curiosity_exploration import CuriosityAgent  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world, SEED_BANDS, transfer_world  # noqa: E402

import multitrig1039_device as D  # noqa: E402

OUT = os.path.join(ROOT, "results", "arb1045_c0.json")
DEVICE_SHA = "d1bf58b690a0b1b941b39e4b33ce0fed25f9880a7215505cb1b72ce24f39f42f"
SMOKE_FIELDS = ("surv", "death_step", "end_energy", "moves_total",
                "moves_harvest", "moves_explore", "bites", "gained",
                "coverage_end", "discovered", "blocks")
V011_KW = dict(plan=True)
L6D_SEEDS = 10             # default-branch contract sample on the 1033 band
L6D_BAND = 2_170_000       # docs/1033 registered band (consumed; rerun only)
L6D_STRIDE = 1600          # docs/1033 phase stride


def sha256_file(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def run_v011(task):
    cond, seed = task
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **V011_KW)
    ag.reset()
    obs = env.reset()
    for _ in range(300):
        if not obs.alive:
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    return {"cond": cond, "seed": seed, "surv": int(bool(obs.alive)),
            "death_step": obs.step, "end_energy": obs.energy}


def l6d_triple_check() -> dict:
    """Default-branch bitwise triple check (docs/1045 s5 L6d; E1/F1 convention)."""
    bad = []
    # ---- (a) TriggerAgent(flag off) == CuriosityAgent, in-process bitwise
    flag_pairs = 0
    for fam in D.FAMILIES:
        for s in range(L6D_SEEDS):
            cfg = transfer_world(fam, L6D_BAND + s)   # consumed 1033 band worlds
            outs = []
            for ag in (CuriosityAgent(cfg, **D.V015),
                       D.TriggerAgent(cfg, memory_reset_trigger="none", **D.V015)):
                ag.reset()
                env = ViabilityEnv(cfg)
                obs = env.reset()
                steps = 0
                for _ in range(D.TOTAL):
                    if not obs.alive:
                        break
                    a = ag.act(obs)
                    r = env.step(a)
                    ag.learn_step(a, r.info, r.observation)
                    obs = r.observation
                    steps += 1
                outs.append(json.dumps({
                    "steps": steps, "alive": int(obs.alive), "energy": obs.energy,
                    "discovered": ag.discovered, "cells": len(ag.obs_cells),
                    "frontier": len(ag.frontier), "depleted": len(ag.depleted),
                    "census": dict(ag.census)}, sort_keys=True))
            flag_pairs += 1
            if outs[0] != outs[1]:
                bad.append(f"{fam}/{s}/L6d-a_flagoff_not_identical")

    # ---- (b)/(c) this device's v015_S == memtrig1035 device's == s2hp1033
    import memtrig1035_device as PREV
    import s2hp1033_device as OLD
    xdev_pairs = 0
    for fam in D.FAMILIES:
        for s in range(L6D_SEEDS):
            mine = D.run_life(fam, s, "v015_S", band=L6D_BAND, stride=L6D_STRIDE)
            prev = PREV.run_life(fam, s, "v015_S", band=L6D_BAND, stride=L6D_STRIDE)
            old = OLD.run_life(fam, s, "v015_S")
            mine2 = {k: v for k, v in mine.items() if k != "digest_all"}
            prev2 = {k: v for k, v in prev.items() if k != "digest_all"}
            xdev_pairs += 1
            if json.dumps(mine2, sort_keys=True) != json.dumps(prev2, sort_keys=True):
                bad.append(f"{fam}/{s}/L6d-b_prev_device_mismatch")
            if json.dumps(mine2, sort_keys=True) != json.dumps(old, sort_keys=True):
                bad.append(f"{fam}/{s}/L6d-c_1033_device_mismatch")
    return {"flagoff_pairs": flag_pairs, "cross_device_pairs": xdev_pairs,
            "bad": bad, "pass": not bad}


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    dev_sha = sha256_file(os.path.join(ROOT, "scripts", "multitrig1039_device.py"))
    assert dev_sha == DEVICE_SHA, \
        "device drift: multitrig1039_device.py does not match the docs/1039 s3 anchor"
    t0 = time.time()
    archive = json.load(open(os.path.join(ROOT, "results/harvest_first_confirm_off0.json"),
                             encoding="utf-8"))
    old = {(r["cond"], r["seed"],
            "harvest_first" if r["arm"] == "v015" else r["arm"]): r
           for r in archive["per_life"] if r["arm"] in ("v014", "harvest_first")}

    tasks = [(c, SEED_BANDS[c][0] + i, a) for a in ("v014", "v015")
             for c in CONDS for i in range(80)]
    with Pool(3) as pool:
        rows = pool.map(hf_run, tasks, chunksize=4)
    rows.sort(key=lambda r: (r["cond"], r["seed"], r["arm"]))

    mism = []
    for r in rows:
        arm_key = "harvest_first" if r["arm"] == "v015" else r["arm"]
        o = old.get((r["cond"], r["seed"], arm_key))
        if o is None:
            mism.append(f"{r['cond']}/{r['seed']}/{arm_key}|missing")
            continue
        for f in SMOKE_FIELDS:
            a, b = r[f], o[f]
            if isinstance(a, float) or isinstance(b, float):
                ok = abs(float(a) - float(b)) < 1e-12
            else:
                ok = a == b
            if not ok:
                mism.append(f"{r['cond']}/{r['seed']}/{arm_key}|{f}|{a}!={b}")
                if len(mism) > 40:
                    break

    sums = {}
    for arm in ("v014", "v015"):
        per = {}
        for c in CONDS:
            rs = [r for r in rows if r["cond"] == c and r["arm"] == arm]
            per[c] = sum(r["surv"] for r in rs)
        frac = sum(Fraction(v, 80) for v in per.values())
        sums[arm] = {"per_cond_surv": per, "band_sum_fraction": str(frac),
                     "band_sum_float": float(frac)}

    # ---- C0c: v0.11 anchor default
    tasks11 = [(c, SEED_BANDS[c][0] + i) for c in CONDS for i in range(80)]
    with Pool(3) as pool:
        rows11 = pool.map(run_v011, tasks11, chunksize=4)
    rows11.sort(key=lambda r: (r["cond"], r["seed"]))
    v11 = json.load(open(os.path.join(ROOT, "results/curiosity_v011_formal.json"),
                         encoding="utf-8"))
    per11 = {}
    for c in CONDS:
        per11[c] = sum(r["surv"] for r in rows11 if r["cond"] == c)
    frac11 = sum(Fraction(v, 80) for v in per11.values())
    c0c_cond_match = {c: (per11[c] == v11["conds"][c]["cur_surv"]) for c in CONDS}
    c0c = {"per_cond_surv": per11,
           "archive_per_cond_cur_surv": {c: v11["conds"][c]["cur_surv"] for c in CONDS},
           "per_cond_match": all(c0c_cond_match.values()),
           "total_fraction": str(frac11), "total_float": float(frac11),
           "archive_total": v11["total_curiosity"]}

    # ---- C0d: default-branch triple check (E1 convention)
    l6d = l6d_triple_check()

    # ---- C0e: oracle faithfulness (rerun of consumed 1039 band seeds)
    of = D.oracle_faithfulness()

    out = {
        "registry": "docs/1045 P0.11",
        "prereg": "docs/1045_预注册_双信号触发遗忘第三仲裁带_miss3w100_multi2_三带确立判据_捕获率趋势规则.md",
        "band": "registered SEED_BANDS + consumed 1033/1039 bands (re-runs, zero new consumption)",
        "device_sha256": dev_sha,
        "smoke_fields": SMOKE_FIELDS,
        "n_compared": len(rows),
        "n_field_comparisons": len(rows) * len(SMOKE_FIELDS),
        "n_mismatched": len(mism),
        "mismatched": mism[:40],
        "C0a_v014": {"band_sum_expected": "57/16", **sums["v014"],
                     "pass": sums["v014"]["band_sum_fraction"] == "57/16" and not mism},
        "C0b_v015": {"band_sum_expected": "77/20", **sums["v015"],
                     "pass": sums["v015"]["band_sum_fraction"] == "77/20" and not mism},
        "C0c_v011": {"total_expected": "241/80", **c0c,
                     "pass": c0c["total_fraction"] == "241/80" and c0c["per_cond_match"]},
        "C0d_l6d_triple": {"expected_pairs": 2 * L6D_SEEDS,
                           **l6d,
                           "pass": l6d["pass"] and l6d["flagoff_pairs"] == 2 * L6D_SEEDS},
        "C0e_oracle_faithfulness": {"checked": of["checked"],
                                    "mismatch_count": len(of["mismatches"]),
                                    "mismatches": of["mismatches"][:4],
                                    "pass": bool(of["pass"])},
        "seconds": round(time.time() - t0, 1),
        "seed_rows_v011": rows11,
    }
    out["pass"] = bool(out["C0a_v014"]["pass"] and out["C0b_v015"]["pass"]
                       and out["C0c_v011"]["pass"] and out["C0d_l6d_triple"]["pass"]
                       and out["C0e_oracle_faithfulness"]["pass"])
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("C0a v014 band sum:", sums["v014"]["band_sum_fraction"],
          "| C0b v015:", sums["v015"]["band_sum_fraction"],
          "| C0c v011:", frac11, "=", str(frac11))
    print("mismatches:", len(mism), "| per-cond v011 match:",
          all(c0c_cond_match.values()))
    print("C0d L6d triple:", l6d["flagoff_pairs"], "flagoff +",
          l6d["cross_device_pairs"], "xdev pairs | bad:", len(l6d["bad"]),
          "| C0e oracle:", of["checked"], "checked,", len(of["mismatches"]), "mismatch")
    print("C0 pass:", out["pass"], "| %.1fs" % out["seconds"])
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
