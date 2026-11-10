"""The engine: turn a table of lives into verdicts about chains.

Order of gates matters and is written down here so it cannot be reordered to taste:

    A  parent -> child, paired across blocks          (does the intervention move it at all)
    B  child -> outcome, controlled and early-anchored (does it predict survival)
    C  biological sign                                 (does it point the way physiology says)
    D  direction consistency                           (do the links multiply to the real gain)
    E  specificity                                     (does it fail, as it should, in a world
                                                        where the intervention does not help)

The first gate that fails is the break point and is reported as such.  A chain only reaches
"supported" by passing all five.
"""

from __future__ import annotations

from typing import Iterable, Sequence

from .biology import MediatorSpec, library_for
from .gates import (
    biological_sign_ok,
    cluster_robust_mean,
    controlled_slope,
    excludes_zero,
    mean,
    paired_contrast,
    permutation_p95,
    sign_consistency,
)
from .schema import Chain, validate_chain


class ChainEngine:
    SELECTION_GAP = 0.15      # docs/722: hard block only past this gap
    FLAG_GAP = 0.05           # docs/722: between the two, report but still adjudicate
    WEIGHT_CAP = 5.0

    def __init__(self, arms: Sequence[str] = ("base", "cand"), perm: int = 1000,
                 intervention: str = "policy", pooled_effect: dict | None = None):
        self.arms = tuple(arms)
        self.perm = perm
        self.intervention = intervention
        self.pooled_effect = pooled_effect

    # -- helpers ---------------------------------------------------------
    @staticmethod
    def _block_means(records: Iterable, world: str, arm: str, variable: str,
                     anchor: int) -> dict:
        """band-aware: the key is (band, block) so two bands' block 0 do not collide."""
        per: dict[tuple, list[float]] = {}
        for r in records:
            if r.world != world or r.arm != arm:
                continue
            v = r.value(variable, anchor)
            if v is None:
                continue
            per.setdefault((getattr(r, "band", None), r.block), []).append(float(v))
        return {k: mean(v) for k, v in per.items()}

    @staticmethod
    def _block_means_outcome(records: Iterable, world: str, arm: str,
                             outcome: str) -> dict:
        per: dict[tuple, list[float]] = {}
        for r in records:
            if r.world != world or r.arm != arm:
                continue
            y = getattr(r, outcome, None)
            if y is None:
                continue
            per.setdefault((getattr(r, "band", None), r.block), []).append(float(y))
        return {k: mean(v) for k, v in per.items()}

    @staticmethod
    def _anchor_coverage(records: Iterable, world: str, anchor: int) -> dict[str, float]:
        totals: dict[str, int] = {}
        have: dict[str, int] = {}
        for r in records:
            if r.world != world:
                continue
            totals[r.arm] = totals.get(r.arm, 0) + 1
            if r.value("energy", anchor) is not None or r.value("e_min", anchor) is not None:
                have[r.arm] = have.get(r.arm, 0) + 1
        return {a: (have.get(a, 0) / totals[a] if totals.get(a) else 0.0) for a in totals}

    def _selection_gap(self, records, world: str, anchor: int) -> dict:
        cov = self._anchor_coverage(records, world, anchor)
        base, cand = self.arms
        gap = abs(cov.get(cand, 0.0) - cov.get(base, 0.0))
        return {"coverage": {k: round(v, 4) for k, v in cov.items()},
                "gap": round(gap, 4),
                "limit": self.SELECTION_GAP,
                "flag_limit": self.FLAG_GAP,
                "pass": bool(gap <= self.SELECTION_GAP),
                "flag": bool(gap > self.FLAG_GAP)}

    def _ipw(self, records, world: str, anchor: int) -> dict[str, float]:
        cov = self._anchor_coverage(records, world, anchor)
        return {a: min(self.WEIGHT_CAP, 1.0 / p) if p > 0 else self.WEIGHT_CAP
                for a, p in cov.items()}

    def _world_summary(self, records, world: str, outcome: str = "alive") -> dict:
        base, cand = self.arms
        alive = {}
        for arm in self.arms:
            vals = [float(getattr(r, outcome)) for r in records
                    if r.world == world and r.arm == arm]
            alive[arm] = round(mean(vals), 4) if vals else None
        total = paired_contrast(
            self._block_means_outcome(records, world, cand, outcome),
            self._block_means_outcome(records, world, base, outcome),
        )
        excluded = {arm: sum(1 for r in records if r.world == world and r.arm == arm
                             and not r.states) for arm in self.arms}
        return {"family": None, "survival": alive, "total_effect": total,
                "excluded_no_states": excluded}

    # -- one mediator ----------------------------------------------------
    def evaluate_mediator(self, records, spec: MediatorSpec, w_effect: str,
                          w_null: str, outcome: str = "alive") -> dict:
        base, cand = self.arms
        a_means = self._block_means(records, w_effect, base, spec.variable, spec.anchor)
        c_means = self._block_means(records, w_effect, cand, spec.variable, spec.anchor)

        # A: paired difference, plus label randomisation on the block deltas.
        # docs/733: when the data carry several bands, blocks are clustered inside bands, so
        # the parent link is pooled with a cluster-robust error instead of pretending blocks
        # from different bands are independent.
        shared = sorted(set(a_means) & set(c_means))
        deltas = [c_means[k] - a_means[k] for k in shared]
        clusters: dict = {}
        for k in shared:
            clusters.setdefault(k[0], []).append(c_means[k] - a_means[k])
        if len([v for v in clusters.values() if v]) >= 2:
            a_stat = cluster_robust_mean(clusters)
            a_stat["mode"] = "cluster_robust"
        else:
            a_stat = paired_contrast(c_means, a_means)
            a_stat["mode"] = "single_band"
        p95 = permutation_p95(deltas, n=self.perm, seed=hash(spec.name) & 0xFFFF)
        a_pass = bool(excludes_zero(a_stat["ci95"]) and
                      (a_stat["mean"] is not None and abs(a_stat["mean"]) > p95))

        # B: controlled, early-anchored slope, weighted by the inverse probability of
        # reaching the anchor (docs/722)
        w_eff = self._ipw(records, w_effect, spec.anchor)
        b_stat = controlled_slope(records, w_effect, spec.variable, spec.anchor,
                                  outcome=outcome, weights=w_eff)
        b_pass = excludes_zero(b_stat["ci95"])

        # C: biological sign
        c_ok = biological_sign_ok(b_stat["slope"], spec.expected_sign_to_survival)

        # D: direction consistency.  docs/730 - when a pooled reference is supplied the sign
        # comes from the pooled interval, and a pooled interval that straddles zero makes the
        # gate undecidable instead of borrowing a single band's coin flip.
        total = self._world_summary(records, w_effect)["total_effect"]
        d_state = "single_band"
        if self.pooled_effect is not None:
            pooled_ci = self.pooled_effect.get("ci95", [None, None])
            if not excludes_zero(pooled_ci):
                d_state = "undecidable_no_pooled_effect"
                d_stat = {"a_sign": 0, "b_sign": 0, "path_sign": 0, "total_sign": 0,
                          "ok": False,
                          "pooled": self.pooled_effect.get("pooled"),
                          "pooled_ci95": pooled_ci}
            else:
                d_state = "pooled"
                d_stat = sign_consistency(a_stat["mean"], b_stat["slope"],
                                          self.pooled_effect.get("pooled"))
                d_stat["pooled_ci95"] = pooled_ci
        else:
            d_stat = sign_consistency(a_stat["mean"], b_stat["slope"], total["mean"])

        # E: specificity - the same chain in the world where the intervention does not help
        a2 = paired_contrast(self._block_means(records, w_null, cand, spec.variable,
                                               spec.anchor),
                             self._block_means(records, w_null, base, spec.variable,
                                               spec.anchor))
        b2 = controlled_slope(records, w_null, spec.variable, spec.anchor, outcome=outcome,
                              weights=self._ipw(records, w_null, spec.anchor))
        a2_pass = excludes_zero(a2["ci95"])
        b2_pass = excludes_zero(b2["ci95"])
        e_binary = not (a2_pass and b2_pass)

        # docs/726: E2 puts a number on specificity - the response of the mediator to the
        # intervention must differ between the two worlds by more than twice the larger of
        # the two resolution thresholds.
        # docs/734: the A statistic may be cluster-robust, which exposes "se" and not "sd";
        # reading only "sd" silently switched E2 off in the first v6 pass.
        se1 = a_stat.get("se")
        if se1 is None and a_stat.get("sd") is not None:
            se1 = a_stat["sd"] / a_stat["n"] ** 0.5
        se2 = a2.get("se")
        if se2 is None and a2.get("sd") is not None:
            se2 = a2["sd"] / a2["n"] ** 0.5
        if se1 is not None and se2 is not None:
            se_s = (se1 ** 2 + se2 ** 2) ** 0.5
            s_val = a_stat["mean"] - a2["mean"]
            mde_max = max(a_stat.get("mde") or 0.0, a2.get("mde") or 0.0)
            s_ci = [round(s_val - 1.96 * se_s, 6), round(s_val + 1.96 * se_s, 6)]
            e2 = bool((s_val - 1.96 * se_s > 0 or s_val + 1.96 * se_s < 0)
                      and abs(s_val) >= 2 * mde_max)
            e2_detail = {"S": round(s_val, 6), "se": round(se_s, 6), "ci95": s_ci,
                         "mde_max": round(mde_max, 6), "threshold": round(2 * mde_max, 6),
                         "pass": e2}
        else:
            e2 = False
            e2_detail = {"S": None, "pass": False}

        sel = self._selection_gap(records, w_effect, spec.anchor)

        if not sel["pass"]:
            verdict, break_at = "selection_warning", "selection_gate"
        elif not a_pass:
            verdict, break_at = "no_effect_to_trace", "parent_to_child"
        elif not b_pass:
            verdict, break_at = "broken_at_child_to_outcome", "child_to_outcome"
        elif not c_ok:
            verdict, break_at = "biological_sign_violation", "child_to_outcome_sign"
        elif d_state == "undecidable_no_pooled_effect":
            verdict, break_at = "undecidable_no_pooled_effect", "pooled_effect"
        elif not d_stat["ok"]:
            verdict, break_at = "direction_inconsistent", "sign_of_path"
        elif not e2:
            verdict, break_at = "non_discriminating", "specificity"
        else:
            verdict, break_at = "chain_supported_pending_replication", None

        from .biology import chain_for

        chain = Chain(name=spec.name, edges=chain_for(spec, self.intervention),
                      outcome=outcome)
        return {
            "mediator": spec.as_dict(),
            "chain": chain.as_dict(),
            "A_parent_to_child": {"contrast": a_stat, "null_p95": p95, "pass": a_pass},
            "B_child_to_outcome": {"fit": b_stat, "pass": b_pass,
                                   "ipw_weights": {k: round(v, 3) for k, v in w_eff.items()}},
            "C_biological_sign": {"expected": spec.expected_sign_to_survival,
                                  "fitted": b_stat["slope"], "pass": c_ok},
            "D_direction": d_stat,
            "D_mode": d_state,
            "E_specificity": {"in_null_world": {"A": a2, "B": b2},
                              "A_pass": a2_pass, "B_pass": b2_pass, "pass": e_binary,
                              "E2_quantified": e2_detail},
            "F_selection": sel,
            "verdict": verdict,
            "break_at": break_at,
        }

    # -- all mediators ---------------------------------------------------
    def run(self, records: Iterable, worlds: dict[str, str],
            names: list[str] | None = None) -> dict:
        records = list(records)
        w_effect, w_null = worlds["effect"], worlds["null"]
        out = {"worlds": {}, "chains": {}, "supported": []}
        for tag, world in worlds.items():
            s = self._world_summary(records, world)
            s["family"] = None
            out["worlds"][tag] = {"world": world, **s}
        for spec in library_for(names):
            ev = self.evaluate_mediator(records, spec, w_effect, w_null)
            out["chains"][spec.name] = ev
            if ev["verdict"] in ("chain_supported",
                                  "chain_supported_pending_replication"):
                out["supported"].append(spec.name)
        out["engine_verdict"] = ("chain_supported_pending_replication" if out["supported"]
                                 else "no_chain_passes_all_five_gates")
        return out

    @staticmethod
    def validate(spec: MediatorSpec, horizon: int = 300) -> list[str]:
        from .biology import chain_for

        return validate_chain(Chain(name=spec.name,
                                    edges=chain_for(spec),
                                    horizon=horizon))
