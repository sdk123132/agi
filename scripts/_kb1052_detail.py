"""docs/1052 s5.4 secondary readings (descriptive, NO gate).

Three things the main ledger cannot answer:
  (a) distinct contra IDs vs contra event counts (docs/1051 s5.2 showed the current
      K=3 is partly the SAME id re-counted during EWMA convergence);
  (b) energy at the moment of firing (the ledger has no energy field);
  (c) the hard-floor recheck on the NEW band: how many G2 lives see nothing at all
      after the switch, and how many have every residual inside the quiet noise band.

Pure observer subclass: records, then delegates.  Bit-exactness against the main
artifact is PROVEN here, not assumed (the _cap1051_bprobe pattern, 579/579 precedent).
Also computes, offline from the main artifact, the G2 / non-G2 split of the net gain.
"""
from __future__ import annotations

import io
import json
import math
import os
import sys
import time
from collections import Counter
from multiprocessing import Pool

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import kb1052_device as K  # noqa: E402

MAIN = os.path.join(ROOT, "results", "kb1052_main.json")
OUT = os.path.join(ROOT, "results", "kb1052_detail.json")
N_PROBE = 300
QUIET_NOISE_MAX = 1.0283      # docs/1051 s5: max quiet residual, read from that doc
CLIP = K.CONTRA_CLIP


class Detail(K.KBTriggerAgent):
    """Records only; every behavioural call is super()'s."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._kb1052_vis = []
        self._kb1052_fire_energy = []
        self._kb1052_pending_energy = None

    def _perceive(self, obs):
        if self.memory_reset_trigger == "none":
            super()._perceive(obs)
            return
        rows = []
        for e in obs.visible_resources:
            m = self.ents.get(e.entity_id)
            rows.append({"id": e.entity_id, "known": m is not None,
                         "residual": (math.hypot(e.x - m["x"], e.y - m["y"])
                                      if m is not None else None)})
        super()._perceive(obs)
        self._kb1052_vis.append({"step": obs.step, "rows": rows})

    def learn_step(self, action, info, obs):
        self._kb1052_pending_energy = obs.energy
        super().learn_step(action, info, obs)

    def _trig_fire(self):
        self._kb1052_fire_energy.append({"step": self.t,
                                         "energy": self._kb1052_pending_energy})
        super()._trig_fire()


def worker(task):
    fam, s, cell = task
    kb = K.K_B_OF[cell.rsplit("_", 1)[0]]
    box = []

    def factory(cfg):
        a = Detail(cfg, memory_reset_trigger=K.TRIGGER_NAME, k_b=kb, **K.V015)
        box.append(a)
        return a

    row = K.run_life(fam, s, cell, band=K.BAND, stride=K.STRIDE,
                     agent_override=factory)
    a = box[0]
    post = [v for v in a._kb1052_vis if v["step"] >= 100]
    contra_ids, residuals, n_vis_steps = set(), [], 0
    for v in post:
        if v["rows"]:
            n_vis_steps += 1
        for r in v["rows"]:
            if r["known"] and r["residual"] is not None:
                residuals.append(r["residual"])
                if r["residual"] > CLIP:
                    contra_ids.add(r["id"])
    row["global_s"] = s
    row["segment"] = "single"
    row["band_used"] = K.BAND
    row["stride_used"] = K.STRIDE
    return {"row": row,
            "detail": {"family": fam, "global_s": s, "cell": cell,
                       "n_post_steps_with_vis": n_vis_steps,
                       "n_post_vis_records": sum(len(v["rows"]) for v in post),
                       "distinct_contra_ids": len(contra_ids),
                       "contra_events_post": sum(
                           1 for v in post for r in v["rows"]
                           if r["known"] and r["residual"] is not None
                           and r["residual"] > CLIP),
                       "max_residual_post": (round(max(residuals), 4)
                                             if residuals else None),
                       "n_residuals_post": len(residuals),
                       "fire_energy": a._kb1052_fire_energy}}


def med(xs):
    xs = sorted(xs)
    return None if not xs else round(xs[len(xs) // 2], 4)


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    m = json.load(open(MAIN, encoding="utf-8"))
    by = {(r["cell"], r["family"], r["global_s"]): r for r in m["seed_rows"]}
    t0 = time.time()
    tasks = [(fam, s, cell) for cell in ("kb1_S", "kb3_S")
             for fam in K.FAMILIES for s in range(N_PROBE)]
    with Pool(6) as pool:
        got = pool.map(worker, tasks, chunksize=8)
    got.sort(key=lambda x: (x["row"]["cell"], x["row"]["family"], x["row"]["global_s"]))

    # ---- bit-exact self-proof against the main artifact ----------------------
    bad = []
    for g in got:
        r = g["row"]
        ref = by[(r["cell"], r["family"], r["global_s"])]
        if json.dumps(r, sort_keys=True, ensure_ascii=False) != json.dumps(
                ref, sort_keys=True, ensure_ascii=False):
            bad.append((r["cell"], r["family"], r["global_s"]))
    print(f"probe bit-exact: {len(got) - len(bad)}/{len(got)}  mismatch {len(bad)}")
    if bad:
        print("ABORT: observer changed behaviour", bad[:5])
        return 1

    det = {(d["detail"]["cell"], d["detail"]["family"], d["detail"]["global_s"]):
           d["detail"] for d in got}

    # ---- (c) hard floor on the NEW band, G2 = exposed & kb3 never fired ------
    floor = {}
    for fam in K.FAMILIES:
        g2 = [s for s in range(N_PROBE)
              if by[("v015_S", fam, s)]["steps"] >= 101
              and by[("kb3_S", fam, s)]["trig_fired_total"] == 0]
        zero_vis = [s for s in g2 if det[("kb3_S", fam, s)]["n_post_vis_records"] == 0]
        subnoise = [s for s in g2
                    if det[("kb3_S", fam, s)]["n_post_vis_records"] > 0
                    and (det[("kb3_S", fam, s)]["max_residual_post"] or 0) <= QUIET_NOISE_MAX]
        reach = [s for s in g2 if s not in zero_vis and s not in subnoise]
        floor[fam] = {"n_G2_in_probe": len(g2), "n_zero_vis": len(zero_vis),
                      "n_subnoise": len(subnoise), "n_reachable": len(reach),
                      "unreachable_frac": (round((len(zero_vis) + len(subnoise)) / len(g2), 4)
                                           if g2 else None),
                      "quiet_noise_max_used": QUIET_NOISE_MAX}

    # ---- (a) distinct vs events, (b) energy at fire --------------------------
    readings = {}
    for fam in K.FAMILIES:
        for cell in ("kb1_S", "kb3_S"):
            ds = [det[(cell, fam, s)] for s in range(N_PROBE)]
            fired = [d for d in ds if d["fire_energy"]]
            fe = [x["energy"] for d in fired for x in d["fire_energy"]]
            post_fe = [x["energy"] for d in fired for x in d["fire_energy"]
                       if x["step"] >= 100]
            readings[f"{cell}|{fam}"] = {
                "n": len(ds),
                "mean_distinct_contra_ids": round(
                    sum(d["distinct_contra_ids"] for d in ds) / len(ds), 4),
                "mean_contra_events_post": round(
                    sum(d["contra_events_post"] for d in ds) / len(ds), 4),
                "n_distinct_ge_1": sum(1 for d in ds if d["distinct_contra_ids"] >= 1),
                "n_distinct_ge_3": sum(1 for d in ds if d["distinct_contra_ids"] >= 3),
                "n_events_ge_3": sum(1 for d in ds if d["contra_events_post"] >= 3),
                "n_lives_fired": len(fired),
                "median_energy_at_fire": med(fe),
                "median_energy_at_post_fire": med(post_fe),
                "n_post_fires_energy_lt_25": sum(1 for e in post_fe if e < 25),
                "n_post_fires": len(post_fe),
            }

    # ---- offline: G2 / non-G2 split of the net paired gain (worlds_run=0) ----
    split = {}
    for fam in K.FAMILIES:
        g2ids, rest = [], []
        for s in range(m["band_segment"]["n"]):
            exposed = by[("v015_S", fam, s)]["steps"] >= 101
            never = by[("kb3_S", fam, s)]["trig_fired_total"] == 0
            (g2ids if (exposed and never) else rest).append(s)
        rec = {}
        for name, ids in (("G2_exposed_never_fired", g2ids), ("non_G2", rest)):
            b = sum(1 for s in ids if by[("kb1_S", fam, s)]["alive"] == 1
                    and by[("kb3_S", fam, s)]["alive"] == 0)
            c = sum(1 for s in ids if by[("kb1_S", fam, s)]["alive"] == 0
                    and by[("kb3_S", fam, s)]["alive"] == 1)
            rec[name] = {"n": len(ids), "b": b, "c": c, "net": b - c,
                         "net_pp_of_total": round((b - c) / m["band_segment"]["n"] * 100, 4)}
        tot = rec["G2_exposed_never_fired"]["net"] + rec["non_G2"]["net"]
        rec["total_net"] = tot
        rec["G2_share_of_net"] = (round(rec["G2_exposed_never_fired"]["net"] / tot, 4)
                                  if tot else None)
        split[fam] = rec

    out = {"doc": "docs/1052 s5.4 secondary readings (descriptive, no gate)",
           "worlds_run": len(got), "n_probe_per_cell_family": N_PROBE,
           "band": K.BAND, "note": "re-runs already-consumed seeds; no new band consumed",
           "observer_bit_exact": {"n": len(got), "mismatch": len(bad), "pass": not bad},
           "hard_floor_new_band": floor, "distinct_and_energy": readings,
           "gain_split_G2_vs_nonG2": split,
           "quiet_noise_max_provenance": "docs/1051 s5 residual bimodality table",
           "seconds": round(time.time() - t0, 2)}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n--- hard floor, NEW band ---")
    for fam, v in floor.items():
        print(f"  {fam:16s} {json.dumps(v)}")
    print("\n--- distinct IDs vs events / energy at fire ---")
    for k, v in readings.items():
        print(f"  {k:22s} {json.dumps(v)}")
    print("\n--- net gain split ---")
    for fam, v in split.items():
        print(f"  {fam:16s} {json.dumps(v)}")
    print("\nwrote", os.path.relpath(OUT, ROOT), f"({out['seconds']}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())