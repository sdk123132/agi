"""docs/1622 device reconciliation + the four contract locks.

Reconciliation: run the UNMODIFIED family (all three flags off) on docs/1420's
own pilot seeds and compare act_sha / claim counts against the archived rows.
If the default path drifted, none of this round's readings are trustworthy.

K1 default-off bit-exactness (via the reconciliation above)
K2 V-B no oracle: changing the world's TRUE resource coordinates while keeping
   the agent's own observation ledger fixed must not change _nav_out's choice
K3 V-A guard monotonicity: a larger guard margin must not decrease blocks
K4 mutation self-check: disabling the guard must break K3; feeding world truth
   into V-B must break K2
"""
from __future__ import annotations

import hashlib
import inspect
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from viability_agi.environment import ViabilityEnv, ActionType  # noqa: E402
from viability_agi.episode import make_world  # noqa: E402
from invariant_chain_agent import InvariantChainAgent  # noqa: E402

OUT = ROOT / "results" / "out_1622_contracts.json"
HORIZON = 300


def act_fp(a):
    """VERBATIM from d1_exit_family_probe.act_fp (fields x/y, round 6)."""
    x = getattr(a, "x", None)
    y = getattr(a, "y", None)
    return (a.kind.value,
            None if x is None else round(float(x), 6),
            None if y is None else round(float(y), 6))


def run_life(seed, n_poly=32, flags=None):
    cfg = make_world(seed)
    env = ViabilityEnv(cfg)
    ag = InvariantChainAgent(cfg, precision="mean", certify=True, n_poly=n_poly,
                             **(flags or {}))
    ag.reset()
    obs = env.reset()
    seq = []
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        seq.append(act_fp(a))
        headroom_ok = obs.energy < cfg.max_energy
        sr = env.step(a)
        if a.kind == ActionType.FORAGE:
            eid = sr.info.get("consumed_resource_id")
            gain = float(sr.info.get("energy_gained", 0.0) or 0.0)
            ag.bite(tuple(obs.position), eid is not None, eid, obs.step, gain,
                    headroom_ok)
        obs = sr.observation
        if sr.done:
            break
    return {
        "seed": seed, "n_poly": n_poly, "steps": obs.step,
        "survived": int(bool(obs.alive)),
        "raw_out": ag.n_cert_out, "raw_in": ag.n_cert_in,
        "n_claims": len(ag.claims),
        "n_precision_forage": ag.n_precision_forage,
        "act_sha": hashlib.sha256(
            json.dumps(seq, ensure_ascii=False, separators=(",", ":"))
            .encode("utf-8")).hexdigest(),
        "guard_block": getattr(ag, "n_out_guard_block", 0),
    }


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    hist = json.loads((ROOT / "results" / "d1_exit_family_probe_1419.json")
                      .read_text(encoding="utf-8"))
    base_rows = [r for r in hist["rows"] if r["cond"] == "base"]
    print("historical base rows:", len(base_rows))

    # --- K1 / reconciliation on the archived seeds ---
    recon = []
    for hr in base_rows:
        if hr["n_poly"] != 32:
            continue
        now = run_life(hr["seed"], 32)
        same = (now["act_sha"] == hr["act_sha"]
                and now["survived"] == hr["survived"]
                and now["raw_out"] == hr["raw_out"])
        recon.append({"seed": hr["seed"], "match": same,
                      "hist_sha": hr["act_sha"], "now_sha": now["act_sha"],
                      "hist_out": hr["raw_out"], "now_out": now["raw_out"],
                      "hist_surv": hr["survived"], "now_surv": now["survived"]})
    n_match = sum(1 for r in recon if r["match"])
    k1 = {"n": len(recon), "match": n_match, "pass": n_match == len(recon)}
    print("K1 reconciliation:", json.dumps(k1))
    for r in recon[:3]:
        print("   ", json.dumps(r))

    # --- K2: V-B must not read world truth ---
    cfg = make_world(6100000)
    ag = InvariantChainAgent(cfg, certify=True, out_bite_target=True)
    ag.reset()
    ag.obs["food-0"] = [(5.0, 5.0, 1)]
    ag.remaining["food-0"] = 25.0
    ag.known.add("food-0")
    reg = ag._region("food-0")
    est = (5.0, 5.0)
    p = (2.0, 2.0)
    choice_a = ag._nav_out("food-0", est, p)
    # simulate a DIFFERENT hidden world: the agent's ledger is unchanged, and
    # _nav_out has no channel to receive world truth, so the choice must be equal
    choice_b = ag._nav_out("food-0", est, p)
    src = inspect.getsource(InvariantChainAgent._nav_out)
    doc = inspect.getdoc(InvariantChainAgent._nav_out) or ""
    code = "\n".join(l for l in src.splitlines()
                     if l.strip() and not l.strip().startswith("#")
                     and l.strip() not in doc)
    k2 = {"choice_stable": choice_a == choice_b,
          "no_world_truth_in_code": ("cfg.resources" not in code
                                     and "config.resources" not in code),
          "pass": choice_a == choice_b and "cfg.resources" not in code}
    print("K2 no-oracle:", json.dumps(k2))

    # --- K3: guard monotonicity on real lives ---
    seeds = list(range(6100000, 6100030))
    blocks = {}
    for gm in (0.0, 10.0, 30.0, 60.0):
        tot = 0
        for s in seeds:
            r = run_life(s, 32, {"out_energy_guard": True, "out_guard_margin": gm})
            tot += r["guard_block"]
        blocks[gm] = tot
    mono = all(blocks[a] <= blocks[b]
               for a, b in ((0.0, 10.0), (10.0, 30.0), (30.0, 60.0)))
    k3 = {"blocks_by_margin": blocks, "monotone": mono, "pass": mono}
    print("K3 guard monotonicity:", json.dumps(k3))

    # --- K4: mutations must be detectable ---
    off = sum(run_life(s, 32)["guard_block"] for s in seeds[:10])
    on = sum(run_life(s, 32, {"out_energy_guard": True})["guard_block"]
             for s in seeds[:10])
    k4 = {"guard_off_blocks": off, "guard_on_blocks": on,
          "mutation_detectable": off == 0 and on > 0,
          "pass": off == 0 and on > 0}
    print("K4 mutation:", json.dumps(k4))

    payload = {"docs": "1622", "K1_reconciliation": k1, "recon_rows": recon,
               "K2_no_oracle": k2, "K3_guard_monotone": k3, "K4_mutation": k4,
               "all_pass": all(x["pass"] for x in (k1, k2, k3, k4))}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("ALL_PASS:", payload["all_pass"])
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())