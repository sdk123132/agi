"""docs/1039 P0.12 / G1 smoke: device-level contract for the DUAL-signal
trigger arm, run BEFORE G2 and Stage B (docs/1039 s11 step 2).

Checks (all preregistered in docs/1039 s5/s6):
  1. G1-1 trigger exists: at least one life fires at least once (trigger-arm
     lives, s in [0,20) x 2 families);
  2. G1-2 / L6r-b pre-fire bitwise identity: every fired life's action digest
     prefix [0, first fire] equals the same-seed carry life's; non-fired
     lives must be digest100-identical to carry unless they fired at
     step <= 100 (early fires listed and exempted from digest100);
  3. G1-3 / L6r-c post-fire divergence: fired lives' post-fire digest_all is
     NOT bit-identical to carry's, POPULATION-level per family with
     terminal-rest exceptions (docs/1036 s5.2 checker semantics);
  4. G1-4 action really took effect: every fire ledger row has
     discovered_before > 0; the fired-lives set re-discovers at least one
     entity after its fire (collective reading, docs/1035 s6.4);
  5. G1-5 / L6d default-branch contract (TRIPLE this round):
       (a) TriggerAgent(memory_reset_trigger="none") behaves bitwise like the
           parent CuriosityAgent on the same worlds (in-process, 10 seeds/family);
       (b) this device's v015_S cell equals the docs/1035 device's v015_S cell
           bit-for-bit on the 1033 registered band 2170000 (rerun of consumed
           worlds, zero new consumption; sample s in [0,10) x 2 families);
       (c) same vs the docs/1033 device's v015_S cell (origin of the lineage;
           strips digest_all keys this device adds, docs/1035 s13 reading);
  6. G1-6 fires only from own evidence: every fire ledger row satisfies
     a_satisfied OR b_satisfied (window counts >= TRIG_K on one channel);
  7. G1-7 A-channel exit proof: at least one fire with a_satisfied == True;
  8. G1-8 B-channel exit proof: at least one fire with b_satisfied == True
     (the new channel must reach the firing path on its own evidence);
  9. L3 obs fields pinned.

Smoke seeds: s in [0,20) per family, cells {v015_S, v015t_S} - a subset of the
Stage B worlds, re-run by Stage B, zero extra band consumption (docs/1039 s9).

output: results/multitrig1039_smoke.json  (refuses to overwrite)
run: .venv/Scripts/python.exe scripts/multitrig1039_smoke.py
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import multitrig1039_device as D  # noqa: E402

OUT = os.path.join(ROOT, "results", "multitrig1039_smoke.json")
SEEDS = 20                 # s in [0,20) per family (Stage B subset)
L6D_SEEDS = 10             # default-branch contract sample on the 1033 band
L6D_BAND = 2_170_000       # docs/1033 registered band (consumed; rerun only)
L6D_STRIDE = 1600          # docs/1033 phase stride


def sha256_file(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    t0 = time.time()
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
    # later fires sit on an already-diverged trajectory.  L6r-c reading:
    # population-level divergence with terminal-rest exceptions
    # (docs/1036 s5.2).  Ledger integrity for every fire.
    all_fires = []
    rediscovered_after_fire = 0
    for (fam, s, _), r in rows.items():
        if _ != "v015t_S":
            continue
        carry = rows[(fam, s, "v015_S")]
        for i, m in enumerate(r["triggers"]):
            all_fires.append(m)
            if not (m["a_satisfied"] or m["b_satisfied"]):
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
                if all(x[0] == "REST" for x in post[:n]) and \
                        all(x[0] == "REST" for x in cpost[:n]) and \
                        len(post) == len(cpost):
                    pass  # terminal-rest exception (listed below)
                else:
                    bad.append(f"{fam}/{s}/L6r-c_no_divergence@fire{f0}")
            if r["discovered"] > 0:
                rediscovered_after_fire += 1
    terminal_rest = [
        {"family": fam, "seed": s, "fire_step": r["first_fire_step"]}
        for (fam, s, cell), r in rows.items()
        if cell == "v015t_S" and r["trig_fired_total"] > 0
        and r["digest_all"][r["first_fire_step"] + 1:] ==
        rows[(fam, s, "v015_S")]["digest_all"][r["first_fire_step"] + 1:]
        and len(r["digest_all"]) == len(rows[(fam, s, "v015_S")]["digest_all"])]
    if fired_lives and rediscovered_after_fire < 1:
        bad.append("G1-4_no_rediscovery_after_fire")

    # channel attribution (G1-7 / G1-8)
    a_fires = sum(1 for m in all_fires if m["a_satisfied"])
    b_fires = sum(1 for m in all_fires if m["b_satisfied"])
    if fired_lives and a_fires < 1:
        bad.append("G1-7_no_A_channel_fire")
    if fired_lives and b_fires < 1:
        bad.append("G1-8_no_B_channel_fire")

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

    # ---- 5b/5c. this device's v015_S == memtrig1035 device's == s2hp1033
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

    out = {
        "registry": "docs/1039 P0.12 / G1",
        "prereg": "docs/1039_预注册_双信号触发遗忘_v016候选第二轮_miss3w100_multi2_G1G2预门_StageB三臂.md",
        "device_sha256": sha256_file(os.path.join(ROOT, "scripts", "multitrig1039_device.py")),
        "provenance": {
            "host": platform.node(),
            "git_head": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                       capture_output=True, text=True).stdout.strip(),
            "python": sys.version.split()[0],
        },
        "seeds_per_family": SEEDS,
        "cells": ["v015_S", "v015t_S"],
        "fires_total": int(sum(r["trig_fired_total"] for (fam, s, cell), r
                               in rows.items() if cell == "v015t_S")),
        "fired_lives": len(fired_lives),
        "fires_a_satisfied": a_fires,
        "fires_b_satisfied": b_fires,
        "channel_attribution": {
            "a_only": sum(1 for m in all_fires if m["a_satisfied"] and not m["b_satisfied"]),
            "b_only": sum(1 for m in all_fires if m["b_satisfied"] and not m["a_satisfied"]),
            "both": sum(1 for m in all_fires if m["a_satisfied"] and m["b_satisfied"]),
        },
        "early_fires_le_100": early_fires,
        "early_fire_exempt_list": l6a_exempt,
        "l6a_pairs": l6a_pairs,
        "terminal_rest_exceptions": terminal_rest,
        "rediscovered_after_fire_lives": rediscovered_after_fire,
        "l6d_flagoff_pairs": flag_pairs,
        "l6d_cross_device_pairs": xdev_pairs,
        "trigger_rule": D.TRIGGER_NAME,
        "trig_window": D.TRIG_WINDOW, "trig_k": D.TRIG_K,
        "contra_clip": D.CONTRA_CLIP,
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
            "G1_7_A_channel_exit": not any(b.startswith("G1-7") for b in bad),
            "G1_8_B_channel_exit": not any(b.startswith("G1-8") for b in bad),
            "L6r_a_digest100_nonfired": not any("L6r-a" in b for b in bad),
        },
        "bad": bad,
        "seconds": round(time.time() - t0, 1),
    }
    out["pass"] = not bad and all(out["checks"].values())
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("smoke checks:", json.dumps(out["checks"]))
    print("fires_total:", out["fires_total"], "fired_lives:", out["fired_lives"],
          "| a_satisfied:", a_fires, "b_satisfied:", b_fires,
          "| attribution:", out["channel_attribution"],
          "| early<=100:", early_fires, "| l6a pairs:", l6a_pairs,
          "| l6d pairs:", flag_pairs, "+", xdev_pairs)
    print("bad:", bad[:10], "total", len(bad))
    print("G1/P0.12 smoke:", "PASS" if out["pass"] else "FAIL",
          "| %.1fs" % out["seconds"])
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
