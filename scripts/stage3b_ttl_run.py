"""docs/1062 Stage3b run: certification TTL + instant contradiction invalidation.

Soundness-first.  Arms (S protocol, band 2200300, stride 100, n=100):
  v015 / oracle / hyb_ref / ttl_only / eid_only /
  ttl10_eid / ttl25_eid / ttl50_eid / ttl25_global
T protocol (static phase-0 world, 300 steps, band 2200400, n=20):
  hyb_ref / ttl25_eid
Gates: C0 default-bitexact, G-replay (vs 1061), G-sound, G-retain, G-quiet,
G-headroom, G-zero-drift.  Verdict tree frozen in docs/1062 s5.
scripts-layer; src/ and curiosity_exploration.py NOT modified.  Refuses overwrite.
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
from certified_curiosity_agent import CertifiedCuriosityAgent
from cert_ttl_agent import CertTTLAgent

PREREG = ROOT / "docs" / ("1062_预注册_Stage3b_认证TTL加矛盾即时作废_"
                          "带2200300_n100_健全性优先.md")
OUT = ROOT / "results" / "stage3b_ttl_2200300_20261113.json"
REF1061 = ROOT / "results" / "stage3_hybrid_2200200_20261113.json"
BAND = 2_200_300
TBAND = 2_200_400
STRIDE = 100
N = 100
TN = 20
FAMS = ["sparse_8", "sparse_short6"]
TOTAL = D.TOTAL
SP = D.STEPS_PER_PHASE

# arm -> (ttl, scope); certify_constraint=True for all cert arms
CERT_ARMS = {
    "hyb_ref": (None, "none"),
    "ttl_only": (25, "none"),
    "eid_only": (None, "eid"),
    "ttl10_eid": (10, "eid"),
    "ttl25_eid": (25, "eid"),
    "ttl50_eid": (50, "eid"),
    "ttl25_global": (25, "global"),
}
SOUND_ARMS = ["ttl_only", "eid_only", "ttl10_eid", "ttl25_eid",
              "ttl50_eid", "ttl25_global"]


def pseed(s, ph):
    return BAND + ph * STRIDE + s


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


def run_cert(arm, fam, s, protocol):
    base = TBAND if protocol == "T" else BAND
    cfg0 = D.transfer_world(fam, base + s)
    env = ViabilityEnv(cfg0)
    ag = make_agent(arm, cfg0)
    ag.reset()
    obs = env.reset()
    steps = meals = 0
    viols = []
    nclaims = 0
    for step in range(TOTAL):
        if protocol == "S" and step > 0 and step % SP == 0:
            D.switch_phase(env, fam, pseed(s, step // SP))
            obs = env._observe()
        if not obs.alive:
            break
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
           "alive": int(steps >= TOTAL and obs.alive), "steps": steps,
           "meals": meals, "energy_end": round(float(obs.energy), 4),
           "n_veto": ag.n_veto, "n_cert_in": ag.n_cert_in,
           "n_cert_out": ag.n_cert_out, "n_claims": nclaims,
           "n_violations": len(viols), "violations_sample": viols[:8],
           "n_invalidations": len(ag._trig_ledger),
           "n_ttl_expired": ag.n_ttl_expired,
           "n_instant_eid": ag.n_instant_eid,
           "n_instant_global": ag.n_instant_global}
    return row


def run_plain(arm, fam, s, protocol):
    base = TBAND if protocol == "T" else BAND
    cfg0 = D.transfer_world(fam, base + s)
    env = ViabilityEnv(cfg0)
    obs = env.reset()
    steps = meals = 0
    if arm == "v015":
        ag = D.CuriosityAgent(cfg0, **D.V015)
        ag.reset()
    for step in range(TOTAL):
        if protocol == "S" and step > 0 and step % SP == 0:
            D.switch_phase(env, fam, pseed(s, step // SP))
            obs = env._observe()
        if not obs.alive:
            break
        if arm == "v015":
            a = ag.act(obs)
        else:
            a = D._oracle_pick(env, env._state)
        sr = env.step(a)
        if arm == "v015":
            ag.learn_step(a, sr.info, sr.observation)
        if float(sr.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
        obs = sr.observation
        steps += 1
        if sr.done:
            break
    return {"arm": arm, "protocol": protocol, "family": fam, "s": s,
            "alive": int(steps >= TOTAL and obs.alive), "steps": steps,
            "meals": meals, "energy_end": round(float(obs.energy), 4)}


def worker(t):
    arm, fam, s, protocol = t
    if arm in CERT_ARMS:
        return run_cert(arm, fam, s, protocol)
    return run_plain(arm, fam, s, protocol)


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


def alive_map(rows, arm, fam, protocol="S"):
    return {r["s"]: r["alive"] for r in rows
            if r["arm"] == arm and r["family"] == fam
            and r["protocol"] == protocol}


def mean_alive(rows, arm, fam, protocol="S"):
    g = [r["alive"] for r in rows if r["arm"] == arm and r["family"] == fam
         and r["protocol"] == protocol]
    return round(sum(g) / len(g), 4) if g else None


def agg(rows, arm, fam, protocol="S"):
    g = [r for r in rows if r["arm"] == arm and r["family"] == fam
         and r["protocol"] == protocol]
    return {"violations": sum(r["n_violations"] for r in g),
            "claims": sum(r["n_claims"] for r in g),
            "veto": sum(r["n_veto"] for r in g),
            "ttl_expired": sum(r["n_ttl_expired"] for r in g),
            "instant_eid": sum(r["n_instant_eid"] for r in g),
            "instant_global": sum(r["n_instant_global"] for r in g),
            "dual_fires": sum(r["n_invalidations"] for r in g),
            "n_lives": len(g)}


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1062 on disk first"
    t0 = time.time()

    # ---- C0: default branch bit-exact -----------------------------------------
    c0_rows = []
    for s in range(20):
        cfg0 = D.transfer_world(FAMS[0], pseed(s, 0))
        env = ViabilityEnv(cfg0)
        ag = CertTTLAgent(cfg0, certify_constraint=False, **D.V015)
        ag.reset()
        obs = env.reset()
        for step in range(TOTAL):
            if step > 0 and step % SP == 0:
                D.switch_phase(env, FAMS[0], pseed(s, step // SP))
                obs = env._observe()
            if not obs.alive:
                break
            a = ag.act(obs)
            sr = env.step(a)
            ag.learn_step(a, sr.info, sr.observation)
            obs = sr.observation
            if sr.done:
                break
        ref = run_plain("v015", FAMS[0], s, "S")
        c0_rows.append({"s": s, "off_steps": obs.step, "v015_steps": ref["steps"],
                        "off_alive": int(obs.alive), "v015_alive": ref["alive"]})
    c0_match = all(x["off_steps"] == x["v015_steps"]
                   and x["off_alive"] == x["v015_alive"] for x in c0_rows)

    # ---- main band + T protocol ----------------------------------------------
    tasks = []
    for fam in FAMS:
        for s in range(N):
            for arm in ["v015", "oracle"] + list(CERT_ARMS):
                tasks.append((arm, fam, s, "S"))
        for s in range(TN):
            for arm in ["hyb_ref", "ttl25_eid"]:
                tasks.append((arm, fam, s, "T"))
    with Pool(6) as pool:
        rows = pool.map(worker, tasks, chunksize=8)
    rows.sort(key=lambda r: (r["protocol"], r["arm"], r["family"], r["s"]))

    # ---- G-replay: hyb_ref vs 1061 -------------------------------------------
    ref_payload = json.loads(REF1061.read_text(encoding="utf-8"))
    ref_sound = ref_payload["gates"]["G_sound"]
    replay = {}
    replay_ok = True
    for fam in FAMS:
        mine = agg(rows, "hyb_ref", fam)["violations"]
        theirs = ref_sound[fam]["hyb_violations"]
        lo, hi = theirs * 0.5, theirs * 1.5
        ok = (theirs == 0 and mine == 0) or (lo <= mine <= hi)
        replay[fam] = {"hyb_ref_violations": mine, "doc1061_violations": theirs,
                       "within_50pct": ok}
        replay_ok = replay_ok and ok

    # ---- gates ----------------------------------------------------------------
    sound, retain, headroom, survival = {}, {}, {}, {}
    for fam in FAMS:
        ref_claims = agg(rows, "hyb_ref", fam)["claims"]
        sound[fam], retain[fam] = {}, {}
        for arm in list(CERT_ARMS):
            a = agg(rows, arm, fam)
            sound[fam][arm] = {"violations": a["violations"],
                               "claims": a["claims"], "veto": a["veto"],
                               "ttl_expired": a["ttl_expired"],
                               "instant_eid": a["instant_eid"],
                               "instant_global": a["instant_global"],
                               "dual_fires": a["dual_fires"]}
            retain[fam][arm] = {"claims": a["claims"], "ref_claims": ref_claims,
                                "ratio": round(a["claims"] / ref_claims, 4)
                                if ref_claims else None,
                                "pass": bool(ref_claims and
                                             a["claims"] >= 0.5 * ref_claims)}
        om = alive_map(rows, "oracle", fam)
        vm = alive_map(rows, "v015", fam)
        mc = mcnemar([(om[s], vm[s]) for s in sorted(om)])
        o, v = mean_alive(rows, "oracle", fam), mean_alive(rows, "v015", fam)
        headroom[fam] = {"oracle_S": o, "v015_S": v,
                         "gap_pp": round((o - v) * 100, 4),
                         "oracle_minus_v015": mc,
                         "has_space": bool(mc["ci95_pp"][0] > 0
                                           and (o - v) >= 0.05)}
        survival[fam] = {"v015_S": v}
        for arm in list(CERT_ARMS):
            hm = alive_map(rows, arm, fam)
            mc2 = mcnemar([(hm[s], vm[s]) for s in sorted(hm)])
            survival[fam][arm] = {"S": mean_alive(rows, arm, fam),
                                  "minus_v015": mc2,
                                  "has_space": headroom[fam]["has_space"]}

    quiet = {}
    quiet_ok = True
    for fam in FAMS:
        a = agg(rows, "ttl25_eid", fam, "T")
        fires = a["instant_eid"] + a["instant_global"] + a["dual_fires"]
        ok = fires <= 5
        quiet[fam] = {"instant_eid": a["instant_eid"],
                      "instant_global": a["instant_global"],
                      "dual_fires": a["dual_fires"], "total_fires": fires,
                      "ttl_expired": a["ttl_expired"], "pass": ok}
        quiet_ok = quiet_ok and ok

    # ---- zero-drift -----------------------------------------------------------
    idx = {(r["protocol"], r["arm"], r["family"], r["s"]):
           json.dumps(r, sort_keys=True, ensure_ascii=False) for r in rows}
    zbad = []
    for s in range(5):
        again = run_cert("ttl25_eid", FAMS[0], s, "S")
        k = ("S", "ttl25_eid", FAMS[0], s)
        if json.dumps(again, sort_keys=True, ensure_ascii=False) != idx[k]:
            zbad.append(s)

    gates = {"C0_default_bitexact": {"pass": c0_match, "n": 20,
                                     "detail": c0_rows[:5]},
             "G_replay": {"pass": replay_ok, "detail": replay},
             "G_sound": sound, "G_retain": retain,
             "G_quiet": {"pass": quiet_ok, "detail": quiet},
             "G_headroom": headroom,
             "G_zero_drift": {"pass": not zbad, "n": 5, "mismatch": zbad}}

    # ---- verdict tree (docs/1062 s5, frozen) ----------------------------------
    if not c0_match:
        verdict = "default_branch_drift_refuted"
    elif not replay_ok:
        verdict = "device_fidelity_suspect"
    else:
        all_sound = all(sound[f][a]["violations"] == 0
                        for f in FAMS for a in SOUND_ARMS)
        all_retain = all(retain[f][a]["pass"] for f in FAMS for a in SOUND_ARMS)
        any_sound = any(all(sound[f][a]["violations"] == 0 for f in FAMS)
                        and all(retain[f][a]["pass"] for f in FAMS)
                        for a in SOUND_ARMS)
        zero_any = any(all(sound[f][a]["violations"] == 0 for f in FAMS)
                       for a in SOUND_ARMS)
        if all_sound and all_retain and quiet_ok:
            verdict = "soundness_restored_ttl_plus_instant"
        elif any_sound and quiet_ok:
            verdict = "soundness_restored_partial"
        elif zero_any:
            verdict = "sound_but_degenerate"
        else:
            verdict = "ttl_instant_insufficient"

    payload = {"probe": "stage3b_ttl", "prereg": "docs/1062",
               "verdict": verdict, "verdict_tree": "docs/1062 s5 first match frozen",
               "band": [BAND, BAND + N - 1], "t_band": [TBAND, TBAND + TN - 1],
               "stride": STRIDE, "n": N, "t_n": TN,
               "src_modified": False, "baseline_unchanged": True,
               "truth_used_for_scoring_only": True,
               "gates": gates, "survival_descriptive": survival,
               "per_life": rows, "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("C0 default bitexact:", c0_match)
    print("G-replay:", json.dumps(replay, ensure_ascii=False))
    for fam in FAMS:
        print(f"\n{fam}: sound {json.dumps(sound[fam], ensure_ascii=False)}")
        print(f"  retain {json.dumps(retain[fam], ensure_ascii=False)}")
        print(f"  headroom {json.dumps(headroom[fam], ensure_ascii=False)}")
    print("G-quiet:", json.dumps(quiet, ensure_ascii=False))
    print("zero_drift:", gates["G_zero_drift"])
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())