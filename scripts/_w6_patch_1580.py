# -*- coding: utf-8 -*-
"""docs/1580 Part A: patch scripts/d7_paid_resample.py with the
ENERGY_ZERO_REFUSE flag (default OFF = bit-identical frozen path).

Minimal diff: import bisect; module flag; refusal branch in
score_with_energy.  Idempotence guard: refuses to re-patch.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "scripts" / "d7_paid_resample.py"
src = P.read_text(encoding="utf-8")

if "ENERGY_ZERO_REFUSE" in src:
    print("already patched; nothing to do")
    raise SystemExit(0)

src = src.replace("import argparse\nimport json",
                  "import argparse\nimport bisect\nimport json", 1)

src = src.replace(
    "SUPPORT_PRIOR = (0.6, 1.6)\n",
    "SUPPORT_PRIOR = (0.6, 1.6)\n"
    "# docs/1580: energy-zero purchase refusal (docstring-promised, never\n"
    "# implemented; default OFF = frozen semantics bit-identical).\n"
    "ENERGY_ZERO_REFUSE = False\n", 1)

old = """    opps = row["opps"]
    passive = row["passive"]
    timeline = row["energy_timeline"]
    # cumulative sensing spend up to each step
    spend_events = []   # (step, cost)
    n_claim = n_wrong = 0
    bought_total = 0
    for o in opps:
        d_obs = o["d_obs"]
        lo_act = o["lo_act"]
        near = abs(d_obs - lo_act) <= band
        n_eff = 1
        if near and band > 0 and n_buy > 1:
            n_eff = n_buy
        # cost of this purchase
        cost = (n_eff - 1) * passive
        if cost > 0:
            spend_events.append((o["step"], cost))
            bought_total += (n_eff - 1)
"""
new = """    opps = row["opps"]
    passive = row["passive"]
    timeline = row["energy_timeline"]
    # cumulative sensing spend up to each step
    spend_events = []   # (step, cost)
    n_claim = n_wrong = 0
    bought_total = 0
    # docs/1580: greedy energy-zero refusal (default OFF -> bit-identical
    # frozen path).  When on, a purchase that would drive the running
    # minimum net energy <= 0 is refused (fall back to n_eff=1).
    refuse = ENERGY_ZERO_REFUSE
    cum_running = 0.0
    if refuse:
        steps_tl = [st for (st, _e) in timeline]
        sufmin = [0.0] * len(timeline)
        _m = float("inf")
        for _i in range(len(timeline) - 1, -1, -1):
            _e = timeline[_i][1]
            if _e < _m:
                _m = _e
            sufmin[_i] = _m
    for o in opps:
        d_obs = o["d_obs"]
        lo_act = o["lo_act"]
        near = abs(d_obs - lo_act) <= band
        n_eff = 1
        if near and band > 0 and n_buy > 1:
            n_eff = n_buy
        # cost of this purchase
        cost = (n_eff - 1) * passive
        if cost > 0 and refuse:
            _j0 = bisect.bisect_left(steps_tl, o["step"])
            _emin = sufmin[_j0] if _j0 < len(steps_tl) else None
            if _emin is not None and _emin - cum_running - cost <= 0:
                n_eff = 1
                cost = 0.0
        if cost > 0:
            spend_events.append((o["step"], cost))
            bought_total += (n_eff - 1)
            cum_running += cost
"""
assert old in src, "score_with_energy anchor not found"
src = src.replace(old, new, 1)
P.write_text(src, encoding="utf-8")
print("patched OK")
