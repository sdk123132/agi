"""1294: R5c six-flag p_body effect independent-band replication (main line).

Two new bands 6400100/6400200, four arms (v015/r5c/r5c_off/kb3), 80 seeds/family x 2 families.
Paired per-seed alive diff (r5c - v015) + bootstrap B=10000 percentile 95% CI (rng seed 12345).
Zero-regression check: r5c_off vs v015 bitwise (default branch not harmed, hard rule 1).
Verdict tree frozen in docs/1294. scripts layer agent_override, src/ untouched, results/ append-only.
"""
from __future__ import annotations
import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)
import sys, json, time, random
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "scripts"))
import kb1052_device as KB
from hazard_flag_agent import HazardFlagAgent

OUT = ROOT / "results" / "r5c_pbody_effect_20261115.json"
BANDS = (6_400_100, 6_400_200)
FAMS = ["sparse_8", "sparse_short6"]
N_SEED = 80
B_BOOT = 10000
V015 = KB.V015
_OFF = dict(p1_f1=False, p1_f2_snap=False, p1_f2_reject=False, p1_f3=False,
            v3_r1=False, v3_f3=False, v3_f3_mode="hi", v3_r3=False,
            v8_haz_snap=False, v8_chaos_rest=False, v3_r5=False, v3_r5_mode="clamp")
R5C = dict(_OFF, p1_f1=True, p1_f2_snap=True, p1_f2_reject=True, v3_r3=True,
           v8_haz_snap=True, v3_r5=True, v3_r5_mode="rest")
FIELDS = ["alive", "steps", "meals_total", "energy_end", "coverage_end", "discovered",
          "integrity_end", "first_meal_step", "blocks"]


def make_override(flags, certify):
    def ov(cfg0):
        return HazardFlagAgent(cfg0, **flags, certify_constraint=certify, **V015)
    return ov


def job(task):
    band, arm, fam, s = task
    if arm == "v015":
        row = KB.run_life(fam, s, "v015_S", band=band)
    elif arm == "kb3":
        row = KB.run_life(fam, s, "kb3_S", band=band)
    elif arm == "r5c_off":
        row = KB.run_life(fam, s, "v015_S", band=band, agent_override=make_override(_OFF, False))
    elif arm == "r5c":
        row = KB.run_life(fam, s, "v015_S", band=band, agent_override=make_override(R5C, True))
    return {"band": band, "arm": arm, "family": fam, "seed": s,
            "alive": row["alive"], "row": {kk: row.get(kk) for kk in FIELDS}}


def boot_ci(diffs, seed=12345):
    rng = random.Random(seed)
    n = len(diffs)
    means = []
    for _ in range(B_BOOT):
        s = sum(diffs[rng.randrange(n)] for _ in range(n)) / n
        means.append(s)
    means.sort()
    lo = means[int(0.025 * B_BOOT)]; hi = means[int(0.975 * B_BOOT)]
    return [round(lo, 5), round(hi, 5)]


def main():
    t0 = time.time()
    tasks = [(band, arm, fam, s) for band in BANDS for arm in ["v015", "r5c", "r5c_off", "kb3"]
             for fam in FAMS for s in range(N_SEED)]
    with ProcessPoolExecutor(max_workers=4) as ex:
        res = list(ex.map(job, tasks))
    # deterministic reduce: sort by (band, arm, family, seed)
    res.sort(key=lambda r: (r["band"], r["arm"], r["family"], r["seed"]))
    idx = {(r["band"], r["arm"], r["family"], r["seed"]): r for r in res}
    per_band = {}
    for band in BANDS:
        # zero regression: r5c_off vs v015 bitwise
        mism = []
        for fam in FAMS:
            for s in range(N_SEED):
                a = idx[(band, "r5c_off", fam, s)]["row"]; b = idx[(band, "v015", fam, s)]["row"]
                for kk in FIELDS:
                    if a.get(kk) != b.get(kk):
                        mism.append({"fam": fam, "s": s, "field": kk})
        # paired alive diff r5c - v015 per family
        fam_diff = {}
        all_diffs = []
        for fam in FAMS:
            diffs = [idx[(band, "r5c", fam, s)]["alive"] - idx[(band, "v015", fam, s)]["alive"]
                     for s in range(N_SEED)]
            all_diffs.extend(diffs)
            net = sum(diffs)
            ci = boot_ci(diffs)
            fam_diff[fam] = {"net_per_80": net, "mean_diff": round(net / N_SEED, 5),
                             "ci95_alive_diff": ci,
                             "alive_r5c": sum(idx[(band, "r5c", fam, s)]["alive"] for s in range(N_SEED)),
                             "alive_v015": sum(idx[(band, "v015", fam, s)]["alive"] for s in range(N_SEED))}
        net_all = sum(all_diffs)
        ci_all = boot_ci(all_diffs)
        gain_ok = (net_all >= 2 and ci_all[0] > 0)  # net>=+2/80 pooled? use per-family below
        # per-family gain criterion: both families net>=+2 and ci lo>0
        both_gain = all(fam_diff[f]["net_per_80"] >= 2 and fam_diff[f]["ci95_alive_diff"][0] > 0
                        for f in FAMS)
        any_gain = any(fam_diff[f]["net_per_80"] >= 2 and fam_diff[f]["ci95_alive_diff"][0] > 0
                       for f in FAMS)
        per_band[str(band)] = {"zero_regression_mismatches": len(mism), "mism_sample": mism[:5],
                               "per_family": fam_diff,
                               "pooled_net": net_all, "pooled_ci95": ci_all,
                               "both_family_gain": both_gain, "any_family_gain": any_gain}
    # overall verdict
    reg = any(per_band[str(b)]["zero_regression_mismatches"] > 0 for b in BANDS)
    gains = [per_band[str(b)]["both_family_gain"] for b in BANDS]
    anys = [per_band[str(b)]["any_family_gain"] for b in BANDS]
    if reg:
        verdict = "E4_regression"
    elif all(gains):
        verdict = "E1_gain_replicated"
    elif any(gains) or (anys[0] != anys[1]):
        verdict = "E2_gain_single_band"
    else:
        # check harm
        harm = all(per_band[str(b)]["pooled_net"] <= -2 and per_band[str(b)]["pooled_ci95"][1] < 0
                   for b in BANDS)
        verdict = "E5_harm" if harm else "E3_no_gain"
    out = {"probe": "r5c_pbody_effect", "date": "2026-11-15", "docs": "1294/1295",
           "bands": list(BANDS), "n_seed": N_SEED, "families": FAMS, "b_boot": B_BOOT,
           "caliber": "paired alive diff (r5c - v015, positive=favorable); CI is alive-diff not net-diff; "
                      "headroom constructive (v015 baseline non-ceiling, no oracle arm per docs/1045/1046)",
           "per_band": per_band, "verdict": verdict,
           "note": "effect round NOT adoption; adoption needs separate prereg + hard rule 1 full; "
                   "R5c cross-device migration of adopted artifact not new variant search",
           "elapsed_s": round(time.time() - t0, 1)}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, flush=True)
    for b in BANDS:
        pb = per_band[str(b)]
        print(b, "reg_mism", pb["zero_regression_mismatches"], "pooled_net", pb["pooled_net"],
              "ci", pb["pooled_ci95"], "both_gain", pb["both_family_gain"], flush=True)
        for f in FAMS:
            fd = pb["per_family"][f]
            print("  ", f, "net", fd["net_per_80"], "ci", fd["ci95_alive_diff"],
                  "r5c", fd["alive_r5c"], "v015", fd["alive_v015"], flush=True)
    print("wrote", OUT, "elapsed", out["elapsed_s"], flush=True)


if __name__ == "__main__":
    main()