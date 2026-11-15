"""docs/1035 P0.12 / G1 smoke: device-level contract for the trigger arm,
run BEFORE G2 and Stage B (docs/1035 s11 step 2).

Checks (all preregistered in docs/1035 s5/s6/s13):
  1. G1-1 trigger exists: at least one life fires at least once (60 lives);
  2. G1-2 / L6r-b pre-fire bitwise identity: every fired life's action digest
     prefix [0, fire] equals the same-seed carry life's (the trigger can only
     be driven by the agent's own experience, so before the fire the two arms
     are constructively identical); non-fired lives must be digest100-identical
     to carry unless they fired at step <= 100 (early fires listed and exempted
     from digest100, then checked by rule 2);
  3. G1-3 / L6r-c post-fire divergence: fired lives' post-fire digest_all is
     NOT bit-identical to carry's;
  4. G1-4 action really took effect: every fire ledger row has
     discovered_before > 0; the fired-lives set re-discovers at least one
     entity after its fire (collective reading, docs/1035 s6.4);
  5. G1-5 / L6d default-branch contract (two checks):
       (a) TriggerAgent(memory_reset_trigger="none") behaves bitwise like the
           parent CuriosityAgent on the same worlds (in-process, 10 seeds/family);
       (b) this device's v015_S cell equals the docs/1033 device's v015_S cell
           bit-for-bit on the 1033 registered band 2170000 (rerun of consumed
           worlds, zero new consumption; sample s in [0,10) x 2 families; the
           comparison strips the digest_all key this device adds, docs/1035 s13);
  6. G1-6 fires only from own evidence: every fire ledger row has
     window_miss_events >= TRIG_K;
  7. L3 obs fields pinned.

Smoke seeds: s in [0,20) per family, cells {v015_S, v015t_S} - a subset of the
Stage B worlds, re-run by Stage B, zero extra band consumption (docs/1035 s9).

output: results/memtrig1035_smoke.json  (refuses to overwrite)
run: .venv/Scripts/python.exe scripts/memtrig1035_smoke.py
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import memtrig1035_device as D  # noqa: E402

OUT = os.path.join(ROOT, "results", "memtrig1035_smoke.json")
SEEDS = 20                 # s in [0,20) per family (Stage B subset)
L6D_SEEDS = 10             # default-branch contract sample on the 1033 band
L6D_BAND = 2_170_000       # docs/1033 registered band (consumed; rerun only)
L6D_STRIDE = 1600          # docs/1033 phase stride


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    assert D.check_l3(), "L3: Observation grew a field"
    rows = {}
    for fam in D.FAMILIES:
        for s in range(SEEDS):
            for cell in ("v015_S", "v015t_S"):
                rows[(fam, s, cell)] = D.run_life(fam, s, cell)

    bad = []

    # ---- 1. trigger exists
    fired_lives = [(k, r) for k, r in rows.items()
                   if k[2] == "v015t_S" and r["trig_fired_total"] > 0]
    if not fired_lives:
        bad.append("G1-1_no_fire_anywhere")

    # ---- 2/3/4/6. per fired life checks
    # L6r-b reading (docs/1035 s13 amendment, checker-level): the pre-fire
    # bitwise prefix identity is checked up to the FIRST fire of each life;
    # later fires sit on an already-diverged trajectory (the previous fire
    # changed it by design), so a prefix test against carry beyond the first
    # fire is meaningless.  Ledger integrity is still checked for every fire.
    rediscovered_after_fire = 0
    for (fam, s, _), r in rows.items():
        if _ != "v015t_S":
            continue
        carry = rows[(fam, s, "v015_S")]
        for i, m in enumerate(r["triggers"]):
            if m["window_miss_events"] < D.TRIG_K:
                bad.append(f"{fam}/{s}/fire{i}/window_below_K")
            if m["discovered_before"] <= 0:
                bad.append(f"{fam}/{s}/fire{i}/nothing_to_clear")
        if r["trig_fired_total"] > 0:
            f0 = r["first_fire_step"]
            if f0 >= r["steps"]:
                bad.append(f"{fam}/{s}/fire_after_death")
            a = r["digest_all"][:f0 + 1]
            b = carry["digest_all"][:min(f0 + 1, len(carry["digest_all"]))]
            if a != b:
                bad.append(f"{fam}/{s}/L6r-b_prefix_mismatch@fire{f0}")
            post = r["digest_all"][f0 + 1:]
            cpost = carry["digest_all"][f0 + 1:]
            n = min(len(post), len(cpost))
            if n > 0 and post[:n] == cpost[:n]:
                bad.append(f"{fam}/{s}/L6r-c_no_divergence@fire{f0}")
            if r["discovered"] > 0:
                rediscovered_after_fire += 1
    if fired_lives and rediscovered_after_fire < 1:
        bad.append("G1-4_no_rediscovery_after_fire")

    # L6r-a: non-fired lives digest100 == carry (early fires exempt, listed)
    early_fires, l6a_pairs, l6a_exempt = 0, 0, []
    for fam in D.FAMILIES:
        for s in range(SEEDS):
            t = rows[(fam, s, "v015t_S")]
            c = rows[(fam, s, "v015_S")]
            if t["trig_fired_total"] > 0 and t["first_fire_step"] is not None \
                    and t["first_fire_step"] <= D.STEPS_PER_PHASE:
                early_fires += 1
                l6a_exempt.append(f"{fam}/{s}@{t['first_fire_step']}")
                continue
            l6a_pairs += 1
            n = min(len(t["digest100"]), len(c["digest100"]), D.STEPS_PER_PHASE)
            if t["digest100"][:n] != c["digest100"][:n]:
                bad.append(f"{fam}/{s}/L6r-a_digest100_mismatch")

    # ---- 5a. TriggerAgent(flag off) == CuriosityAgent, in-process bitwise
    from scripts.curiosity_exploration import CuriosityAgent
    from viability_agi.environment import ViabilityEnv
    from viability_agi.perturbations import transfer_world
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

    # ---- 5b. this device's v015_S == s2hp1033 device's v015_S (1033 band)
    import s2hp1033_device as OLD
    xdev_pairs = 0
    for fam in D.FAMILIES:
        for s in range(L6D_SEEDS):
            mine = D.run_life(fam, s, "v015_S", band=L6D_BAND, stride=L6D_STRIDE)
            theirs = OLD.run_life(fam, s, "v015_S")
            mine2 = {k: v for k, v in mine.items() if k != "digest_all"}
            xdev_pairs += 1
            if json.dumps(mine2, sort_keys=True) != json.dumps(theirs, sort_keys=True):
                bad.append(f"{fam}/{s}/L6d-b_cross_device_mismatch")

    out = {
        "registry": "docs/1035 P0.12 / G1",
        "device_sha256_prefix": "d501eb142aa876d5",
        "seeds_per_family": SEEDS,
        "cells": ["v015_S", "v015t_S"],
        "fires_total": int(sum(r["trig_fired_total"] for (fam, s, cell), r
                               in rows.items() if cell == "v015t_S")),
        "fired_lives": len(fired_lives),
        "early_fires_le_100": early_fires,
        "early_fire_exempt_list": l6a_exempt,
        "l6a_pairs": l6a_pairs,
        "rediscovered_after_fire_lives": rediscovered_after_fire,
        "l6d_flagoff_pairs": flag_pairs,
        "l6d_cross_device_pairs": xdev_pairs,
        "trigger_rule": D.TRIGGER_NAME,
        "trig_window": D.TRIG_WINDOW, "trig_k": D.TRIG_K,
        "sample_fire_ledger": ([fired_lives[0][1]["triggers"][0]]
                               if fired_lives else []),
        "checks": {
            "L3_obs_fields_pinned": D.check_l3(),
            "G1_1_trigger_exists": not any(b.startswith("G1-1") for b in bad),
            "G1_2_prefix_bitwise": not any("L6r-b" in b for b in bad),
            "G1_3_post_fire_divergence": not any("L6r-c" in b for b in bad),
            "G1_4_action_took_effect": not any(b.startswith("G1-4") for b in bad)
                                        and not any("nothing_to_clear" in b for b in bad),
            "G1_5_default_branch_bitwise": not any("L6d" in b for b in bad),
            "G1_6_fires_from_own_evidence": not any("window_below_K" in b for b in bad),
            "L6r_a_digest100_nonfired": not any("L6r-a" in b for b in bad),
        },
        "bad": bad,
    }
    out["pass"] = not bad and all(out["checks"].values())
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("smoke checks:", json.dumps(out["checks"]))
    print("fires_total:", out["fires_total"], "fired_lives:", out["fired_lives"],
          "early_fires<=100:", early_fires, "| l6a pairs:", l6a_pairs,
          "| l6d pairs:", flag_pairs, "+", xdev_pairs)
    print("bad:", bad[:10], "total", len(bad))
    print("G1/P0.12 smoke:", "PASS" if out["pass"] else "FAIL")
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
