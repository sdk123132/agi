"""Self-loop v1: propose -> select on train -> judge on a fresh band -> adopt or revert.

docs/610.  The structural core decides what is *allowed* (energy ledger, acquisition
direction, trip feasibility); the frozen audit decides whether a difference is
*resolvable* (block-level interval, MDE).  This file owns neither the bands nor the
thresholds: they are constants below, and the loop only reads them.

New in v1
  * two zero-parameter structural arms, `rate` and `rate_rt` (engine docs/610);
  * a shuffle control per family: 8 uniform draws from the frozen grammar, judged by
    the same gate; adoption is withheld when any draw passes;
  * automatic adoption: pass -> write configs/policy_axisA_v11.json with provenance,
    fail -> write nothing (revert = keep v10) and record the reason.

Run: .venv\\Scripts\\python.exe scripts\\self_loop.py --train 1223600 --val 1226000
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import random
import sys
import time
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

BLOCKS, SEEDS = 12, 8
T_CRIT = 2.201
SHUFFLE_DRAWS = 8
SHUFFLE_SEED = 610

# Frozen grammar.  Adding a member is an L2 change; docs/610 (owner-approved) added
# `rate` and `rate_rt`.  The loop may sample this list, never extend it.
ARMS = [("value", "value", 0.0), ("cells", "cells", 0.0),
        ("nearest", "nearest", 0.10), ("nearest", "nearest", 0.25),
        ("farthest", "farthest", 0.10), ("safe", "safe", 0.0),
        ("rate", "rate", 0.0), ("rate_rt", "rate_rt", 0.0)]
CONTROL_POOL = ["cells", "nearest:0.1", "nearest:0.25", "farthest:0.1",
                "safe", "rate", "rate_rt"]
FAMILIES = ["sparse_short6", "sparse_mid6", "sparse_8", "sparse_short",
            "sparse_mid", "sense_long"]
ADOPTED = FAMILIES[:5]
TABLE = {"sparse_short6": "cells", "sparse_mid6": "cells", "sparse_8": "cells",
         "sparse_short": "cells", "sparse_mid": "nearest:0.1"}


def label(pick, margin):
    return pick if pick in ("value", "cells", "safe", "rate", "rate_rt") \
        else "%s:%.2g" % (pick, margin)


def run(family, seed, pick, margin):
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    if pick != "value":
        kw.update(frontier_pick=pick, pick_margin=margin)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = move_steps = rest_steps = 0
    meals = 0
    ingested = 0.0
    dig = hashlib.sha256()
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if a.kind.value == "move":
            move_steps += 1
        elif a.kind.value == "rest":
            rest_steps += 1
        gained = float(r.info.get("energy_gained", 0.0) or 0.0)
        if gained > 0:
            meals += 1
            ingested += gained
        dig.update(repr((a.kind.value, round(a.dx, 6), round(a.dy, 6))).encode())
    # Energy ledger (docs/610 C1).  residual < 0 is the tank clamping at max_energy;
    # it may never be positive (that would be invented energy).
    residual = ((obs.energy - cfg.initial_energy)
                - (ingested - cfg.passive_energy_cost * steps
                   - cfg.move_energy_cost * move_steps
                   + cfg.rest_energy_gain * rest_steps))
    alive_full = bool(obs.alive and steps >= HORIZON)
    # Clamping explains the only legal positive residual: on the death step the tank is
    # floored at 0, so up to one step of cost never leaves the ledger.
    cap = 1e-6 if alive_full else cfg.passive_energy_cost + cfg.move_energy_cost
    return {"alive": int(alive_full), "steps": steps,
            "meals": meals, "ingested": ingested,
            "meal_mean": (ingested / meals) if meals else 0.0,
            "residual": residual, "book_ok": bool(residual <= cap + 1e-9),
            "digest": dig.hexdigest()[:12]}


def cell(args):
    family, band, block, seed, pick, margin = args
    out = run(family, band + 100 * block + seed, pick, margin)
    out.update({"family": family, "band": band, "block": block, "seed": seed,
                "arm": label(pick, margin)})
    return out


def stats(d):
    n = len(d)
    mean = float(sum(d) / n)
    sd = float((sum((x - mean) ** 2 for x in d) / (n - 1)) ** 0.5)
    se = sd / (n ** 0.5)
    return {"n": n, "mean": round(mean, 4), "sd": round(sd, 4),
            "ci95": [round(mean - T_CRIT * se, 4), round(mean + T_CRIT * se, 4)],
            "mde": round(T_CRIT * se, 4),
            "positive": int(sum(x > 0 for x in d))}


def gate(d):
    st = stats(d)
    st["pass"] = bool(st["ci95"][0] > 0 and st["mean"] >= st["mde"])
    return st


def block_metric(rows, arm, key):
    per = {}
    for r in rows:
        if r["arm"] != arm:
            continue
        per.setdefault(r["block"], []).append(float(r[key]))
    return {b: sum(v) / len(v) for b, v in per.items()}


def evaluate_band(pool, family, band):
    """Every arm on every cell; the value arm is run once and reused."""
    tasks = [(family, band, b, s, "value", 0.0) for b in range(BLOCKS) for s in range(SEEDS)]
    rows = pool.map(cell, tasks, chunksize=4)
    for _name, pick, margin in ARMS[1:]:
        tasks = [(family, band, b, s, pick, margin)
                 for b in range(BLOCKS) for s in range(SEEDS)]
        rows.extend(pool.map(cell, tasks, chunksize=4))
    return rows


def band_summary(rows):
    arms = sorted({r["arm"] for r in rows})
    out = {}
    for arm in arms:
        surv = block_metric(rows, arm, "alive")
        out[arm] = {
            "survival": round(sum(surv.values()) / len(surv), 4),
            "meals_per_100": round(sum(block_metric(rows, arm, "meals")[b]
                                        / max(1.0, block_metric(rows, arm, "steps")[b]) * 100
                                        for b in surv) / len(surv), 4),
            "meal_mean": round(sum(block_metric(rows, arm, "meal_mean").values())
                               / len(surv), 4),
            "book_max_residual": round(max(r["residual"] for r in rows if r["arm"] == arm), 9),
            "book_fail": int(sum(1 for r in rows if r["arm"] == arm and not r["book_ok"])),
        }
    return out


def deltas(rows, arm, ref):
    a = block_metric(rows, arm, "alive")
    b = block_metric(rows, ref, "alive")
    return [a[k] - b[k] for k in sorted(a)]


def adopt(out, args, result_path, dry=False):
    """Write configs/policy_axisA_v11.json for every family that cleared every gate.

    Returns (changed_families, written_name).  `dry=True` returns the payload instead
    of writing, so the write path can be shown to work without touching configs/.
    """
    v10_path = os.path.join(ROOT, "configs", "policy_axisA_v10.json")
    v11 = copy.deepcopy(json.load(open(v10_path, encoding="utf-8")))
    changed = []
    for family, entry in out["families"].items():
        if family not in ADOPTED or not entry["adopt"]:
            continue
        pick = entry["winner"].split(":")[0]
        margin = 0.10 if entry["winner"] == "nearest:0.1" else 0.0
        base = {"plan_full_lo": v11["per_family"].get(family, {}).get("plan_full_lo", False),
                "frontier_pick": pick,
                "evidence": ("docs/611: 12 blocks on band %d, %+.4f [%+.4f,%+.4f], %d/%d blocks, "
                             "MDE %.4f; mechanism acquisition %+.3f meals per 100 steps"
                             % (out["val_band"], entry["winner_vs_value"]["mean"],
                                entry["winner_vs_value"]["ci95"][0],
                                entry["winner_vs_value"]["ci95"][1],
                                entry["winner_vs_value"]["positive"], BLOCKS,
                                entry["winner_vs_value"]["mde"],
                                entry.get("C2_acquisition", {}).get("mean_per_step", 0.0))),
                "status": "provisional (12 blocks, docs/611; 24-block confirmation pending)"}
        if margin:
            base["pick_margin"] = margin
        if entry["winner"] in ("rate", "rate_rt"):
            base["score"] = ("new_cells * rho_hat / (steps + 1)"
                             if entry["winner"] == "rate"
                             else "new_cells * rho_hat / (steps + 1), "
                                  "2*steps*step_cost <= energy - 0.5")
            base["free_parameters"] = 0
        v11["per_family"][family] = base
        changed.append(family)
    if not changed:
        return [], None
    v11["policy_id"] = "axisA_v11"
    v11["supersedes"] = "axisA_v10"
    v11["created"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    v11["updated"] = ("docs/611 self-loop v1: %s replaced by the arm that cleared the "
                      "frozen gate, the ledger, the mechanism check and the shuffle control"
                      % ", ".join(changed))
    v11["registry"] = "docs/611"
    v11["provenance"] = {"script": "scripts/self_loop.py",
                         "train_band": out["train_band"], "val_band": out["val_band"],
                         "blocks": BLOCKS, "seeds": SEEDS,
                         "result_json": os.path.basename(result_path),
                         "changed": changed}
    if dry:
        return changed, v11
    v11_path = os.path.join(ROOT, "configs", "policy_axisA_v11.json")
    if os.path.exists(v11_path):
        v11_path = v11_path.replace(".json", "_b.json")
    json.dump(v11, open(v11_path, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1, default=float)
    return changed, os.path.basename(v11_path)


FREE_PARAMS = {"value": 0, "cells": 0, "safe": 0, "rate": 0, "rate_rt": 0,
               "nearest:0.1": 1, "nearest:0.25": 1, "farthest:0.1": 1}
ORDER = [label(p, m) for _n, p, m in ARMS]


def pick_winner(summary, mode):
    """docs/612: the loop's brain.  `survival` reads the outcome; `acquisition`
    reads a conserved count (meals per 100 steps) and never looks at survival.
    Ties break towards fewer fitted parameters, then grammar order."""
    key = "survival" if mode == "survival" else "meals_per_100"
    return sorted(summary,
                  key=lambda k: (-summary[k][key], FREE_PARAMS.get(k, 1), ORDER.index(k)))[0]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", type=int, required=True)
    ap.add_argument("--val", type=int, required=True)
    ap.add_argument("--families", default=",".join(FAMILIES))
    ap.add_argument("--select", choices=("survival", "acquisition"), default="survival")
    ap.add_argument("--blocks", type=int, default=12)
    args = ap.parse_args()
    global BLOCKS
    BLOCKS = int(args.blocks)
    families = [f for f in args.families.split(",") if f]
    t0 = time.time()
    stamp = time.strftime("%Y%m%d_%H%M%S")
    out = {"policy": "selfloop_v1", "registry": "docs/610",
           "train_band": args.train, "val_band": args.val,
           "blocks": BLOCKS, "seeds": SEEDS, "t_crit": T_CRIT,
           "grammar": [label(p, m) for _n, p, m in ARMS],
           "select": args.select,
           "families": {}, "revert": [], "written": None}
    path = os.path.join(ROOT, "results", "selfloop_v1_%s.json" % stamp)

    def save():
        json.dump(out, open(path, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, default=float)

    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        for family in families:
            tr = evaluate_band(pool, family, args.train)
            va = evaluate_band(pool, family, args.val)
            sum_tr, sum_va = band_summary(tr), band_summary(va)
            winner = pick_winner(sum_tr, args.select)
            win_struct = pick_winner(sum_tr, "acquisition")
            win_outcome = pick_winner(sum_tr, "survival")
            best_val = pick_winner(sum_va, "survival")
            g1 = gate(deltas(va, winner, "value"))
            table = TABLE.get(family)
            entry = {"winner": winner, "train": sum_tr, "val": sum_va,
                     "winner_vs_value": g1,
                     "selection": {"structural": win_struct, "outcome": win_outcome,
                                   "val_best": best_val,
                                   "same_arm": bool(win_struct == win_outcome)},
                     "struct_vs_val_best": stats(deltas(va, win_struct, best_val)),
                     "struct_vs_outcome": stats(deltas(va, win_struct, win_outcome)),
                     "discriminating": bool(win_struct != win_outcome),
                     "struct_vs_value": stats(deltas(va, win_struct, "value")),
                     "outcome_vs_value": stats(deltas(va, win_outcome, "value"))}
            entry["P1_pass"] = bool(
                entry["struct_vs_val_best"]["ci95"][0]
                >= -max(entry["struct_vs_val_best"]["mde"], 1e-9))
            sv = entry["struct_vs_value"]
            entry["P2_pass"] = bool(sv["ci95"][0] > 0 and sv["mean"] >= sv["mde"])
            if table:
                entry["struct_vs_table"] = stats(deltas(va, win_struct, table))
            if table:
                entry["table_arm"] = table
                entry["winner_vs_table"] = stats(deltas(va, winner, table))
                entry["table_vs_value"] = stats(deltas(va, table, "value"))
            # The pre-registered primary comparison is rate against the family table,
            # whichever arm the train band happened to pick (docs/610 section 7 A2).
            entry["rate_vs_value"] = stats(deltas(va, "rate", "value"))
            entry["rate_rt_vs_value"] = stats(deltas(va, "rate_rt", "value"))
            entry["rate_vs_rt"] = stats(deltas(va, "rate_rt", "rate"))
            if table:
                entry["rate_vs_table"] = stats(deltas(va, "rate", table))
                entry["rate_rt_vs_table"] = stats(deltas(va, "rate_rt", table))
                entry["rate_vs_table_blocks"] = [round(x, 4) for x in deltas(va, "rate", table)]
                entry["A2_non_inferior_rate"] = bool(
                    entry["rate_vs_table"]["ci95"][0]
                    >= -max(entry["rate_vs_table"]["mde"], 1e-9))
            # structural criteria for `rate`: acquisition up, per-meal size not up
            dm = [block_metric(va, "rate", "meals")[b] / max(1.0, block_metric(va, "rate", "steps")[b])
                  - block_metric(va, "value", "meals")[b] / max(1.0, block_metric(va, "value", "steps")[b])
                  for b in range(BLOCKS)]
            de = [block_metric(va, "rate", "meal_mean")[b]
                  - block_metric(va, "value", "meal_mean")[b] for b in range(BLOCKS)]
            entry["C2_acquisition"] = {"mean_per_step": round(100 * sum(dm) / len(dm), 4),
                                       "blocks_positive": int(sum(x > 0 for x in dm))}
            entry["C2_meal_size"] = {"mean": round(sum(de) / len(de), 4),
                                     "blocks_positive": int(sum(x > 0 for x in de))}
            entry["C2_pass"] = bool(entry["C2_acquisition"]["mean_per_step"] > 0
                                     and entry["C2_acquisition"]["blocks_positive"] >= 9
                                     and entry["C2_meal_size"]["mean"] <= 0)
            # shuffle control: 8 uniform draws from the frozen grammar, same gate
            rng = random.Random(SHUFFLE_SEED)
            draws = [rng.choice(CONTROL_POOL) for _ in range(SHUFFLE_DRAWS)]
            sh = []
            for arm in draws:
                g = gate(deltas(va, arm, "value"))
                sh.append({"arm": arm, "pass": g["pass"], "mean": g["mean"],
                           "ci95": g["ci95"]})
            entry["shuffle"] = {"draws": draws,
                                "pass_count": int(sum(1 for s in sh if s["pass"])),
                                "rows": sh}
            # bookkeeping: every life's energy ledger closes within its clamp allowance
            entry["C1_max_residual"] = max(sum_va[a]["book_max_residual"] for a in sum_va)
            entry["C1_fail_lives"] = int(sum(sum_va[a]["book_fail"] for a in sum_va))
            entry["C1_pass"] = bool(entry["C1_fail_lives"] == 0)
            ranked = sorted(sum_va, key=lambda k: -sum_va[k]["survival"])
            entry["winner_val_rank"] = ranked.index(winner) + 1
            adopt_ok = bool(g1["pass"] and entry["C1_pass"] and entry["shuffle"]["pass_count"] == 0)
            reason = []
            if not g1["pass"]:
                reason.append("winner vs value did not clear the frozen gate")
            if not entry["C1_pass"]:
                reason.append("energy ledger residual positive")
            if entry["shuffle"]["pass_count"] > 0:
                reason.append("shuffle control passed %d/%d draws: gate not discriminating"
                              % (entry["shuffle"]["pass_count"], SHUFFLE_DRAWS))
            if winner.startswith("rate"):
                if not entry["C2_pass"]:
                    reason.append("mechanism direction failed (acquisition up / meal size not up)")
                    adopt_ok = False
                wt = entry.get("winner_vs_table")
                if wt is not None:
                    non_inf = wt["ci95"][0] >= -max(wt["mde"], 1e-9)
                    entry["A2_non_inferior"] = bool(non_inf)
                    if not non_inf:
                        reason.append("structural arm worse than the table beyond MDE")
                        adopt_ok = False
            entry["adopt"] = adopt_ok
            entry["reason"] = reason or ["cleared frozen gate, ledger, mechanism and shuffle"]
            if not adopt_ok and family in ADOPTED:
                out["revert"].append({"family": family, "kept": TABLE[family],
                                      "why": entry["reason"]})
            out["families"][family] = entry
            save()                                   # partial result on disk per family
            print("[%5.1fs] %-13s winner=%-11s d=%+.4f ci=[%+.4f,%+.4f] mde=%.4f pos=%d/%d adopt=%s"
                  % (time.time() - t0, family, winner, g1["mean"], g1["ci95"][0],
                     g1["ci95"][1], g1["mde"], g1["positive"], BLOCKS, adopt_ok))
            if winner.startswith("rate") and "winner_vs_table" in entry:
                wt = entry["winner_vs_table"]
                print("        rate vs table %-10s d=%+.4f ci=[%+.4f,%+.4f] mde=%.4f pos=%d/%d noninf=%s"
                      % (table, wt["mean"], wt["ci95"][0], wt["ci95"][1], wt["mde"],
                         wt["positive"], BLOCKS, entry.get("A2_non_inferior")))
            print("        shuffle pass %d/%d  C1 residual %.3g  C2 %s"
                  % (entry["shuffle"]["pass_count"], SHUFFLE_DRAWS,
                     entry["C1_max_residual"], entry.get("C2_pass", "n/a")))

    # ---- adoption: write v11 only for families that cleared every gate -----------
    out["changed"], out["written"] = adopt(out, args, path)
    out["seconds"] = round(time.time() - t0, 1)
    save()
    print("adopted families:", out["changed"] or "none (all reverted to v10)")
    print("written:", path, "| config:", out["written"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
