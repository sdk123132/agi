"""docs/1611 Step 1: READ-ONLY diagnosis of the claim-use point on the main line.

Question: does `mech_agent._choose_by_mechanism` ever USE a mechanism claim that
has already been refuted, without checking?

Counts (exact, no sampling error):
  n_use              predict() returned non-None during forward simulation
  n_use_refuted      the used action-kind had a refutation recorded at or before
                     that step, with no later accept covering it
  n_use_no_account   validity undecidable from the existing ledger (A6 bottom)

ZERO src behaviour change: we wrap learner.predict with a counting proxy that
delegates verbatim. No new ledger is created. No new seed band is consumed
(reuses the smoke-test worlds 200000+i, an existing diagnostic device).

Exits (docs/1611 s2, mutually exclusive, in order):
  n_use == 0                     -> S1_device_starved
  n_use_refuted == 0             -> S1_no_gap
  else                           -> gap exists, Step 2 permitted
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import MechAgent, MechLearner
from viability_agi.environment import ViabilityEnv
from viability_agi.episode import make_world, run_episode

OUT = ROOT / "results" / "a6_use_point_diag_1611_r2.json"
LEARNER_PATH = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"
N_LIVES = 40
HORIZON = 100


class CountingLearner:
    """Transparent proxy: delegates every attribute, counts predict() uses.

    Delegation is verbatim -- the returned value is the wrapped learner's own
    object, unmodified. This changes no decision.
    """

    def __init__(self, inner):
        self._inner = inner
        self.n_predict = 0
        self.n_use = 0
        self.n_use_refuted = 0
        self.n_use_no_account = 0
        self.uses = []
        # CORRECTION (docs/1611 s1 self-audit): the loaded learner carries 1557
        # refutations accumulated across 60 TRAINING lives, whose anchor.step is a
        # per-life local step number. Comparing those to the current life's step is
        # meaningless and inflated the first reading to 43.8%. Only refutations
        # produced DURING THIS LIFE may count. We snapshot the inherited count and
        # ignore everything at or below it.
        self._inherited_refs = len(getattr(inner, "refutations", []) or [])
        self.n_new_refs_this_life = 0

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def _refuted_kinds_at(self, step):
        """Kinds refuted WITHIN THIS LIFE at <= step, minus later accepts.

        Derived ONLY from the existing ledger (A2 single source). Inherited
        training-era refutations are excluded: their step numbers belong to other
        lives. Returns None only if the ledger is absent (A6 bottom).
        """
        inner = self._inner
        refs = getattr(inner, "refutations", None)
        if refs is None:
            return None
        fresh = refs[self._inherited_refs:]
        self.n_new_refs_this_life = len(fresh)
        ref_step = {}
        for r in fresh:
            k = r.get("action") or r.get("kind")
            a = r.get("anchor") or {}
            s = a.get("step") if isinstance(a, dict) else getattr(a, "step", None)
            if k is None or s is None:
                continue
            if s <= step:
                ref_step[k] = max(ref_step.get(k, -1), s)
        journal = getattr(inner, "journal", None)
        if journal is not None:
            for j in journal:
                if j.get("kind") == "accept":
                    a = j.get("anchor") or {}
                    s = a.get("step") if isinstance(a, dict) else getattr(a, "step", None)
                    tgt = j.get("target") or ""
                    k = tgt.split("-")[-1] if tgt else None
                    if k is not None and s is not None and k in ref_step and s > ref_step[k]:
                        del ref_step[k]
        return set(ref_step)

    def predict(self, obs, action):
        self.n_predict += 1
        out = self._inner.predict(obs, action)
        if out is None:
            return out
        self.n_use += 1
        step = getattr(obs, "step", None)
        refuted = self._refuted_kinds_at(step) if step is not None else None
        kind = getattr(action.kind, "value", str(action.kind))
        if refuted is None:
            self.n_use_no_account += 1
            verdict = "no_account"
        elif kind in refuted:
            self.n_use_refuted += 1
            verdict = "refuted"
        else:
            verdict = "clean"
        if len(self.uses) < 400:
            self.uses.append({"step": step, "kind": kind, "verdict": verdict})
        return out


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    if not LEARNER_PATH.exists():
        print("ERROR: trained learner not found:", LEARNER_PATH.name)
        return 1

    data = json.loads(LEARNER_PATH.read_text(encoding="utf-8"))
    base_learner = MechLearner.from_dict(data["learner"])
    n_mech = len(base_learner.mechanisms())
    n_refs = len(getattr(base_learner, "refutations", []) or [])
    print(f"loaded learner: {n_mech} mechanisms, {n_refs} refutations on record")

    # ledger shape probe: can facts_true be built at all?
    refs = getattr(base_learner, "refutations", []) or []
    sample = refs[0] if refs else None
    print("refutation record sample keys:", sorted(sample.keys()) if isinstance(sample, dict) else None)

    tot = {"n_predict": 0, "n_use": 0, "n_use_refuted": 0, "n_use_no_account": 0}
    tot_new_refs = 0
    per_life = []
    all_uses = []
    for i in range(N_LIVES):
        proxy = CountingLearner(MechLearner.from_dict(data["learner"]))
        agent = MechAgent(proxy, mode="mechanism", seed=100000 + i, horizon=3)
        env = ViabilityEnv(make_world(200000 + i))
        ep = run_episode(env, agent, horizon=HORIZON)
        for k in tot:
            tot[k] += getattr(proxy, k)
        tot_new_refs += proxy.n_new_refs_this_life
        per_life.append({
            "seed": 100000 + i, "world": 200000 + i,
            "steps": ep.steps, "survived": bool(ep.survived),
            "n_predict": proxy.n_predict, "n_use": proxy.n_use,
            "n_use_refuted": proxy.n_use_refuted,
            "n_use_no_account": proxy.n_use_no_account,
            "new_refs_this_life": proxy.n_new_refs_this_life,
        })
        all_uses.extend(proxy.uses[:20])

    if tot["n_use"] == 0:
        verdict = "S1_device_starved"
    elif tot["n_use_refuted"] == 0:
        verdict = "S1_no_gap"
    else:
        verdict = "gap_exists_step2_permitted"

    payload = {
        "docs": "1611", "step": 1, "nature": "read-only diagnosis, zero src change",
        "device": "smoke-test worlds 200000+i, trained learner band 2193000 v040",
        "n_lives": N_LIVES, "horizon": HORIZON,
        "learner_mechanisms": n_mech, "learner_refutations": n_refs,
        "refutation_keys": sorted(sample.keys()) if isinstance(sample, dict) else None,
        "totals": tot,
        "total_new_refs_this_life": tot_new_refs,
        "device_online_learning": tot_new_refs > 0,
        "r1_retracted": {
            "product": "a6_use_point_diag_1611.json",
            "r1_claim": "n_use_refuted=11120 / 25360 = 43.8%",
            "why_wrong": "compared inherited training-era refutations (60 other "
                         "lives, per-life local step numbers) against the current "
                         "life's step; run_episode and mech_agent never call "
                         "observe_fit, so this device produces ZERO new refutations "
                         "at run time",
            "status": "RETRACTED, original product kept unchanged (hard rule 4)",
        },
        "refuted_share": (tot["n_use_refuted"] / tot["n_use"]) if tot["n_use"] else None,
        "no_account_share": (tot["n_use_no_account"] / tot["n_use"]) if tot["n_use"] else None,
        "verdict": verdict,
        "per_life": per_life, "use_sample": all_uses[:200],
        "limits": "device is the smoke-test world family, NOT p_body/stage13; "
                  "facts_true derived from observed refutations only, which is NOT "
                  "the same as 'still true in the world' (D6 distance item 4, unclosed)",
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("totals:", json.dumps(tot))
    print("refuted_share:", payload["refuted_share"])
    print("no_account_share:", payload["no_account_share"])
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())