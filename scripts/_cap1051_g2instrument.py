"""docs/1051 instrumented re-run of the never-fired (G2) lives.

WHY: the additive decomposition (results/cap1051_precheck.json) shows the
exposed-but-never-fired group carries 67-93% of the capture gap, and the G2
characterisation (results/cap1051_g2probe.json) shows those are the CATASTROPHIC
collapse lives (intake -25 meals/phase, death median 146).  The archived rows
cannot say why the counter never reached K: digest_all is truncated to 25
entries and the trigger ledger only exists for lives that FIRED.

HOW: reuse the frozen device loop verbatim.  D.TriggerAgent is replaced at
runtime by a subclass whose learn_step records diagnostics and then calls
super() - no behaviour is added, removed or reordered.  The frozen device file,
curiosity_exploration.py and src/ are NOT modified.

SELF-PROOF: every re-run life must reproduce the archived row bit-exactly on
alive / steps / meals_per_phase / trig_fired_total / first_fire_step /
energy_end.  Any mismatch aborts the round (apparatus drift, not a finding).

Seeds are ALREADY consumed and registered (band3 arb1045 layout); this is a
reproduction, not a new band.  No new seed is taken.
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import arb1045_run as R          # noqa: E402  reuse layout_of verbatim
import multitrig1039_device as D  # noqa: E402

MAIN = os.path.join(ROOT, "results", "arb1045_main.json")
OUT = os.path.join(ROOT, "results", "cap1051_g2instrument.json")
SPP = D.STEPS_PER_PHASE
VERIFY = ("alive", "steps", "meals_per_phase", "trig_fired_total",
          "first_fire_step", "energy_end")


class Instrumented(D.TriggerAgent):
    """Pure observer: records, then delegates.  Behaviour is super()'s."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._cap1051_trace = []

    def learn_step(self, action, info, obs):
        if self.memory_reset_trigger == "none":
            super().learn_step(action, info, obs)
            return
        mb = sum(m["misses"] for m in self.ents.values())
        n_ents_before = len(self.ents)
        super().learn_step(action, info, obs)
        ma = sum(m["misses"] for m in self.ents.values())
        gained = float(info.get("energy_gained", 0.0) or 0.0)
        self._cap1051_trace.append({
            "t": self.t, "kind": action.kind.value, "gained": gained,
            "miss_sum_before": mb, "miss_sum_after": ma,
            "miss_sum_dropped": ma < mb,
            "n_ents_before": n_ents_before, "n_ents_after": len(self.ents),
            "win_a": len(self._trig_events), "win_b": len(self._trig_contra),
            "energy": round(float(obs.energy), 4),
        })


def run():
    j = json.load(open(MAIN, encoding="utf-8"))
    rows = j["seed_rows"]
    idx = {(r["cell"], r.get("global_s", r["seed"])): r
           for r in rows if r["family"] == "sparse_8"}
    carry = {s: r for (c, s), r in idx.items() if c == "v015_S"}
    trig = {s: r for (c, s), r in idx.items() if c == "v015t_S"}
    g2, g1 = [], []
    for s, t in trig.items():
        if t["steps"] < SPP + 1:
            continue
        (g2 if t["trig_fired_total"] == 0 else g1).append(s)
    g2.sort()
    g1.sort()
    print(f"sparse_8 band3: G2 never-fired {len(g2)} | G1 fired {len(g1)}")

    # capture the trace by wrapping the constructor (run_life builds it inline)
    orig_init = Instrumented.__init__
    holder = {}

    def init(self, *a, **kw):
        orig_init(self, *a, **kw)
        holder["agent"] = self

    Instrumented.__init__ = init

    def task_run(task):
        fam, gs, group = task
        seg, local_s = R.layout_of(gs)
        holder.clear()
        row = D.run_life(fam, local_s, "v015t_S", band=seg["band"],
                         stride=seg["stride"])
        ag = holder.get("agent")
        return fam, gs, group, row, (ag._cap1051_trace if ag else None)

    D.TriggerAgent = Instrumented
    tasks = ([("sparse_8", s, "G2") for s in g2]
             + [("sparse_8", s, "G1") for s in g1])
    out = [task_run(t) for t in tasks]

    bad, recs = [], []
    for fam, gs, group, row, tr in out:
        arch = trig[gs]
        mism = {k: (row.get(k), arch.get(k)) for k in VERIFY
                if row.get(k) != arch.get(k)}
        if mism:
            bad.append({"global_s": gs, "group": group, "mismatch": mism})
        post = [x for x in (tr or []) if x["t"] >= SPP]
        kinds = Counter(x["kind"] for x in post)
        forage_fail = sum(1 for x in post
                          if x["kind"] == "forage" and x["gained"] <= 0)
        forage_ok = sum(1 for x in post
                        if x["kind"] == "forage" and x["gained"] > 0)
        recs.append({
            "global_s": gs, "group": group,
            "reproduced": not mism,
            "n_post_steps": len(post),
            "post_action_kinds": dict(kinds),
            "post_forage_fail": forage_fail, "post_forage_ok": forage_ok,
            "post_move_miss_increment": sum(
                1 for x in post if x["kind"] == "move"
                and x["miss_sum_after"] > x["miss_sum_before"]),
            "post_miss_sum_dropped_events": sum(
                1 for x in post if x["miss_sum_dropped"]),
            "max_win_a": max([x["win_a"] for x in post], default=0),
            "max_win_b": max([x["win_b"] for x in post], default=0),
            "max_win_a_whole_life": max([x["win_a"] for x in (tr or [])],
                                        default=0),
            "max_win_b_whole_life": max([x["win_b"] for x in (tr or [])],
                                        default=0),
            "n_contra_events_post": sum(
                1 for i, x in enumerate(post)
                if i and x["win_b"] > post[i - 1]["win_b"]),
            "death_step": row.get("death_step"),
            "trig_fired_total": row.get("trig_fired_total"),
            # compact per-step streams, so a detector can be prototyped OFFLINE
            # without re-running worlds: '1' = ate this step, kind m/f/r/other
            "meal_stream": "".join(
                "1" if x["gained"] > 0 else "0" for x in (tr or [])),
            "kind_stream": "".join(
                {"move": "m", "forage": "f", "rest": "r"}.get(x["kind"], "?")
                for x in (tr or [])),
            "energy_stream": [x["energy"] for x in (tr or [])],
        })

    def agg(group):
        rs = [r for r in recs if r["group"] == group]
        if not rs:
            return {}
        n = len(rs)

        def m(k):
            return round(sum(r[k] for r in rs) / n, 4)

        def hist(k):
            return dict(sorted(Counter(r[k] for r in rs).items()))
        return {
            "n": n,
            "mean_post_steps": m("n_post_steps"),
            "mean_post_forage_ok": m("post_forage_ok"),
            "mean_post_forage_fail": m("post_forage_fail"),
            "mean_post_move_miss_increment": m("post_move_miss_increment"),
            "mean_post_miss_sum_dropped": m("post_miss_sum_dropped_events"),
            "mean_max_win_a_post": m("max_win_a"),
            "mean_max_win_b_post": m("max_win_b"),
            "hist_max_win_a_post": hist("max_win_a"),
            "hist_max_win_b_post": hist("max_win_b"),
            "hist_max_win_a_whole_life": hist("max_win_a_whole_life"),
            "n_never_reached_K_post": sum(1 for r in rs if r["max_win_a"] < 3
                                          and r["max_win_b"] < 3),
            "n_max_win_a_eq_2": sum(1 for r in rs if r["max_win_a"] == 2),
            "n_max_win_a_eq_0": sum(1 for r in rs if r["max_win_a"] == 0),
            "n_zero_forage_fail_post": sum(
                1 for r in rs if r["post_forage_fail"] == 0),
            "action_kinds_total": dict(sum(
                (Counter(r["post_action_kinds"]) for r in rs), Counter())),
        }

    res = {
        "doc": "docs/1051 instrumented G2 re-run (reproduction, no new seed)",
        "band": "arb1045 band3 layout, sparse_8, cell v015t_S",
        "device_modified": False,
        "verify_fields": list(VERIFY),
        "n_reproduced": sum(1 for r in recs if r["reproduced"]),
        "n_total": len(recs),
        "n_mismatch": len(bad),
        "mismatches": bad[:20],
        "G2_never_fired": agg("G2"),
        "G1_fired": agg("G1"),
        "per_life": recs,
    }
    res["reproduction_bit_exact"] = (len(bad) == 0)
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False,
              indent=1)
    print(f"reproduced {res['n_reproduced']}/{res['n_total']} "
          f"bit-exact | mismatches {len(bad)}")
    for g in ("G2_never_fired", "G1_fired"):
        a = res[g]
        if not a:
            continue
        print(f"\n=== {g} n={a['n']} ===")
        for k in ("mean_post_steps", "mean_post_forage_ok",
                  "mean_post_forage_fail", "mean_post_move_miss_increment",
                  "mean_post_miss_sum_dropped", "mean_max_win_a_post",
                  "mean_max_win_b_post", "n_never_reached_K_post",
                  "n_max_win_a_eq_2", "n_max_win_a_eq_0",
                  "n_zero_forage_fail_post"):
            print(f"  {k:34s} {a[k]}")
        print("  hist max_win_a post:", a["hist_max_win_a_post"])
        print("  hist max_win_b post:", a["hist_max_win_b_post"])
        print("  action kinds:", a["action_kinds_total"])
    if bad:
        print("\nAPPARATUS DRIFT - first mismatches:", bad[:3])
    print("\nwrote", os.path.relpath(OUT, ROOT))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(run())