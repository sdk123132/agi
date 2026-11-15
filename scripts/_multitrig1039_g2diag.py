"""docs/1039 G2 checker-diagnostic (internal, underscore): instrument the two
G2 r1 no-divergence lives (sparse_8 seeds 413 / 535) to determine WHY their
post-fire action digests coincide with carry.

Re-runs the four lives (2 seeds x {v015t_S, v015_S}) on the SAME consumed G2
seeds (rerun of worlds already consumed by the r1 G2 run - zero new band
consumption) and records per step: action digest, the agent's pending forage
target id (self._last_forage_id at act time - engine bookkeeping
curiosity_exploration.py:1528/1563/1942/1954), energy_gained, discovered,
energy.  Then compares trig vs carry POST-FIRE on three levels:
  (a) action-kind digest (the frozen G2 r1 criterion),
  (b) (digest, forage-target) stream,
  (c) (digest, forage-target, energy_gained) stream + meals_total.

Reading:
  - if (b)/(c) also coincide -> perception-rebuilt coincidence: the clear was
    behaviorally inert for that life because immediate re-observation rebuilt
    identical beliefs (constructive exception class, checker blind spot of the
    kind-level digest - to be disclosed, docs/1039 s13);
  - if (b) diverges -> the lives DID diverge in effect and the kind-level
    digest is blind (checker insufficiency, disclosed; the frozen prereg text
    reads at population level either way).

output: results/_multitrig1039_g2diag.json (internal artifact, underscore)
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import multitrig1039_device as D  # noqa: E402
from scripts.curiosity_exploration import CuriosityAgent  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

SEEDS = [413, 535]


class TargetAgent(D.TriggerAgent):
    """Records the pending forage target chosen at each act (engine field)."""

    def __init__(self, config, **kw):
        super().__init__(config, **kw)
        self.targets_last = []

    def act(self, obs):
        a = super().act(obs)
        self.targets_last.append(self._last_forage_id)
        return a


def run_instr(family: str, seed: int, flag: str) -> dict:
    band, stride = D.BAND, D.PHASE_STRIDE
    def pseed_for(p):   # noqa: E306
        return band + p * stride + seed
    cfg0 = transfer_world(family, pseed_for(0))
    if flag == "none":
        agent = TargetAgent(cfg0, memory_reset_trigger="none", **D.V015)
    else:
        agent = TargetAgent(cfg0, memory_reset_trigger=D.TRIGGER_NAME, **D.V015)
    agent.reset()
    env = ViabilityEnv(cfg0)
    obs = env.reset()
    rows = []
    for step in range(D.TOTAL):
        if step > 0 and step % D.STEPS_PER_PHASE == 0:
            D.switch_phase(env, family, pseed_for(step // D.STEPS_PER_PHASE))
            obs = env._observe()
        if not obs.alive:
            break
        a = agent.act(obs)
        tgt = agent.targets_last[-1]
        r = env.step(a)
        gained = float(r.info.get("energy_gained", 0.0) or 0.0)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        rows.append({"t": step, "a": D._act_digest(a), "tgt": tgt,
                     "gained": round(gained, 4),
                     "disc": agent.discovered, "energy": round(obs.energy, 3)})
    return {"family": family, "seed": seed, "flag": flag,
            "alive": int(obs.alive), "steps": len(rows),
            "meals_total": sum(1 for r in rows if r["gained"] > 0),
            "energy_end": rows[-1]["energy"] if rows else None,
            "rows": rows}


def main() -> int:
    out = {"seeds": SEEDS, "note": "rerun of consumed G2 seeds; checker diagnostic only"}
    cases = []
    for fam, s in [("sparse_8", x) for x in SEEDS]:
        trig = run_instr(fam, s, D.TRIGGER_NAME)
        carry = run_instr(fam, s, "none")
        # first fire step from the trigger ledger reconstruction: find the first
        # step where the trig agent's discovered dropped to 0 after being >0
        disc = [r["disc"] for r in trig["rows"]]
        f0 = None
        for i in range(1, len(disc)):
            if disc[i - 1] > 0 and disc[i] == 0:
                f0 = i - 1   # fire recorded at learn_step of step i-1
                break
        cmp_rows = {
            "family": fam, "seed": s, "first_fire_step": f0,
            "trig": {k: trig[k] for k in ("alive", "steps", "meals_total", "energy_end")},
            "carry": {k: carry[k] for k in ("alive", "steps", "meals_total", "energy_end")},
        }
        if f0 is None:
            cmp_rows["note"] = "no clear observed (instrumentation mismatch)"
            cases.append(cmp_rows)
            continue
        tp = trig["rows"][f0 + 1:]
        cp = carry["rows"][f0 + 1:]
        n = min(len(tp), len(cp))
        a_kind = [r["a"] for r in tp[:n]] == [r["a"] for r in cp[:n]]
        b_tgt = [(r["a"], r["tgt"]) for r in tp[:n]] == [(r["a"], r["tgt"]) for r in cp[:n]]
        c_full = [(r["a"], r["tgt"], r["gained"]) for r in tp[:n]] == \
                 [(r["a"], r["tgt"], r["gained"]) for r in cp[:n]]
        cmp_rows["post_steps_compared"] = n
        cmp_rows["same_action_kind_stream"] = a_kind
        cmp_rows["same_action_plus_target_stream"] = b_tgt
        cmp_rows["same_action_target_gained_stream"] = c_full
        # where does the target stream first differ (if it does)?
        first_diff = None
        for i in range(n):
            if (tp[i]["a"], tp[i]["tgt"]) != (cp[i]["a"], cp[i]["tgt"]):
                first_diff = i
                break
        cmp_rows["first_target_stream_diff_offset"] = first_diff
        cmp_rows["sample_post"] = [
            {"t": f0 + 1 + i, "trig": tp[i], "carry": cp[i]}
            for i in range(min(6, n))]
        cases.append(cmp_rows)
    out["cases"] = cases
    with open(os.path.join(ROOT, "results", "_multitrig1039_g2diag.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1)[:3000])
    print("saved -> results/_multitrig1039_g2diag.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
