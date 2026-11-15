"""docs/1051 quiet-world (T protocol) null, instrumented bit-exact reproduction.

WHY: the S-protocol probe (results/cap1051_streamprobe.json) shows the G2
never-fired lives lose ~40% of their meal-arrival rate right after the world
switch, while their forage-failure count stays ~0.  Before a rate detector can
be pre-registered, one confound must be killed: does the meal rate ALSO decline
in a single quiet world over 300 steps (resource depletion, map saturation)?
If it does, a falling rate is the null and not the drift, and any threshold must
be calibrated against that trend.

The T protocol runs the phase-0 world for all 300 steps with no switch, so it is
the clean quiet null.  Two cells:
  v015_T   carry, trigger disarmed  -> pure rate trend, no reset contamination
  v015t_T  carry, trigger armed     -> the existing <=5/400 false-fire gate

HOW: same observer trick as _cap1051_g2instrument.py - a subclass whose
learn_step records and then delegates to super().  The frozen device,
curiosity_exploration.py and src/ are NOT modified.  Both agent classes are
patched because run_life builds TriggerAgent for v015t and CuriosityAgent
otherwise, and TriggerAgent's base class is already bound at import time.

SELF-PROOF: every life must reproduce its archived row bit-exactly.  Any
mismatch aborts (apparatus drift, not a finding).

Seeds are ALREADY consumed and registered (arb1045 band3 layout).  This is a
reproduction, not a new band.  worlds_run counts NEW worlds: 0.
"""
from __future__ import annotations

import json
import os
import sys
import time
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import arb1045_run as R          # noqa: E402  reuse layout_of verbatim
import multitrig1039_device as D  # noqa: E402

MAIN = os.path.join(ROOT, "results", "arb1045_main.json")
OUT = os.path.join(ROOT, "results", "cap1051_tnull.json")
FAM = "sparse_8"
CELLS = ("v015_T", "v015t_T")
SPP = D.STEPS_PER_PHASE
BIN = 50
VERIFY_COMMON = ("alive", "steps", "meals_per_phase", "energy_end")
VERIFY_TRIG = ("trig_fired_total", "first_fire_step")


def observer(base):
    """Pure observer subclass: records, then delegates.  No behaviour added."""

    class Obs(base):
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            self._cap1051_trace = []

        def learn_step(self, action, info, obs):
            mb = sum(m["misses"] for m in self.ents.values())
            super().learn_step(action, info, obs)
            ma = sum(m["misses"] for m in self.ents.values())
            self._cap1051_trace.append({
                "t": self.t, "kind": action.kind.value,
                "gained": float(info.get("energy_gained", 0.0) or 0.0),
                "miss_sum_dropped": ma < mb,
                "win_a": len(getattr(self, "_trig_events", [])),
                "win_b": len(getattr(self, "_trig_contra", [])),
                "energy": round(float(obs.energy), 4),
            })

    return Obs


def run():
    j = json.load(open(MAIN, encoding="utf-8"))
    arch = {(r["cell"], r.get("global_s", r["seed"])): r
            for r in j["seed_rows"] if r["family"] == FAM}
    seeds = sorted({s for (c, s) in arch if c == "v015_T"})
    print(f"{FAM} band3 quiet null: {len(seeds)} seeds x {len(CELLS)} cells "
          f"= {len(seeds) * len(CELLS)} lives")

    holder = {}
    patched = {}
    for name in ("TriggerAgent", "CuriosityAgent"):
        base = getattr(D, name)
        cls = observer(base)
        orig_init = cls.__init__

        def init(self, *a, _oi=orig_init, **kw):
            _oi(self, *a, **kw)
            holder["agent"] = self

        cls.__init__ = init
        patched[name] = cls
        setattr(D, name, cls)

    t0 = time.time()
    bad, recs = [], []
    for cell in CELLS:
        vf = VERIFY_COMMON + (VERIFY_TRIG if cell == "v015t_T" else ())
        for gs in seeds:
            seg, local_s = R.layout_of(gs)
            holder.clear()
            row = D.run_life(FAM, local_s, cell, band=seg["band"],
                             stride=seg["stride"])
            ag = holder.get("agent")
            tr = ag._cap1051_trace if ag else []
            a = arch[(cell, gs)]
            mism = {k: (row.get(k), a.get(k)) for k in vf
                    if row.get(k) != a.get(k)}
            if mism:
                bad.append({"cell": cell, "global_s": gs, "mismatch": mism})
            ms = "".join("1" if x["gained"] > 0 else "0" for x in tr)
            ks = "".join({"move": "m", "forage": "f", "rest": "r"}.get(
                x["kind"], "?") for x in tr)
            if len(ms) != a["steps"]:
                bad.append({"cell": cell, "global_s": gs,
                            "mismatch": {"stream_len": (len(ms), a["steps"])}})
            recs.append({
                "cell": cell, "global_s": gs, "reproduced": not mism,
                "alive": a["alive"], "steps": a["steps"],
                "death_step": a["death_step"],
                "trig_fired_total": row.get("trig_fired_total"),
                "first_fire_step": row.get("first_fire_step"),
                "meal_stream": ms, "kind_stream": ks,
                "energy_stream": [x["energy"] for x in tr],
                "miss_dropped_stream": "".join(
                    "1" if x["miss_sum_dropped"] else "0" for x in tr),
            })
    dt = time.time() - t0

    def trend(cell):
        rs = [r for r in recs if r["cell"] == cell]
        n = len(rs)
        # pooled rate per 50-step bin over the steps actually lived
        bins = []
        for b in range(6):
            lo, hi = b * BIN, (b + 1) * BIN
            tot = eaten = 0
            for r in rs:
                if r["steps"] <= lo:
                    continue
                seg = r["meal_stream"][lo:min(hi, r["steps"])]
                tot += len(seg)
                eaten += sum(c == "1" for c in seg)
            bins.append({"bin": f"{lo}-{hi}", "n_lives": sum(
                1 for r in rs if r["steps"] > lo),
                "steps": tot, "meals": eaten,
                "rate": round(eaten / tot, 4) if tot else None})
        # per-life first-half vs second-half of the WHOLE quiet life
        drops = 0
        cmp_n = 0
        for r in rs:
            s = r["steps"]
            if s < 2 * BIN:
                continue
            h = s // 2
            r1 = sum(c == "1" for c in r["meal_stream"][:h]) / h
            r2 = sum(c == "1" for c in r["meal_stream"][h:s]) / (s - h)
            cmp_n += 1
            drops += int(r2 < r1)
        return {
            "n": n,
            "n_alive300": sum(1 for r in rs if r["alive"]),
            "mean_steps": round(sum(r["steps"] for r in rs) / n, 2),
            "pooled_rate_by_50bin": bins,
            "rate_bin0": bins[0]["rate"], "rate_bin5": bins[5]["rate"],
            "n_second_half_below_first": drops, "n_comparable": cmp_n,
            "frac_second_half_below_first": (
                round(drops / cmp_n, 4) if cmp_n else None),
            "n_fired": sum(1 for r in rs if (r["trig_fired_total"] or 0) > 0),
            "fired_total": sum(r["trig_fired_total"] or 0 for r in rs),
        }

    res = {
        "doc": "docs/1051 quiet-world (T) null, instrumented reproduction",
        "band": "arb1045 band3 layout, sparse_8 (already-registered seeds)",
        "new_worlds": 0,
        "device_modified": False,
        "verify_fields": {"common": list(VERIFY_COMMON),
                          "trigger": list(VERIFY_TRIG)},
        "n_reproduced": sum(1 for r in recs if r["reproduced"]),
        "n_total": len(recs), "n_mismatch": len(bad), "mismatches": bad[:20],
        "reproduction_bit_exact": not bad,
        "seconds": round(dt, 2),
        "v015_T": trend("v015_T"),
        "v015t_T": trend("v015t_T"),
        "per_life": recs,
    }
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False,
              indent=1)
    print(f"reproduced {res['n_reproduced']}/{res['n_total']} bit-exact | "
          f"mismatches {len(bad)} | {dt:.1f}s")
    for cell in CELLS:
        a = res[cell]
        print(f"\n=== {cell} n={a['n']} alive300={a['n_alive300']} "
              f"mean steps {a['mean_steps']} ===")
        print("  pooled meal rate by 50-step bin:")
        for b in a["pooled_rate_by_50bin"]:
            print(f"    {b['bin']:>8s}  n={b['n_lives']:3d}  "
                  f"steps={b['steps']:5d}  rate={b['rate']}")
        print(f"  second half below first: {a['n_second_half_below_first']}"
              f"/{a['n_comparable']} = {a['frac_second_half_below_first']}")
        print(f"  trigger fired lives {a['n_fired']} | fires {a['fired_total']}")
    if bad:
        print("\nAPPARATUS DRIFT - first mismatches:", bad[:3])
    print("\nwrote", os.path.relpath(OUT, ROOT))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(run())