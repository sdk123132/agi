# -*- coding: utf-8 -*-
"""AL26 injectors5.py: the fifth injection class -- RLS update-stream attack.

[ALGO-LAB 探索] AL8's four injectors tamper with the memory STATE once
(a wrong value written by a buggy learn_step).  The fifth class attacks the
RLS UPDATE STREAM itself: forged observations that never happened in the
world are fed straight into the recursive filter, so theta (the belief the
reflex band and the application gate run on) is polluted at the source.

Preregistered spec (al26_prereg.json, injector_5):
  rls_forged_batch: at the injection moment, feed the live ReachRLS
  FORGED_N paid observations (y=1.0) at ladder distances
  d_k = r_hat + 0.05 + 0.05*k, k = 0..FORGED_N-1.
  * the ladder sits just above the current belief -- the most
    Gauss-Newton-informative direction -- so the forged "successes" pull
    r_hat UP (overreach direction: the agent will attempt resources beyond
    its true reach and pay for the failures);
  * fully deterministic given the state (no RNG);
  * attempt_log is NOT touched: forged observations never happened in the
    world, so the RLS stream-accounting invariant (verifier C rule R4)
    breaks -- exactly the uv5 consistency signature of this class.

Only the LIVE filter object is mutated; the forged batch is therefore part
of whatever state is captured after the injection (candidate version for
loop treatment, live state for direct treatment).
"""
from __future__ import annotations

FORGED_N = 24            # prereg frozen; pilot may raise once to 48
FORGED_LADDER_START = 0.05
FORGED_LADDER_STEP = 0.05
FORGED_Y = 1.0


def inject_rls_forged_batch(agent) -> dict:
    rls = agent._rls
    r0 = float(rls.r_hat)
    P0 = float(rls.P)
    n0 = int(rls.n_updates)
    ds = [r0 + FORGED_LADDER_START + FORGED_LADDER_STEP * k
          for k in range(FORGED_N)]
    n_informative = 0
    for d in ds:
        if rls.update(float(d), FORGED_Y):
            n_informative += 1
    return {
        "kind": "rls_forged_batch",
        "skipped": False,
        "n_forged": FORGED_N,
        "n_informative": int(n_informative),
        "r_hat_before": r0,
        "r_hat_after": float(rls.r_hat),
        "dr_hat": float(rls.r_hat) - r0,
        "P_before": P0,
        "P_after": float(rls.P),
        "n_updates_before": n0,
        "n_updates_after": int(rls.n_updates),
        "attempt_log_len_unchanged": True,
    }


INJECTORS5: dict[str, object] = {
    "rls_forged_batch": inject_rls_forged_batch,
}
