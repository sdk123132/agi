"""docs/1025 doccheck: every decimal in the result document, checked against
the artifacts it claims to summarize. Nothing hand-typed passes unverified.

Each check is (location in docs/1025, value the doc prints, value recomputed
from results/rhoprior1024_*.json). A check passes when the recomputed value
rounded to the doc's printed precision equals the printed value. r1 artifacts
are authoritative (this round has no r1->r2 event; see docs/1025 §1).

Run: .venv/Scripts/python.exe scripts/rhoprior1024_doccheck.py
"""
import sys, json
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")


def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


P = load("results/rhoprior1024_probe.json")
D = load("results/rhoprior1024_dose.json")
B0 = load("results/rhoprior1024_stageB_off0_r1.json")
B4 = load("results/rhoprior1024_stageB_off4200000_r1.json")
BR = load("results/rhoprior1024_stageB_off0_r1_rerun.json")
J = load("results/rhoprior1024_judgement.json")

checks = []


def chk(loc, printed, actual, nd=4):
    if isinstance(printed, str) or isinstance(actual, str):
        ok = str(printed) == str(actual)
    else:
        ok = (actual is not None
              and round(float(actual), nd) == round(float(printed), nd))
    checks.append((loc, printed, actual, ok))


def rate(doc, cond, arm):
    pc = doc["per_cond"][cond]
    return pc[arm]["surv"] / pc[arm]["n"]


# ---- §1 execution facts ---------------------------------------------------
chk("§1 probe lives", 180, len(P["rows"]) * 3, 0)
chk("§1 dose tasks x runs", 80, len(D["rows"]) * 4, 0)
chk("§1 stageB reg lives", 3920, len(B0["per_life"]), 0)
chk("§1 stageB blind lives", 4320, len(B4["per_life"]), 0)
chk("§1 rerun lives", 3920, len(BR["per_life"]), 0)
# ---- §2.1 device gates ----------------------------------------------------
chk("§2.1 D2 min calls", 28, min(r["arms"]["hf_pos"]["n_field_calls"]
                                 for r in P["rows"]), 0)
chk("§2.1 D2 max calls", 234, max(r["arms"]["hf_pos"]["n_field_calls"]
                                  for r in P["rows"]), 0)
cfd = [r["cfd"] for r in D["rows"]]
chk("§2.1 D3 cand steps", 2749, sum(c["n_cand_steps"] for c in cfd), 0)
chk("§2.1 D3 all-no-ev", 2645, sum(c["n_all_no_ev"] for c in cfd), 0)
chk("§2.1 D3 pos flips", 1321, sum(c["n_pos_flip_allnoev"] for c in cfd), 0)
chk("§2.1 D3 flip frac", 0.499,
    sum(c["n_pos_flip_allnoev"] for c in cfd)
    / sum(c["n_all_no_ev"] for c in cfd), 3)
chk("§2.1 D3 mirror flips", 499,
    sum(c.get("n_mirror_flip_allnoev", 0) for c in cfd), 0)
chk("§2.1 D3 mirror frac", 0.189,
    sum(c.get("n_mirror_flip_allnoev", 0) for c in cfd)
    / sum(c["n_all_no_ev"] for c in cfd), 3)
chk("§2.1 D5 n vals", 16784, sum(c["n_prior_vals"] for c in cfd), 0)
chk("§2.1 D5 min", 0.006969, min(c["prior_min"] for c in cfd if c["n_prior_vals"]), 6)
chk("§2.1 D5 max", 0.048193, max(c["prior_max"] for c in cfd if c["n_prior_vals"]), 6)
# ---- §2.2 G1 --------------------------------------------------------------
for c, v in (("clean", 7), ("p_resource_layout", 13), ("p_vision", 20)):
    chk(f"§2.2 G1 {c}", v, P["G1"]["lives_differing"][c], 0)
chk("§2.2 G1 total", 40, P["G1"]["total_differing"], 0)
fds = [r["diffs"]["hf_pos"]["first_diff_step"] for r in P["rows"]
       if r["diffs"]["hf_pos"]["differs"]]
chk("§2.2 first diff min", 9, min(fds), 0)
chk("§2.2 first diff med", 69.5, sorted(fds)[len(fds) // 2 - 1] * 0.5
    + sorted(fds)[len(fds) // 2] * 0.5, 1)
chk("§2.2 first diff max", 275, max(fds), 0)
chk("§2.2 mirror layout 14/20", 14, P["G1"]["mirror_differing"]["p_resource_layout"], 0)
# ---- §2.3 G2 --------------------------------------------------------------
chk("§2.3 G2 layout", 13, D["G2"]["lives_differing"], 0)
chk("§2.3 G2 mirror", 14, D["G2"]["mirror_lives_differing"], 0)
# ---- §3.1 registered band table -------------------------------------------
for arm, col in (("v014", "v014"), ("hf", "hf"), ("hf_pos", "hf_pos"),
                 ("hf_pos_mirror", "hf_pos_mirror"), ("fullinfo", "fullinfo")):
    for c in CONDS:
        printed = {(("clean", "v014")): 0.9750}.get((c, col))
        # printed values from docs/1025 §3.1
        REG = {
            "clean": {"v014": .9750, "hf": .9625, "hf_pos": .9750,
                      "hf_pos_mirror": .9625, "fullinfo": .9750},
            "p_resource_layout": {"v014": .5125, "hf": .6250, "hf_pos": .5750,
                                  "hf_pos_mirror": .5750, "fullinfo": .6625},
            "p_dynamics": {"v014": .8000, "hf": .7750, "hf_pos": .7750,
                           "hf_pos_mirror": .7875, "fullinfo": .6750},
            "p_vision": {"v014": .8500, "hf": .9000, "hf_pos": .8125,
                         "hf_pos_mirror": .8750, "fullinfo": .9875},
            "p_hazard": {"v014": .3875, "hf": .3000, "hf_pos": .3000,
                         "hf_pos_mirror": .3000, "fullinfo": .5125},
            "p_body": {"v014": .0375, "hf": .2875, "hf_pos": .3000,
                       "hf_pos_mirror": .3250, "fullinfo": .4625},
            "p_scarcity": {"v014": 0.0, "hf": 0.0, "hf_pos": 0.0,
                           "hf_pos_mirror": 0.0, "fullinfo": 0.0},
        }[c][col]
        chk(f"§3.1 {c} {col}", REG, rate(B0, c, col))
REG_SUMS = {"v014": 3.5625, "hf": 3.8500, "hf_pos": 3.7375,
            "hf_pos_mirror": 3.8250, "fullinfo": 4.2750, "v011": 3.0125}
for a, v in REG_SUMS.items():
    chk(f"§3.1 SUM {a}", v, B0["sums"][a])
# ---- §3.2 blind band table -------------------------------------------------
BLIND = {
    "clean": {"v014": .9125, "hf": .9500, "hf_pos": .9500,
              "hf_pos_mirror": .9500, "fullinfo": .9500},
    "p_resource_layout": {"v014": .4458, "hf": .5000, "hf_pos": .4625,
                          "hf_pos_mirror": .4833, "fullinfo": .6042},
    "p_dynamics": {"v014": .7750, "hf": .8000, "hf_pos": .7500,
                   "hf_pos_mirror": .8250, "fullinfo": .6625},
    "p_vision": {"v014": .8250, "hf": .8750, "hf_pos": .8000,
                 "hf_pos_mirror": .8125, "fullinfo": .9750},
    "p_hazard": {"v014": .2625, "hf": .3375, "hf_pos": .3000,
                 "hf_pos_mirror": .3125, "fullinfo": .4125},
    "p_body": {"v014": .0375, "hf": .3125, "hf_pos": .3500,
               "hf_pos_mirror": .3250, "fullinfo": .4750},
    "p_scarcity": {"v014": 0.0, "hf": 0.0, "hf_pos": 0.0,
                   "hf_pos_mirror": 0.0, "fullinfo": 0.0},
}
for col in ("v014", "hf", "hf_pos", "hf_pos_mirror", "fullinfo"):
    for c in CONDS:
        chk(f"§3.2 {c} {col}", BLIND[c][col], rate(B4, c, col))
BLIND_SUMS = {"v014": 3.2583, "hf": 3.7750, "hf_pos": 3.6125,
              "hf_pos_mirror": 3.7083, "fullinfo": 4.0792}
for a, v in BLIND_SUMS.items():
    chk(f"§3.2 SUM {a}", v, B4["sums"][a])
# ---- §3 paired counts ------------------------------------------------------
chk("§3 layout reg wins/losses", "3/7",
    f"{B0['stats_vs_hf']['hf_pos']['p_resource_layout']['b_arm_wins']}"
    f"/{B0['stats_vs_hf']['hf_pos']['p_resource_layout']['c_hf_wins']}")
chk("§3 layout blind wins/losses", "15/24",
    f"{B4['stats_vs_hf']['hf_pos']['p_resource_layout']['b_arm_wins']}"
    f"/{B4['stats_vs_hf']['hf_pos']['p_resource_layout']['c_hf_wins']}")
chk("§3 vision reg wins/losses", "1/8",
    f"{B0['stats_vs_hf']['hf_pos']['p_vision']['b_arm_wins']}"
    f"/{B0['stats_vs_hf']['hf_pos']['p_vision']['c_hf_wins']}")
chk("§3 vision blind wins/losses", "5/11",
    f"{B4['stats_vs_hf']['hf_pos']['p_vision']['b_arm_wins']}"
    f"/{B4['stats_vs_hf']['hf_pos']['p_vision']['c_hf_wins']}")
# ---- §4 gate readings ------------------------------------------------------
chk("§4 C0 spawn max", 33, B0["apparatus"]["max_spawn_leg_cells"], 0)
chk("§4 C1 reg delta", -0.1125,
    float(Fraction(J["per_arm"]["hf_pos"]["exact_band_delta_sum"]["registered"]
                   .replace("u", "/"))), 4)
chk("§4 C1 blind delta", -0.1625,
    float(Fraction(J["per_arm"]["hf_pos"]["exact_band_delta_sum"]["plus4200000"]
                   .replace("u", "/"))), 4)
chk("§4 C1 reg CI lo", -0.2625,
    J["per_arm"]["hf_pos"]["band_boot_ci_lo"]["registered"])
chk("§4 C1 blind CI lo", -0.3167,
    J["per_arm"]["hf_pos"]["band_boot_ci_lo"]["plus4200000"])
chk("§4 C2 reg", -0.05,
    float(Fraction(J["per_arm"]["hf_pos"]["exact_layout_delta"]["registered"]
                   .replace("u", "/"))), 4)
chk("§4 C2 blind", -0.0375,
    float(Fraction(J["per_arm"]["hf_pos"]["exact_layout_delta"]["plus4200000"]
                   .replace("u", "/"))), 4)
chk("§4 C3 reg", -0.0875,
    float(Fraction(J["per_arm"]["hf_pos"]["exact_vision_delta"]["registered"]
                   .replace("u", "/"))), 4)
chk("§4 C3 blind", -0.0750,
    float(Fraction(J["per_arm"]["hf_pos"]["exact_vision_delta"]["plus4200000"]
                   .replace("u", "/"))), 4)
c4 = J["C4"]["hf_pos"]
chk("§4 C4 ratio", 0.8702, c4["ratio_of_ratios"])
chk("§4 C4 hf disc/move", 0.1112, c4["hf_disc_per_move_explore"])
chk("§4 C4 pos disc/move", 0.0968, c4["arm_disc_per_move_explore"])
chk("§4 C4 hf worse pct", 12.98, (1 - c4["ratio_of_ratios"]) * 100, 2)
chk("§4 C4 move reduction", -0.7208, c4["moves_explore_reduction"])
chk("§4 C4 disc loss", 0.5833, c4["discovered_loss"])
chk("§4 C6 mirror reg", -0.05,
    float(Fraction(J["per_arm"]["hf_pos_mirror"]["exact_layout_delta"]
                   ["registered"].replace("u", "/"))), 4)
chk("§4 C6 mirror blind", -0.0167,
    float(Fraction(J["per_arm"]["hf_pos_mirror"]["exact_layout_delta"]
                   ["plus4200000"].replace("u", "/"))), 4)
for n, doc in (("registered", B0), ("plus4200000", B4)):
    chk(f"§4 C7 {n} differing", 0,
        doc["identity"]["C7_fullinfo_pos_vs_fullinfo"]["n_differing"], 0)
chk("§4 C7 n total", 1280,
    B0["identity"]["C7_fullinfo_pos_vs_fullinfo"]["n"]
    + B4["identity"]["C7_fullinfo_pos_vs_fullinfo"]["n"], 0)
chk("§4 harvest ref", 0.3558, c4["harvest_leg_reference_disc_per_move"])
chk("§4 hf explore pooled", 0.1188,
    c4["hf_explore_leg_pooled_disc_per_move_registered"])
chk("§4 smoke match", 13, J["C0"]["new_arm_smoke"]["probe_layout_differing_lives"], 0)
chk("§4 smoke stageb", 13, J["C0"]["new_arm_smoke"]["stageb_layout_differing_lives"], 0)
chk("§4 rerun mismatched", 0, J["C0"]["rerun_n_mismatched_fields"], 0)
# ---- §6 mirror band-sum deltas --------------------------------------------
chk("§6 mirror delta reg", -0.0250, B0["sums"]["hf_pos_mirror"] - B0["sums"]["hf"])
chk("§6 mirror delta blind", -0.0667, B4["sums"]["hf_pos_mirror"] - B4["sums"]["hf"])
chk("§6 pos delta reg", -0.1125, B0["sums"]["hf_pos"] - B0["sums"]["hf"])
chk("§6 pos delta blind", -0.1625, B4["sums"]["hf_pos"] - B4["sums"]["hf"])
# ---- §1 elapsed seconds (1 decimal) ----------------------------------------
chk("§1 probe s", 3.4, P["seconds"], 1)
chk("§1 dose s", 1.9, D["seconds"], 1)
chk("§1 reg s", 62.2, B0["elapsed_s"], 1)
chk("§1 blind s", 67.0, B4["elapsed_s"], 1)

bad = [c for c in checks if not c[3]]
print(f"docs/1025 doccheck: {len(checks)} checks, {len(bad)} failed")
for loc, printed, actual, ok in checks:
    print(f"  {'OK  ' if ok else 'FAIL'} {loc}: doc={printed} artifact={actual}")
if bad:
    sys.exit(1)
print("verdict: all numbers hit artifacts")
