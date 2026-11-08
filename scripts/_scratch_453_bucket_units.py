"""docs/453: rebuild 450's bucket table from data (not from an ad-hoc run) and
give 451's blacklist a unit that cannot be misread.

AL147/F233: docs/450's table mixed two sources - the numbers 0.437/0.184 came from
an unsaved ad-hoc computation, while the committed JSON folds no_food into
no_capacity (0.621). The table also dropped affordable_full, summing to 0.980.

AL147/F234: 31,073 in docs/451 is charge x entity-steps, not charge. A single
blacklisted resource is counted on every step it is observed, so the figure
overstates the loss by one to two orders of magnitude.

This script writes both corrected artefacts:
  results/bucket_table_20261112.json   five buckets, must sum to 1.000
  results/blacklist_units_20261112.json  distinct entities, median charge

outputs refuse to overwrite.
"""
from __future__ import annotations

import dataclasses
import json
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILY = "sparse_short6"
BLOCKS = {"N1": 949_220, "N2": 949_300, "N3": 949_400}
N, SCALES = 32, [0.6, 0.8, 1.0, 1.2]


def buckets_from_448():
    rows = json.loads((ROOT / "results" / "breakpoint_probe_20261112.json")
                      .read_text(encoding="utf-8"))["rows"]
    from collections import Counter

    def tally(g):
        c = Counter()
        for r in g:
            b = r["break"]
            if b is None:
                c["no_break"] += 1
            elif b["bucket"] == "no_food":
                c["no_food"] += 1
            elif (b["gain"] or 0) <= 0:
                c["no_capacity"] += 1
            elif b["bucket"] == "unreachable":
                c["too_far"] += 1
            else:
                c["affordable_full"] += 1
        n = len(g)
        return n, dict(c), {k: v / n for k, v in c.items()}

    dead = [r for r in rows if not r["alive"]]
    alive = [r for r in rows if r["alive"]]
    out = {}
    for name, g in (("deaths", dead), ("survivors", alive)):
        n, counts, shares = tally(g)
        out[name] = {"n": n, "counts": counts, "shares": shares,
                     "sum_shares": round(sum(shares.values()), 6)}
    return out


def blacklist_units(args):
    tag, seed, scale = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    seen = {}
    for _ in range(HORIZON):
        if not obs.alive:
            break
        for eid in list(agent.depleted):
            if eid in seen:
                continue
            try:
                true_rem = env.resource_remaining(eid)
            except Exception:
                continue
            if true_rem > 0:
                seen[eid] = round(true_rem, 1)
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
    return {"block": tag, "seed": seed, "scale": scale,
            "blacklisted_with_charge": seen, "n_entities": len(seen)}


def main() -> int:
    b_path = ROOT / "results" / "bucket_table_20261112.json"
    u_path = ROOT / "results" / "blacklist_units_20261112.json"
    for p in (b_path, u_path):
        if p.exists():
            print("REFUSING to overwrite", p)
            return 2

    table = buckets_from_448()
    b_path.write_text(json.dumps({"registry": "docs/453", "table": table}, ensure_ascii=False,
                                 indent=1), encoding="utf-8")

    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(blacklist_units, tasks, chunksize=8)
    charges = sorted(v for r in rows for v in r["blacklisted_with_charge"].values())
    n_ent = sum(r["n_entities"] for r in rows)
    lives_any = sum(1 for r in rows if r["n_entities"] > 0)
    units = {"registry": "docs/453", "lives": len(rows),
             "seconds": round(time.time() - t0, 1),
             "distinct_blacklisted_entities": n_ent,
             "lives_with_any": lives_any,
             "median_charge": charges[len(charges) // 2] if charges else None,
             "max_charge": charges[-1] if charges else None,
             "charges": charges,
             "note": "distinct (life, entity) pairs whose first observation inside "
                     "depleted still had true charge > 0"}
    u_path.write_text(json.dumps(units, ensure_ascii=False, indent=1), encoding="utf-8")

    for name, v in table.items():
        print("%-9s n=%d sum=%.3f %s" % (name, v["n"], v["sum_shares"],
                                         " ".join("%s=%.3f" % (k, s) for k, s in sorted(v["shares"].items()))))
    print("blacklisted entities %d in %d/%d lives | median charge %s | max %s"
          % (n_ent, lives_any, len(rows), units["median_charge"], units["max_charge"]))
    print("seconds", units["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
