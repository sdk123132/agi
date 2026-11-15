"""Read `chain_condition_free_control_20261112.json` and ask the only fair question.

The widest state-blind box per action answers 100% of validation, so correctness alone
cannot separate the causal chain from "forage usually gains something". What the chain is
supposed to buy is *specificity*: a narrow interval that is still right. So compare at
equal summed width, which is the quantity `score_chain` already charges for.

Two allocations of one width per action:
  fair   - choose each action's box by its FIT accuracy, under a budget, then score on
           validation. This is a legal competitor: it never sees a validation transition.
  oracle - choose by validation accuracy. This peeks, so it is an upper bound on what any
           state-blind predictor could do, not a competitor.

Read-only on results/. Writes one probe artifact.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

SRC = json.loads((ROOT / "results" / "chain_condition_free_control_20261112.json")
                 .read_text(encoding="utf-8"))

# budgets spanning "as sharp as the chain" up to "the widest state-blind box"
BUDGETS = (2000.0, 4000.0, 4950.5, 6000.0, 8000.0, 12000.0, 20000.0, 40000.0)


def allocate(options: list[list[dict]], counts: list[int], budget: float,
             key: str) -> tuple[float, int, list[dict]]:
    """Multiple-choice knapsack: each action contributes exactly one box, and the charge
    for a box is its width times how many validation transitions that action answers."""
    scaled = int(budget * 2)  # widths land on 0.5, so integers after doubling
    NEG = (-1, ())
    dp: list[tuple[int, tuple]] = [NEG] * (scaled + 1)
    dp[0] = (0, ())
    for cap in range(1, scaled + 1):
        dp[cap] = dp[cap - 1]  # a cheaper allocation is always allowed
    for opts, n in zip(options, counts):
        nxt: list[tuple[int, tuple]] = [NEG] * (scaled + 1)
        for cap in range(scaled + 1):
            for opt in opts:
                cost = int(round(opt["box_width"] * n * 2))
                if cost > cap or dp[cap - cost][0] < 0:
                    continue
                cand = (dp[cap - cost][0] + opt[key], dp[cap - cost][1] + (opt,))
                if cand[0] > nxt[cap][0]:
                    nxt[cap] = cand
        for cap in range(1, scaled + 1):
            if nxt[cap][0] < nxt[cap - 1][0]:
                nxt[cap] = nxt[cap - 1]
        dp = nxt
    total, picks = dp[scaled]
    used = sum(p["box_width"] * counts[i] for i, p in enumerate(picks)) if picks else 0.0
    return used, max(total, 0), list(picks)


def min_width_to_match(options: list[list[dict]], counts: list[int],
                       target: int, key: str) -> tuple[float, list[dict]]:
    """Invert the question: the least total width a state-blind predictor can pay and
    still reach `target` validation answers. With key="val_correct" this peeks, so it is
    the *best case* for the state-blind rival — a bound, not a competitor. If the chain
    still wins, nothing of this shape can catch it."""
    big = float("inf")
    dp: list[float] = [big] * (target + 1)
    dp[0] = 0.0
    picks: list[list[dict]] = [[] for _ in range(target + 1)]
    for opts, n in zip(options, counts):
        nxt = list(dp)
        nxt_picks = [list(p) for p in picks]
        for acc in range(target + 1):
            if dp[acc] == big:
                continue
            for opt in opts:
                gain = min(opt[key], target - acc)
                cost = dp[acc] + opt["box_width"] * n
                if cost < nxt[acc + gain] - 1e-9:
                    nxt[acc + gain] = cost
                    nxt_picks[acc + gain] = picks[acc] + [opt]
        dp, picks = nxt, nxt_picks
    return dp[target], picks[target]


def main():
    report = {}
    for name, blk in SRC.items():
        acts = sorted(blk["per_action_frontiers_fitted_on_fit_only"])
        if not acts:
            continue
        options, envs, counts = [], [], []
        for a in acts:
            blk_a = blk["per_action_frontiers_fitted_on_fit_only"][a]
            counts.append(blk_a["val_rows"])
            options.append(blk_a["frontier"])
            envs.append(blk_a["val_envelope_bound"])
        chain = blk["chain"]
        rows = []
        for b in BUDGETS:
            # the objective value is in the chosen metric; the other one is read back
            # off the picked boxes, so a fit-chosen row cannot print its fit total as
            # a validation accuracy
            fu, _, fp = allocate(options, counts, b, "fit_correct")
            fair_correct = sum(x["val_correct"] for x in fp)
            ou, oracle_correct, op = allocate(envs, counts, b, "val_correct")
            rows.append({
                "budget": b,
                "fair_used_width": round(fu, 1), "fair_val_correct": fair_correct,
                "fair_boxes": [[round(x["box_width"], 1), x["fit_correct"],
                                x["val_correct"]] for x in fp],
                "oracle_used_width": round(ou, 1), "oracle_val_correct": oracle_correct,
            })
        target = chain["correct"]
        mw, mbox = min_width_to_match(envs, counts, target, "val_correct")
        report[name] = {"chain": chain, "validation_total": sum(counts), "rows": rows,
                        "state_blind_min_width_to_match_chain": round(mw, 1) if mw != float("inf") else None,
                        "state_blind_boxes_at_that_width": [
                            [round(x["box_width"], 1), x["val_correct"]] for x in mbox],
                        "width_multiplier_vs_chain": (round(mw / chain["width"], 2)
                                                      if mw != float("inf") and chain["width"]
                                                      else None)}
        print(f"=== {name}  [{blk['device']}]")
        print(f"  链: 答对 {chain['correct']} / 问 {sum(counts)}"
              f"  付宽 {chain['width']}")
        print(f"  无条件者要达到链的 {target} 对，最少要付宽 "
              f"{report[name]['state_blind_min_width_to_match_chain']}"
              f"  = 链的 {report[name]['width_multiplier_vs_chain']} 倍"
              f"  盒={report[name]['state_blind_boxes_at_that_width']}")
        print(f"  {'预算':>9s} {'公平:用宽':>9s} {'公平:val对':>10s} "
              f"{'神谕:用宽':>9s} {'神谕:val对':>10s}")
        for r in rows:
            print(f"  {r['budget']:9.1f} {r['fair_used_width']:9.1f} {r['fair_val_correct']:10d} "
                  f"{r['oracle_used_width']:9.1f} {r['oracle_val_correct']:10d}")
        for r in rows:
            print(f"    预算 {r['budget']:.1f} 公平解每动作[宽,fit对,val对]: {r['fair_boxes']}")
    dest = ROOT / "results" / "chain_condition_free_matched_width_20261112.json"
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("out:", dest.name)


if __name__ == "__main__":
    main()
