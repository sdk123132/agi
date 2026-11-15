"""docs/1051 why is signal B absent?  Direct observation-level probe.

THE PUZZLE
  results/cap1051_g2instrument.json: in the 58 never-fired (G2) lives,
  max_win_b post-switch is 0 for 42 lives, 1 for 7, 2 for 9.  Yet those same
  lives average 18.78 successful forages AFTER the switch, so they DO see
  resources.  Signal B fires when a KNOWN entity_id is re-observed with
  residual > CONTRA_CLIP=2.0 (multitrig1039_device.py:299-303).

  transfer_world preserves r.entity_id and sparse_8 takes resources[::3], so
  two worlds of the same family carry the SAME 8 ids at DIFFERENT positions.
  B should therefore be available.  There is no ents pruning/retirement in the
  engine (grep found none).  So the absence needs a measured explanation, not
  a guessed one.

WHAT IS RECORDED (pure observation, behaviour is super()'s)
  per step: visible resource ids, which were already in self.ents BEFORE the
  engine update, the pre-update residual for each known id, whether the
  trigger's B counter grew, len(ents), discovered.

WHY THIS MATTERS
  B is drift-specific BY CONSTRUCTION: in a quiet world resources do not move,
  so a known id cannot show residual > 2.0.  The T null confirms 0 fires in 352
  quiet lives.  If B's absence in G2 is a THRESHOLD problem (K=3 too high for
  the number of distinct ids re-encountered) rather than an INFORMATION problem,
  then lowering B's K is a quiet-safe lever - unlike every rate detector, which
  the tradeoff curve in results/cap1051_detector_proto.json showed to be
  non-discriminative (ROC on the diagonal).

Seeds already registered (arb1045 band3).  Reproduction, not a new band.
Every life must reproduce its archived row bit-exactly or the round aborts.
"""
from __future__ import annotations

import json
import math
import os
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import arb1045_run as R          # noqa: E402
import multitrig1039_device as D  # noqa: E402

MAIN = os.path.join(ROOT, "results", "arb1045_main.json")
OUT = os.path.join(ROOT, "results", "cap1051_bprobe.json")
SPP = D.STEPS_PER_PHASE
CLIP = D.CONTRA_CLIP
VERIFY = ("alive", "steps", "meals_per_phase", "trig_fired_total",
          "first_fire_step", "energy_end")


class BProbe(D.TriggerAgent):
    """Records the observation-level facts, then delegates.  Pure observer."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._bprobe = []

    def _perceive(self, obs):
        if self.memory_reset_trigger == "none":
            super()._perceive(obs)
            return
        rows = []
        for e in obs.visible_resources:
            m = self.ents.get(e.entity_id)
            rows.append({
                "id": e.entity_id,
                "known": m is not None,
                "residual": (round(math.hypot(e.x - m["x"], e.y - m["y"]), 4)
                             if m is not None else None),
                "n": (m["n"] if m is not None else 0),
            })
        b_before = len(self._trig_contra)
        super()._perceive(obs)
        self._bprobe.append({
            "t": obs.step, "pos": [round(obs.position[0], 3),
                                   round(obs.position[1], 3)],
            "vis": rows, "n_vis": len(rows),
            "n_known": sum(1 for r in rows if r["known"]),
            "n_contra": sum(1 for r in rows
                            if r["known"] and r["residual"] > CLIP),
            "b_grew": len(self._trig_contra) > b_before,
            "win_b": len(self._trig_contra), "win_a": len(self._trig_events),
            "n_ents": len(self.ents), "discovered": self.discovered,
        })


def run():
    j = json.load(open(MAIN, encoding="utf-8"))
    arch = {(r["cell"], r.get("global_s", r["seed"])): r
            for r in j["seed_rows"] if r["family"] == "sparse_8"}
    trig = {s: r for (c, s), r in arch.items() if c == "v015t_S"}
    g2, g1 = [], []
    for s, t in trig.items():
        if t["steps"] < SPP + 1:
            continue
        (g2 if t["trig_fired_total"] == 0 else g1).append(s)
    g2.sort()
    g1.sort()
    # quiet control: same seeds, T protocol, trigger armed
    quiet = sorted({s for (c, s) in arch if c == "v015t_T"})
    print(f"G2 {len(g2)} | G1 {len(g1)} | quiet_T {len(quiet)}")

    holder = {}
    orig_init = BProbe.__init__

    def init(self, *a, **kw):
        orig_init(self, *a, **kw)
        holder["agent"] = self

    BProbe.__init__ = init
    D.TriggerAgent = BProbe

    bad, recs = [], []
    tasks = ([("v015t_S", s, "G2") for s in g2]
             + [("v015t_S", s, "G1") for s in g1]
             + [("v015t_T", s, "quiet") for s in quiet])
    for cell, gs, group in tasks:
        seg, local_s = R.layout_of(gs)
        holder.clear()
        row = D.run_life("sparse_8", local_s, cell, band=seg["band"],
                         stride=seg["stride"])
        ag = holder.get("agent")
        tr = ag._bprobe if ag else []
        a = arch[(cell, gs)]
        mism = {k: (row.get(k), a.get(k)) for k in VERIFY
                if row.get(k) != a.get(k)}
        if mism:
            bad.append({"cell": cell, "global_s": gs, "mismatch": mism})

        # post-switch window (for quiet lives: the same step range, no switch)
        post = [x for x in tr if x["t"] >= SPP]
        ids_post = [r["id"] for x in post for r in x["vis"]]
        known_post = [r for x in post for r in x["vis"] if r["known"]]
        contra_post = [r for r in known_post if r["residual"] > CLIP]
        recs.append({
            "cell": cell, "global_s": gs, "group": group,
            "reproduced": not mism, "steps": a["steps"],
            "n_post_obs_steps": len(post),
            "n_post_steps_with_vis": sum(1 for x in post if x["n_vis"] > 0),
            "n_post_vis_events": len(ids_post),
            "n_post_distinct_ids": len(set(ids_post)),
            "n_post_known_events": len(known_post),
            "n_post_distinct_known_ids": len({r["id"] for r in known_post}),
            "n_post_contra_events": len(contra_post),
            "n_post_distinct_contra_ids": len({r["id"] for r in contra_post}),
            "max_win_b_post": max([x["win_b"] for x in post], default=0),
            "n_post_b_grew": sum(1 for x in post if x["b_grew"]),
            "max_residual_post": max([r["residual"] for r in known_post],
                                     default=None),
            "n_ents_at_switch": next((x["n_ents"] for x in tr
                                      if x["t"] == SPP - 1), None),
            "discovered_at_switch": next((x["discovered"] for x in tr
                                          if x["t"] == SPP - 1), None),
            "sample_ids": sorted(set(ids_post))[:10],
            "trig_fired_total": row.get("trig_fired_total"),
        })

    def agg(group):
        rs = [r for r in recs if r["group"] == group]
        n = len(rs)
        if not n:
            return {}

        def m(k):
            vals = [r[k] for r in rs if r[k] is not None]
            return round(sum(vals) / len(vals), 4) if vals else None

        def hist(k):
            return dict(sorted(Counter(r[k] for r in rs).items()))
        return {
            "n": n,
            "mean_post_obs_steps": m("n_post_obs_steps"),
            "mean_post_steps_with_vis": m("n_post_steps_with_vis"),
            "mean_post_vis_events": m("n_post_vis_events"),
            "mean_post_distinct_ids": m("n_post_distinct_ids"),
            "mean_post_known_events": m("n_post_known_events"),
            "mean_post_distinct_known_ids": m("n_post_distinct_known_ids"),
            "mean_post_contra_events": m("n_post_contra_events"),
            "mean_post_distinct_contra_ids": m("n_post_distinct_contra_ids"),
            "mean_n_ents_at_switch": m("n_ents_at_switch"),
            "hist_max_win_b_post": hist("max_win_b_post"),
            "hist_post_distinct_contra_ids": hist("n_post_distinct_contra_ids"),
            "n_zero_contra": sum(1 for r in rs
                                 if r["n_post_contra_events"] == 0),
            "n_zero_known": sum(1 for r in rs
                                if r["n_post_known_events"] == 0),
            "n_zero_vis": sum(1 for r in rs if r["n_post_vis_events"] == 0),
            "n_contra_ge_1": sum(1 for r in rs
                                 if r["n_post_contra_events"] >= 1),
            "n_contra_ge_2": sum(1 for r in rs
                                 if r["n_post_contra_events"] >= 2),
            "n_contra_ge_3": sum(1 for r in rs
                                 if r["n_post_contra_events"] >= 3),
            "n_distinct_contra_ge_1": sum(
                1 for r in rs if r["n_post_distinct_contra_ids"] >= 1),
            "n_distinct_contra_ge_2": sum(
                1 for r in rs if r["n_post_distinct_contra_ids"] >= 2),
            "n_distinct_contra_ge_3": sum(
                1 for r in rs if r["n_post_distinct_contra_ids"] >= 3),
        }

    res = {
        "doc": "docs/1051 signal-B observation probe (reproduction, no new seed)",
        "band": "arb1045 band3 layout, sparse_8",
        "new_worlds": 0, "device_modified": False,
        "contra_clip": CLIP, "trig_k": D.TRIG_K,
        "n_reproduced": sum(1 for r in recs if r["reproduced"]),
        "n_total": len(recs), "n_mismatch": len(bad), "mismatches": bad[:20],
        "reproduction_bit_exact": not bad,
        "G2": agg("G2"), "G1": agg("G1"), "quiet": agg("quiet"),
        "per_life": recs,
    }
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False,
              indent=1)
    print(f"reproduced {res['n_reproduced']}/{res['n_total']} bit-exact | "
          f"mismatches {len(bad)}")
    for g in ("G2", "G1", "quiet"):
        a = res[g]
        if not a:
            continue
        print(f"\n=== {g} n={a['n']} ===")
        for k in ("mean_post_obs_steps", "mean_post_steps_with_vis",
                  "mean_post_vis_events", "mean_post_distinct_ids",
                  "mean_post_known_events", "mean_post_distinct_known_ids",
                  "mean_post_contra_events", "mean_post_distinct_contra_ids",
                  "mean_n_ents_at_switch", "n_zero_vis", "n_zero_known",
                  "n_zero_contra", "n_contra_ge_1", "n_contra_ge_2",
                  "n_contra_ge_3", "n_distinct_contra_ge_1",
                  "n_distinct_contra_ge_2", "n_distinct_contra_ge_3"):
            print(f"  {k:34s} {a[k]}")
        print("  hist max_win_b post:", a["hist_max_win_b_post"])
        print("  hist distinct contra ids:", a["hist_post_distinct_contra_ids"])
    print("\nsample post-switch ids (G2 first life):",
          next((r["sample_ids"] for r in recs if r["group"] == "G2"), None))
    if bad:
        print("\nAPPARATUS DRIFT:", bad[:3])
    print("\nwrote", os.path.relpath(OUT, ROOT))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(run())