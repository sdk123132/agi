"""docs/1414: does the IN criterion have a DECISION EXIT in the D1 device?

Twelve rounds (1370..1393) judged the criterion layer. None asked whether
changing the IN verdict changes the agent's ACTIONS at all.

Method (identity placebo, docs/1019): force the IN verdict to two opposite
extremes on the SAME observation stream and compare action sequences bitwise.
  base       -- unmodified
  force_in   -- every certification branch returns "in"
  force_amb  -- what would be "in" becomes "amb" (out untouched)
  force_out  -- what would be "in" becomes "out"   [DISCRIMINATION ARM]

If force_in == force_amb bitwise AND force_out differs => IN has NO decision
exit in this device (provable identity, not a statistical inference).
If force_out ALSO does not differ => the certification branch never fires =>
E4_device_error, NOT "no exit".  This arm is mandatory (patch 3).

Device limits (docs/1414, quote with any result):
  * CertifiedCuriosityAgent family ONLY (where the two D1 flags live).
    InvariantChainAgent uses IN as its main FORAGE exit -- NOT judged here.
  * offline unit level, ZERO new band, ZERO new world (reuses D.transfer_world)
  * no survival endpoint, no src/ change, no default-flag change.

Deterministic reduction: sorted by (cond, n_poly, seed). Zero-drift: base rerun.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)
_k.SetPriorityClass(_k.GetCurrentProcess(), 0x00004000)  # BELOW_NORMAL

import argparse
import hashlib
import inspect
import io
import json
import sys
import time
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.environment import ViabilityEnv  # noqa: E402
from certified_curiosity_agent import CertifiedCuriosityAgent  # noqa: E402
from cert_ttl_agent import CertTTLAgent  # noqa: E402
from hazard_flag_agent import HazardFlagAgent  # noqa: E402
import multitrig1039_device as D  # noqa: E402

OUT = ROOT / "results" / "d1_in_decision_exit_1414.json"
TOTAL = D.TOTAL
SP_PHASE = D.STEPS_PER_PHASE
V015 = D.V015
CONDS = ("base", "force_in", "force_amb", "force_out")


class ForcedClaimAgent(CertTTLAgent):
    """Override ONLY _claim's verdict; geometry/learning untouched."""

    def __init__(self, config, force="base", **kw):
        self.force = force
        super().__init__(config, **kw)
        # after super(): reset() inside the parent may re-init cert state
        self.n_raw_in = 0
        self.n_raw_out = 0
        self.n_raw_amb = 0

    def reset(self):
        super().reset()
        self.n_raw_in = 0
        self.n_raw_out = 0
        self.n_raw_amb = 0

    def _claim(self, eid, p):
        c = super()._claim(eid, p)
        if c == "in":
            self.n_raw_in += 1
        elif c == "out":
            self.n_raw_out += 1
        else:
            self.n_raw_amb += 1
        if self.force == "force_in":
            return "in"
        if self.force == "force_amb" and c == "in":
            return "amb"
        if self.force == "force_out" and c == "in":
            return "out"
        return c


def act_fp(a):
    x = getattr(a, "x", None)
    y = getattr(a, "y", None)
    return (a.kind.value,
            None if x is None else round(float(x), 6),
            None if y is None else round(float(y), 6))


def run_life(force, fam, seed, band, n_poly):
    cfg0 = D.transfer_world(fam, D.phase_seed(seed, 0, band, D.PHASE_STRIDE))
    env = ViabilityEnv(cfg0)
    kw = dict(V015)
    kw.update(certify_constraint=True, cert_ttl=3, n_poly=n_poly)
    # n_poly may not be a kwarg of this agent; fall back cleanly.
    try:
        agent = ForcedClaimAgent(cfg0, force=force, **kw)
    except TypeError:
        kw.pop("n_poly", None)
        agent = ForcedClaimAgent(cfg0, force=force, **kw)
    agent.reset()
    obs = env.reset()
    seq = []
    steps = 0
    for step in range(TOTAL):
        if step > 0 and step % SP_PHASE == 0:
            D.switch_phase(env, fam,
                           D.phase_seed(seed, step // SP_PHASE, band, D.PHASE_STRIDE))
            obs = env._observe()
        if not obs.alive:
            break
        a = agent.act(obs)
        seq.append(act_fp(a))
        sr = env.step(a)
        agent.learn_step(a, sr.info, sr.observation)
        obs = sr.observation
        steps += 1
        if sr.done:
            break
    blob = json.dumps(seq, ensure_ascii=False, separators=(",", ":"))
    return {
        "cond": force, "family": fam, "seed": seed, "n_poly": n_poly,
        "steps": steps, "alive": int(steps >= TOTAL and obs.alive),
        "n_claims": len(agent.cert_claims),
        "n_raw_in": agent.n_raw_in, "n_raw_out": agent.n_raw_out,
        "n_raw_amb": agent.n_raw_amb,
        "n_cert_in": agent.n_cert_in, "n_cert_out": agent.n_cert_out,
        "n_veto": agent.n_veto,
        "act_sha": hashlib.sha256(blob.encode("utf-8")).hexdigest(),
        "act_seq": seq,
    }


def static_structure_check():
    """Confirm subclasses do not override the certification branch of act."""
    out = {}
    for cls in (CertifiedCuriosityAgent, CertTTLAgent, HazardFlagAgent):
        own = "act" in cls.__dict__
        src = inspect.getsource(cls.act) if own else ""
        out[cls.__name__] = {
            "defines_act": own,
            "act_mentions_claim": ("_claim" in src) if own else None,
            "act_len_lines": len(src.split("\n")) if own else 0,
        }
    # where does the IN verdict go in the base implementation?
    src = inspect.getsource(CertifiedCuriosityAgent.act)
    out["base_act_in_branch_returns_action"] = (
        'if c == "in":' in src and "return action" in src)
    out["base_act_source"] = src
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=12)
    ap.add_argument("--band", type=int, default=2199000)
    ap.add_argument("--family", default="sparse_8")
    ap.add_argument("--npoly", default="8,32")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    t0 = time.time()
    struct = static_structure_check()
    rows = []
    for n_poly in [int(z) for z in args.npoly.split(",")]:
        for cond in CONDS:
            for s in range(args.seeds):
                rows.append(run_life(cond, args.family, s, args.band, n_poly))
    # deterministic reduction
    rows.sort(key=lambda r: (r["cond"], r["n_poly"], r["seed"]))

    # zero-drift: rerun base
    drift = []
    for n_poly in [int(z) for z in args.npoly.split(",")]:
        for s in range(min(4, args.seeds)):
            a = run_life("base", args.family, s, args.band, n_poly)
            b = next(r for r in rows if r["cond"] == "base"
                     and r["n_poly"] == n_poly and r["seed"] == s)
            drift.append({"n_poly": n_poly, "seed": s,
                          "same": a["act_sha"] == b["act_sha"]})
    zero_drift = all(d["same"] for d in drift)

    # per-config verdicts
    verdicts = {}
    for n_poly in [int(z) for z in args.npoly.split(",")]:
        sub = [r for r in rows if r["n_poly"] == n_poly]
        by = {(r["cond"], r["seed"]): r for r in sub}
        n_claims = sum(r["n_claims"] for r in sub if r["cond"] == "base")
        raw_in = sum(r["n_raw_in"] for r in sub if r["cond"] == "base")
        # docs/1414 CORRECTION (self-caught, see docs/1417 s2):
        # force_in promotes AMB->IN as well, MANUFACTURING claims that the base
        # device never made. Any base-vs-force_in difference is therefore an
        # artefact of the probe, NOT evidence of an IN decision exit.
        # The clean contrast is base vs force_amb: it only DEMOTES real IN
        # claims, touching nothing else. force_out is the discrimination arm.
        diff_base_amb, diff_base_out, diff_base_in = [], [], []
        for s in range(args.seeds):
            fi, fa, fo, ba = (by[("force_in", s)], by[("force_amb", s)],
                              by[("force_out", s)], by[("base", s)])
            if ba["act_sha"] != fa["act_sha"]:
                diff_base_amb.append(s)
            if ba["act_sha"] != fo["act_sha"]:
                diff_base_out.append(s)
            if ba["act_sha"] != fi["act_sha"]:
                diff_base_in.append(s)
        if n_claims == 0:
            v = "E4_device_error"
        elif raw_in == 0:
            # no real IN claim exists to demote => no dose, cannot judge exit
            v = "E3_no_dose"
        elif not diff_base_out:
            v = "E4_device_error"      # discrimination arm inert
        elif not diff_base_amb:
            v = "E1_no_decision_exit"
        else:
            v = "E2_exit_exists"
        verdicts[str(n_poly)] = {
            "verdict": v,
            "base_total_claims": n_claims,
            "base_raw_in": raw_in,
            "base_raw_out": sum(r["n_raw_out"] for r in sub if r["cond"] == "base"),
            "base_raw_amb": sum(r["n_raw_amb"] for r in sub if r["cond"] == "base"),
            "seeds_base_ne_force_amb": diff_base_amb,
            "seeds_base_ne_force_out": diff_base_out,
            "seeds_base_ne_force_in_ARTEFACT": diff_base_in,
            "contrast_note": "exit judged by base-vs-force_amb (demotion only); "
                             "force_in also promotes AMB->IN and is NOT used "
                             "for the exit verdict (docs/1417 s2)",
            "n_seeds": args.seeds,
        }

    payload = {
        "prereg": "docs/1414",
        "device": "CertifiedCuriosityAgent family (CertTTLAgent subclass); "
                  "NOT InvariantChainAgent family",
        "limits": "offline unit level; zero new band; zero new world; "
                  "no survival endpoint; src untouched; defaults untouched",
        "family": args.family, "band": args.band, "seeds": args.seeds,
        "static_structure": struct,
        "verdicts": verdicts,
        "zero_drift": zero_drift, "drift_detail": drift,
        "rows": [{k: v for k, v in r.items() if k != "act_seq"} for r in rows],
        "elapsed_s": round(time.time() - t0, 2),
    }
    Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    print("STATIC:", json.dumps({k: v for k, v in struct.items()
                                 if k != "base_act_source"}, ensure_ascii=False))
    for k, v in verdicts.items():
        print(f"n_poly={k}: {v['verdict']} claims={v['base_total_claims']} "
              f"raw_in={v['base_raw_in']} raw_out={v['base_raw_out']} "
              f"diff(base,amb)={len(v['seeds_base_ne_force_amb'])} "
              f"diff(base,out)={len(v['seeds_base_ne_force_out'])}")
    print("zero_drift:", zero_drift, "elapsed", payload["elapsed_s"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())