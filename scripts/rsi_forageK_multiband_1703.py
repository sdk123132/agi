"""docs/1703 -- adoption-grade completion of docs/1660: FORAGE_K swept on EIGHT
consumed bands instead of one.

1660 was an EXPLORATORY single-band (L2) appendix: K in {1,2,3,5,8,12} was flat
(44-46/60), so K=3 looked like a wide platform, not a spike.  1660 itself
declared it is NOT an adoption basis and that adoption requires multi-band
sensitivity (docs/1625 precedent).  This is that completion, authorised by
D-2026-11-18-01 item 2b (multi-band sensitivity of D4/FORAGE_K).

Design (frozen in docs/1703 before running):
  * FORAGE_K is a class constant of RSILoopV3Agent.  It is overridden here with
    a per-life INSTANCE attribute (`agent.FORAGE_K = k`) -- src is not touched,
    no default changes, and _self_diagnose reads self.FORAGE_K, so the override
    is exactly what the agent sees.  D2 STATIC_K and D3 WANDER_K stay declared.
  * Eight bands of docs/1656 (L2/L3/M2/M3/N2/N3/O2/O3), all CONSUMED => zero new
    band.  v3 arm only; oracle_cov reference numbers are read from the 1656
    archive and are NOT re-run.
  * G-anchor: the K=3 cells must match the archived 1656 v3 rows BITWISE
    (surv, meals per seed).  Mismatch => S0_anchor_mismatch, nothing else judged.
  * A band carries evidence only if D4 fires there at K=3 (load-bearing).
    Flatness on bands where D4 never fires is recorded as INERT, not as a vote.
  * Frozen thresholds: NOISE=4 (isolated-peak / k3-worse margin, lives),
    PLAT_MAX=8 (per-band max-min over six K arms, out of 60 lives).

Zero new band, zero new world; 2880 lives, single process, offline runner.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import MechAgent, MechLearner  # noqa: E402
from viability_agi.chain.rsi_loop import RSILoopV3Agent  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.episode import run_episode  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

ARCHIVE = ROOT / "results" / "rsi_v3_1656.json"
OUT = ROOT / "results" / "rsi_v3_forageK_multiband_1703.json"
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"

KS = (1, 2, 3, 5, 8, 12)
K_DECLARED = 3
HORIZON = 100
NOISE = 4
PLAT_MAX = 8


def run_one(data, fam, seed, forage_k=None):
    learner = MechLearner.from_dict(data["learner"])
    kw = dict(mode="mechanism", seed=seed, horizon=3, advance_sim=True)
    agent = RSILoopV3Agent(learner, **kw, rsi_v3_enabled=True)
    if forage_k is not None and forage_k != RSILoopV3Agent.FORAGE_K:
        agent.FORAGE_K = forage_k
    env = ViabilityEnv(perturbed_world(fam, seed))
    ep = run_episode(env, agent, horizon=HORIZON)
    dets = [e.get("detector") for e in getattr(agent, "rsi_journal", [])]
    return {"seed": seed, "surv": int(bool(ep.survived)),
            "meals": ep.resources_consumed,
            "d2": dets.count("D2_static"), "d3": dets.count("D3_wandering"),
            "d4": dets.count("D4_visible_unreachable")}


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    arch = json.loads(ARCHIVE.read_text(encoding="utf-8"))
    # archive plan stores [start, end] inclusive per band
    plan = {f: {b: (v[0], v[1] - v[0] + 1) for b, v in bs.items()}
            for f, bs in arch["plan"].items()}
    data = json.loads(LEARNER.read_text(encoding="utf-8"))
    t0 = time.time()

    aggregates = {}
    cells = {}
    for fam, bands in plan.items():
        aggregates[fam] = {}
        cells[fam] = {}
        for b, (start, n) in sorted(bands.items()):
            aggregates[fam][b] = {}
            cells[fam][b] = {}
            seeds = list(range(start, start + n))
            for k in KS:
                rr = [run_one(data, fam, s, forage_k=k) for s in seeds]
                rr.sort(key=lambda r: r["seed"])
                cells[fam][b][k] = rr
                aggregates[fam][b][str(k)] = {
                    "alive": sum(r["surv"] for r in rr),
                    "meals": sum(r["meals"] for r in rr),
                    "d2": sum(r["d2"] for r in rr),
                    "d3": sum(r["d3"] for r in rr),
                    "d4": sum(r["d4"] for r in rr)}
            print(f"{fam} {b}: " + " ".join(
                f"K{k}={aggregates[fam][b][str(k)]['alive']}" for k in KS)
                + f" [{time.time()-t0:.0f}s]", flush=True)

    # G-anchor: K=3 rows vs archived 1656 v3 rows, bitwise on (surv, meals)
    anchor = []
    for fam, bands in plan.items():
        for b in sorted(bands):
            old = sorted(arch["rows"][fam][b]["v3"], key=lambda r: r["seed"])
            new = cells[fam][b][K_DECLARED]
            same = (len(old) == len(new)
                    and all(o["surv"] == nw["surv"] and o["meals"] == nw["meals"]
                            for o, nw in zip(old, new)))
            anchor.append({"family": fam, "band": b, "match": same,
                           "n": len(new)})
            if not same:
                print("ANCHOR MISMATCH:", fam, b, flush=True)
    g_anchor = all(a["match"] for a in anchor)

    # G-zero-drift: rerun two cells (one load-bearing L2, one likely-inert O2)
    drift = []
    for fam, b in (("p_resource_layout", "L2"), ("clean", "O2")):
        start, n = plan[fam][b]
        s0 = start + 1
        a = run_one(data, fam, s0, forage_k=5)
        c = run_one(data, fam, s0, forage_k=5)
        drift.append({"family": fam, "band": b, "seed": s0,
                      "same": (a["surv"] == c["surv"] and a["meals"] == c["meals"]
                               and a["d4"] == c["d4"])})
    g_drift = all(d["same"] for d in drift)

    per_band = {}
    for fam, bands in plan.items():
        for b in sorted(bands):
            ag = aggregates[fam][b]
            load = ag[str(K_DECLARED)]["d4"] > 0
            vals = {k: ag[str(k)]["alive"] for k in KS}
            others = [v for kk, v in vals.items() if kk != K_DECLARED]
            spike = vals[K_DECLARED] >= max(others) + NOISE
            worse = vals[K_DECLARED] <= min(others) - NOISE
            rng = max(vals.values()) - min(vals.values())
            per_band[f"{fam}/{b}"] = {
                "load_bearing": load, "alive_by_K": vals,
                "isolated_peak": bool(spike), "k3_worse": bool(worse),
                "range": rng, "within_plateau_bound": rng <= PLAT_MAX}

    load_bands = [k for k, v in per_band.items() if v["load_bearing"]]
    spikes = [k for k, v in per_band.items()
              if v["load_bearing"] and v["isolated_peak"]]
    worses = [k for k, v in per_band.items()
              if v["load_bearing"] and v["k3_worse"]]
    all_flat = bool(load_bands) and all(per_band[k]["within_plateau_bound"]
                                        for k in load_bands)

    if not g_anchor or not load_bands:
        verdict = "S0_anchor_mismatch"
    elif spikes:
        verdict = "S1_isolated_peak"
    elif worses:
        verdict = "S1_k3_worse"
    elif all_flat:
        verdict = "S2_flat_platform_multi_band"
    else:
        verdict = "S3_mixed_ranges"

    payload = {
        "prereg": "docs/1703",
        "authorization": "D-2026-11-18-01 item 2b (multi-band FORAGE_K "
                         "sensitivity; adoption-grade completion of 1660)",
        "verdict": verdict,
        "gates": {"G_anchor_1656_bitwise": g_anchor, "G_zero_drift": g_drift},
        "anchor_detail": anchor, "drift_detail": drift,
        "frozen_thresholds": {"NOISE": NOISE, "PLAT_MAX": PLAT_MAX,
                              "K_DECLARED": K_DECLARED, "KS": list(KS)},
        "load_bearing_bands": load_bands,
        "spike_bands": spikes, "worse_bands": worses,
        "per_band": per_band,
        "aggregates": aggregates,
        "oracle_ref_from_1656": {
            f: {b: arch["stats"][f]["oracle_cov"][b]["alive"] for b in bs}
            for f, bs in arch["plan"].items()},
        "limits": "eight CONSUMED bands (zero new band); v3 arm only; oracle "
                  "numbers read from the 1656 archive, not re-run; FORAGE_K "
                  "overridden per life as an instance attribute, src "
                  "untouched, default unchanged; flatness on bands where D4 "
                  "never fires is recorded as INERT, not as evidence; "
                  "MechAgent device only, no p_body extrapolation",
        "elapsed_s": round(time.time() - t0, 1),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("GATES:", json.dumps(payload["gates"]))
    print("load-bearing bands:", load_bands)
    print("spikes:", spikes, "| worses:", worses)
    print("VERDICT:", verdict)
    print("wrote", OUT.name, f"[{time.time()-t0:.0f}s]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
