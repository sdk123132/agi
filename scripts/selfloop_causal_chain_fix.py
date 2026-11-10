"""docs/711: the audit agent's second look - the child-to-outcome link as pre-registered is
confounded by block difficulty.

The pre-registration asked for a block-level regression of survival on the child.  A block
where the world is easy raises both, so every chain passes.  This script keeps the
pre-registered test intact and adds the version that removes block means within each arm
(block fixed effects), then reports how many chains survive the stricter reading.

reads:  results/selfloop_causal_chain_20261119.json
writes: results/selfloop_causal_chain_20261119_b.json
        configs/selfloop_proposals/causal_chain_20261119_withdrawal.json
"""
from __future__ import annotations

import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "results", "selfloop_causal_chain_20261119.json")
DST = os.path.join(ROOT, "results", "selfloop_causal_chain_20261119_b.json")
WD = os.path.join(ROOT, "configs", "selfloop_proposals",
                  "causal_chain_20261119_withdrawal.json")
T = 2.011


def ols(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 0:
        return {"slope": None, "ci95": [None, None], "n": n}
    k = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    a = my - k * mx
    resid = [y - (a + k * x) for x, y in zip(xs, ys)]
    s2 = sum(r * r for r in resid) / (n - 2)
    se = math.sqrt(s2 / sxx)
    return {"slope": round(k, 6), "se": round(se, 6),
            "ci95": [round(k - T * se, 6), round(k + T * se, 6)], "n": n}


def main() -> int:
    if os.path.exists(DST):
        print("REFUSING to overwrite", DST)
        return 2
    d = json.load(open(SRC, encoding="utf-8"))
    rows = d["seed_rows"]

    out = {"registry": "docs/711", "source": os.path.basename(SRC),
           "family": d["family"], "band": d["band"], "blocks": d["blocks"],
           "as_preregistered": {k: v["verdict"] for k, v in d["chains"].items()},
           "fixed_effects": {}, "note": "block means removed inside each arm, so block "
                                        "difficulty cannot produce a slope"}
    survive = []
    for name, v in d["chains"].items():
        child = v["child"] + "_"
        xs, ys = [], []
        for arm in ("base", "cand"):
            per_block = {}
            for r in rows:
                key = (r["block"], arm)
                per_block.setdefault(key, []).append(
                    (float(r[child + arm]), float(r["alive_" + arm])))
            for key, pairs in per_block.items():
                mc = sum(p[0] for p in pairs) / len(pairs)
                my = sum(p[1] for p in pairs) / len(pairs)
                if all(p[1] == pairs[0][1] for p in pairs):
                    continue          # block with no variation in survival: no information
                xs.extend([p[0] - mc for p in pairs])
                ys.extend([p[1] - my for p in pairs])
        fe = ols(xs, ys) if len(xs) > 10 else {"slope": None, "ci95": [None, None], "n": len(xs)}
        sig = bool(fe["ci95"][0] is not None and
                   (fe["ci95"][0] > 0 or fe["ci95"][1] < 0))
        out["fixed_effects"][name] = {"child": v["child"], "pooled": fe,
                                      "significant": sig,
                                      "still_supported": bool(sig)}
        if sig:
            survive.append(name)

    out["supported_after_fe"] = survive
    out["agent_verdict"] = ("chain_supported" if survive else
                            "no_chain_survives_block_fixed_effects")
    json.dump(out, open(DST, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    if not survive and not os.path.exists(WD):
        os.makedirs(os.path.dirname(WD), exist_ok=True)
        json.dump({"withdrawal_of": "causal_chain_20261119.json",
                   "reason": "the child-to-outcome link as pre-registered regressed across "
                             "blocks, so block difficulty produced the slope; with block "
                             "means removed inside each arm no chain survives",
                   "status": "withdrawn", "line": "rsi",
                   "policy_untouched": True},
                  open(WD, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for name, v in out["fixed_effects"].items():
        p = v["pooled"]
        print("%s %-15s slope %s ci %s n %s -> %s"
              % (name, v["child"], p["slope"], p["ci95"], p["n"],
                 "survives" if v["still_supported"] else "dead"))
    print("as pre-registered:", out["as_preregistered"])
    print("after fixed effects:", survive or "none", "->", out["agent_verdict"])
    print("json", DST)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
