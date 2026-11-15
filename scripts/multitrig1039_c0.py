"""docs/1039 P0.11 zero-drift anchors for the dual-signal trigger round.

Verbatim copy of scripts/memtrig1035_c0.py discipline (which is itself a
verbatim copy of scripts/s2hp1033_c0.py; only the output name and the
registry string change; the original scripts are NOT modified):
  C0a  v0.14 explicit config, registered band 7x80, per-life 11-field compare
       against results/harvest_first_confirm_off0.json (docs/1018 archive),
       band sum must equal Fraction(57,16) = 3.5625.
  C0b  v0.15 explicit config, same band, compare against the archive's
       harvest_first arm, band sum must equal Fraction(77,20) = 3.8500.
  C0c  v0.11 anchor default (CuriosityAgent(cfg, plan=True)), registered band,
       per-condition survival counts vs results/curiosity_v011_formal.json,
       total must equal Fraction(241,80) = 3.0125.

output: results/multitrig1039_c0.json
usage: .venv/Scripts/python.exe scripts/multitrig1039_c0.py
"""
from __future__ import annotations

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
from viability_agi.perturbations import perturbed_world, SEED_BANDS  # noqa: E402

OUT = os.path.join(ROOT, "results", "multitrig1039_c0.json")
SMOKE_FIELDS = ("surv", "death_step", "end_energy", "moves_total",
                "moves_harvest", "moves_explore", "bites", "gained",
                "coverage_end", "discovered", "blocks")
V011_KW = dict(plan=True)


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


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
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

    out = {
        "registry": "docs/1039 P0.11",
        "band": "registered SEED_BANDS (re-run, zero new consumption)",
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
        "seconds": round(time.time() - t0, 1),
        "seed_rows_v011": rows11,
    }
    out["pass"] = bool(out["C0a_v014"]["pass"] and out["C0b_v015"]["pass"]
                       and out["C0c_v011"]["pass"])
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("C0a v014 band sum:", sums["v014"]["band_sum_fraction"],
          "| C0b v015:", sums["v015"]["band_sum_fraction"],
          "| C0c v011:", frac11, "=", str(frac11))
    print("mismatches:", len(mism), "| per-cond v011 match:",
          all(c0c_cond_match.values()))
    print("C0 pass:", out["pass"], "| %.1fs" % out["seconds"])
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
