"""docs/1051 OFFLINE detector prototype on already-persisted streams.

worlds_run = 0.  Reads only:
  results/cap1051_g2instrument.json  (S protocol, 58 G2 never-fired + 169 G1)
  results/cap1051_tnull.json         (T protocol, 352 quiet lives, bit-exact)

Both were produced by instrumented BIT-EXACT reproductions of already-registered
arb1045 band3 seeds, so nothing here consumes a new seed or a new world.

WHAT IS BEING ASKED
  The dual trigger's signal A (forage rejected / chase miss) is nearly dead in
  the never-fired group: 54/58 lives have ZERO post-switch forage failures.  The
  change that actually happens is in the meal-ARRIVAL rate.  Can a causal
  detector on that Bernoulli stream (a) stay quiet in a quiet world, and
  (b) fire early enough in a drifting world to leave room to recover?

THREE DETECTORS, cheapest first, so the fancy one has to earn its place
  D0 fixed-window drop   last W2 steps vs the W1 steps before them
  D1 Bernoulli LLR-CUSUM trailing-window reference p0, alternative p0*ratio
                         (Page 1954 / Lorden 1971 / Moustakides 1986: minimax)
  D2 ADWIN               distribution-free Hoeffding split test
                         (Bifet & Gavaldà, SDM 2007, doi 10.1137/1.9781611972771.42)

CALIBRATION IS IN-SAMPLE AND IS LABELLED AS SUCH
  Thresholds are fitted on the 352 band3 QUIET lives and evaluated on the band3
  DRIFT lives.  Same band, same seeds.  This is a feasibility prototype, NOT a
  result.  Any establishment needs a fresh registered band (hard rule 3).

WHAT THIS CANNOT SAY
  Detection is not survival.  Offline we can measure detection rate, delay, and
  energy remaining at detection.  Whether firing actually saves the life needs
  a world run, which is what the pre-registration is for.
"""
from __future__ import annotations

import json
import math
import os
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S_SRC = os.path.join(ROOT, "results", "cap1051_g2instrument.json")
T_SRC = os.path.join(ROOT, "results", "cap1051_tnull.json")
OUT = os.path.join(ROOT, "results", "cap1051_detector_proto.json")
SPP = 100


# ---------------------------------------------------------------- detectors
def d0_window_drop(bits, w1=70, w2=30, drop=0.15, arm=100):
    """Fire when the recent rate is `drop` below the preceding reference rate."""
    n = len(bits)
    for t in range(arm, n):
        if t < w1 + w2:
            continue
        ref = bits[t - w1 - w2:t - w2]
        rec = bits[t - w2:t]
        p_ref = sum(ref) / len(ref)
        p_rec = sum(rec) / len(rec)
        if p_ref - p_rec >= drop and p_ref > 0:
            return t
    return None


def d1_cusum(bits, h=3.0, ratio=0.5, w=100, arm=60, p0_floor=0.05,
             p0_cap=0.95):
    """Bernoulli LLR-CUSUM with a trailing-window reference.

    S_t = max(0, S_{t-1} + log( p1^x (1-p1)^(1-x) / p0^x (1-p0)^(1-x) ))
    p0 is the trailing mean over the last w bits (causal: excludes step t).
    p1 = p0 * ratio.  Fires at S_t >= h.  Causal, no fitted p1 constant.
    """
    n = len(bits)
    s = 0.0
    pref = [0] * (n + 1)
    for i, b in enumerate(bits):
        pref[i + 1] = pref[i] + b
    for t in range(n):
        lo = max(0, t - w)
        cnt = t - lo
        if cnt < arm:
            continue
        p0 = (pref[t] - pref[lo]) / cnt
        p0 = min(max(p0, p0_floor), p0_cap)
        p1 = min(max(p0 * ratio, 1e-6), 1 - 1e-6)
        x = bits[t]
        llr = (math.log(p1 / p0) if x else math.log((1 - p1) / (1 - p0)))
        s = max(0.0, s + llr)
        if s >= h:
            return t
    return None


def d2_adwin(bits, delta=0.002, maxw=200, stride=2, arm=60):
    """Naive ADWIN: keep a window, test every split with a Hoeffding bound.

    eps_cut = sqrt( (1/(2m)) * ln(4n/delta) ),  m = n0*n1/(n0+n1)
    (Bifet & Gavaldà 2007).  On a significant split the oldest part is dropped.
    Returns the first step at which a split was significant.
    """
    return _adwin_core(bits, delta, maxw, stride, arm)


def d4_adwin_energy(energy, delta=0.002, maxw=200, stride=2, arm=60,
                    scale=100.0):
    """ADWIN on the energy trace scaled to [0,1].

    WHY a second stream: energy is the running integral of the meal stream minus
    burn, so it low-passes the burstiness of patch-to-patch travel.  A quiet
    world dips and recovers; a stale map bleeds.  Hoeffding is valid for any
    bounded stream, so the same bound applies with scale=100 (the energy cap).
    """
    return _adwin_core([e / scale for e in energy], delta, maxw, stride, arm)


def _adwin_core(vals, delta, maxw, stride, arm):
    n = len(vals)
    win = []
    for t in range(n):
        win.append(vals[t])
        if len(win) > maxw:
            win.pop(0)
        if t < arm or len(win) < 2 * arm:
            continue
        nw = len(win)
        pref = [0.0] * (nw + 1)
        for i, b in enumerate(win):
            pref[i + 1] = pref[i] + b
        total = pref[nw]
        log_term = math.log(4.0 * nw / delta)
        for k in range(arm, nw - arm + 1, stride):
            n0, n1 = k, nw - k
            m = n0 * n1 / nw
            eps = math.sqrt(log_term / (2.0 * m))
            if abs(pref[k] / n0 - (total - pref[k]) / n1) >= eps:
                return t
    return None


DETECTORS = {
    "D0_window_drop": d0_window_drop,
    "D1_cusum": d1_cusum,
    "D2_adwin": d2_adwin,
    "D4_adwin_energy": d4_adwin_energy,
}
STREAM = {"D0_window_drop": "meal_stream", "D1_cusum": "meal_stream",
          "D2_adwin": "meal_stream", "D4_adwin_energy": "energy_stream"}


def bits_of(stream):
    return [1 if c == "1" else 0 for c in stream]


def evaluate(lives, fn, kw, label, stream="meal_stream"):
    """lives: list of dicts with the chosen stream / steps / group."""
    out = []
    for r in lives:
        raw = r[stream]
        vals = (bits_of(raw) if stream == "meal_stream" else list(raw))
        det = fn(vals, **kw)
        es = r.get("energy_stream") or []
        out.append({
            "global_s": r["global_s"], "group": r.get("group", r.get("cell")),
            "steps": r["steps"], "death_step": r.get("death_step"),
            "detected": det is not None, "det_step": det,
            "det_lag_past_switch": (det - (det // SPP) * SPP
                                    if det is not None else None),
            "energy_at_det": es[det] if det is not None and det < len(es)
            else None,
            "energy_at_switch": es[SPP - 1] if len(es) >= SPP else None,
            "steps_left_after_det": (r["steps"] - 1 - det
                                     if det is not None else None),
        })
    n = len(out)
    nd = sum(1 for x in out if x["detected"])

    def mean(k, only_detected=True):
        vals = [x[k] for x in out
                if x[k] is not None and (x["detected"] or not only_detected)]
        return round(sum(vals) / len(vals), 4) if vals else None

    def med(k):
        vals = sorted(x[k] for x in out if x[k] is not None and x["detected"])
        if not vals:
            return None
        m = len(vals) // 2
        return vals[m] if len(vals) % 2 else round(
            (vals[m - 1] + vals[m]) / 2, 2)

    return {
        "label": label, "params": kw, "n": n, "n_detected": nd,
        "detect_rate": round(nd / n, 4) if n else None,
        "mean_det_step": mean("det_step"), "median_det_step": med("det_step"),
        "mean_lag_past_switch": mean("det_lag_past_switch"),
        "median_lag_past_switch": med("det_lag_past_switch"),
        "mean_energy_at_det": mean("energy_at_det"),
        "median_energy_at_det": med("energy_at_det"),
        "mean_energy_at_switch": mean("energy_at_switch", False),
        "mean_steps_left_after_det": mean("steps_left_after_det"),
        "n_det_before_death": sum(
            1 for x in out if x["detected"] and x["death_step"] is not None
            and x["det_step"] < x["death_step"]),
        "n_det_energy_ge_25": sum(
            1 for x in out if x["energy_at_det"] is not None
            and x["energy_at_det"] >= 25),
        "lag_hist": dict(sorted(Counter(
            (x["det_lag_past_switch"] // 10) * 10
            for x in out if x["detected"]).items())),
        "per_life": out,
    }


def run():
    s = json.load(open(S_SRC, encoding="utf-8"))
    t = json.load(open(T_SRC, encoding="utf-8"))
    if not s["reproduction_bit_exact"] or not t["reproduction_bit_exact"]:
        raise SystemExit("ABORT: source reproduction was not bit-exact")

    g2 = [r for r in s["per_life"] if r["group"] == "G2"]
    g1 = [r for r in s["per_life"] if r["group"] == "G1"]
    # the S records carry no `steps` field; the alignment gate in
    # _cap1051_streamprobe.py proved len(meal_stream) == archived steps, so the
    # stream length IS the step count.
    for r in g2 + g1:
        r["steps"] = len(r["meal_stream"])
    quiet = [r for r in t["per_life"] if r["cell"] == "v015_T"]
    for r in quiet:
        r["group"] = "quiet_T"
    print(f"loaded: G2 {len(g2)} | G1 {len(g1)} | quiet_T {len(quiet)}")

    # ---- full tradeoff curve, NOT just "no admissible setting".  A detector
    #      that misses the budget can still be informative if its G2 yield is
    #      high; reporting only the admission decision throws that away.
    grids = {
        "D0_window_drop": [dict(w1=70, w2=30, drop=d, arm=100)
                           for d in (0.10, 0.20, 0.30)],
        "D1_cusum": [dict(h=h, ratio=ra, w=100, arm=60)
                     for h in (2.0, 3.0, 5.0) for ra in (0.4, 0.6)],
        "D2_adwin": [dict(delta=d, maxw=200, stride=2, arm=a)
                     for d in (0.05, 0.01, 0.002, 0.0005)
                     for a in (30, 60)],
        "D4_adwin_energy": [dict(delta=d, maxw=200, stride=2, arm=a)
                            for d in (0.05, 0.01, 0.002, 0.0005)
                            for a in (30, 60)],
    }
    BUDGET = 5          # existing dual-trigger quiet gate is <=5/400
    curve = {}
    for name, grid in grids.items():
        fn = DETECTORS[name]
        stream = STREAM[name]
        rows = []
        print(f"\n--- {name} on {stream}: quiet false-fire vs G2 yield ---")
        print(f"  {'params':58s} {'quiet':>10s} {'G2 det':>9s} "
              f"{'med lag':>8s} {'medE@det':>9s} {'E>=25':>6s} {'det<death':>9s}")
        for kw in grid:
            q = evaluate(quiet, fn, kw, "quiet_T", stream)
            g = evaluate(g2, fn, kw, "G2", stream)
            row = {"params": kw,
                   "quiet_fires": q["n_detected"], "n_quiet": q["n"],
                   "quiet_fire_rate": q["detect_rate"],
                   "quiet_median_det_step": q["median_det_step"],
                   "g2_detected": g["n_detected"], "n_g2": g["n"],
                   "g2_detect_rate": g["detect_rate"],
                   "g2_median_det_step": g["median_det_step"],
                   "g2_median_lag": g["median_lag_past_switch"],
                   "g2_median_energy_at_det": g["median_energy_at_det"],
                   "g2_n_energy_ge_25": g["n_det_energy_ge_25"],
                   "g2_n_det_before_death": g["n_det_before_death"],
                   "g2_lag_hist": g["lag_hist"],
                   "admissible": q["n_detected"] <= BUDGET}
            rows.append(row)
            print(f"  {json.dumps(kw, sort_keys=True):58s} "
                  f"{q['n_detected']:3d}/{q['n']:<3d}{'*' if row['admissible'] else ' '} "
                  f"{g['n_detected']:3d}/{g['n']:<3d} "
                  f"{str(g['median_lag_past_switch']):>8s} "
                  f"{str(g['median_energy_at_det']):>9s} "
                  f"{g['n_det_energy_ge_25']:>6d} "
                  f"{g['n_det_before_death']:>9d}")
        curve[name] = rows

    # ---- best admissible setting per detector, then full G1 readout for it
    chosen, results = {}, {}
    for name, rows in curve.items():
        ok = [r for r in rows if r["admissible"]]
        if not ok:
            chosen[name] = None
            results[name] = {
                "admissible": False,
                "reason": f"no setting met quiet budget <={BUDGET}/{len(quiet)}",
                "best_effort": max(rows, key=lambda r: r["g2_detect_rate"]),
            }
            print(f"\n=== {name}: NO ADMISSIBLE SETTING (budget {BUDGET}) ===")
            continue
        # most sensitive admissible setting = highest G2 yield, tie-break lowest
        # quiet fires, then earliest median lag
        best = max(ok, key=lambda r: (r["g2_detect_rate"], -r["quiet_fires"],
                                      -(r["g2_median_lag"] or 999)))
        chosen[name] = best["params"]
        fn, stream = DETECTORS[name], STREAM[name]
        kw = best["params"]
        res = {"admissible": True, "quiet_budget": BUDGET,
               "quiet": evaluate(quiet, fn, kw, "quiet_T", stream),
               "G2_never_fired": evaluate(g2, fn, kw, "G2", stream),
               "G1_fired": evaluate(g1, fn, kw, "G1", stream)}
        results[name] = res
        print(f"\n=== {name} ADMISSIBLE params {json.dumps(kw, sort_keys=True)} ===")
        for g in ("quiet", "G2_never_fired", "G1_fired"):
            a = res[g]
            print(f"  {g:16s} n={a['n']:3d} detected {a['n_detected']:3d} "
                  f"({a['detect_rate']:.4f}) med step {a['median_det_step']} "
                  f"med lag {a['median_lag_past_switch']} "
                  f"med E@det {a['median_energy_at_det']} "
                  f"det<death {a['n_det_before_death']} "
                  f"E@det>=25 {a['n_det_energy_ge_25']}")
            print(f"                   lag hist (10-step bins): {a['lag_hist']}")

    res = {
        "doc": "docs/1051 OFFLINE detector prototype (worlds_run=0)",
        "worlds_run": 0,
        "sources": {"S": os.path.relpath(S_SRC, ROOT),
                    "T": os.path.relpath(T_SRC, ROOT)},
        "sources_bit_exact": True,
        "in_sample_warning": (
            "thresholds fitted on band3 QUIET lives and evaluated on band3 "
            "DRIFT lives - same band, same seeds.  Feasibility prototype only. "
            "Establishment requires a fresh registered band (hard rule 3)."),
        "cannot_claim": (
            "detection is not survival; offline numbers bound feasibility "
            "(rate, delay, energy left) and do not measure lives saved."),
        "quiet_budget": BUDGET,
        "tradeoff_curve": curve,
        "chosen_params": chosen,
        "results": results,
    }
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False,
              indent=1)
    print("\n* = within quiet budget")
    print("wrote", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(run())