"""Outside referee: does the chain's *condition structure* earn anything?

C5 (shuffled transitions) breaks the pre -> post pairing, so it tests whether the chain
tracks consequences. It never asks the other question, which is the one the whole design
claim rests on: is answering *per condition* better than answering one interval per action
and ignoring the state entirely? A chain that only re-derives "forage usually gains a lot"
would still pass every inheritance criterion.

For each action kind this fits ONE condition-free box [e_lo, e_hi] x [i_lo, i_hi] on the
*fit* worlds, at a grid of width budgets, and scores it on the held-out validation worlds.
Fitting never reads validation, so the frontier it prints is a legal comparison. It is
compared against the chain's own (width, correct) on the same transitions, where width is
the same quantity the learner scores: the winning edge's width summed per answered
transition.

Read-only on results/ and logs/. Writes one probe artifact.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from _chain_loo_recompute import chain_from, steps_from  # noqa: E402


def _prefix(rows: list[tuple[float, float]], e: list[float], i: list[float]):
    """O(1) box counts: a cumulative table over the (delta_energy, delta_integrity) grid."""
    ei = {v: k for k, v in enumerate(e)}
    ii = {v: k for k, v in enumerate(i)}
    m = [[0] * len(i) for _ in range(len(e))]
    for de, di in rows:
        a, b = ei.get(de), ii.get(di)
        if a is not None and b is not None:
            m[a][b] += 1
    p = [[0] * (len(i) + 1) for _ in range(len(e) + 1)]
    for a in range(len(e)):
        run = 0
        for b in range(len(i)):
            run += m[a][b]
            p[a + 1][b + 1] = p[a][b + 1] + run
    return p


def _at(p, lo, hi, ilo, ihi) -> int:
    return (p[hi + 1][ihi + 1] - p[lo][ihi + 1] - p[hi + 1][ilo] + p[lo][ilo])


def frontier(fit: list[tuple[float, float]],
             val: list[tuple[float, float]]) -> list[dict[str, Any]]:
    """Best fit-chosen box at each total width budget, reported with its val accuracy.

    Box edges sit on observed fit values, which is the whole Pareto candidate set for
    data this coarse: 45 distinct energy deltas and 2 integrity deltas per action.
    """
    ef = sorted({round(x, 4) for x, _ in fit})
    inf = sorted({round(y, 4) for _, y in fit})
    # one shared grid for both tables, so a box's indices mean the same thing in each;
    # values seen only in validation sit outside every candidate box and stay uncovered
    e = sorted(set(ef) | {round(x, 4) for x, _ in val})
    i = sorted(set(inf) | {round(y, 4) for _, y in val})
    ei = {v: k for k, v in enumerate(e)}
    ii = {v: k for k, v in enumerate(i)}
    pf, pv = _prefix(fit, e, i), _prefix(val, e, i)

    seen: dict[float, tuple] = {}
    seen_v: dict[float, tuple] = {}
    ea = sorted(ei[v] for v in ef)
    ia = sorted(ii[v] for v in inf)
    for a in ea:
        for b in ea:
            if b < a:
                continue
            for c in ia:
                for d in ia:
                    if d < c:
                        continue
                    w = round((e[b] - e[a]) + (i[d] - i[c]), 4)
                    fc, vc = _at(pf, a, b, c, d), _at(pv, a, b, c, d)
                    box = (e[a], e[b], i[c], i[d])
                    # two envelopes, because they answer different questions: the
                    # fit-chosen one is a legal competitor, the validation-chosen one is
                    # only a bound, and taking it from the fit-argmax box would flatter
                    # the chain by understating the rival
                    if w not in seen or fc > seen[w][1]:
                        seen[w] = (box, fc, vc, w)
                    if w not in seen_v or vc > seen_v[w][2]:
                        seen_v[w] = (box, fc, vc, w)

    def rows(table: dict[str, tuple], metric: int) -> list[dict[str, Any]]:
        out = [{"box_width": w, "fit_correct": table[w][1], "val_correct": table[w][2],
                "box": list(table[w][0])} for w in sorted(table)]
        pruned, best = [], -1
        for row in out:  # as budget grows, accuracy must grow
            if row[metric] > best:
                pruned.append(row)
                best = row[metric]
        return pruned

    return {"fit_chosen": rows(seen, "fit_correct"),
            "val_chosen_bound": rows(seen_v, "val_correct")}


def run(name: str) -> dict[str, Any]:
    payload = json.loads((ROOT / "results" / name).read_text(encoding="utf-8"))
    chain, refusal = chain_from(payload, tolerant=True)
    fit_rows: dict[Any, list] = defaultdict(list)
    val_rows: dict[Any, list] = defaultdict(list)
    for life in payload["lives"]:
        rows = fit_rows if life["role"] == "fit" else val_rows
        for _, tr in steps_from(Path(life["log"])):
            # no `post.alive` filter: the chain is scored on every transition, including
            # the ones that end a life, so the control must be scored on the same set
            rows[tr.action.kind].append((round(tr.d_energy, 4), round(tr.d_integrity, 4)))

    val_total = [r for kind in val_rows for r in val_rows[kind]]
    per_action = {}
    for kind in sorted(val_rows, key=lambda k: k.value):
        fr = frontier(fit_rows[kind], val_rows[kind])
        per_action[kind.value] = {
            "fit_rows": len(fit_rows[kind]), "val_rows": len(val_rows[kind]),
            "frontier": fr["fit_chosen"],
            "val_envelope_bound": fr["val_chosen_bound"],
        }

    printed = {**(payload.get("C5", {}).get("real") or {}), **(payload.get("D2") or {})}
    return {
        "artifact": name,
        "device": payload.get("device"),
        "constructor_refusal": refusal,
        "validation_transitions": len(val_total),
        "chain": {"correct": printed.get("correct"), "coverage": printed.get("coverage"),
                  "errors": printed.get("errors"), "width": printed.get("width"),
                  "active_edges": len(chain.active()),
                  "conditions_used": sorted({p for c in chain.active() for p in c.when})},
        "per_action_frontiers_fitted_on_fit_only": per_action,
    }


def main():
    names = ["chain_certify_2190000_v030_full_20261112.json",
             "chain_certify_2191000_v030_full_20261112.json",
             "chain_certify_2190000_v021_20261112.json",
             "chain_certify_2191000_v021_20261112.json"]
    report = {}
    for name in names:
        r = run(name)
        report[name] = r
        c = r["chain"]
        print(f"=== {name}  [{r['device']}]")
        print(f"  链: 答对 {c['correct']} / 覆盖 {c['coverage']}"
              f" 宽 {c['width']}  活边 {c['active_edges']}"
              f"  用到谓词 {len(c['conditions_used'])} 个")
        for kind, blk in r["per_action_frontiers_fitted_on_fit_only"].items():
            fr, env = blk["frontier"], blk["val_envelope_bound"]
            if not fr:
                continue
            widest = fr[-1]
            print(f"    {kind:6s} 问 {blk['val_rows']:5d}"
                  f"  最宽 fit 盒(宽 {widest['box_width']:.1f}) val对 {widest['val_correct']}"
                  f"  | 同宽下神谕可达 {max(x['val_correct'] for x in env)}"
                  f"  | 零宽盒(点区间) val对 {fr[0]['val_correct']}")
    dest = ROOT / "results" / "chain_condition_free_control_20261112.json"
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("out:", dest.name)


if __name__ == "__main__":
    main()
