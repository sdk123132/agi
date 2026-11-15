"""1298: R5c vs kb3 (v0.16 K=3) p_body paired comparison (main line).

Reuse 1295 bands 6400100/6400200, three arms (r5c/kb3/v015), 80 seeds/family x 2 families.
Paired per-seed alive diff (r5c - kb3, positive = R5c better) + bootstrap B=10000 (rng 12345).
Zero-drift recheck: r5c/v015 per-family alive totals vs 1295 product. Verdict tree docs/1298.
scripts layer, src/ untouched, zero new band, results/ append-only.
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

OUT = ROOT / "results" / "r5c_vs_kb3_20261115.json"
P1295 = ROOT / "results" / "r5c_pbody_effect_20261115.json"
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


def r5c_override(cfg0):
    return HazardFlagAgent(cfg0, **R5C, certify_constraint=True, **V015)


def job(task):
    band, arm, fam, s = task
    if arm == "v015":
        row = KB.run_life(fam, s, "v015_S", band=band)
    elif arm == "kb3":
        row = KB.run_life(fam, s, "kb3_S", band=band)
    elif arm == "r5c":
        row = KB.run_life(fam, s, "v015_S", band=band, agent_override=r5c_override)
    return {"band": band, "arm": arm, "family": fam, "seed": s, "alive": row["alive"]}


def boot_ci(diffs, seed=12345):
    rng = random.Random(seed)
    n = len(diffs)
    means = sorted(sum(diffs[rng.randrange(n)] for _ in range(n)) / n for _ in range(B_BOOT))
    return [round(means[int(0.025 * B_BOOT)], 5), round(means[int(0.975 * B_BOOT)], 5)]


def main():
    t0 = time.time()
    tasks = [(band, arm, fam, s) for band in BANDS for arm in ["r5c", "kb3", "v015"]
             for fam in FAMS for s in range(N_SEED)]
    with ProcessPoolExecutor(max_workers=4) as ex:
        res = list(ex.map(job, tasks))
    res.sort(key=lambda r: (r["band"], r["arm"], r["family"], r["seed"]))
    idx = {(r["band"], r["arm"], r["family"], r["seed"]): r["alive"] for r in res}
    j1295 = json.loads(P1295.read_text(encoding="utf-8"))["per_band"]
    per_band = {}
    drift = []
    for band in BANDS:
        # zero-drift recheck vs 1295
        for fam in FAMS:
            r5c_tot = sum(idx[(band, "r5c", fam, s)] for s in range(N_SEED))
            v015_tot = sum(idx[(band, "v015", fam, s)] for s in range(N_SEED))
            ref = j1295[str(band)]["per_family"][fam]
            if r5c_tot != ref["alive_r5c"] or v015_tot != ref["alive_v015"]:
                drift.append({"band": band, "fam": fam, "r5c": r5c_tot, "ref_r5c": ref["alive_r5c"],
                              "v015": v015_tot, "ref_v015": ref["alive_v015"]})
        fam_cmp = {}
        all_diffs = []
        for fam in FAMS:
            diffs = [idx[(band, "r5c", fam, s)] - idx[(band, "kb3", fam, s)] for s in range(N_SEED)]
            all_diffs.extend(diffs)
            net = sum(diffs)
            fam_cmp[fam] = {"net_per_80": net, "mean_diff": round(net / N_SEED, 5),
                            "ci95_alive_diff": boot_ci(diffs),
                            "alive_r5c": sum(idx[(band, "r5c", fam, s)] for s in range(N_SEED)),
                            "alive_kb3": sum(idx[(band, "kb3", fam, s)] for s in range(N_SEED)),
                            "alive_v015": sum(idx[(band, "v015", fam, s)] for s in range(N_SEED))}
        net_all = sum(all_diffs)
        both_better = all(fam_cmp[f]["net_per_80"] >= 2 and fam_cmp[f]["ci95_alive_diff"][0] > 0 for f in FAMS)
        both_worse = all(fam_cmp[f]["net_per_80"] <= -2 and fam_cmp[f]["ci95_alive_diff"][1] < 0 for f in FAMS)
        both_equiv = all(abs(fam_cmp[f]["net_per_80"]) < 2 and fam_cmp[f]["ci95_alive_diff"][0] <= 0
                         and fam_cmp[f]["ci95_alive_diff"][1] >= 0 for f in FAMS)
        per_band[str(band)] = {"per_family": fam_cmp, "pooled_net_r5c_minus_kb3": net_all,
                               "pooled_ci95": boot_ci(all_diffs),
                               "both_r5c_better": both_better, "both_kb3_better": both_worse,
                               "both_equivalent": both_equiv}
    if drift:
        verdict = "C5_drift"
    elif all(per_band[str(b)]["both_r5c_better"] for b in BANDS):
        verdict = "C1_r5c_better"
    elif all(per_band[str(b)]["both_kb3_better"] for b in BANDS):
        verdict = "C3_kb3_better"
    elif all(per_band[str(b)]["both_equivalent"] for b in BANDS):
        verdict = "C2_equivalent"
    else:
        verdict = "C4_mixed"
    out = {"probe": "r5c_vs_kb3", "date": "2026-11-15", "docs": "1298/1299",
           "bands": list(BANDS), "n_seed": N_SEED, "families": FAMS, "b_boot": B_BOOT,
           "caliber": "paired alive diff (r5c - kb3, positive=R5c better); CI alive-diff not net-diff; "
                      "config comparison of two adopted artifacts not new variant search",
           "zero_drift_vs_1295": drift, "per_band": per_band, "verdict": verdict,
           "note": "comparison NOT adoption; R5c gain vs v015 already established (1295); "
                   "this decides p_body integration direction (R5c replace kb3 / coexist / keep kb3); "
                   "R5c+KBTrigger multi-inheritance MRO not tested this round",
           "elapsed_s": round(time.time() - t0, 1)}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "drift", len(drift), flush=True)
    for b in BANDS:
        pb = per_band[str(b)]
        print(b, "pooled_net", pb["pooled_net_r5c_minus_kb3"], "ci", pb["pooled_ci95"],
              "r5c_better", pb["both_r5c_better"], "kb3_better", pb["both_kb3_better"],
              "equiv", pb["both_equivalent"], flush=True)
        for f in FAMS:
            fc = pb["per_family"][f]
            print("  ", f, "net", fc["net_per_80"], "ci", fc["ci95_alive_diff"],
                  "r5c", fc["alive_r5c"], "kb3", fc["alive_kb3"], "v015", fc["alive_v015"], flush=True)
    print("wrote", OUT, "elapsed", out["elapsed_s"], flush=True)


if __name__ == "__main__":
    main()