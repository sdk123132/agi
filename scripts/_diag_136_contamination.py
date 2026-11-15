"""docs/136 scratch diagnostic: is the sensing-radius estimate contaminated by
GHOST memory entries (mem rem > 0.1 while the env's remaining is 0)?

Read-only with respect to the research code: it imports CuriosityAgent and
wraps its methods at run time. Nothing in curiosity_exploration.py or
l2real_*.py is modified.

Three families x 8 worlds, band 920000, same THETA/priors as
scripts/l2real_sense_fit.py.

For every `_measure_sense` call it records, per appended visibility sample,
the entity id, the distance, whether the entity still holds energy in the world
(env.resource_remaining) and the staleness of the sighting. It then compares:
  raw     : the estimator as the code runs it (replica, verified float-equal)
  noghost : the same sample stream with true_rem == 0 entries removed
  fresh   : the same sample stream with true_rem == 0 or age > 20 removed
and attributes every estimate jump (|delta| > 0.5) either to the visible
support in the window (est == max visible d) or to a ghost sample.

A second pass ("corrected") re-runs each world with the forage bookkeeping
rewritten in the diagnostic only: the resource that ACTUALLY paid
(info["consumed_resource_id"]) is debited and the intended target's memory rem
is restored. That is the counterfactual "no ghost entries" life.

Usage:
    python scripts/_diag_136_contamination.py                 # 4 workers, 8 worlds
    python scripts/_diag_136_contamination.py --workers 2 --worlds 4
"""
from __future__ import annotations

import argparse
import math
import os
import statistics
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from scripts.curiosity_exploration import CuriosityAgent            # noqa: E402
from viability_agi.environment import ViabilityEnv                  # noqa: E402
from viability_agi.perturbations import transfer_world              # noqa: E402

HORIZON = 300
THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
         "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}
FAMILIES = [("sense_short", 2.5), ("same_density", 4.0), ("sense_long", 6.0)]
BAND = 920_000
JUMP = 0.5
GHOST_REM = 0.1
TOL = 1e-9


# -- estimator replica ------------------------------------------------------
def fit_fast(samples):
    """Same semantics as CuriosityAgent._fit_sense (smallest best t)."""
    if len(samples) < 6:
        return None
    ordered = sorted(samples)
    total_vis = sum(1 for _, v in ordered if v)
    n = len(ordered)
    best, best_err = None, None
    idx = 0
    inv_cum = 0          # invisible with d <= t
    vis_cum = 0          # visible with d <= t
    while idx < n:
        t = ordered[idx][0]
        while idx < n and ordered[idx][0] <= t:
            if ordered[idx][1]:
                vis_cum += 1
            else:
                inv_cum += 1
            idx += 1
        err = inv_cum + (total_vis - vis_cum)
        if best_err is None or err < best_err:
            best, best_err = t, err
    return best


def clamp(est):
    return None if est is None else min(12.0, max(0.5, est))


def run_world(kind: str, seed: int, corrected: bool) -> dict:
    cfg = transfer_world(kind, seed)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           cal_sense=True, sense_mode="fit")
    agent.reset()
    obs = env.reset()

    out = {
        "kind": kind, "seed": seed, "corrected": corrected,
        "truth": cfg.sensor_radius, "n_res": len(cfg.resources),
        "est": [], "est_noghost": [], "est_fresh": [], "vis_max": [],
        "vis_max_noghost": [], "ghost_in_window": [],
        "ghost_pop": [], "steps": 0,
        "forage_paid": 0, "forage_mismatch": 0, "mismatch_none": 0,
        "forage_gain0": 0, "n_samples": 0,
        "n_invis_small": 0, "n_invis_small_ghost": 0,
        "n_ghost_samples_all": 0, "ghost_steps": 0,
        "ghost_by_bucket": {}, "jump_base": [], "jump_noghost": [],
        "trace": [],
        "jump_fresh": [], "final_ghosts": 0, "equiv_bad": 0,
        "match_agree": 0, "match_total": 0, "ghost_samples": [],
        "agree_with_ghost": 0, "steps_with_ghost": 0,
        "clean_agree": 0, "clean_total": 0,
        "jump_attr": [],
    }
    window = []          # mirror of agent.sense_samples, with attribution

    learn = agent.learn_step

    def learn_wrapped(action, info, observation):
        intent = agent._last_forage_id
        pre = {eid: m["rem"] for eid, m in agent.ents.items()}
        learn(action, info, observation)
        if action.kind.value == "forage":
            paid = info.get("consumed_resource_id")
            gained = float(info.get("energy_gained", 0.0))
            if gained > 0.0:
                out["forage_paid"] += 1
                if paid != intent:
                    out["forage_mismatch"] += 1
                    if intent is None:
                        out["mismatch_none"] += 1
            else:
                out["forage_gain0"] += 1
            if corrected and gained > 0.0 and paid is not None:
                if intent is not None and intent != paid and intent in agent.ents:
                    agent.ents[intent]["rem"] = pre.get(intent, agent.ents[intent]["rem"])
                    if agent.ents[intent]["rem"] > GHOST_REM:
                        agent.depleted.discard(intent)
                if paid in agent.ents:
                    rem = max(0.0, pre.get(paid, agent.ents[paid]["rem"]) - gained)
                    agent.ents[paid]["rem"] = rem
                    if rem <= GHOST_REM:
                        agent.depleted.add(paid)

    agent.learn_step = learn_wrapped

    measure = agent._measure_sense

    def measure_wrapped(observation):
        rec = []
        if not agent._sense_frozen:
            visible = {e.entity_id for e in observation.visible_resources}
            px, py = observation.position
            for eid, m in agent.ents.items():
                if m["rem"] < GHOST_REM or eid in agent.depleted:
                    continue
                d = math.hypot(px - m["x"], py - m["y"])
                if 0.5 < d < 25.0:
                    rec.append({"eid": eid, "d": d, "vis": eid in visible,
                                "true_rem": env.resource_remaining(eid),
                                "age": observation.step - m["seen"],
                                "step": observation.step,
                                "mem_rem": m["rem"]})
        est_before = agent.sensor_r
        measure(observation)
        window.extend(rec)
        if len(window) > 240:
            del window[:-240]
        if [(s["d"], s["vis"]) for s in window] != agent.sense_samples:
            out["equiv_bad"] += 1
        for s in rec:
            s["small"] = (not s["vis"]) and s["d"] < est_before
            s["ghost"] = s["true_rem"] <= 0.0
        out["n_samples"] += len(rec)
        out["n_ghost_samples_all"] += sum(1 for s in rec if s["ghost"])
        small = [s for s in rec if s["small"]]
        out["n_invis_small"] += len(small)
        out["n_invis_small_ghost"] += sum(1 for s in small if s["ghost"])
        for s in rec:
            if s["ghost"]:
                out["ghost_samples"].append((observation.step, s["d"], s["small"]))
                b = observation.step // 25
                out["ghost_by_bucket"][b] = out["ghost_by_bucket"].get(b, 0) + 1

    agent._measure_sense = measure_wrapped

    for _ in range(HORIZON):
        if not obs.alive:
            break
        action = agent.act(obs)
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)
        obs = result.observation
        out["steps"] = obs.step
        out["est"].append(agent.sensor_r)
        out["est_noghost"].append(clamp(fit_fast(
            [(s["d"], s["vis"]) for s in window if not s["ghost"]])))
        out["est_fresh"].append(clamp(fit_fast(
            [(s["d"], s["vis"]) for s in window
             if not s["ghost"] and s["age"] <= 20])))
        vis = [s["d"] for s in window if s["vis"]]
        vmax = clamp(max(vis)) if vis else None
        out["vis_max"].append(vmax)
        n_inv = sum(1 for s in window if not s["vis"])
        n_gh = sum(1 for s in window if s["ghost"])
        span = obs.step - min(s["step"] for s in window) if window else 0
        out["trace"].append({"step": obs.step, "est": agent.sensor_r,
                             "vmax": vmax, "n": len(window),
                             "n_inv": n_inv, "n_ghost": n_gh,
                             "span": span})
        vis_ng = [s["d"] for s in window if s["vis"] and not s["ghost"]]
        out["vis_max_noghost"].append(clamp(max(vis_ng)) if vis_ng else None)
        out["ghost_pop"].append(sum(
            1 for eid, m in agent.ents.items()
            if m["rem"] >= GHOST_REM and eid not in agent.depleted
            and env.resource_remaining(eid) <= 0.0))
        gwin = any(s["ghost"] for s in window)
        out["ghost_in_window"].append(gwin)
        if vmax is not None:
            out["match_total"] += 1
            if abs(clamp(agent.sensor_r) - vmax) <= 1e-6:
                out["match_agree"] += 1
                if gwin:
                    out["agree_with_ghost"] += 1
        if gwin:
            out["steps_with_ghost"] += 1
        vng = out["vis_max_noghost"][-1]
        if vng is not None and out["est_noghost"][-1] is not None:
            out["clean_total"] += 1
            if abs(out["est_noghost"][-1] - vng) <= 1e-6:
                out["clean_agree"] += 1
        rep = clamp(fit_fast(agent.sense_samples))
        if rep is not None and abs(rep - agent.sensor_r) > 1e-12:
            out["equiv_bad"] += 1

    out["final_ghosts"] = out["ghost_pop"][-1] if out["ghost_pop"] else 0
    out["ghost_steps"] = sum(1 for g in out["ghost_pop"] if g > 0)
    for tag in ("est", "est_noghost", "est_fresh"):
        series = out[tag]
        jumps = []
        for i in range(1, len(series)):
            a, b = series[i - 1], series[i]
            if a is None or b is None:
                continue
            if abs(b - a) > JUMP:
                jumps.append((i + 1, a, b))
        key = "jump_base" if tag == "est" else "jump_" + tag.split("_", 1)[1]
        out[key] = jumps

    # jumps counted only where BOTH the raw and the ghost-free series exist,
    # so the two counts are over the same steps.
    common = [i for i in range(len(out["est"]))
              if out["est_noghost"][i] is not None]
    out["common_range"] = (common[0], common[-1]) if common else (0, -1)

    def count_jumps(series, lo, hi):
        n = 0
        for i in range(max(1, lo), min(len(series) - 1, hi) + 1):
            a, b = series[i - 1], series[i]
            if a is None or b is None:
                continue
            if abs(b - a) > JUMP:
                n += 1
        return n

    lo, hi = out["common_range"]
    out["jumps_common"] = {
        "raw": count_jumps(out["est"], lo, hi),
        "noghost": count_jumps(out["est_noghost"], lo, hi),
        "fresh": count_jumps(out["est_fresh"], lo, hi),
    }

    # attribute every jump of the real series
    for step, before, after in out["jump_base"]:
        i = step - 1
        vmax = out["vis_max"][i]
        prev_vmax = out["vis_max"][i - 1] if i >= 1 else None
        ng = out["est_noghost"][i]
        recent = [g for g in out["ghost_samples"] if step - 5 <= g[0] <= step]
        out["jump_attr"].append({
            "step": step, "before": before, "after": after,
            "vis_max": vmax, "prev_vis_max": prev_vmax,
            "is_vis_max": vmax is not None and abs(after - vmax) <= 1e-6,
            "no_visible": vmax is None,
            "ghost_changes": ng is not None and abs(ng - after) > 1e-6,
            "ghost_recent": len(recent),
            "same_jump_noghost": (i >= 1 and out["est_noghost"][i] is not None
                                  and out["est_noghost"][i - 1] is not None
                                  and abs(out["est_noghost"][i]
                                          - out["est_noghost"][i - 1]) > JUMP),
        })
    out["shift_gt"] = sum(
        1 for i in range(len(out["est"]))
        if out["est_noghost"][i] is not None
        and abs(out["est"][i] - out["est_noghost"][i]) > 0.05)
    out["shift_max"] = max(
        [abs(out["est"][i] - out["est_noghost"][i])
         for i in range(len(out["est"])) if out["est_noghost"][i] is not None]
        or [0.0])
    return out


def run_task(task):
    kind, seed, corrected = task
    return run_world(kind, seed, corrected)


def mean(xs):
    xs = [x for x in xs if x is not None]
    return statistics.fmean(xs) if xs else float("nan")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--worlds", type=int, default=8)
    ap.add_argument("--trace", default=None,
                    help="kind:seed, e.g. sense_long:920000")
    ap.add_argument("--trace-range", default=None, help="lo:hi")
    args = ap.parse_args()

    tasks = []
    for kind, _ in FAMILIES:
        for i in range(args.worlds):
            tasks.append((kind, BAND + i, False))
            tasks.append((kind, BAND + i, True))
    with Pool(max(1, min(4, args.workers))) as pool:
        res = pool.map(run_task, tasks, chunksize=1)

    base = {(r["kind"], r["seed"]): r for r in res if not r["corrected"]}
    corr = {(r["kind"], r["seed"]): r for r in res if r["corrected"]}

    print("== %d worlds per family, band %d, horizon %d, jump threshold %.1f"
          % (args.worlds, BAND, HORIZON, JUMP))
    print("== replica equivalence failures: %d" % sum(r["equiv_bad"] for r in res))

    print("\n[1] forage accounting: came the meal from the INTENDED target?")
    print("family        truth  paid  paid!=intent  rate   (intent=None)  zero_gain")
    for kind, truth in FAMILIES:
        rows = [base[(kind, BAND + i)] for i in range(args.worlds)]
        paid = sum(r["forage_paid"] for r in rows)
        mism = sum(r["forage_mismatch"] for r in rows)
        print("%-13s %5.1f  %4d  %12d  %5.1f%%  %13d  %9d"
              % (kind, truth, paid, mism, 100.0 * mism / max(1, paid),
                 sum(r["mismatch_none"] for r in rows),
                 sum(r["forage_gain0"] for r in rows)))

    print("\n[2] ghosts: memory rem>=0.1 while the world's remaining is 0")
    print("family        truth  samples  ghost_samp  ghost_steps/life  max_pop  small_invis  ghost  share  final_pop  corr_ghost_samp")
    for kind, truth in FAMILIES:
        rows = [base[(kind, BAND + i)] for i in range(args.worlds)]
        crows = [corr[(kind, BAND + i)] for i in range(args.worlds)]
        small = sum(r["n_invis_small"] for r in rows)
        gh = sum(r["n_invis_small_ghost"] for r in rows)
        print("%-13s %5.1f  %7d  %10d  %16.1f  %7.1f  %11d  %5d  %5.1f%%  %9.1f  %15d"
              % (kind, truth, sum(r["n_samples"] for r in rows),
                 sum(r["n_ghost_samples_all"] for r in rows),
                 mean([r["ghost_steps"] for r in rows]),
                 mean([max(r["ghost_pop"]) if r["ghost_pop"] else 0 for r in rows]),
                 small, gh, 100.0 * gh / max(1, small),
                 mean([r["final_ghosts"] for r in rows]),
                 sum(r["n_ghost_samples_all"] for r in crows)))

    print("\n[3] is the estimate just 'largest visible distance in the window'?")
    print("family        truth  est==vis_max  with_ghost_in_window  clean_est==clean_vis_max  mean|est-vis_max|  raw_mean  raw_min  corrected_mean")
    for kind, truth in FAMILIES:
        rows = [base[(kind, BAND + i)] for i in range(args.worlds)]
        agree = sum(r["match_agree"] for r in rows)
        tot = sum(r["match_total"] for r in rows)
        ag = sum(r["agree_with_ghost"] for r in rows)
        sg = sum(r["steps_with_ghost"] for r in rows)
        ca = sum(r["clean_agree"] for r in rows)
        ct = sum(r["clean_total"] for r in rows)
        devs = [abs(r["est"][i] - r["vis_max"][i]) for r in rows
                for i in range(len(r["est"]))
                if r["vis_max"][i] is not None]
        crows = [corr[(kind, BAND + i)] for i in range(args.worlds)]
        print("%-13s %5.1f  %6.1f%%  %8d/%d  %12d/%d (%5.1f%%)  %17.4f  %8.2f  %7.2f  %14.2f"
              % (kind, truth, 100.0 * agree / max(1, tot), ag, sg, ca, ct,
                 100.0 * ca / max(1, ct), mean(devs),
                 mean([r["est"][-1] for r in rows]),
                 min(r["est"][-1] for r in rows),
                 mean([r["est"][-1] for r in crows])))

    print("\n[4] jump attribution (|delta|>0.5 on the raw series)")
    print("family        truth  jumps  est==max_visible  no_visible(fallback)  ghost_removal_changes_est  same_jump_without_ghosts  ghost_in_prev5")
    for kind, truth in FAMILIES:
        rows = [base[(kind, BAND + i)] for i in range(args.worlds)]
        attrs = [a for r in rows for a in r["jump_attr"]]
        print("%-13s %5.1f  %5d  %16d  %20d  %26d  %24d  %14d"
              % (kind, truth, len(attrs),
                 sum(1 for a in attrs if a["is_vis_max"]),
                 sum(1 for a in attrs if a["no_visible"]),
                 sum(1 for a in attrs if a["ghost_changes"]),
                 sum(1 for a in attrs if a["same_jump_noghost"]),
                 sum(1 for a in attrs if a["ghost_recent"] > 0)))

    print("\n[5] ghost-free refit of the SAME sample stream")
    print("family        truth  raw_mean  noghost_mean  fresh_mean  jumps* raw/noghost/fresh  steps_shift>0.05  max_shift")
    for kind, truth in FAMILIES:
        rows = [base[(kind, BAND + i)] for i in range(args.worlds)]
        print("%-13s %5.1f  %8.2f  %12.2f  %10.2f  %11d/%d/%d  %16d  %9.3f"
              % (kind, truth, mean([r["est"][-1] for r in rows]),
                 mean([r["est_noghost"][-1] for r in rows]),
                 mean([r["est_fresh"][-1] for r in rows]),
                 sum(r["jumps_common"]["raw"] for r in rows),
                 sum(r["jumps_common"]["noghost"] for r in rows),
                 sum(r["jumps_common"]["fresh"] for r in rows),
                 sum(r["shift_gt"] for r in rows),
                 max(r["shift_max"] for r in rows)))
    print("    * counted only on the steps where both series exist (same-step comparison)")

    print("\n[6] corrected-bookkeeping re-run (debit the resource that actually paid)")
    print("family        truth  final_est_mean  est_min  final_ghosts  jumps  steps_mean")
    for kind, truth in FAMILIES:
        rows = [corr[(kind, BAND + i)] for i in range(args.worlds)]
        print("%-13s %5.1f  %14.2f  %7.2f  %12.2f  %5d  %10.1f"
              % (kind, truth, mean([r["est"][-1] for r in rows]),
                 min(r["est"][-1] for r in rows),
                 mean([r["final_ghosts"] for r in rows]),
                 sum(len(r["jump_base"]) for r in rows),
                 mean([r["steps"] for r in rows])))

    print("\n[7] per-world detail (baseline)")
    print("family        seed    truth  final  vis_max  ghost_samp  ghost_window_steps  max_ghost_pop  jumps (step a->b | vis_max)")
    for kind, truth in FAMILIES:
        for i in range(args.worlds):
            r = base[(kind, BAND + i)]
            js = "; ".join("%d %.2f->%.2f|vm=%s" % (
                a["step"], a["before"], a["after"],
                "-" if a["vis_max"] is None else "%.2f" % a["vis_max"])
                for a in r["jump_attr"]) or "-"
            print("%-13s %7d  %5.1f  %5.2f  %7s  %10d  %18d  %13d  %s"
                  % (kind, r["seed"], truth, r["est"][-1],
                     "-" if r["vis_max"][-1] is None else "%.2f" % r["vis_max"][-1],
                     r["n_ghost_samples_all"], r["steps_with_ghost"],
                     max(r["ghost_pop"]) if r["ghost_pop"] else 0, js))

    print("\n[9] paired: baseline life vs offline ghost-free refit vs corrected-bookkeeping life")
    print("family        seed    truth  raw_final  offline_noghost_final  corr_final  raw_ghosts  corr_ghosts  raw_jumps  corr_jumps  raw_steps")
    for kind, truth in FAMILIES:
        for i in range(args.worlds):
            r = base[(kind, BAND + i)]
            c = corr[(kind, BAND + i)]
            print("%-13s %7d  %5.1f  %9.2f  %21s  %10.2f  %10d  %11d  %9d  %10d  %9d"
                  % (kind, r["seed"], truth, r["est"][-1],
                     "-" if r["est_noghost"][-1] is None
                     else "%.2f" % r["est_noghost"][-1],
                     c["est"][-1], r["n_ghost_samples_all"], c["n_ghost_samples_all"],
                     len(r["jump_base"]), len(c["jump_base"]), r["steps"]))

    print("\n[10] how long the 240-sample window reaches back (steps)")
    print("family        truth  median_span  p90_span  median_samples_per_step")
    for kind, truth in FAMILIES:
        rows = [base[(kind, BAND + i)] for i in range(args.worlds)]
        spans = [t["span"] for r in rows for t in r["trace"] if t["span"]]
        per = [t["n"] / max(1, t["span"] + 1) for r in rows for t in r["trace"]]
        spans.sort()
        print("%-13s %5.1f  %11.0f  %8.0f  %24.1f"
              % (kind, truth, statistics.median(spans),
                 spans[int(0.9 * (len(spans) - 1))], statistics.median(per)))

    if args.trace:
        kind, seed = args.trace.split(":")
        seed = int(seed)
        lo, hi = (0, 10 ** 6)
        if args.trace_range:
            lo, hi = (int(x) for x in args.trace_range.split(":"))
        r = base[(kind, seed)]
        print("\n[trace] %s seed %d  truth %.1f" % (kind, seed, r["truth"]))
        print("  step   est   max_vis  n_samp  n_invis  n_ghost  window_span_steps  ghost_events")
        ev = {}
        for st, d, small in r["ghost_samples"]:
            ev.setdefault(st, []).append((round(d, 2), small))
        for t in r["trace"]:
            if lo <= t["step"] <= hi:
                print("  %4d  %5.2f  %7s  %6d  %7d  %7d  %17d  %s"
                      % (t["step"], t["est"],
                         "-" if t["vmax"] is None else "%.2f" % t["vmax"],
                         t["n"], t["n_inv"], t["n_ghost"], t["span"],
                         ev.get(t["step"], "")))

    print("\n[8] ghost samples per 25-step bucket, pooled; jumps in the same bucket")
    nb = HORIZON // 25 + 1
    for kind, truth in FAMILIES:
        rows = [base[(kind, BAND + i)] for i in range(args.worlds)]
        gcnt = [0] * nb
        jcnt = [0] * nb
        for r in rows:
            for b, c in r["ghost_by_bucket"].items():
                gcnt[b] += c
            for a in r["jump_attr"]:
                jcnt[min(nb - 1, a["step"] // 25)] += 1
        print("  " + kind)
        print("    bucket  " + " ".join("%4d" % b for b in range(nb)))
        print("    ghost   " + " ".join("%4d" % c for c in gcnt))
        print("    jumps   " + " ".join("%4d" % c for c in jcnt))


if __name__ == "__main__":
    main()
