"""docs/1026 section 10-S1: offline headroom check for direction (2).

p_body headroom = oracle - v0.15, paired per seed, from EXISTING archives
(no new worlds). Evaluable bands = those whose archive carries an oracle arm
with per-life rows:
  off0 / off3700000 / off3800000  (results/harvest_first_confirm_off*.json,
      docs/1019; v0.15 proxy = the harvest_first arm, same explicit config)
Not evaluable (no oracle arm in archive): off3900000 (hf1020_path_r2_off3900000)
and off4100000 (hf_adop1022_band_r1) -> declared oracle_per_life_not_archived.

Pre-registered reading rule (docs/1026 section 10): room at band b iff
  diff_rate = Fraction(diff, 80) >= Fraction(5, 100)  AND  bootstrap CI low > 0
  (B=10000, random.Random(20261112), paired, percentile sorted[int(round(q*(B-1)))]).
ALL evaluable bands fail -> direction 2 = no_room_closed;
any evaluable band passes -> room_open_but_undercovered.

Run: .venv/Scripts/python.exe scripts/enum1026_s1_headroom.py
"""
import sys, json
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.enum1026_judge import paired_bootstrap, frac_str

BANDS = [
    ("0_registered", "results/harvest_first_confirm_off0.json",
     "harvest_first", "oracle"),
    ("off3700000", "results/harvest_first_confirm_off3700000.json",
     "harvest_first", "oracle"),
    ("off3800000", "results/harvest_first_confirm_off3800000.json",
     "harvest_first", "oracle"),
    ("off3900000", "results/hf1020_path_r2_off3900000.json",
     "harvest_first", None),
    ("off4100000", "results/hf_adop1022_band_r1.json", "v015", None),
]


def band_check(name, path, hf_arm, oracle_arm):
    d = json.loads((ROOT / path).read_text(encoding="utf-8"))
    rows = [r for r in (d.get("per_life") or d.get("seed_rows"))
            if r["cond"] == "p_body"]
    hf = {r["seed"]: r["surv"] for r in rows if r["arm"] == hf_arm}
    if oracle_arm is None:
        return {"band": name, "archive": path,
                "v015_proxy_arm": hf_arm, "v015_pbody_surv": sum(hf.values()),
                "evaluable": False,
                "reason": "oracle_per_life_not_archived"}
    oc = {r["seed"]: r["surv"] for r in rows if r["arm"] == oracle_arm}
    assert set(hf) == set(oc) and len(hf) == 80, (name, len(hf), len(oc))
    seeds = sorted(hf)
    diffs = [oc[s] - hf[s] for s in seeds]
    point = Fraction(sum(diffs), 80)
    lo, hi = paired_bootstrap(diffs, 80)
    room = bool(point >= Fraction(5, 100) and lo > 0)
    up = sum(1 for x in diffs if x == 1)
    down = sum(1 for x in diffs if x == -1)
    return {"band": name, "archive": path, "evaluable": True,
            "n": 80, "oracle_surv": sum(oc.values()),
            "v015_pbody_surv": sum(hf.values()),
            "diff_frac": frac_str(point), "diff_float": float(point),
            "ci95_low_frac": frac_str(lo), "ci95_high_frac": frac_str(hi),
            "ci95_low_float": float(lo), "ci95_high_float": float(hi),
            "paired_up": up, "paired_down": down,
            "room_ge5pp_and_ci_low_gt0": room,
            "room_float": (sum(diffs) / 80 >= 0.05) and (float(lo) > 0)}


def main():
    res = [band_check(*b) for b in BANDS]
    evaluable = [r for r in res if r["evaluable"]]
    n_room = sum(1 for r in evaluable if r["room_ge5pp_and_ci_low_gt0"])
    if evaluable and n_room == 0:
        verdict = "no_room_closed"
    elif n_room > 0:
        verdict = "room_open_but_undercovered"
    else:
        verdict = "not_evaluable"
    out = {"doc": "docs/1026", "mode": "s1_headroom_offline",
           "target": "direction 2 p_body end-stage budget lever, hard rule 10",
           "bands": res, "n_evaluable": len(evaluable),
           "n_room": n_room, "verdict": verdict,
           "declarations": [
               "zero new worlds; archives only (docs/1026 section 10)",
               "off3900000/off4100000 archives carry no oracle arm",
               "v0.15 proxy = harvest_first arm (identical explicit config, "
               "docs/1019 archive lineage, bitwise-verified by enum1026 C0a)",
           ]}
    (ROOT / "results/enum1026_s1_headroom.json").write_text(
        json.dumps(out, indent=1), encoding="utf-8")
    for r in res:
        if r["evaluable"]:
            print(f"{r['band']}: oracle {r['oracle_surv']}/80 - v0.15 "
                  f"{r['v015_pbody_surv']}/80 = {r['diff_frac']} "
                  f"CI[{r['ci95_low_frac']},{r['ci95_high_frac']}] "
                  f"room={r['room_ge5pp_and_ci_low_gt0']}")
        else:
            print(f"{r['band']}: not evaluable ({r['reason']}); v0.15 "
                  f"{r['v015_pbody_surv']}/80")
    print("S1 verdict:", verdict)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
