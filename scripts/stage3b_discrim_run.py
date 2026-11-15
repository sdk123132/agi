"""docs/1070 Stage3b two-stage: sparse_8 discriminative probe + TTL short grid.

Reuses cert_ttl_agent.py UNCHANGED.  Stage A: hyb_ref probe on band 2201100
(sparse_8, n=300) -> screen discriminative seeds D = {s: hyb_ref violations>0}.
Stage B: 6 arms on D (sparse_8) + 6 arms x short6 x100 (band 2201400) + T.
Gates: C0, G-discrim, G-sound, G-retain, G-quiet, G-zero-drift.
Verdict tree frozen in docs/1070 s4.  scripts-layer; src/ NOT modified.
Refuses overwrite.
"""
from __future__ import annotations

import io
import json
import math
import sys
import time
from multiprocessing import Pool
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import multitrig1039_device as D
from viability_agi.environment import ViabilityEnv
from cert_ttl_agent import CertTTLAgent

PREREG = ROOT / "docs" / ("1070_预注册_Stage3b_sparse8判别力探针加TTL短档_"
                          "带2201100_两阶段.md")
OUT = ROOT / "results" / "stage3b_discrim_2201100_20261113.json"
PROBE_BAND = 2_201_100
MEAS_BAND = 2_201_400
TBAND = 2_201_500
STRIDE = 100
PROBE_N = 300
SHORT6_N = 100
TN = 20
FAMS = ["sparse_8", "sparse_short6"]
TOTAL = D.TOTAL
SP = D.STEPS_PER_PHASE

CERT_ARMS = {
    "hyb_ref": (None, "none"),
    "ttl25_eid": (25, "eid"),
    "ttl15_eid": (15, "eid"),
    "ttl10_eid": (10, "eid"),
    "ttl5_eid": (5, "eid"),
    "ttl3_eid": (3, "eid"),
}
GRID_ARMS = ["ttl3_eid", "ttl5_eid", "ttl10_eid", "ttl15_eid", "ttl25_eid"]
T_ARMS = ["ttl25_eid", "ttl10_eid", "ttl5_eid", "ttl3_eid"]


def pseed(band, s, ph):
    return band + ph * STRIDE + s


def audit(claims, truth, r):
    bad = []
    for c in claims:
        if c["claim"] == "amb":
            continue
        tq = truth.get(c["eid"])
        if tq is None:
            continue
        d = math.hypot(c["p"][0] - tq[0], c["p"][1] - tq[1])
        ok = (d <= r) if c["claim"] == "in" else (d > r)
        if not ok:
            bad.append({"step": c["step"], "eid": c["eid"],
                        "claim": c["claim"], "d_true": round(d, 6)})
    return bad


def make_agent(arm, cfg):
    if arm == "v015":
        return D.CuriosityAgent(cfg, **D.V015)
    if arm in CERT_ARMS:
        ttl, scope = CERT_ARMS[arm]
        return CertTTLAgent(cfg, certify_constraint=True, drift_invalidate=True,
                            cert_ttl=ttl, invalidate_scope=scope, **D.V015)
    raise ValueError(arm)


def run_life(arm, fam, s, band, protocol):
    cfg0 = D.transfer_world(fam, pseed(band, s, 0))
    env = ViabilityEnv(cfg0)
    ag = make_agent(arm, cfg0)
    ag.reset()
    obs = env.reset()
    steps = meals = 0
    viols = []
    nclaims = 0
    for step in range(TOTAL):
        if protocol == "S" and step > 0 and step % SP == 0:
            D.switch_phase(env, fam, pseed(band, s, step // SP))
            obs = env._observe()
        if not obs.alive:
            break
        if arm == "v015":
            a = ag.act(obs)
        else:
            nb = len(ag.cert_claims)
            a = ag.act(obs)
            new = ag.cert_claims[nb:]
            truth = {e.entity_id: (e.x, e.y) for e in env.config.resources}
            viols.extend(audit(new, truth, float(env.config.interaction_radius)))
            nclaims += len(new)
        sr = env.step(a)
        ag.learn_step(a, sr.info, sr.observation)
        if float(sr.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
        obs = sr.observation
        steps += 1
        if sr.done:
            break
    row = {"arm": arm, "protocol": protocol, "family": fam, "s": s,
           "band": band, "alive": int(steps >= TOTAL and obs.alive),
           "steps": steps, "meals": meals,
           "energy_end": round(float(obs.energy), 4)}
    if arm != "v015":
        row.update({"n_veto": ag.n_veto, "n_cert_in": ag.n_cert_in,
                    "n_cert_out": ag.n_cert_out, "n_claims": nclaims,
                    "n_violations": len(viols), "violations_sample": viols[:8],
                    "n_invalidations": len(ag._trig_ledger),
                    "n_ttl_expired": ag.n_ttl_expired,
                    "n_instant_eid": ag.n_instant_eid,
                    "n_instant_global": ag.n_instant_global})
    return row


def worker(t):
    arm, fam, s, band, protocol = t
    return run_life(arm, fam, s, band, protocol)


def mcnemar(pairs):
    n = len(pairs)
    b = sum(1 for x, y in pairs if x == 1 and y == 0)
    c = sum(1 for x, y in pairs if x == 0 and y == 1)
    delta = (b - c) / n
    se = math.sqrt((b + c) / n / n)
    z = 1.959963984540054
    return {"n": n, "b": b, "c": c, "delta_pp": round(delta * 100, 4),
            "ci95_pp": [round((delta - z * se) * 100, 4),
                        round((delta + z * se) * 100, 4)]}


def agg(rows, arm, fam, protocol="S"):
    g = [r for r in rows if r["arm"] == arm and r["family"] == fam
         and r["protocol"] == protocol]
    return {"violations": sum(r.get("n_violations", 0) for r in g),
            "claims": sum(r.get("n_claims", 0) for r in g),
            "veto": sum(r.get("n_veto", 0) for r in g),
            "ttl_expired": sum(r.get("n_ttl_expired", 0) for r in g),
            "instant_eid": sum(r.get("n_instant_eid", 0) for r in g),
            "instant_global": sum(r.get("n_instant_global", 0) for r in g),
            "dual_fires": sum(r.get("n_invalidations", 0) for r in g),
            "n_lives": len(g)}


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1070 on disk first"
    t0 = time.time()

    # ---- C0 ------------------------------------------------------------------
    c0_rows = []
    for s in range(20):
        off = run_life("v015", FAMS[0], s, PROBE_BAND, "S")
        # default-off CertTTLAgent must equal v015
        cfg0 = D.transfer_world(FAMS[0], pseed(PROBE_BAND, s, 0))
        env = ViabilityEnv(cfg0)
        ag = CertTTLAgent(cfg0, certify_constraint=False, **D.V015)
        ag.reset()
        obs = env.reset()
        for step in range(TOTAL):
            if step > 0 and step % SP == 0:
                D.switch_phase(env, FAMS[0], pseed(PROBE_BAND, s, step // SP))
                obs = env._observe()
            if not obs.alive:
                break
            a = ag.act(obs)
            sr = env.step(a)
            ag.learn_step(a, sr.info, sr.observation)
            obs = sr.observation
            if sr.done:
                break
        c0_rows.append({"s": s, "off_steps": obs.step, "v015_steps": off["steps"],
                        "off_alive": int(obs.alive), "v015_alive": off["alive"]})
    c0_match = all(x["off_steps"] == x["v015_steps"]
                   and x["off_alive"] == x["v015_alive"] for x in c0_rows)

    # ---- Stage A: probe ------------------------------------------------------
    probe_tasks = [("hyb_ref", "sparse_8", s, PROBE_BAND, "S")
                   for s in range(PROBE_N)]
    with Pool(6) as pool:
        probe_rows = pool.map(worker, probe_tasks, chunksize=8)
    probe_rows.sort(key=lambda r: r["s"])
    D_seeds = sorted(r["s"] for r in probe_rows if r["n_violations"] > 0)
    probe_viol_total = sum(r["n_violations"] for r in probe_rows)
    probe_viol_lives = len(D_seeds)

    # ---- Stage B: TTL on D (sparse_8, SAME probe band) + short6 fixed + T -----
    # sparse_8 TTL arms run on PROBE_BAND over D (same worlds as the probe), so
    # the hyb_ref baseline violations are guaranteed >0 on these exact seeds.
    tasks = []
    for arm in CERT_ARMS:
        for s in D_seeds:
            tasks.append((arm, "sparse_8", s, PROBE_BAND, "S"))
    for arm in list(CERT_ARMS) + ["v015"]:
        for s in range(SHORT6_N):
            tasks.append((arm, "sparse_short6", s, MEAS_BAND, "S"))
    for fam in FAMS:
        for s in range(TN):
            for arm in T_ARMS:
                tasks.append((arm, fam, s, TBAND, "T"))
    with Pool(6) as pool:
        rows = pool.map(worker, tasks, chunksize=8)
    rows.sort(key=lambda r: (r["protocol"], r["arm"], r["family"], r["s"]))

    # ---- gates ---------------------------------------------------------------
    short6_hyb_viol = agg(rows, "hyb_ref", "sparse_short6")["violations"]
    discrim_ok = probe_viol_lives > 0 and short6_hyb_viol > 0

    # sparse_8 TTL arms + hyb_ref baseline both run on PROBE_BAND over D (same
    # worlds as the probe), so hyb_ref baseline violations are guaranteed >0.
    sound, retain = {}, {}
    s8_ref = agg(rows, "hyb_ref", "sparse_8")  # on PROBE_BAND over D
    s6_ref = agg(rows, "hyb_ref", "sparse_short6")
    for fam, ref in (("sparse_8", s8_ref), ("sparse_short6", s6_ref)):
        sound[fam], retain[fam] = {}, {}
        for arm in CERT_ARMS:
            a = agg(rows, arm, fam)
            sound[fam][arm] = {"violations": a["violations"],
                               "claims": a["claims"], "veto": a["veto"],
                               "ttl_expired": a["ttl_expired"],
                               "instant_eid": a["instant_eid"],
                               "dual_fires": a["dual_fires"],
                               "n_lives": a["n_lives"]}
            retain[fam][arm] = {"claims": a["claims"],
                                "ref_claims": ref["claims"],
                                "ratio": round(a["claims"] / ref["claims"], 4)
                                if ref["claims"] else None,
                                "pass": bool(ref["claims"] and
                                             a["claims"] >= 0.5 * ref["claims"])}

    quiet = {}
    quiet_ok = True
    t_retain = {}
    for fam in FAMS:
        ref_t = agg(rows, "ttl25_eid", fam, "T")["claims"]
        t_retain[fam] = {}
        for arm in T_ARMS:
            a = agg(rows, arm, fam, "T")
            fires = a["instant_eid"] + a["instant_global"] + a["dual_fires"]
            ok = fires <= 5
            quiet[f"{fam}/{arm}"] = {"total_fires": fires,
                                     "ttl_expired": a["ttl_expired"], "pass": ok}
            quiet_ok = quiet_ok and ok
            t_retain[fam][arm] = {"claims": a["claims"],
                                  "ratio_vs_ttl25": round(a["claims"] / ref_t, 4)
                                  if ref_t else None}

    # survival (short6 fixed band, vs v015)
    vm = {r["s"]: r["alive"] for r in rows
          if r["arm"] == "v015" and r["family"] == "sparse_short6"
          and r["protocol"] == "S"}
    survival = {"sparse_short6": {"v015_S": round(
        sum(vm.values()) / len(vm), 4) if vm else None}}
    for arm in CERT_ARMS:
        hm = {r["s"]: r["alive"] for r in rows
              if r["arm"] == arm and r["family"] == "sparse_short6"
              and r["protocol"] == "S"}
        survival["sparse_short6"][arm] = {
            "S": round(sum(hm.values()) / len(hm), 4) if hm else None,
            "minus_v015": mcnemar([(hm[s], vm[s]) for s in sorted(hm)])}

    idx = {(r["protocol"], r["arm"], r["family"], r["s"]):
           json.dumps(r, sort_keys=True, ensure_ascii=False) for r in rows}
    zbad = []
    if D_seeds:
        for s in D_seeds[:5]:
            again = run_life("ttl5_eid", "sparse_8", s, PROBE_BAND, "S")
            k = ("S", "ttl5_eid", "sparse_8", s)
            if json.dumps(again, sort_keys=True, ensure_ascii=False) != idx[k]:
                zbad.append(s)

    gates = {"C0_default_bitexact": {"pass": c0_match, "n": 20},
             "G_discrim": {"pass": discrim_ok,
                           "probe_viol_lives": probe_viol_lives,
                           "probe_viol_total": probe_viol_total,
                           "D_seeds": D_seeds,
                           "short6_hyb_ref_violations": short6_hyb_viol},
             "G_sound": sound, "G_retain": retain,
             "G_quiet": {"pass": quiet_ok, "detail": quiet},
             "G_zero_drift": {"pass": not zbad, "n": len(D_seeds[:5]),
                              "mismatch": zbad}}

    # ---- verdict tree (docs/1070 s4) -----------------------------------------
    def arm_sound(a):
        return (sound["sparse_8"][a]["violations"] == 0
                and sound["sparse_short6"][a]["violations"] == 0)

    def arm_retain(a):
        return retain["sparse_8"][a]["pass"] and retain["sparse_short6"][a]["pass"]

    if not c0_match:
        verdict = "default_branch_drift_refuted"
    elif probe_viol_lives == 0:
        verdict = "no_discriminative_power"
    elif not discrim_ok:
        verdict = "device_fidelity_suspect"
    else:
        sr_arms = [a for a in GRID_ARMS if arm_sound(a) and arm_retain(a)]
        s_only = [a for a in GRID_ARMS if arm_sound(a)]
        if sr_arms and quiet_ok:
            verdict = "sound_ttl_discriminative_found"
        elif s_only:
            verdict = "sound_but_degenerate"
        else:
            verdict = "ttl_insufficient_discriminative"

    payload = {"probe": "stage3b_discrim", "prereg": "docs/1070",
               "verdict": verdict, "verdict_tree": "docs/1070 s4 first match frozen",
               "probe_band": PROBE_BAND, "meas_band": MEAS_BAND, "t_band": TBAND,
               "probe_n": PROBE_N, "D_seeds": D_seeds,
               "grid_arms_frozen": GRID_ARMS,
               "sound_retain_arms": [a for a in GRID_ARMS
                                     if arm_sound(a) and arm_retain(a)],
               "src_modified": False, "baseline_unchanged": True,
               "mechanism_frozen": "cert_ttl_agent.py unchanged",
               "truth_used_for_scoring_only": True,
               "gates": gates, "t_claim_retention": t_retain,
               "survival_descriptive": survival,
               "probe_rows": probe_rows, "per_life": rows,
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("C0:", c0_match)
    print(f"Stage A probe: {PROBE_N} lives, viol_lives {probe_viol_lives}, "
          f"viol_total {probe_viol_total}, D={D_seeds}")
    print("G-discrim:", discrim_ok, "short6 hyb_ref viol", short6_hyb_viol)
    for fam in FAMS:
        print(f"\n{fam}: sound {json.dumps(sound[fam], ensure_ascii=False)}")
        print(f"  retain {json.dumps(retain[fam], ensure_ascii=False)}")
    print("G-quiet:", quiet_ok, "zero_drift:", gates["G_zero_drift"])
    print("sound_retain_arms:", payload["sound_retain_arms"])
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())