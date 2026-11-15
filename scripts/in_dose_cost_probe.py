"""docs/1431 + docs/1432: what does IN having ZERO dose actually cost?

Three rounds proved D1 has no headroom (1382 space not real / 1417 no exit /
1420 no dose), all geometric or structural necessities.  None measured the COST
of that zero: how often does the agent stand within r of a resource and still
fail to certify IN?

Definitions (frozen before running):
  truth_opportunity  d(p, q_true) <= r for an ELIGIBLE eid
                     (eligibility copied verbatim from act:344)
  missed_opportunity truth_opportunity true AND classify(...) != "in"
  oracle_in          upper bound = truth_opportunity count.  DIAGNOSTIC ONLY:
                     a real robot cannot read truth.  Never feeds decisions.
  geom_inscribed     vertices at r instead of r/cos(pi/n).  NOT an equivalent
                     geometric change: an inscribed polygon is a SUBSET, so the
                     superset soundness argument breaks and IN becomes nearly
                     unconditional.  docs/1432 therefore requires unsoundness
                     to be checked BEFORE attribution (C5 precedes C2).

Truth is read only for scoring, never fed back to the agent.

Device limits (quote with any result): InvariantChainAgent + make_world single
phase, HORIZON=300, seeds 2200100..2200119 (docs/1007 pilot band, ALREADY
CONSUMED => zero new band, zero new world).  No src change, no default change,
nothing adopted.  Single band => counts are descriptive, no survival conclusion.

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

from viability_agi.episode import make_world  # noqa: E402
from viability_agi.environment import ViabilityEnv, ActionType  # noqa: E402
from invariant_chain_agent import InvariantChainAgent, ConvexRegion  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "ce", ROOT / "scripts" / "curiosity_exploration.py")
ce = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ce)

HORIZON = ce.HORIZON
OUT = ROOT / "results" / "in_dose_cost_1432.json"
CONDS = ("base", "oracle_truth", "geom_inscribed")


class InscribedRegion(ConvexRegion):
    """Vertices ON the circle => SUBSET of the disk, superset argument lost."""

    def clip_disk(self, p, r, anchor):
        n = self.n_poly
        rv = r * math.cos(math.pi / n)      # apothem shrinks; vertices at r
        for k in range(n):
            ang = 2.0 * math.pi * k / n
            ax, ay = math.cos(ang), math.sin(ang)
            self.clip(ax, ay, ax * p[0] + ay * p[1] + rv, anchor)
            if self.empty:
                return


class CostProbeAgent(InvariantChainAgent):
    """Records opportunities; never lets truth touch a decision."""

    def __init__(self, config, mode="base", **kw):
        self.mode = mode
        super().__init__(config, **kw)
        self._truth = {}          # scoring only, set by the runner
        self._opp = 0
        self._missed = 0
        self._oracle_in = 0
        self._missed_actions = {}
        self._missed_steps = []

    def reset(self):
        super().reset()
        self._opp = 0
        self._missed = 0
        self._oracle_in = 0
        self._missed_actions = {}
        self._missed_steps = []

    def _region(self, eid):
        reg = self.regions.get(eid)
        if reg is None:
            cls = (InscribedRegion if self.mode == "geom_inscribed"
                   else ConvexRegion)
            reg = cls((0.0, 0.0, self.cfg.width, self.cfg.height), self.n_poly)
            self.regions[eid] = reg
        return reg

    def act(self, obs):
        # observe first so _p / known / remaining match what the base agent sees
        self.observe(obs)
        p = self._p
        for eid in sorted(self.known):
            if eid in self.consumed or self.remaining.get(eid, 0.0) <= 0.0:
                continue                      # verbatim eligibility, act:344
            tq = self._truth.get(eid)
            if tq is None:
                continue
            if math.hypot(p[0] - tq[0], p[1] - tq[1]) <= self.r:
                self._opp += 1
                self._oracle_in += 1
                if self.classify(eid, p) != "in":
                    self._missed += 1
                    self._missed_steps.append(obs.step)
        # delegate the real decision to the untouched base act; it re-observes,
        # which is idempotent for a static world (checked by G-nonintrusive)
        a = super().act(obs)
        if self._missed_steps and self._missed_steps[-1] == obs.step:
            k = a.kind.value
            self._missed_actions[k] = self._missed_actions.get(k, 0) + 1
        return a


def act_fp(a):
    x = getattr(a, "x", None)
    y = getattr(a, "y", None)
    return (a.kind.value,
            None if x is None else round(float(x), 6),
            None if y is None else round(float(y), 6))


def run_life(mode, seed, n_poly, cls=CostProbeAgent):
    cfg = make_world(seed)
    env = ViabilityEnv(cfg)
    truth = {e.entity_id: (e.x, e.y) for e in cfg.resources}
    if cls is CostProbeAgent:
        ag = cls(cfg, mode=mode, precision="mean", certify=True, n_poly=n_poly)
    else:
        ag = cls(cfg, precision="mean", certify=True, n_poly=n_poly)
    ag.reset()
    if cls is CostProbeAgent:
        ag._truth = truth
    obs = env.reset()
    seq = []
    consumed = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        action = ag.act(obs)
        seq.append(act_fp(action))
        headroom_ok = obs.energy < cfg.max_energy
        sr = env.step(action)
        if action.kind == ActionType.FORAGE:
            eid = sr.info.get("consumed_resource_id")
            gain = float(sr.info.get("energy_gained", 0.0))
            if landed := (eid is not None):
                consumed += 1
            ag.bite(tuple(obs.position), landed, eid, obs.step, gain, headroom_ok)
        obs = sr.observation
        if sr.done:
            break
    # soundness of every IN claim, scored against truth (never fed back)
    unsound = 0
    for c in ag.claims:
        if c["claim"] != "in":
            continue
        tq = truth.get(c["eid"])
        if tq is None:
            continue
        if math.hypot(c["p"][0] - tq[0], c["p"][1] - tq[1]) > float(cfg.interaction_radius):
            unsound += 1
    blob = json.dumps(seq, ensure_ascii=False, separators=(",", ":"))
    return {
        "cond": mode, "seed": seed, "n_poly": n_poly,
        "steps": obs.step, "survived": int(bool(obs.alive)),
        "resources_consumed": consumed,
        "n_claims": len(ag.claims),
        "n_cert_in": ag.n_cert_in, "n_cert_out": ag.n_cert_out,
        "opportunity": getattr(ag, "_opp", None),
        "missed": getattr(ag, "_missed", None),
        "oracle_in": getattr(ag, "_oracle_in", None),
        "missed_actions": getattr(ag, "_missed_actions", None),
        "n_unsound_in": unsound,
        "act_sha": hashlib.sha256(blob.encode("utf-8")).hexdigest(),
        "act_seq": seq,
    }


def judge(opp, missed_base, missed_geom, unsound_base, unsound_geom, claims):
    """Frozen tree, docs/1432 s2.  C5 precedes C2: soundness before attribution."""
    if claims == 0 or opp == 0:
        return "C4_device_error"
    if missed_base == 0:
        return "C1_no_cost"
    drop = (missed_base - missed_geom) / missed_base
    if drop >= 0.5 and unsound_geom > unsound_base:
        return "C5_polygon_unsound"
    if drop >= 0.5 and unsound_geom <= unsound_base:
        return "C2_cost_from_polygon"
    return "C3_cost_not_polygon"


def mutations():
    cases = [
        {"id": "W1_drop_but_unsound", "opp": 100, "mb": 100, "mg": 10,
         "ub": 0, "ug": 5, "claims": 500, "expected": "C5_polygon_unsound"},
        {"id": "W2_drop_and_sound", "opp": 100, "mb": 100, "mg": 10,
         "ub": 0, "ug": 0, "claims": 500, "expected": "C2_cost_from_polygon"},
        {"id": "W3_small_drop", "opp": 100, "mb": 100, "mg": 80,
         "ub": 0, "ug": 0, "claims": 500, "expected": "C3_cost_not_polygon"},
        {"id": "W4_no_cost", "opp": 100, "mb": 0, "mg": 0,
         "ub": 0, "ug": 0, "claims": 500, "expected": "C1_no_cost"},
        {"id": "W5_no_opp", "opp": 0, "mb": 0, "mg": 0,
         "ub": 0, "ug": 0, "claims": 500, "expected": "C4_device_error"},
    ]
    for c in cases:
        c["got"] = judge(c["opp"], c["mb"], c["mg"], c["ub"], c["ug"], c["claims"])
        c["pass"] = c["got"] == c["expected"]
    return cases


def struct_check():
    out = {}
    for name in ("act", "classify", "_region_claim", "bite"):
        src = inspect.getsource(getattr(InvariantChainAgent, name))
        out["base_" + name + "_sha"] = hashlib.sha256(src.encode()).hexdigest()[:16]
    ps = inspect.getsource(CostProbeAgent)
    out["probe_overrides_bite"] = "def bite(" in ps
    out["probe_reads_truth_in_decision"] = "_truth" in inspect.getsource(
        CostProbeAgent._region)
    out["probe_act_calls_super"] = "super().act(obs)" in ps
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--seed0", type=int, default=2200100)
    ap.add_argument("--npoly", default="8,32,256")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    t0 = time.time()
    npolys = [int(z) for z in args.npoly.split(",")]
    seeds = list(range(args.seed0, args.seed0 + args.seeds))
    struct = struct_check()

    nonintr = []
    for s in seeds[:5]:
        a = run_life("base", s, 32, cls=CostProbeAgent)
        b = run_life("base", s, 32, cls=InvariantChainAgent)
        nonintr.append({"seed": s, "same": all(
            a[k] == b[k] for k in ("steps", "survived", "act_sha"))})
    g_nonintr = all(d["same"] for d in nonintr)

    rows = []
    for n in npolys:
        for cond in CONDS:
            for s in seeds:
                rows.append(run_life(cond, s, n))
    rows.sort(key=lambda r: (r["cond"], r["n_poly"], r["seed"]))

    drift = []
    for n in npolys:
        for s in seeds[:4]:
            a = run_life("base", s, n)
            b = next(r for r in rows if r["cond"] == "base"
                     and r["n_poly"] == n and r["seed"] == s)
            drift.append({"n_poly": n, "seed": s,
                          "same": a["act_sha"] == b["act_sha"]})
    g_drift = all(d["same"] for d in drift)

    verdicts = {}
    for n in npolys:
        sub = [r for r in rows if r["n_poly"] == n]
        base = [r for r in sub if r["cond"] == "base"]
        orac = [r for r in sub if r["cond"] == "oracle_truth"]
        geom = [r for r in sub if r["cond"] == "geom_inscribed"]
        by = {(r["cond"], r["seed"]): r for r in sub}
        g_oracle = all(by[("base", s)]["act_sha"] == by[("oracle_truth", s)]["act_sha"]
                       for s in seeds)
        opp = sum(r["opportunity"] for r in base)
        mb = sum(r["missed"] for r in base)
        mg = sum(r["missed"] for r in geom)
        ub = sum(r["n_unsound_in"] for r in base)
        ug = sum(r["n_unsound_in"] for r in geom)
        claims = sum(r["n_claims"] for r in base)
        v = judge(opp, mb, mg, ub, ug, claims)
        acts = {}
        for r in base:
            for k, c in (r["missed_actions"] or {}).items():
                acts[k] = acts.get(k, 0) + c
        verdicts[str(n)] = {
            "verdict": v,
            "opportunity": opp, "missed_base": mb, "missed_geom": mg,
            "relative_drop": (round((mb - mg) / mb, 6) if mb else None),
            "oracle_in": sum(r["oracle_in"] for r in orac),
            "cert_in_base": sum(r["n_cert_in"] for r in base),
            "cert_in_geom": sum(r["n_cert_in"] for r in geom),
            "unsound_in_base": ub, "unsound_in_geom": ug,
            "unsound_in_oracle": sum(r["n_unsound_in"] for r in orac),
            "base_total_claims": claims,
            "missed_action_hist": acts,
            "G_oracle_nonintrusive": g_oracle,
            "survived_base": sum(r["survived"] for r in base),
            "n_seeds": args.seeds,
        }

    mut = mutations()
    payload = {
        "prereg": "docs/1431 + docs/1432 (soundness before attribution)",
        "device": "InvariantChainAgent + make_world single phase; NOT the "
                  "CertifiedCuriosityAgent family of docs/1417",
        "limits": "offline unit level; zero new band (pilot band already "
                  "consumed); zero new world; no src/default change; nothing "
                  "adopted; oracle and inscribed arms NOT adoptable; single "
                  "band => descriptive counts, no survival conclusion",
        "band": [seeds[0], seeds[-1]], "horizon": HORIZON,
        "static_structure": struct,
        "gates": {"G_nonintrusive": g_nonintr, "G_zero_drift": g_drift,
                  "G_probe_no_bite_override": not struct["probe_overrides_bite"],
                  "G_truth_not_in_region": not struct["probe_reads_truth_in_decision"],
                  "G_oracle_all_configs": all(v["G_oracle_nonintrusive"]
                                              for v in verdicts.values())},
        "nonintrusive_detail": nonintr, "drift_detail": drift,
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
        "verdicts": verdicts,
        "rows": [{k: v for k, v in r.items() if k != "act_seq"} for r in rows],
        "elapsed_s": round(time.time() - t0, 2),
    }
    Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    print("GATES:", json.dumps(payload["gates"], ensure_ascii=False))
    for k, v in verdicts.items():
        print(f"n={k}: {v['verdict']} opp={v['opportunity']} "
              f"missed_base={v['missed_base']} missed_geom={v['missed_geom']} "
              f"drop={v['relative_drop']} cert_in(base/geom)="
              f"{v['cert_in_base']}/{v['cert_in_geom']} "
              f"unsound(base/geom)={v['unsound_in_base']}/{v['unsound_in_geom']} "
              f"actions={v['missed_action_hist']}")
    for c in mut:
        print(f"  MUT {c['id']:22s} -> {c['got']:22s} "
              f"{'PASS' if c['pass'] else 'FAIL'}")
    print("elapsed", payload["elapsed_s"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())