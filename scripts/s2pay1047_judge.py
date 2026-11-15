"""docs/1047 gate judge: P0 / protocol consistency (5.1, five products incl
the P0.13 rerun vs the 1041 device) / T band-local gate (5.4) / M five-band
pooled merge (5.2, headline = sparse_8 family; short6 five-band recorded
descriptively, the docs/1042 four-band verdict untouched) / H heterogeneity
quantification (1, descriptive, Cochran Q + I2, df=4) / ST stratified
sensitivity formal readout (1, equal band weights, no gate) / S1 secondary
(5.5, no gate, five points side by side) / sign table (descriptive) /
quantitative boundary (5.3, updated residual bill) / commitment-vs-achieved
accounting.

All threshold comparisons use fractions.Fraction on 4-decimal-rounded CI
endpoints (docs/1021 lesson 3); float readings are recorded alongside and the
verdict uses only the rational reading.  Bootstrap: paired over seeds,
B=10000, numpy.random.default_rng(20261113), percentile convention of
docs/1022 s5 (lo = sorted[int(round(0.025*(B-1)))], hi = 0.975 analogue);
resampling generated in fixed 2000-rep chunks (docs/1033 convention).

rng consumption order is FROZEN in docs/1047 s5: band Q1 (sparse_8, short6),
band oracle-v015 (both), band oracle-v014 (both), band meals (both), pooled
alive (both), pooled meals (both), stratified alive (both; within each chunk
the bands are drawn in ascending band_start order).  The H readout consumes
no rng (point estimates only).

Verdict word table is FROZEN in docs/1047 s8 (five words, headline anchored
to the sparse_8 family per the task authorization): P0 failure maps to
apparatus_not_ready (failure detail in JSON), protocol-consistency failure to
protocol_mismatch_halted (merge aborted, no pooled numbers), and the merged
words advantage_established_pooled / advantage_refuted_pooled_sparse8 /
advantage_undecided_bound_quantified with the priority
established > refuted > undecided on the sparse_8 five-band CI.  The
advantage_refuted_pooled_sparse8 word is the reserved reversal word (docs/1042
lesson); short6's docs/1042 four-band advantage_established is a different
pool and is never re-judged here.

output: results/s2pay1047_judgement.json
usage: .venv/Scripts/python.exe scripts/s2pay1047_judge.py --pytest-exit <int>
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from fractions import Fraction

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, "results", "s2pay1047_main.json")
C0 = os.path.join(ROOT, "results", "s2pay1047_c0.json")
SMOKE = os.path.join(ROOT, "results", "s2pay1047_smoke.json")
M_1031 = os.path.join(ROOT, "results", "s2formal1028_main_r2.json")
J_1031 = os.path.join(ROOT, "results", "s2formal1028_judgement.json")
M_1034 = os.path.join(ROOT, "results", "s2hp1033_main_r2.json")
J_1034 = os.path.join(ROOT, "results", "s2hp1033_judgement.json")
M_1037 = os.path.join(ROOT, "results", "s2arb1037_main.json")
J_1037 = os.path.join(ROOT, "results", "s2arb1037_judgement_r2.json")
M_1041 = os.path.join(ROOT, "results", "s2pay1041_main.json")
J_1041 = os.path.join(ROOT, "results", "s2pay1041_judgement.json")
PREREG_1028 = os.path.join(ROOT, "docs",
                           "1028_预注册_S2首次正式测量_主线v015v014在相位替换漂移下的存活与适应空间.md")
PREREG_1033 = os.path.join(ROOT, "docs",
                           "1033_预注册_S2高功效复测_v015v014漂移差分辨率提升_reset臂_适应空间复核.md")
PREREG_1037 = os.path.join(
    ROOT, "docs",
    "1037_预注册_S2第三带仲裁_三带合并池化判据冻结_跨带符号稳定性与定量边界.md")
PREREG_1041 = os.path.join(
    ROOT, "docs",
    "1041_预注册_S2功效支付轮_四带合并批量新带_stopping规则预先承诺_可分配上限降级承诺.md")
PREREG_SELF = os.path.join(
    ROOT, "docs",
    "1047_预注册_S2功效支付收官轮_sparse8残余账单_五带池化判据_stopping规则预先承诺_可分配上限降级承诺.md")
CALIB = os.path.join(ROOT, "results", "s2pay1047_calibrate.json")
OUT = os.path.join(ROOT, "results", "s2pay1047_judgement.json")

FAMILIES = ["sparse_8", "sparse_short6"]
HEADLINE_FAMILY = "sparse_8"
SEEDS = 352
BOOT = 10000
CHUNK = 2000
RNG_SEED = 20261113
RESOLUTION = Fraction(1, 25)     # docs/1028 s6 convention, cross-round comparability
HEADROOM = Fraction(1, 20)       # floor clause (docs/1047 s5.6)
BANDS = [("1031_2163000", 2_163_000), ("1034_2170000", 2_170_000),
         ("1037_2180000", 2_180_000), ("1041_2182200", 2_182_200),
         ("1047_5300000", 5_300_000)]


def boot_ci(diffs: np.ndarray, rng: np.random.Generator) -> dict:
    n = len(diffs)
    means = []
    for _ in range(0, BOOT, CHUNK):
        b = min(CHUNK, BOOT - len(means))
        idx = rng.integers(0, n, size=(b, n))
        means.extend(diffs[idx].mean(axis=1).tolist())
    s = np.sort(np.array(means))
    lo = float(s[int(round(0.025 * (BOOT - 1)))])
    hi = float(s[int(round(0.975 * (BOOT - 1)))])
    lo4, hi4 = round(lo, 4), round(hi, 4)
    blocks = [round(float(diffs[i:i + 8].mean()), 4) for i in range(0, n, 8)]
    mean4 = round(float(diffs.mean()), 4)
    return {"mean": mean4,
            "mean_fraction": str(Fraction(str(mean4))),
            "ci95_float": [lo, hi],
            "ci95": [lo4, hi4],
            "ci95_fraction": [str(Fraction(str(lo4))), str(Fraction(str(hi4)))],
            "ci95_halfwidth": round((hi4 - lo4) / 2.0, 4),
            "n": n,
            "blocks": len(blocks), "block_values": blocks}


def strat_boot_ci(vecs: list, rng: np.random.Generator) -> dict:
    """Equal band weights (docs/1047 s1 ST: the frozen weight choice, five
    bands), band level resampling, chunked; within each chunk bands are drawn
    in ascending band_start order (rng order frozen in docs/1047 s5 item 7)."""
    K = len(vecs)
    means = []
    for _ in range(0, BOOT, CHUNK):
        b = min(CHUNK, BOOT - len(means))
        total = None
        for v in vecs:
            idx = rng.integers(0, len(v), size=(b, len(v)))
            m = v[idx].mean(axis=1)
            total = m if total is None else total + m
        means.extend((total / K).tolist())
    s = np.sort(np.array(means))
    lo = float(s[int(round(0.025 * (BOOT - 1)))])
    hi = float(s[int(round(0.975 * (BOOT - 1)))])
    point = float(sum(v.mean() for v in vecs) / K)
    return {"mean": round(point, 4),
            "ci95": [round(lo, 4), round(hi, 4)],
            "weights": "equal band weights (1/5 each)",
            "note": "formal readout without gate (docs/1047 s1 ST); "
                    "n-proportional weighting is identical to pooling by "
                    "construction and is not a separate readout"}


def frac(x) -> Fraction:
    return Fraction(str(x))


def gate_word(lo4: float, hi4: float) -> str:
    lo, hi = frac(lo4), frac(hi4)
    if lo > 0:
        return "positive"
    if hi < 0:
        return "negative"
    return "undecided"


def diff_vec_from(path: str, fam: str, cells=("v015_S", "v014_S"),
                  field: str = "alive") -> np.ndarray:
    d = json.load(open(path, encoding="utf-8"))
    idx = {}
    for r in d["seed_rows"]:
        if r["family"] == fam and r["cell"] in cells:
            idx.setdefault(r["seed"], {})[r["cell"]] = r[field]
    seeds = sorted(idx)
    assert len(seeds) == len(idx), f"pairing broken in {path} {fam}"
    if field == "alive":
        return np.array([int(bool(idx[s][cells[0]])) - int(bool(idx[s][cells[1]]))
                         for s in seeds], dtype=float)
    return np.array([float(idx[s][cells[0]]) - float(idx[s][cells[1]])
                     for s in seeds], dtype=float)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pytest-exit", type=int, default=1)
    args = ap.parse_args()
    rng = np.random.default_rng(RNG_SEED)

    main_doc = json.load(open(MAIN, encoding="utf-8"))
    c0 = json.load(open(C0, encoding="utf-8"))
    smoke = json.load(open(SMOKE, encoding="utf-8"))
    rows = main_doc["seed_rows"]
    index = {(r["family"], r["seed"], r["cell"]): r for r in rows}

    # P0.8 oracle faithfulness: computed here, not assumed (docs/1031 s8 lesson)
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    sys.path.insert(0, ROOT)
    sys.path.insert(0, os.path.join(ROOT, "src"))
    from scripts.curiosity_exploration import _PLAN  # noqa: E402
    _PLAN[0] = True
    import s2pay1047_device as D
    of = D.oracle_faithfulness()

    # ---------------- P0 ----------------
    lc = main_doc["leak_checks"]
    p0_leaks = {k: lc[k] for k in ("L1_schedule_hidden", "L2_mirror_per_switch",
                                   "L3_obs_fields_pinned", "L4_rerun_bit_identical",
                                   "L5_info_keys_clean", "L6_first100_digest_identical",
                                   "L7_generator_fidelity")}
    leaks_pass = all(p0_leaks.values())
    wiring_pass = (main_doc["wiring"]["blocks_v015_S_total"] > 0
                   and main_doc["wiring"]["blocks_v014_S_total"] == 0)
    legality_pass = not main_doc["life_legality_bad"]
    spawn_pass = bool(main_doc["spawn_pairing_ok"])
    c0_pass = bool(c0["pass"])
    smoke_pass = bool(smoke["pass"])
    pytest_pass = args.pytest_exit == 0
    p0 = {"leaks": p0_leaks, "leaks_pass": leaks_pass,
          "oracle_faithful": bool(of["pass"]),
          "oracle_faithfulness": {"checked": of["checked"],
                                  "mismatch_count": len(of["mismatches"])},
          "wiring": main_doc["wiring"], "wiring_pass": wiring_pass,
          "life_legality_pass": legality_pass,
          "spawn_pairing_pass": spawn_pass,
          "smoke_pass": smoke_pass,
          "C0a_v014_pass": c0["C0a_v014"]["pass"],
          "C0b_v015_pass": c0["C0b_v015"]["pass"],
          "C0c_v011_pass": c0["C0c_v011"]["pass"],
          "C0d_pytest_exit": args.pytest_exit, "C0d_pytest_pass": pytest_pass,
          "c0_pass": c0_pass}
    p0_pass = (leaks_pass and wiring_pass and legality_pass and spawn_pass
               and c0_pass and smoke_pass and pytest_pass)
    # docs/1047 s4/s8: this round's frozen word table maps ALL P0 failures
    # (leaks included) to apparatus_not_ready; the failing items stay in JSON.
    p0_word = None if p0_pass else "apparatus_not_ready"

    # ---------------- 5.1 protocol consistency (merge precondition) ----------
    m31 = json.load(open(M_1031, encoding="utf-8"))
    m34 = json.load(open(M_1034, encoding="utf-8"))
    m37 = json.load(open(M_1037, encoding="utf-8"))
    m41 = json.load(open(M_1041, encoding="utf-8"))
    five_mains = (m31, m34, m37, m41, main_doc)
    meta = []
    meta.append({"item": "phases==3 (five products)",
                 "ok": all(m["phases"] == 3 for m in five_mains)})
    meta.append({"item": "steps_per_phase==100 (five products)",
                 "ok": all(m["steps_per_phase"] == 100 for m in five_mains)})
    meta.append({"item": "total==300 (five products)",
                 "ok": all(m["total"] == 300 for m in five_mains)})
    kw_same = all(m["kwargs"]["v014"] == m31["kwargs"]["v014"]
                  and m["kwargs"]["v015"] == m31["kwargs"]["v015"]
                  for m in five_mains)
    meta.append({"item": "kwargs(v014,v015) identical across five devices",
                 "ok": bool(kw_same)})
    fresh_arm = all(m["comparison"]["arm"] == "S_phase_replacement_fresh"
                    for m in five_mains)
    meta.append({"item": "all five products' comparison.arm == S_phase_replacement_fresh",
                 "ok": bool(fresh_arm)})
    t28 = open(PREREG_1028, encoding="utf-8").read()
    t33 = open(PREREG_1033, encoding="utf-8").read()
    t37 = open(PREREG_1037, encoding="utf-8").read()
    t41 = open(PREREG_1041, encoding="utf-8").read()
    t47 = open(PREREG_SELF, encoding="utf-8").read()
    # docs/1037 judge r1 lesson: predicates use quoted phrases from the preregs
    fresh_decl = (("每相位 fresh" in t28) and ("fresh 抽样" in t33)
                  and ("每相位独立 fresh 抽样" in t37)
                  and ("每相位独立 fresh 抽样" in t41)
                  and ("每相位独立 fresh 抽样" in t47))
    meta.append({"item": "all five preregs declare the fresh-transfer protocol "
                         "(textual check: docs/1028 '每相位 fresh' + docs/1033 "
                         "'fresh 抽样' + docs/1037/1041/1047 '每相位独立 fresh 抽样')",
                 "ok": bool(fresh_decl)})
    probes = {c["check"]: c for c in smoke["checks"]}
    p13 = bool(probes["P013_equiv_1041_device"]["pass"])
    layout_ok = bool(probes["layout_audit_two_segment_affine"]["pass"])
    meta.append({"item": "P0.13 behavioral equivalence vs 1041 device "
                         "(task-specified rerun; extends the frozen chain "
                         "1028==1033==1037==1041 to 1047)",
                 "ok": p13})
    meta.append({"item": "two-segment affine layout audit (all 1056 numeric "
                         "phase seeds distinct, inside the authorized "
                         "segments, fragments and G1 segments untouched)",
                 "ok": layout_ok})
    protocol_consistent = all(m["ok"] for m in meta)
    merge_status = ("protocol_consistent" if protocol_consistent
                    else "protocol_mismatch_halted")

    # ---------------- band-local paired differences (frozen rng order) -------
    def paired_vec(cell_a: str, cell_b: str, field: str):
        out = {}
        for fam in FAMILIES:
            vec = []
            for s in range(SEEDS):
                ra = index[(fam, s, cell_a)]
                rb = index[(fam, s, cell_b)]
                va, vb = ra[field], rb[field]
                if field == "alive":
                    vec.append(int(bool(va)) - int(bool(vb)))
                else:
                    vec.append(float(va) - float(vb))
            out[fam] = np.array(vec, dtype=float)
        return out, f"{cell_a}_minus_{cell_b}"

    def gate(dv: dict, delta_def: str, field: str, with_word: bool = True) -> dict:
        res = {}
        for fam, vec in dv.items():
            b = boot_ci(vec, rng)
            w = gate_word(b["ci95"][0], b["ci95"][1]) if with_word else None
            mean_f = Fraction(str(round(b["mean"], 4)))
            under = bool(w == "undecided" and abs(mean_f) < RESOLUTION) if w else None
            res[fam] = {"delta_definition": delta_def,
                        "field": field, **b, "word": w,
                        "underpowered_not_refuted": under}
        return res

    # (1) band-local Q1
    dv, dd = paired_vec("v015_S", "v014_S", "alive")
    t_q1 = gate(dv, dd, "alive")
    t_words = [t_q1[f]["word"] for f in FAMILIES]
    if "negative" in t_words and "positive" not in t_words:
        t_word = "v015_advantage_collapses_under_drift"
    elif "positive" in t_words and "negative" not in t_words:
        t_word = "v015_advantage_survives_drift"
    elif "positive" in t_words and "negative" in t_words:
        t_word = "v015_v014_mixed_under_drift"
    else:
        t_word = "v015_v014_undecided_under_drift"
    # (2)+(3) S1 secondary, oracle reads
    s1 = {}
    for key, (a, b) in {"oracle_minus_v015": ("oracle_S", "v015_S"),
                        "oracle_minus_v014": ("oracle_S", "v014_S")}.items():
        dv, dd = paired_vec(a, b, "alive")
        g = gate(dv, dd, "alive", with_word=False)
        for fam in FAMILIES:
            lo, hi = g[fam]["ci95"]
            g[fam]["point_1031"] = j31_point(key, fam)
            g[fam]["point_1034"] = j34_point(key, fam)
            g[fam]["point_1037"] = j37_point(key, fam)
            g[fam]["point_1041"] = j41_point(key, fam)
            g[fam]["ci_contains_1031_point"] = bool(lo <= g[fam]["point_1031"] <= hi)
            g[fam]["ci_contains_1034_point"] = bool(lo <= g[fam]["point_1034"] <= hi)
            g[fam]["ci_contains_1037_point"] = bool(lo <= g[fam]["point_1037"] <= hi)
            g[fam]["ci_contains_1041_point"] = bool(lo <= g[fam]["point_1041"] <= hi)
        s1[key] = g

    # (4) band-local meals descriptive
    dv_m, dd_m = paired_vec("v015_S", "v014_S", "meals_total")
    t_meals = gate(dv_m, dd_m, "meals_total", with_word=False)

    # ---------------- M: five-band pooled merge (headline = sparse_8) --------
    pool_bands = {}
    pool = {}
    for fam in FAMILIES:
        vecs = [diff_vec_from(p, fam) for p in (M_1031, M_1034, M_1037, M_1041)]
        v47, _ = paired_vec("v015_S", "v014_S", "alive")
        vecs.append(v47[fam])
        pool_bands[fam] = vecs
        pool[fam] = np.concatenate(vecs)
    # (5) pooled alive
    pooled = {}
    for fam in FAMILIES:
        pooled[fam] = boot_ci(pool[fam], rng)
        pooled[fam]["delta_definition"] = "alive_v015_S_minus_alive_v014_S_pooled_five_bands"
        pooled[fam]["field"] = "alive"
        lo, hi = pooled[fam]["ci95"]
        pooled[fam]["word"] = ("advantage_established" if frac(lo) > 0
                               else "advantage_refuted" if frac(hi) < 0
                               else "undecided_bound_quantified")
    # headline = the sparse_8 family only (task-frozen word table docs/1047 s8)
    sp = pooled[HEADLINE_FAMILY]
    sp_lo, sp_hi = frac(sp["ci95"][0]), frac(sp["ci95"][1])
    if sp_lo > 0:
        merge_word = "advantage_established_pooled"
    elif sp_hi < 0:
        merge_word = "advantage_refuted_pooled_sparse8"
    else:
        merge_word = "advantage_undecided_bound_quantified"
    reversal = bool(sp_hi < 0)

    # short6 five-band: recorded descriptively, NO gate; the docs/1042
    # four-band verdict advantage_established is a different pool and is
    # never re-judged here (docs/1047 s1/s11: each pool locks its own word).
    short6_record = {k: pooled["sparse_short6"][k]
                     for k in ("mean", "mean_fraction", "ci95", "ci95_fraction",
                               "ci95_halfwidth", "n", "word")}

    # (6) pooled meals descriptive
    pool_meals = {}
    for fam in FAMILIES:
        vecs = [diff_vec_from(p, fam, field="meals_total")
                for p in (M_1031, M_1034, M_1037, M_1041)]
        vecs.append(paired_vec("v015_S", "v014_S", "meals_total")[0][fam])
        pool_meals[fam] = boot_ci(np.concatenate(vecs), rng)
        pool_meals[fam]["delta_definition"] = \
            "meals_total_v015_S_minus_v014_S_pooled_five_bands"
        pool_meals[fam]["field"] = "meals_total"

    # (7) stratified sensitivity (ST: formal readout, equal weights, no gate)
    strat = {}
    for fam in FAMILIES:
        strat[fam] = strat_boot_ci(pool_bands[fam], rng)

    # ---------------- H: heterogeneity quantification (descriptive, no rng) --
    hetero = {}
    for fam in FAMILIES:
        W5 = pooled[fam]["ci95_halfwidth"]
        pv = pool[fam]
        pool_mean = float(pv.mean())
        per_band = []
        for (label, start), v in zip(BANDS, pool_bands[fam]):
            mb = float(v.mean())
            dev = mb - pool_mean
            per_band.append({
                "band": label, "band_start": start, "n": int(len(v)),
                "mean": round(mb, 4),
                "dev_from_pool": round(dev, 4),
                "abs_dev_over_W5": round(abs(dev) / W5, 2) if W5 > 0 else None,
                "sign": "+" if mb > 0 else "-" if mb < 0 else "0"})
        n_exceed = sum(1 for r in per_band
                       if r["abs_dev_over_W5"] is not None and r["abs_dev_over_W5"] > 1.0)
        q = sum(r["n"] * (r["mean"] - pool_mean) ** 2 for r in per_band)
        df = len(per_band) - 1
        i2 = max(0.0, (q - df) / q) if q > 0 else 0.0
        hetero[fam] = {
            "pool_mean": round(pool_mean, 4), "W5": W5,
            "per_band": per_band,
            "n_bands_abs_dev_over_W5": n_exceed,
            "cochran_Q_w_equals_n": round(q, 4), "df": df,
            "I2": round(i2, 4),
            "note": "descriptive quantification only, no gate, no threshold; "
                    "Q/I2 are descriptive statistics, not hypothesis tests "
                    "(docs/1047 s1 H / s11); formal heterogeneity criteria "
                    "belong to a future preregistration (S3 draft, docs/1042 "
                    "handoff s8 three-option menu, not chosen here)"}

    # ---------------- sign table (descriptive) -------------------------------
    j31 = json.load(open(J_1031, encoding="utf-8"))
    j34 = json.load(open(J_1034, encoding="utf-8"))
    j37 = json.load(open(J_1037, encoding="utf-8"))
    j41 = json.load(open(J_1041, encoding="utf-8"))
    sign_table = {}
    for fam in FAMILIES:
        rows_st = []
        for name, mean in (("1031_2163000", j31["P2"][fam]["mean"]),
                           ("1034_2170000", j34["Q1"][fam]["mean"]),
                           ("1037_2180000", j37["T_band_local"][fam]["mean"]),
                           ("1041_2182200", j41["T_band_local"][fam]["mean"]),
                           ("1047_5300000", t_q1[fam]["mean"])):
            rows_st.append({"band": name, "point_estimate": mean,
                            "sign": "+" if mean > 0 else "-" if mean < 0 else "0"})
        sign_table[fam] = rows_st

    # ---------------- quantitative boundary (5.3) ----------------------------
    boundary = {}
    for fam in FAMILIES:
        p = pooled[fam]
        n_pool = p["n"]
        w = p["ci95_halfwidth"]
        rows_b = {"pooled_halfwidth_W": w,
                  "MDE50": w,
                  "MDE95_approx": round(2 * w, 4),
                  "assumption": "dispersion does not grow with more bands; "
                                "W scales as 1/sqrt(n) (docs/1047 s5.3/s6)"}
        for target in (0.0100, 0.0050, 0.0025):
            nreq = math.ceil(n_pool * (w / target) ** 2)
            rows_b[f"n_required_hw_{target:.4f}"] = {
                "n_required_pairs": nreq,
                "multiple_of_current_pool": round(nreq / n_pool, 2),
                "remaining_pairs_beyond_this_round": max(0, nreq - n_pool)}
        boundary[fam] = rows_b

    # ---------------- commitment vs achieved (docs/1047 s0/s6) ---------------
    calib = json.load(open(CALIB, encoding="utf-8"))
    commit = {"target_requested": calib["downgraded_commitment"]["target_requested"],
              "geometry_finding": calib["allocable_capacity"][
                  "coordinator_bill_shortfall_note"],
              "frozen_commitment": "allocable cap = 352 new pairs/family "
                                   "(two-segment affine band_algorithm +5300000, "
                                   "stopping rule pre-committed, docs/1047 s0/s6)",
              "predicted_MDE50_pp": {f: calib["five_band_prediction"][f]["MDE50_prediction_pp"]
                                     for f in FAMILIES},
              "achieved_MDE50_pp": {f: round(100 * pooled[f]["ci95_halfwidth"], 2)
                                    for f in FAMILIES},
              "achieved_W5": {f: pooled[f]["ci95_halfwidth"] for f in FAMILIES},
              "target_1pp_met": {f: bool(frac(pooled[f]["ci95"][0]) > 0
                                         or frac(pooled[f]["ci95"][1]) < 0
                                         or pooled[f]["ci95_halfwidth"] <= 0.0100)
                                 for f in FAMILIES},
              "note": "MDE50 = pooled half-width; the 1pp target is met iff "
                      "W5 <= 0.01 (or the CI excludes 0 outright); honest "
                      "reporting obligation regardless of outcome"}

    # ---------------- floor clause (5.6) -------------------------------------
    summary = main_doc["summary"]
    floor_cells = sorted(k for k, v in summary.items() if v["survival"] <= 0.05)
    floor_hit = bool(floor_cells)
    never_ate_half = sorted(
        k for k, v in summary.items() if v["never_ate"] > v["n"] / 2)
    partial = bool(floor_hit or never_ate_half)

    # ---------------- verdict assembly (precedence: docs/1047 s8) ------------
    if not p0_pass:
        round_verdict = p0_word
        gates_binding = False
    elif not protocol_consistent:
        round_verdict = "protocol_mismatch_halted"
        gates_binding = False
    else:
        round_verdict = (merge_word + ("_partial_single_family" if partial else ""))
        gates_binding = True

    out = {
        "registry": "docs/1047",
        "bootstrap": {"B": BOOT, "rng": "numpy.random.default_rng(20261113)",
                      "chunking": f"resampling generated in fixed {CHUNK}-rep chunks",
                      "percentile_convention": "docs/1022 s5 (0-based round)",
                      "paired_over": "seed (same phase-0 world, within band)",
                      "rng_order": "docs/1047 s5 frozen: t_q1, s1(oracle-v015), "
                                   "s1(oracle-v014), t_meals, pooled_alive, "
                                   "pooled_meals, stratified_alive (bands in "
                                   "ascending band_start within each chunk)"},
        "thresholds": {"resolution": str(RESOLUTION), "floor": str(HEADROOM)},
        "pytest_exit": args.pytest_exit,
        "P0": {**p0, "pass": p0_pass, "word": p0_word},
        "protocol_consistency": {"checks": meta, "status": merge_status},
        "T_band_local": {**t_q1, "meals_descriptive": t_meals,
                         "word": t_word, "registry_word_family": "docs/1028 s5"},
        "M_pooled_merge": {**{k: v for k, v in pooled[HEADLINE_FAMILY].items()},
                           "headline_family": HEADLINE_FAMILY,
                           "word": merge_word, "headline": True,
                           "merge_status": merge_status,
                           "reversal_disclosed": reversal,
                           "short6_five_band_record_only_no_gate": {
                               **short6_record,
                               "note": "recorded descriptively; the docs/1042 "
                                       "four-band pool verdict "
                                       "advantage_established is untouched "
                                       "(each pool locks its own word, "
                                       "docs/1047 s1/s11)"},
                           "refuted_family_disclosed": reversal,
                           "pooled_meals_descriptive": pool_meals,
                           "stratified_sensitivity_ST": strat,
                           "heterogeneity_H_descriptive": hetero,
                           "sign_table_descriptive": sign_table,
                           "quantitative_boundary": boundary,
                           "commitment_vs_achieved": commit},
        "S1_secondary_no_gate": s1,
        "floor_cells": floor_cells,
        "never_ate_over_half_cells": never_ate_half,
        "floor_hit": floor_hit,
        "partial_single_family": partial,
        "gates_binding": gates_binding,
        "round_verdict": round_verdict,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    print("P0 pass:", p0_pass, "" if p0_pass else f"({p0_word})")
    print("protocol:", merge_status)
    for fam in FAMILIES:
        e = t_q1[fam]
        print(f"[{fam}] T-band dAdv {e['mean']:+.4f} CI{e['ci95']} {e['word']}")
    for fam in FAMILIES:
        p = pooled[fam]
        tag = "HEADLINE" if fam == HEADLINE_FAMILY else "record-only"
        print(f"[{fam}] POOLED5 {p['mean']:+.4f} CI{p['ci95']} hw={p['ci95_halfwidth']:.4f} "
              f"{p['word']} ({tag}) | strat {strat[fam]['mean']:+.4f} CI{strat[fam]['ci95']} "
              f"| Q={hetero[fam]['cochran_Q_w_equals_n']} I2={hetero[fam]['I2']}")
    for key in s1:
        print(f"S1 {key}: " + " | ".join(
            f"{f} {s1[key][f]['mean']:+.4f} CI{s1[key][f]['ci95']}" for f in FAMILIES))
    print("commit:", json.dumps(commit["achieved_MDE50_pp"]),
          "predicted", json.dumps(commit["predicted_MDE50_pp"]))
    print("round verdict:", round_verdict)
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0


def j31_point(key: str, fam: str) -> float:
    j = json.load(open(J_1031, encoding="utf-8"))
    return j["P4"]["primary" if key == "oracle_minus_v015"
                  else "secondary_vs_v014"][fam]["mean"]


def j34_point(key: str, fam: str) -> float:
    j = json.load(open(J_1034, encoding="utf-8"))
    return j["Q3_no_gate"][key][fam]["mean"]


def j37_point(key: str, fam: str) -> float:
    j = json.load(open(J_1037, encoding="utf-8"))
    return j["S1_secondary_no_gate"][key][fam]["mean"]


def j41_point(key: str, fam: str) -> float:
    j = json.load(open(J_1041, encoding="utf-8"))
    return j["S1_secondary_no_gate"][key][fam]["mean"]


if __name__ == "__main__":
    raise SystemExit(main())
