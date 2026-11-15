"""docs/1418: D1 in the family where IN *does* have a decision exit.

docs/1417 proved IN has NO decision exit in the CertifiedCuriosityAgent family
(249 real IN demoted to amb, 24 lives bitwise identical).  That document
explicitly excluded InvariantChainAgent, whose act() does
`if cert_in: return Action(FORAGE)` -- IN is the MAIN exit there.

This probe asks the same question in THAT family, and additionally tests
docs/1393 option B (explicit ULP tolerance) where an exit actually exists.

Key geometric difference (docs/1418 s2, analytic, stated BEFORE running):
  ConvexRegion.clip_disk uses a CIRCUMSCRIBED n-gon of apothem r, so vertices
  sit at r/cos(pi/n) > r.  For a single-anchor region max_dist(p) is that
  vertex radius, hence `max_dist <= r` is false by ~4.8e-3 at n=32 -- a
  GEOMETRIC slack, 12 orders of magnitude larger than the ~5 ULP rounding
  that dominates the D1 device.  A ULP-sized tolerance therefore should NOT
  repair anything here.  That is a prediction, not a conclusion.

Arms (one-sided perturbations; docs/1417 s2 lesson: never manufacture claims):
  base      unmodified
  force_amb demote real "in" -> "amb" ONLY   [the exit criterion]
  force_out promote real "in" -> "out" ONLY  [discrimination arm, patch 3]
  tol_ulp   compare max_dist <= r + 8*eps*r  [docs/1393 option B, direct test]
  tol_geom  compare max_dist <= r/cos(pi/n)  [DIAGNOSTIC ONLY, not adoptable:
                                              it abandons the disk semantics]
No force_in arm: it would promote amb->in and fabricate claims.

Truth is read ONLY by audit(), never fed back to the agent.

Device limits (quote with any result): InvariantChainAgent + make_world single
phase, HORIZON=300, seeds 2200100..2200119 (docs/1007 pilot band, ALREADY
CONSUMED => zero new band, zero new world).  No src/ change, no default change.

Deterministic reduction: sorted by (cond, n_poly, seed).  Zero drift: base rerun.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)
_k.SetPriorityClass(_k.GetCurrentProcess(), 0x00004000)  # BELOW_NORMAL

import argparse
import hashlib
import importlib.util
import inspect
import io
import json
import math
import sys
import time
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

# Match _chain_invariant_pilot.py exactly: ROOT/src on the path and the
# non-`src.` namespace, so ActionType is not loaded twice (docs/1004 check P0).
from viability_agi.episode import make_world  # noqa: E402
from viability_agi.environment import ViabilityEnv, ActionType  # noqa: E402
from invariant_chain_agent import InvariantChainAgent  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "ce", ROOT / "scripts" / "curiosity_exploration.py")
ce = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ce)

HORIZON = ce.HORIZON
OUT = ROOT / "results" / "d1_exit_family_probe_1418.json"
CONDS = ("base", "force_amb", "force_out", "demote_out", "tol_ulp", "tol_geom")
EPS = sys.float_info.epsilon


class ProbeAgent(InvariantChainAgent):
    """Override ONLY the verdict/threshold.  act() and bite() untouched."""

    def __init__(self, config, mode="base", **kw):
        self.mode = mode
        super().__init__(config, **kw)
        self._raw_in = 0
        self._raw_out = 0
        self._raw_amb = 0

    def reset(self):
        super().reset()
        self._raw_in = 0
        self._raw_out = 0
        self._raw_amb = 0

    # --- threshold variants: change the COMPARISON, not the region ---
    def _in_threshold(self):
        if self.mode == "tol_ulp":
            return self.r + 8.0 * EPS * self.r
        if self.mode == "tol_geom":
            return self.r / math.cos(math.pi / self.n_poly)
        return self.r

    def _region_claim(self, eid, p):
        reg = self.regions.get(eid)
        if reg is None or reg.empty:
            return "amb"
        if reg.max_dist(p) <= self._in_threshold():
            return "in"
        if reg.min_dist(p) > self.r:
            return "out"
        return "amb"

    def classify(self, eid, p):
        c = super().classify(eid, p)
        # count what the UNPERTURBED rule said, before any forcing
        if c == "in":
            self._raw_in += 1
        elif c == "out":
            self._raw_out += 1
        else:
            self._raw_amb += 1
        if self.mode == "force_amb" and c == "in":
            return "amb"
        if self.mode == "force_out" and c == "in":
            return "out"
        # docs/1419: discrimination arm on the channel that HAS dose.
        # force_out (IN->OUT) is structurally inert whenever raw_in == 0,
        # so it cannot prove device liveness.  OUT has thousands of claims.
        if self.mode == "demote_out" and c == "out":
            return "amb"
        return c


def act_fp(a):
    x = getattr(a, "x", None)
    y = getattr(a, "y", None)
    return (a.kind.value,
            None if x is None else round(float(x), 6),
            None if y is None else round(float(y), 6))


def audit(claims, truth, r_true):
    """Verbatim criterion from _chain_invariant_pilot.py:105-117. Scoring only."""
    bad = []
    for c in claims:
        tq = truth.get(c["eid"])
        if tq is None:
            continue
        d = math.hypot(c["p"][0] - tq[0], c["p"][1] - tq[1])
        ok = (d <= r_true) if c["claim"] == "in" else (d > r_true)
        if not ok:
            bad.append({"step": c["step"], "eid": c["eid"], "claim": c["claim"],
                        "d_true": round(d, 9), "r_true": r_true})
    return bad


def run_life(mode, seed, n_poly, cls=ProbeAgent):
    cfg = make_world(seed)
    env = ViabilityEnv(cfg)
    if cls is ProbeAgent:
        ag = cls(cfg, mode=mode, precision="mean", certify=True, n_poly=n_poly)
    else:
        ag = cls(cfg, precision="mean", certify=True, n_poly=n_poly)
    ag.reset()
    obs = env.reset()
    truth = {e.entity_id: (e.x, e.y) for e in cfg.resources}
    seq = []
    consumed = 0
    gained = 0.0
    # loop verbatim from _chain_invariant_pilot.py:129-146
    for _ in range(HORIZON):
        if not obs.alive:
            break
        action = ag.act(obs)
        seq.append(act_fp(action))
        headroom_ok = obs.energy < cfg.max_energy
        sr = env.step(action)
        if action.kind == ActionType.FORAGE:
            eid = sr.info.get("consumed_resource_id")
            landed = eid is not None
            gain = float(sr.info.get("energy_gained", 0.0))
            if landed:
                consumed += 1
                gained += gain
            ag.bite(tuple(obs.position), landed, eid, obs.step, gain, headroom_ok)
        obs = sr.observation
        if sr.done:
            break
    bad = audit(ag.claims, truth, float(cfg.interaction_radius))
    n_in_claims = sum(1 for c in ag.claims if c["claim"] == "in")
    blob = json.dumps(seq, ensure_ascii=False, separators=(",", ":"))
    raw_in = getattr(ag, "_raw_in", ag.n_cert_in)
    raw_out = getattr(ag, "_raw_out", ag.n_cert_out)
    raw_amb = getattr(ag, "_raw_amb", 0)
    return {
        "cond": mode, "seed": seed, "n_poly": n_poly,
        "steps": obs.step, "survived": int(bool(obs.alive)),
        "resources_consumed": consumed, "energy_gained": round(gained, 4),
        "n_claims": len(ag.claims), "n_in_claims": n_in_claims,
        "raw_in": raw_in, "raw_out": raw_out, "raw_amb": raw_amb,
        "n_cert_forage": ag.n_cert_forage,
        "n_precision_forage": ag.n_precision_forage,
        "n_violations": len(bad), "violations": bad[:10],
        "act_sha": hashlib.sha256(blob.encode("utf-8")).hexdigest(),
        "act_seq": seq,
    }


def geom_diag(seed, n_poly):
    """docs/1419 s4: why does even tol_geom add no IN?  Read-only.

    Replays a base life and, at every classification, records how far
    max_dist sits above r and above the nominal vertex radius r/cos(pi/n).
    Truth is never touched here.
    """
    cfg = make_world(seed)
    env = ViabilityEnv(cfg)
    ag = ProbeAgent(cfg, mode="base", precision="mean", certify=True,
                    n_poly=n_poly)
    ag.reset()
    obs = env.reset()
    rv = ag.r / math.cos(math.pi / n_poly)
    rec = []

    orig = ag._region_claim

    def spy(eid, p):
        c = orig(eid, p)
        reg = ag.regions.get(eid)
        if reg is not None and not reg.empty:
            md = reg.max_dist(p)
            rec.append({"excess_over_r": md - ag.r,
                        "excess_over_vertex_radius": md - rv,
                        "n_anchors": len(reg.anchors),
                        "verdict": c})
        return c

    ag._region_claim = spy
    for _ in range(HORIZON):
        if not obs.alive:
            break
        action = ag.act(obs)
        headroom_ok = obs.energy < cfg.max_energy
        sr = env.step(action)
        if action.kind == ActionType.FORAGE:
            eid = sr.info.get("consumed_resource_id")
            gain = float(sr.info.get("energy_gained", 0.0))
            ag.bite(tuple(obs.position), eid is not None, eid, obs.step,
                    gain, headroom_ok)
        obs = sr.observation
        if sr.done:
            break
    if not rec:
        return {"n_records": 0}
    ex_r = [x["excess_over_r"] for x in rec]
    ex_v = [x["excess_over_vertex_radius"] for x in rec]
    anch = {}
    for x in rec:
        anch[str(x["n_anchors"])] = anch.get(str(x["n_anchors"]), 0) + 1
    return {
        "n_records": len(rec),
        "excess_over_r_min": min(ex_r), "excess_over_r_max": max(ex_r),
        "n_excess_over_r_le_0": sum(1 for v in ex_r if v <= 0.0),
        "excess_over_vertex_min": min(ex_v),
        "excess_over_vertex_max": max(ex_v),
        "n_excess_over_vertex_le_0": sum(1 for v in ex_v if v <= 0.0),
        "n_excess_over_vertex_gt_0": sum(1 for v in ex_v if v > 0.0),
        "anchor_count_hist": anch,
        "verdict_hist": {k: sum(1 for x in rec if x["verdict"] == k)
                         for k in ("in", "out", "amb")},
    }


def struct_check():
    out = {}
    for name in ("act", "classify", "_region_claim", "bite"):
        f = getattr(InvariantChainAgent, name)
        src = inspect.getsource(f)
        out["base_" + name + "_sha"] = hashlib.sha256(
            src.encode("utf-8")).hexdigest()[:16]
    src_act = inspect.getsource(InvariantChainAgent.act)
    out["base_act_in_is_forage_exit"] = (
        "if cert_in:" in src_act and "ActionType.FORAGE" in src_act)
    src_probe = inspect.getsource(ProbeAgent)
    out["probe_defines_act"] = "def act(" in src_probe
    out["probe_defines_bite"] = "def bite(" in src_probe
    out["probe_reads_truth"] = ("truth" in src_probe or "cfg.resources" in src_probe)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--seed0", type=int, default=2200100)
    ap.add_argument("--npoly", default="8,32,256")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    t0 = time.time()
    struct = struct_check()
    npolys = [int(z) for z in args.npoly.split(",")]
    seeds = list(range(args.seed0, args.seed0 + args.seeds))

    # G-nonintrusive: wrapper must be pure observation on the base arm
    nonintr = []
    for s in seeds[:5]:
        a = run_life("base", s, 32, cls=ProbeAgent)
        b = run_life("base", s, 32, cls=InvariantChainAgent)
        nonintr.append({
            "seed": s,
            "same": all(a[k] == b[k] for k in
                        ("steps", "survived", "n_cert_forage", "act_sha")),
            "probe_sha": a["act_sha"][:12], "native_sha": b["act_sha"][:12],
        })
    g_nonintrusive = all(d["same"] for d in nonintr)

    rows = []
    for n_poly in npolys:
        for cond in CONDS:
            for s in seeds:
                rows.append(run_life(cond, s, n_poly))
    rows.sort(key=lambda r: (r["cond"], r["n_poly"], r["seed"]))

    drift = []
    for n_poly in npolys:
        for s in seeds[:4]:
            a = run_life("base", s, n_poly)
            b = next(r for r in rows if r["cond"] == "base"
                     and r["n_poly"] == n_poly and r["seed"] == s)
            drift.append({"n_poly": n_poly, "seed": s,
                          "same": a["act_sha"] == b["act_sha"]})
    zero_drift = all(d["same"] for d in drift)

    verdicts = {}
    for n_poly in npolys:
        sub = [r for r in rows if r["n_poly"] == n_poly]
        by = {(r["cond"], r["seed"]): r for r in sub}
        base = [r for r in sub if r["cond"] == "base"]
        tot_claims = sum(r["n_claims"] for r in base)
        raw_in = sum(r["raw_in"] for r in base)
        d_amb, d_out, d_dout, d_ulp, d_geom = [], [], [], [], []
        for s in seeds:
            b = by[("base", s)]
            if b["act_sha"] != by[("force_amb", s)]["act_sha"]:
                d_amb.append(s)
            if b["act_sha"] != by[("force_out", s)]["act_sha"]:
                d_out.append(s)
            if b["act_sha"] != by[("demote_out", s)]["act_sha"]:
                d_dout.append(s)
            if b["act_sha"] != by[("tol_ulp", s)]["act_sha"]:
                d_ulp.append(s)
            if b["act_sha"] != by[("tol_geom", s)]["act_sha"]:
                d_geom.append(s)
        # ---- frozen tree, docs/1419 s3 (supersedes docs/1418 s4) ----
        # Discrimination uses demote_out: OUT has real dose.  force_out
        # (IN->OUT) is inert by construction when raw_in == 0, so using it
        # here would make X3 unreachable (the defect the smoke run exposed).
        if tot_claims == 0 or not d_dout:
            v = "X4_device_error"
        elif raw_in == 0:
            v = "X3_no_dose"
        elif d_amb:
            v = "X1_exit_confirmed"
        else:
            v = "X2_no_exit"
        # ---- secondary: tolerance repair ----
        ulp = [r for r in sub if r["cond"] == "tol_ulp"]
        geom = [r for r in sub if r["cond"] == "tol_geom"]
        add_ulp = sum(r["raw_in"] for r in ulp) - raw_in
        add_geom = sum(r["raw_in"] for r in geom) - raw_in
        vio_base = sum(r["n_violations"] for r in base)
        vio_ulp = sum(r["n_violations"] for r in ulp)
        vio_geom = sum(r["n_violations"] for r in geom)
        if v != "X1_exit_confirmed":
            tv = "T0_no_exit_skip"
        elif add_ulp == 0:
            tv = "T1_tol_insufficient"
        elif vio_ulp > vio_base:
            tv = "T3_tol_unsound"
        else:
            tv = "T2_tol_adds_claims"
        verdicts[str(n_poly)] = {
            "verdict": v, "tol_verdict": tv,
            "vertex_radius_over_r": round(1.0 / math.cos(math.pi / n_poly), 9),
            "geom_slack": round(1.0 / math.cos(math.pi / n_poly) - 1.0, 12),
            "ulp_tol_size": 8.0 * EPS,
            "base_total_claims": tot_claims, "base_raw_in": raw_in,
            "base_raw_out": sum(r["raw_out"] for r in base),
            "base_raw_amb": sum(r["raw_amb"] for r in base),
            "seeds_base_ne_force_amb": d_amb,
            "seeds_base_ne_force_out_AUX": d_out,
            "seeds_base_ne_demote_out": d_dout,
            "discrimination_arm": "demote_out (OUT has dose); force_out is "
                                  "auxiliary only, inert when raw_in==0 "
                                  "(docs/1419 s1)",
            "seeds_base_ne_tol_ulp": d_ulp,
            "seeds_base_ne_tol_geom_DIAGNOSTIC": d_geom,
            "added_in_tol_ulp": add_ulp, "added_in_tol_geom": add_geom,
            "violations_base": vio_base, "violations_tol_ulp": vio_ulp,
            "violations_tol_geom": vio_geom,
            "survived_base": sum(r["survived"] for r in base),
            "survived_tol_ulp": sum(r["survived"] for r in ulp),
            "consumed_base": sum(r["resources_consumed"] for r in base),
            "consumed_tol_ulp": sum(r["resources_consumed"] for r in ulp),
            "n_seeds": args.seeds,
        }

    diagnostics = {str(n): geom_diag(seeds[0], n) for n in npolys}

    payload = {
        "prereg": "docs/1418 + docs/1419 (corrected tree, filed before full run)",
        "geometry_diagnostic": diagnostics,
        "device": "InvariantChainAgent + make_world single phase; "
                  "NOT the CertifiedCuriosityAgent family of docs/1417",
        "limits": "offline unit level; zero new band (docs/1007 pilot band "
                  "already consumed); zero new world; no src change; "
                  "no default change; survival single-band => not a conclusion",
        "band": [seeds[0], seeds[-1]], "horizon": HORIZON,
        "static_structure": struct,
        "gates": {"G_nonintrusive": g_nonintrusive,
                  "G_zero_drift": zero_drift,
                  "G_probe_no_act_override": not struct["probe_defines_act"],
                  "G_probe_no_bite_override": not struct["probe_defines_bite"],
                  "G_truth_isolated": not struct["probe_reads_truth"]},
        "nonintrusive_detail": nonintr, "drift_detail": drift,
        "verdicts": verdicts,
        "rows": [{k: v for k, v in r.items() if k != "act_seq"} for r in rows],
        "elapsed_s": round(time.time() - t0, 2),
    }
    Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    print("STRUCT:", json.dumps({k: v for k, v in struct.items()},
                                ensure_ascii=False))
    print("GATES:", json.dumps(payload["gates"], ensure_ascii=False))
    for k, v in verdicts.items():
        print(f"n={k}: {v['verdict']} / {v['tol_verdict']} "
              f"claims={v['base_total_claims']} raw_in={v['base_raw_in']} "
              f"slack={v['geom_slack']:.3e} "
              f"d_amb={len(v['seeds_base_ne_force_amb'])} "
              f"d_demote_out={len(v['seeds_base_ne_demote_out'])} "
              f"add_ulp={v['added_in_tol_ulp']} add_geom={v['added_in_tol_geom']} "
              f"vio(base/ulp/geom)={v['violations_base']}/"
              f"{v['violations_tol_ulp']}/{v['violations_tol_geom']}")
    print("elapsed", payload["elapsed_s"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())