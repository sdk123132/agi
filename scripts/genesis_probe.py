"""Read-only probe: does the current individual have any slot for
"not-yet-generated" (docs/107 §5), or is every next focus fully recomputable
from the state before the step?

This changes NO agent behaviour. It only records, per step:
  - the focus (which branch was taken, and which entity/frontier it targeted)
  - the candidate sources available at decision time (known entities, frontier cells)
  - whether a shadow copy of the agent, given the IDENTICAL pre-decision state,
    produces the identical focus (perfect recomputability check)

If all three come out closed/identical, there is no "not-yet-generated" slot in
this carrier: focus is a function of state, not something that happens.

Run: .venv\\Scripts\\python.exe scripts\\genesis_probe.py
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import SEED_BANDS, perturbed_world  # noqa: E402

_PLAN[0] = True

BRANCHES = ("target_chain", "target_frontier", "flee", "forage",
            "rest_hold", "rest_floor", "rest", "gamble_entity", "move_full")
PAIRS = ([(c, s) for c in ("clean", "p_body", "p_vision")
          for s in list(SEED_BANDS[c])[:8]])


def branch(before: dict, after: dict) -> str:
    changed = {k for k in after if after[k] != before.get(k, 0)}
    for k in BRANCHES:
        if k in changed:
            return k
    return "unclassified"


def trace(cond: str, seed: int, shadow: bool = False) -> dict:
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, plan=True)
    ag.reset()
    obs = env.reset()
    foci = []
    sources = []
    shadow_ok = shadow_n = 0
    for step in range(HORIZON):
        if not obs.alive:
            break
        known = sum(1 for e, m in ag.ents.items()
                    if e not in ag.depleted and m["rem"] > 0)
        sources.append((known, len(ag.frontier)))
        before = dict(ag.census)
        snap = copy.deepcopy(ag) if (shadow and step < 40) else None
        a = ag.act(obs)
        b = branch(before, ag.census)
        focus = (b, ag._last_forage_id)
        foci.append(focus)
        if snap is not None:
            b2before = dict(snap.census)
            snap.act(obs)
            b2 = branch(b2before, snap.census)
            shadow_n += 1
            shadow_ok += int((b2, snap._last_forage_id) == focus)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    return {"foci": foci, "sources": sources,
            "shadow_ok": shadow_ok, "shadow_n": shadow_n,
            "steps": obs.step, "alive": obs.alive}


def main() -> None:
    identical = 0
    alphabet = set()
    shadow_ok = shadow_n = 0
    empty_source = 0
    total_steps = 0
    rows = []
    for cond, seed in PAIRS:
        a = trace(cond, seed, shadow=True)
        b = trace(cond, seed, shadow=False)
        same = a["foci"] == b["foci"]
        identical += int(same)
        alphabet.update(x[0] for x in a["foci"])
        shadow_ok += a["shadow_ok"]
        shadow_n += a["shadow_n"]
        total_steps += a["steps"]
        empty_source += sum(1 for k, f in a["sources"] if k == 0 and f == 0)
        rows.append({"cond": cond, "seed": seed, "steps": a["steps"],
                     "identical_rerun": same,
                     "shadow_ok": a["shadow_ok"], "shadow_n": a["shadow_n"],
                     "distinct_entities_seen": max((k for k, _ in a["sources"]),
                                                   default=0)})
    print(f"lives={len(PAIRS)}  total steps={total_steps}")
    print(f"focus sequence identical on rerun : {identical}/{len(PAIRS)}")
    print(f"shadow recompute identical       : {shadow_ok}/{shadow_n} "
          f"({shadow_ok/max(1,shadow_n):.4f})")
    print(f"focus alphabet (fixed branches)  : {sorted(alphabet)}")
    print(f"steps with NO candidate source   : {empty_source}/{total_steps}")
    print("candidate sources at decision    : known entities + frontier cells only")
    out = ROOT / "results" / "genesis_probe.json"
    out.write_text(json.dumps({
        "version": "genesis-probe-read-only",
        "what": "is focus a function of pre-decision state?",
        "lives": len(PAIRS), "total_steps": total_steps,
        "identical_rerun": identical,
        "shadow_ok": shadow_ok, "shadow_n": shadow_n,
        "focus_alphabet": sorted(alphabet),
        "steps_without_candidate_source": empty_source,
        "rows": rows,
    }, indent=2))
    print(f"saved -> {out}")


if __name__ == "__main__":
    main()
