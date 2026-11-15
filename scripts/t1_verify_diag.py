"""docs/1234: independent verification of GLM T1 failure classification.

ZERO new band/worlds. Reads GLM T1 products (t1_failures per-food cls,
t1_perseed_classes), independently recomputes per-life primary class from
crit_foods, verifies GLM's reported proportions, and deepens the info-failure
mechanism (info_never food spatial distribution vs death step). Offline only.

Run: .venv/Scripts/python.exe scripts/t1_verify_diag.py
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FAIL = ROOT / "inbox/glm_t1_failures_pbody_20261114.json"
CLASSES = ROOT / "inbox/glm_t1_perseed_classes_20261114.json"


def primary_class(crit_foods):
    """Per-life primary class — GLM life_class criteria (late only adds +late
    flag, does NOT affect pure_info vs mixed; only search vs info matters)."""
    cnt = Counter(f.get("cls") for f in crit_foods)
    info_side = cnt.get("info_never", 0) + cnt.get("info_at_death", 0)
    search_side = cnt.get("search", 0)
    late_side = cnt.get("late", 0)
    if search_side == 0 and info_side == 0 and late_side == 0:
        return "all_eaten"
    if info_side == 0 and search_side > 0:
        return "pure_search"
    if search_side == 0 and info_side == 0 and late_side > 0:
        return "late_only"
    if search_side == 0 and info_side > 0:
        return "pure_info"
    return "mixed"


def main():
    dst = ROOT / "results/t1_verify_diag_20261114_v3.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    fail = json.loads(FAIL.read_text(encoding="utf-8"))
    glm_classes = json.loads(CLASSES.read_text(encoding="utf-8"))
    glm_by_seed = {x["seed"]: x for x in glm_classes}

    # dead lives: hf_surv=0 (v0.15 also dies) — GLM's 362 in362 cohort.
    # (all 487 in fail dict have obs_surv=0; the 362 hf_surv=0 are the primary
    #  analysis cohort; the 125 hf_surv=1 are v0.15-survives-but-obs-dies.)
    dead = []
    for seed, rec in fail.items():
        if rec.get("hf_surv") == 0:
            dead.append((int(seed), rec))
    n_dead = len(dead)

    my_cls = Counter()
    agree = 0
    disagree_samples = []
    info_never_foods = []
    for seed, rec in dead:
        cf = rec.get("crit_foods", [])
        pc = primary_class(cf)
        my_cls[pc] += 1
        glm_pc = glm_by_seed.get(seed, {}).get("cls_primary", "?")
        # normalize: GLM mixed+late etc -> compare base
        if pc == glm_pc:
            agree += 1
        elif len(disagree_samples) < 10:
            disagree_samples.append({"seed": seed, "mine": pc, "glm": glm_pc})
        for f in cf:
            if f.get("cls") == "info_never":
                info_never_foods.append({
                    "seed": seed, "x": f.get("x"), "y": f.get("y"),
                    "death_step": rec.get("death_step"),
                    "moves_obs": rec.get("moves_obs"),
                    "rests_obs": rec.get("rests_obs")})

    # proportions
    prop = {c: round(my_cls[c] / n_dead, 4) for c in my_cls} if n_dead else {}
    p_info = prop.get("pure_info", 0)
    p_search = prop.get("pure_search", 0)
    p_mixed = prop.get("mixed", 0)
    # R1 verification vs GLM 60.8% / 35.1%
    r1 = abs(p_info - 0.608) <= 0.05 and abs(p_mixed - 0.351) <= 0.05
    # V mechanism
    if n_dead < 100:
        verdict = "V4_floor_data"
    elif p_info >= 0.5 and p_search < 0.10:
        verdict = "V1_info_failure_dominant"
    elif p_search >= 0.5:
        verdict = "V2_search_failure_dominant"
    else:
        verdict = "V3_mixed"

    # info_never spatial stats
    xs = [f["x"] for f in info_never_foods if f["x"] is not None]
    ys = [f["y"] for f in info_never_foods if f["y"] is not None]
    def quart(vals):
        if not vals:
            return None
        s = sorted(vals)
        return {"min": round(s[0], 2), "p25": round(s[len(s)//4], 2),
                "med": round(s[len(s)//2], 2), "p75": round(s[3*len(s)//4], 2),
                "max": round(s[-1], 2)}
    # rests fraction among pure_info dead lives (exploration leg starved?)
    info_dead = [(s, r) for s, r in dead if primary_class(r.get("crit_foods", [])) == "pure_info"]
    rest_fracs = [r["rests_obs"] / max(1, r["moves_obs"] + r["rests_obs"] + r["forages_obs"])
                  for s, r in info_dead]
    mean_rest_frac = round(sum(rest_fracs) / len(rest_fracs), 4) if rest_fracs else None

    payload = {
        "n_dead": n_dead,
        "my_class_counts": dict(my_cls),
        "my_class_proportions": prop,
        "glm_reported": {"pure_info": 0.608, "mixed": 0.351},
        "R1_verification_replicates": r1,
        "agree_with_glm": agree, "agree_frac": round(agree / n_dead, 4) if n_dead else 0,
        "disagree_samples": disagree_samples,
        "verdict": verdict,
        "info_never_food_n": len(info_never_foods),
        "info_never_x_quartiles": quart(xs),
        "info_never_y_quartiles": quart(ys),
        "pure_info_mean_rest_frac": mean_rest_frac,
        "elapsed_s": round(time.time() - t0, 1),
    }
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"n_dead={n_dead} my_classes={dict(my_cls)}")
    print(f"proportions={prop}")
    print(f"R1_replicates={r1} agree={agree}/{n_dead} ({agree/n_dead:.1%})")
    print(f"info_never foods={len(info_never_foods)} x_quart={quart(xs)}")
    print(f"pure_info mean_rest_frac={mean_rest_frac}")
    print(f"VERDICT={verdict} elapsed={payload['elapsed_s']}s -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())