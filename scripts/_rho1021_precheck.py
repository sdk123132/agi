"""docs/1021 stage-0 precheck: READ-ONLY. No life is run, no file is modified.

Three questions, all answerable from stored artifacts, source AST and world configs:

  P1  is the spatial density field really dead code?  (AST call-site census, repo-wide)
  P2  is there headroom for an information-side lever, per world, per band and pooled?
      hard rule 10 literally says oracle - dflt; docs/1012 established the myopic oracle
      is dominated, so both ceilings are reported and the deviation is declared.
  P3  prior-vs-truth: can the field's own dispersion discriminator fire in each world?
      s_eff is recomputed on TRUE resource positions (an upper bound on what the agent
      can reach from noisy partial discoveries).

Run: .venv/Scripts/python.exe scripts/_rho1021_precheck.py
"""
import ast
import json
import math
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
from viability_agi.perturbations import perturbed_world, SEED_BANDS, CLUSTER_RING_RADIUS

CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
BANDS = (0, 3700000, 3800000)
KERNEL_SIGMA = 1.5      # curiosity_exploration.py:71
FIELD_SHRINK = 0.8      # curiosity_exploration.py:72
FIELD_RATIO_CAP = 5.0   # curiosity_exploration.py:73
B = 20000
RNG_SEED = 20261112


def p1_dead_reader():
    """Count call sites of _rho_field / _deposit across every .py in the repo."""
    hits = {"_rho_field": [], "_deposit": []}
    defs = {"_rho_field": [], "_deposit": []}
    n_files = 0
    for p in sorted(ROOT.rglob("*.py")):
        if ".venv" in p.parts:
            continue
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            continue
        n_files += 1
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name in defs:
                defs[node.name].append(f"{rel}:{node.lineno}")
            if isinstance(node, ast.Call):
                f = node.func
                name = f.attr if isinstance(f, ast.Attribute) else (
                    f.id if isinstance(f, ast.Name) else None)
                if name in hits:
                    hits[name].append(f"{rel}:{node.lineno}")
    return {"n_py_files_parsed": n_files, "definitions": defs, "call_sites": hits,
            "rho_field_never_called": len(hits["_rho_field"]) == 0,
            "deposit_is_called": len(hits["_deposit"]) > 0}


def boot_ci(deltas):
    if not deltas:
        return None
    rng = random.Random(RNG_SEED)
    n = len(deltas)
    means = []
    for _ in range(B):
        s = 0.0
        for _ in range(n):
            s += deltas[rng.randrange(n)]
        means.append(s / n)
    means.sort()
    lo = means[int(0.025 * B)]
    hi = means[int(0.975 * B) - 1]
    return {"mean": sum(deltas) / n, "ci_lo": lo, "ci_hi": hi,
            "p_le_0": sum(1 for m in means if m <= 0) / B, "n": n}


def p2_headroom():
    per_band = {}
    pooled = {c: {"fi": [], "orc": []} for c in CONDS}
    for off in BANDS:
        d = json.loads((ROOT / f"results/harvest_first_confirm_off{off}.json")
                       .read_text(encoding="utf-8"))
        rows = d["per_life"]
        tab = {(r["cond"], r["seed"], r["arm"]): r["surv"] for r in rows}
        per_band[off] = {}
        for c in CONDS:
            seeds = sorted({r["seed"] for r in rows if r["cond"] == c})
            fi = [tab[(c, s, "fullinfo")] - tab[(c, s, "harvest_first")]
                  for s in seeds]
            orc = [tab[(c, s, "oracle")] - tab[(c, s, "harvest_first")]
                   for s in seeds]
            pooled[c]["fi"].extend(fi)
            pooled[c]["orc"].extend(orc)
            per_band[off][c] = {
                "hf": sum(tab[(c, s, "harvest_first")] for s in seeds) / len(seeds),
                "fullinfo": sum(tab[(c, s, "fullinfo")] for s in seeds) / len(seeds),
                "oracle": sum(tab[(c, s, "oracle")] for s in seeds) / len(seeds),
                "gap_fullinfo": sum(fi) / len(fi),
                "gap_oracle": sum(orc) / len(orc), "n": len(seeds)}
    out = {}
    for c in CONDS:
        fi = boot_ci(pooled[c]["fi"])
        orc = boot_ci(pooled[c]["orc"])
        out[c] = {"pooled_fullinfo_minus_hf": fi, "pooled_oracle_minus_hf": orc,
                  "rule10_literal_oracle_ge_5pp": orc["mean"] >= 0.05,
                  "rule10_literal_oracle_ci_lo_gt_0": orc["ci_lo"] > 0,
                  "fullinfo_ge_5pp": fi["mean"] >= 0.05,
                  "fullinfo_ci_lo_gt_0": fi["ci_lo"] > 0,
                  "n_positive_bands": sum(
                      1 for off in BANDS
                      if per_band[off][c]["gap_fullinfo"] > 0)}
    return {"per_band": per_band, "pooled": out,
            "pooling_rule": "pool the three stored bands life-by-life (240 paired "
                            "lives per world); registered for the headroom "
                            "precondition only, never for an effect claim"}


def p3_clustering():
    out = {}
    for c in CONDS:
        recs = []
        for s in SEED_BANDS[c]:
            cfg = perturbed_world(c, s)
            pts = [(r.x, r.y) for r in cfg.resources]
            n = len(pts)
            if n < 2:
                continue
            d_nn = statistics.fmean(
                min(math.hypot(a[0] - b[0], a[1] - b[1])
                    for b in pts if b is not a) for a in pts)
            d_exp = 0.5 * math.sqrt(400.0 / n)
            ratio = d_exp / max(d_nn, 1e-9)
            s_eff = FIELD_SHRINK * min(1.0, max(0.0, ratio - 1.0)) * min(1.0, n / 6.0)
            recs.append({"seed": s, "n": n, "d_nn": d_nn, "d_exp": d_exp,
                         "ratio": ratio, "s_eff_truth": s_eff})
        out[c] = {
            "n_worlds": len(recs),
            "median_d_nn": statistics.median(r["d_nn"] for r in recs),
            "median_d_exp": statistics.median(r["d_exp"] for r in recs),
            "median_ratio": statistics.median(r["ratio"] for r in recs),
            "median_s_eff_truth": statistics.median(r["s_eff_truth"] for r in recs),
            "frac_s_eff_gt_0.05": sum(1 for r in recs if r["s_eff_truth"] > 0.05) / len(recs),
            "frac_s_eff_at_cap": sum(
                1 for r in recs if r["s_eff_truth"] >= FIELD_SHRINK - 1e-9) / len(recs),
            "rows": recs}
    return out


def main():
    p1 = p1_dead_reader()
    p2 = p2_headroom()
    p3 = p3_clustering()
    print("== P1 dead-reader census ==")
    print(json.dumps({k: v for k, v in p1.items() if k != "call_sites"}, indent=2))
    print("call sites:", json.dumps(p1["call_sites"]))
    print("\n== P2 headroom (hf is the reference, not v014) ==")
    print(f"{'cond':20s}{'fi-pool':>9s}{'CI':>20s}{'orc-pool':>10s}"
          f"{'>=5pp(fi)':>11s}{'lo>0(fi)':>10s}{'+bands':>8s}")
    for c in CONDS:
        d = p2["pooled"][c]
        fi, orc = d["pooled_fullinfo_minus_hf"], d["pooled_oracle_minus_hf"]
        print(f"{c:20s}{fi['mean']:+9.4f}"
              f"{'[%+.4f,%+.4f]' % (fi['ci_lo'], fi['ci_hi']):>20s}"
              f"{orc['mean']:+10.4f}{str(d['fullinfo_ge_5pp']):>11s}"
              f"{str(d['fullinfo_ci_lo_gt_0']):>10s}{d['n_positive_bands']:>8d}")
    print("\n== P3 can the field's discriminator fire? (TRUE positions) ==")
    print(f"{'cond':20s}{'d_nn':>8s}{'d_exp':>8s}{'ratio':>8s}{'s_eff':>8s}"
          f"{'frac>0.05':>11s}{'frac@cap':>10s}")
    for c in CONDS:
        d = p3[c]
        print(f"{c:20s}{d['median_d_nn']:8.3f}{d['median_d_exp']:8.3f}"
              f"{d['median_ratio']:8.3f}{d['median_s_eff_truth']:8.3f}"
              f"{d['frac_s_eff_gt_0.05']:11.3f}{d['frac_s_eff_at_cap']:10.3f}")
    print(f"\nKERNEL_SIGMA={KERNEL_SIGMA} vs CLUSTER_RING_RADIUS={CLUSTER_RING_RADIUS}"
          f"  FIELD_SHRINK={FIELD_SHRINK}  FIELD_RATIO_CAP={FIELD_RATIO_CAP}")
    dst = ROOT / "results/rho1021_precheck.json"
    dst.write_text(json.dumps({
        "read_only": True, "worlds_run": 0, "src_modified": False,
        "engine_modified": False, "bands_consumed": [],
        "constants": {"KERNEL_SIGMA": KERNEL_SIGMA, "FIELD_SHRINK": FIELD_SHRINK,
                      "FIELD_RATIO_CAP": FIELD_RATIO_CAP,
                      "CLUSTER_RING_RADIUS": CLUSTER_RING_RADIUS},
        "P1_dead_reader": p1, "P2_headroom": p2, "P3_clustering": p3,
        "bootstrap": {"B": B, "seed": RNG_SEED, "paired": True}},
        indent=2), encoding="utf-8")
    print("Saved ->", dst)


if __name__ == "__main__":
    main()