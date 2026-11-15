"""DESIGN PROBE for docs/1039 (dual-signal trigger) - internal, underscore.

Runs on Agent D1's ALREADY-CONSUMED G2 seeds (band 2175400, s in [400,440),
phase blocks 2175800-2175839 / 2176400-2176439 / 2177000-2177039) - rerun of
consumed worlds, ZERO new band consumption.  Output informs the signal-B
mapping choice only; it is not gate or measurement data for docs/1039.

Question: which agent-observable "discovery" quantity actually diverges
between drift-S carry and static-T carry after the step-100 switch, per
family (sparse_8 / sparse_short6)?  Candidate quantities logged per step:
  - entity discoveries (self.discovered delta)
  - new cells (self.new_cells_seen delta)
  - meals (energy_gained > 0)
  - miss events (hard_miss + chase_miss, miss3_w100 semantics)
  - re-observation residuals (|new pos - EWMA pos| on known entities)
  - frontier / obs_cells / discovered levels, energy, sigma
Then several candidate B mappings are scored for T-false-fire vs S-fire.
"""
from __future__ import annotations

import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent  # noqa: E402
from scripts.memtrig1035_device import (  # noqa: E402
    BAND, FAMILIES, PHASE_STRIDE, STEPS_PER_PHASE, TOTAL, V015,
    _spawn_dist, phase_seed, switch_phase)
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

PROBE_SEEDS = 40          # s in [400, 400+40)
PROBE_S0 = 400
W = 100                   # miss3_w100 window (semantic reuse)
V015K = dict(V015)


class ProbeAgent(CuriosityAgent):
    """Logs residuals of re-observed KNOWN entities (pre-update) each step."""

    def __init__(self, config, **kw):
        super().__init__(config, **kw)
        self.residuals_last: list = []

    def _perceive(self, obs):
        self.residuals_last = []
        self.contra_last = 0
        for e in obs.visible_resources:
            m = self.ents.get(e.entity_id)
            if m is not None:
                res = math.hypot(e.x - m["x"], e.y - m["y"])
                self.residuals_last.append(res)
                if res > 2.0:   # engine's own noise-evidence clip, :750
                    self.contra_last += 1
        super()._perceive(obs)


def run_probe_life(family: str, s: int, protocol: str) -> dict:
    band = BAND
    if protocol == "T":
        pseed_for = lambda p: phase_seed(s, 0, band, PHASE_STRIDE)   # noqa: E731
    else:
        pseed_for = lambda p: phase_seed(s, p, band, PHASE_STRIDE)   # noqa: E731
    cfg0 = transfer_world(family, phase_seed(s, 0, band, PHASE_STRIDE))
    agent = ProbeAgent(cfg0, **V015K)
    agent.reset()
    env = ViabilityEnv(cfg0)
    obs = env.reset()
    rows = []
    miss_events = []          # (step, kind)
    for step in range(TOTAL):
        if protocol == "S" and step > 0 and step % STEPS_PER_PHASE == 0:
            switch_phase(env, family, pseed_for(step // STEPS_PER_PHASE))
            obs = env._observe()
        if not obs.alive:
            break
        disc0, cells0 = agent.discovered, agent.new_cells_seen
        nf0, nc0 = len(agent.frontier), len(agent.obs_cells)
        miss_before = sum(m["misses"] for m in agent.ents.values())
        a = agent.act(obs)
        disc_d = agent.discovered - disc0
        cells_d = agent.new_cells_seen - cells0
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        miss_after = sum(m["misses"] for m in agent.ents.values())
        obs = r.observation
        kind = a.kind.value
        gained = float(r.info.get("energy_gained", 0.0) or 0.0)
        ev = None
        if kind == "forage" and gained <= 0.0:
            ev = "hard_miss"
        elif kind == "move" and miss_after > miss_before:
            ev = "chase_miss"
        if ev:
            miss_events.append((step, ev))
        rows.append({
            "t": step, "kind": kind, "meal": int(gained > 0),
            "disc_d": disc_d, "cells_d": cells_d,
            "frontier": nf0, "obs_cells": nc0,
            "discovered": disc0, "energy": round(obs.energy, 3),
            "res_max": round(max(agent.residuals_last), 4) if agent.residuals_last else None,
            "n_res_obs": len(agent.residuals_last),
            "n_contra": agent.contra_last,
            "sigma": round(agent.sigma, 4),
        })
    return {"family": family, "s": s, "protocol": protocol,
            "alive": int(obs.alive), "steps": len(rows),
            "rows": rows, "miss_events": miss_events,
            "spawn": round(_spawn_dist(cfg0, env.reset.__self__._state.position), 4) if False else None}


def window_rate(rows, t0, t1, key, count_key=None):
    """Sum of key (or count of rows where key truthy) over [t0, t1) / (t1-t0)."""
    n = 0.0
    tot = 0.0
    for r in rows:
        if t0 <= r["t"] < t1:
            tot += 1.0
            if count_key is None:
                n += float(r[key])
            else:
                n += 1.0 if r[key] else 0.0
    return n / tot if tot else None


def main() -> None:
    lives = []
    for fam in FAMILIES:
        for s in range(PROBE_S0, PROBE_S0 + PROBE_SEEDS):
            for proto in ("S", "T"):
                lives.append(run_probe_life(fam, s, proto))
    out = {"probe_seeds": f"{PROBE_S0}-{PROBE_S0+PROBE_SEEDS-1}",
           "band": BAND, "note": "rerun of D1 consumed G2 seeds; design only"}
    # ---- per-phase aggregate table -------------------------------------
    table = {}
    for fam in FAMILIES:
        for proto in ("S", "T"):
            sel = [L for L in lives if L["family"] == fam and L["protocol"] == proto]
            agg = {}
            for ph in range(3):
                t0, t1 = ph * 100, (ph + 1) * 100
                def mean(key, count_key=None, live=None, none_safe=False):  # noqa: E306
                    vals = []
                    for L in sel:
                        rr = L["rows"]
                        # rates use only steps actually lived in the window
                        sub = [r for r in rr if t0 <= r["t"] < t1]
                        if not sub:
                            continue
                        if count_key is None:
                            if none_safe:
                                nn = [float(r[key]) for r in sub if r[key] is not None]
                                vals.append(sum(nn) / len(nn) if nn else None)
                            else:
                                vals.append(sum(float(r[key]) for r in sub) / len(sub))
                        else:
                            vals.append(sum(1.0 for r in sub if r[key]) / len(sub))
                    vv = [x for x in vals if x is not None]
                    return sum(vv) / len(vv) if vv else None
                agg[f"ph{ph}"] = {
                    "n_lives_in_window": sum(1 for L in sel
                                             if any(t0 <= r["t"] < t1 for r in L["rows"])),
                    "disc_per_step": mean("disc_d"),
                    "cells_per_step": mean("cells_d"),
                    "meals_per_step": mean("meal", count_key=True),
                    "res_max_mean": mean("res_max", none_safe=True),
                    "frontier_mean": mean("frontier"),
                    "obs_cells_mean": mean("obs_cells"),
                    "energy_mean": mean("energy"),
                }
            # miss events per phase
            miss_ph = [0, 0, 0]
            for L in sel:
                for st, _k in L["miss_events"]:
                    miss_ph[min(2, st // 100)] += 1
            agg["miss_events_ph"] = miss_ph
            # lives with >=3 miss events in some 100-window after step 100
            n_a_pos = 0
            for L in sel:
                steps_ev = [st for st, _k in L["miss_events"]]
                fired = False
                for st in steps_ev:
                    w0 = st - W + 1
                    c = sum(1 for x in steps_ev if w0 <= x <= st)
                    if c >= 3 and st >= 100:
                        fired = True
                        break
                n_a_pos += int(fired)
            agg["A_fire_lives_of"] = [n_a_pos, len(sel)]
            table[f"{fam}_{proto}"] = agg
    out["table"] = table
    # ---- candidate B mapping scores -------------------------------------
    # B1: entity-discovery collapse vs birth reference (first W_b=100 steps):
    #     fire at first t>=100 where sum(disc_d, t-99..t) < 0.5 * disc[0,100)
    # B2: same with new cells as the discovery quantity
    # B3: entity-discovery collapse vs structural floor GRID_N*GRID_N/HORIZON/2
    # B4: meal-rate collapse vs birth meal rate (first 100)
    # B5: residual spike: any re-observed known entity with residual > 2.0
    #     (engine's own sigma cap constant) - perceptual contradiction
    scores = {}
    for fam in FAMILIES:
        for proto in ("S", "T"):
            sel = [L for L in lives if L["family"] == fam and L["protocol"] == proto]
            sc = {k: 0 for k in ("B1", "B2", "B4", "B5",
                                 "B6_contra3", "OR_AB6", "A_only", "B6_only")}
            fire_steps = {k: [] for k in sc}
            for L in sel:
                rows = L["rows"]
                disc_birth = sum(r["disc_d"] for r in rows if r["t"] < 100)
                cells_birth = sum(r["cells_d"] for r in rows if r["t"] < 100)
                meals_birth = sum(r["meal"] for r in rows if r["t"] < 100)
                # miss events from this life (miss3_w100 semantics)
                a_steps = [st for st, _k in L["miss_events"]]
                fired = {k: False for k in sc}
                for r in rows:
                    t = r["t"]
                    # B6: >=3 contradiction events (residual > 2.0 on known
                    # re-observation) inside W=100 agent-step window
                    w0 = t - W + 1
                    n_contra_w = sum(x["n_contra"] for x in rows if w0 <= x["t"] <= t)
                    a_fire = any(w0 <= st <= t and
                                 sum(1 for y in a_steps if w0 <= y <= t) >= 3
                                 for st in a_steps)
                    if not fired["B6_contra3"] and t >= 100 and n_contra_w >= 3:
                        fired["B6_contra3"] = True
                        fire_steps["B6_contra3"].append(t)
                    if not fired["OR_AB6"] and t >= 100 and (n_contra_w >= 3 or a_fire):
                        fired["OR_AB6"] = True
                        fire_steps["OR_AB6"].append(t)
                    if t < 100:
                        continue
                    win = [x for x in rows if w0 <= x["t"] <= t]
                    if len(win) < W:
                        continue
                    d_rate = sum(x["disc_d"] for x in win) / W
                    c_rate = sum(x["cells_d"] for x in win) / W
                    m_rate = sum(x["meal"] for x in win) / W
                    if not fired["B1"] and disc_birth > 0 and \
                            d_rate < 0.5 * disc_birth / 100.0:
                        fired["B1"] = True
                        fire_steps["B1"].append(t)
                    if not fired["B2"] and cells_birth > 0 and \
                            c_rate < 0.5 * cells_birth / 100.0:
                        fired["B2"] = True
                        fire_steps["B2"].append(t)
                    if not fired["B4"] and meals_birth >= 2 and \
                            m_rate < 0.5 * meals_birth / 100.0:
                        fired["B4"] = True
                        fire_steps["B4"].append(t)
                    if not fired["B5"] and r["res_max"] is not None \
                            and r["res_max"] > 2.0:
                        fired["B5"] = True
                        fire_steps["B5"].append(t)
                # A-only / B6-only attribution (which signal carries each life)
                a_any = fired["OR_AB6"] and any(
                    (t - W + 1) <= st <= t and
                    sum(1 for y in a_steps if (t - W + 1) <= y <= t) >= 3
                    for st in a_steps for t in [st])
                b_any = fired["B6_contra3"]
                if fired["OR_AB6"]:
                    if a_any and not b_any:
                        sc["A_only"] += 1
                    elif b_any and not a_any:
                        sc["B6_only"] += 1
                for k in ("B1", "B2", "B4", "B5", "B6_contra3", "OR_AB6"):
                    sc[k] += int(fired[k])
            scores[f"{fam}_{proto}"] = {
                "n_lives": len(sel),
                **{k: f"{v}/{len(sel)}" for k, v in sc.items()},
                "first_fire_median": {k: (sorted(v)[len(v)//2] if v else None)
                                      for k, v in fire_steps.items()},
            }
    out["candidates"] = scores
    with open(os.path.join(ROOT, "results", "_multitrig1039_design_probe.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out["table"], indent=1))
    print(json.dumps(out["candidates"], indent=1))


if __name__ == "__main__":
    main()
