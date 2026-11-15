"""docs/1051 feasibility arithmetic for the K_B lever (no worlds run).

Hard rule 2 requires the feasibility triple BEFORE the pre-registration is
filed: effect size vs resolution, floor effect, prior-to-truth distance.  Every
number here is computed from already-persisted bit-exact reproductions; nothing
is estimated in prose.

Inputs
  results/cap1051_precheck.json    additive gap decomposition (G1/G2/G3)
  results/cap1051_g2probe.json     G2 carry vs reset survival
  results/cap1051_bprobe.json      per-life contradiction counts + residuals

Outputs the predicted effect (optimistic and conservative), the paired-binary
MDE at several n, and the hard floor that no observation-based trigger can pass.
"""
from __future__ import annotations

import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "results", "cap1051_feasibility.json")
Z = 1.959963984540054          # two-sided 95%
Z_POWER = 0.8416212335729143   # 80% power


def load(name):
    return json.load(open(os.path.join(ROOT, "results", name), encoding="utf-8"))


def mcnemar_mde(n, discordant_rate, alpha_z=Z):
    """MDE for a paired binary difference at n pairs.

    McNemar: SE = sqrt(b+c)/n.  With discordant rate d = (b+c)/n,
    SE = sqrt(d/n).  MDE(50%) = z*SE ; MDE(80% power) = (z+z_power)*SE.
    """
    se = math.sqrt(discordant_rate / n)
    return {"n": n, "discordant_rate": discordant_rate,
            "se_pp": round(se * 100, 4),
            "mde50_pp": round(alpha_z * se * 100, 4),
            "mde80_pp": round((alpha_z + Z_POWER) * se * 100, 4)}


def run():
    pre = load("cap1051_precheck.json")
    g2p = load("cap1051_g2probe.json")
    bp = load("cap1051_bprobe.json")

    # ---- locate the band3 sparse_8 cells in each artifact
    def find(obj, *keys):
        for k in keys:
            if isinstance(obj, dict) and k in obj:
                obj = obj[k]
            else:
                return None
        return obj

    print("precheck top keys:", list(pre.keys()))
    print("g2probe top keys:", list(g2p.keys()))
    print("bprobe top keys:", list(bp.keys()))

    # ---- G2 counts and the K_B reach, straight from the B probe
    per = bp["per_life"]
    g2 = [r for r in per if r["group"] == "G2"]
    quiet = [r for r in per if r["group"] == "quiet"]
    n_g2 = len(g2)
    reach = {}
    for k in (1, 2, 3):
        # the trigger uses a 100-step sliding window; for K=1 the window is
        # irrelevant, for K>=2 this is an UPPER bound (window expiry can only
        # reduce the count).  Labelled as such.
        reach[k] = {
            "n_g2_lives_with_contra_events_ge_k": sum(
                1 for r in g2 if r["n_post_contra_events"] >= k),
            "n_g2_lives_with_distinct_contra_ids_ge_k": sum(
                1 for r in g2 if r["n_post_distinct_contra_ids"] >= k),
            "n_quiet_lives_with_contra_events_ge_k": sum(
                1 for r in quiet if r["n_post_contra_events"] >= k),
        }

    # ---- hard floor: lives no observation-based trigger can reach
    n_zero_vis = sum(1 for r in g2 if r["n_post_vis_events"] == 0)
    n_subnoise = sum(1 for r in g2 if r["n_post_vis_events"] > 0
                     and r["n_post_contra_events"] == 0)
    floor = {
        "n_g2": n_g2,
        "n_see_nothing_post_switch": n_zero_vis,
        "n_see_only_subnoise_residuals": n_subnoise,
        "n_unreachable_by_any_observation_trigger": n_zero_vis + n_subnoise,
        "frac_unreachable": round((n_zero_vis + n_subnoise) / n_g2, 4),
        "n_reachable_by_B_at_K1": reach[1][
            "n_g2_lives_with_contra_events_ge_k"],
    }

    # ---- G2 save rate under the boundary reset, READ from the artifact
    g2b = g2p["bands"]["band3_arb1045"]["sparse_8"]["G2_missed"]
    n_band = pre["bands"]["band3_arb1045"]["families"]["sparse_8"]["n"]
    g2_carry_alive = g2b["carry_alive"]
    g2_reset_alive = g2b["reset_alive"]
    save_rate = g2_reset_alive - g2_carry_alive
    newly = reach[1]["n_g2_lives_with_contra_events_ge_k"]
    opt_lives = newly * save_rate
    cons_lives = newly * save_rate * 0.5
    pred = {
        "band3_sparse_8_n": n_band,
        "g2_n": g2b["n"],
        "g2_carry_alive": g2_carry_alive, "g2_reset_alive": g2_reset_alive,
        "g2_n_reset_saves": g2b["n_reset_saves"],
        "g2_reset_save_rate": round(save_rate, 4),
        "n_g2_newly_firing_at_KB1": newly,
        "optimistic_lives_saved": round(opt_lives, 4),
        "optimistic_effect_pp": round(opt_lives / n_band * 100, 4),
        "conservative_lives_saved": round(cons_lives, 4),
        "conservative_effect_pp": round(cons_lives / n_band * 100, 4),
        "note": ("upper bounds: assumes a mid-phase fire saves a life as often "
                 "as a boundary reset does, which is optimistic because the "
                 "fire happens later with less energy.  G1 lives may also "
                 "change (earlier fire), sign unknown - not counted here."),
    }

    # ---- resolution: paired-binary MDE at candidate n, under the discordant
    #      rate implied by the predicted effect (b+c ~ effect when c~0)
    d_opt = pred["optimistic_effect_pp"] / 100
    d_cons = pred["conservative_effect_pp"] / 100
    res = {"optimistic_discordant_rate": round(d_opt, 6),
           "conservative_discordant_rate": round(d_cons, 6),
           "optimistic": [mcnemar_mde(n, d_opt) for n in (352, 600, 1000, 1500)],
           "conservative": [mcnemar_mde(n, d_cons)
                            for n in (352, 600, 1000, 1500)]}

    # ---- prior-to-truth distance: is any constant fitted?
    prior = {
        "fitted_constants": 0,
        "reason": ("K_B=1 is the minimal threshold, not a fitted value; "
                   "CONTRA_CLIP=2.0 is the engine's own noise clip and is NOT "
                   "changed.  Quiet-safety is structural (a static world cannot "
                   "displace a known entity) and was verified at 0/352."),
        "residual_gap": {
            "quiet_max_residual": max(
                (r["max_residual_post"] or 0) for r in quiet),
            "g2_contra_min_residual": min(
                (r["max_residual_post"] for r in g2
                 if r["n_post_contra_events"] > 0), default=None),
            "clip": bp["contra_clip"],
        },
        "in_sample_caveat": (
            "the reach counts come from band3, the same band whose gap is being "
            "attacked.  The registered test must use a FRESH band (hard rule 3)."
            "  New band: 5400000-5404499, SINGLE segment, stride 1500, n 1500 "
            "(3 phase blocks of 1500).  Verified unregistered: zero mentions of "
            "any 54xxxxx number in auto-state-agi.md / docs / scripts / configs "
            "before this round.  5300000+5350000 are CONSUMED by docs/1047/1048 "
            "despite the stale 'next free +5300000' note in the state file."),
        "chosen_n": 1500,
        "chosen_n_reason": (
            "at n=1500 MDE80 = 1.0905pp (optimistic discordant rate) and "
            "0.7711pp (conservative), both below the predicted effect "
            "2.2727pp / 1.1364pp.  n=1000 resolves the optimistic case but is "
            "marginal for the conservative one (0.9444pp vs 1.1364pp)."),
    }

    out = {"doc": "docs/1051 feasibility triple (worlds_run=0)",
           "worlds_run": 0,
           "kb_reach": reach, "hard_floor": floor,
           "predicted_effect": pred, "resolution": res,
           "prior_to_truth": prior}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("\n=== K_B reach (G2 n=%d, quiet n=%d) ===" % (n_g2, len(quiet)))
    for k, v in reach.items():
        print(f"  K_B={k}: G2 events>=k {v['n_g2_lives_with_contra_events_ge_k']:3d}"
              f" | G2 distinct>=k {v['n_g2_lives_with_distinct_contra_ids_ge_k']:3d}"
              f" | quiet events>=k {v['n_quiet_lives_with_contra_events_ge_k']:3d}")
    print("\n=== hard floor ===")
    for k, v in floor.items():
        print(f"  {k:46s} {v}")
    print("\n=== predicted effect ===")
    for k, v in pred.items():
        if k != "note":
            print(f"  {k:46s} {v}")
    print("\n=== resolution (paired binary, McNemar) ===")
    for tag in ("optimistic", "conservative"):
        print(f"  {tag}:")
        for r in res[tag]:
            print(f"    n={r['n']:5d} d={r['discordant_rate']:.6f} "
                  f"SE={r['se_pp']:.4f}pp MDE50={r['mde50_pp']:.4f}pp "
                  f"MDE80={r['mde80_pp']:.4f}pp")
    print("\n=== prior-to-truth ===")
    print("  fitted constants:", prior["fitted_constants"])
    print("  residual gap:", prior["residual_gap"])
    print("\nwrote", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(run())