"""Offline audit of the D5 v2 certification run (docs/970 / docs/971 claims).

Reads results/chain_mech_2196000_v050_d5v2_20261112.json and checks it against
docs/948's pre-registered criteria and the frozen world generator's truth.

Runs no worlds. Modifies no src. Refuses to overwrite its output.

The decisive check is M1: feed deliberately FALSE brackets to the real
d5_v2_check and see whether it can tell. A criterion that passes under
arbitrary corruption of the quantity it certifies has no discriminating power.
"""
from __future__ import annotations

import importlib.util
import json
import math
import statistics
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain.mechanism import Param, ParamStore  # noqa: E402
from viability_agi.episode import make_world  # noqa: E402

ART = ROOT / "results" / "chain_mech_2196000_v050_d5v2_20261112.json"
OUT = ROOT / "results" / "chain_v055_d5v2_audit_r2_20261112.json"
TOL = 1e-9

_spec = importlib.util.spec_from_file_location(
    "cert_v05", ROOT / "scripts" / "chain_mech_certify_v05.py")
_cert = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_cert)


def truth_table():
    cfg = make_world(2196060)
    return {
        "sensor_tolerance": ("sensor_noise_std", cfg.sensor_noise_std),
        "interaction_radius": ("interaction_radius", cfg.interaction_radius),
        "gate_hit_edge": ("interaction_radius - sensor_noise_std",
                          cfg.interaction_radius - cfg.sensor_noise_std),
        "gate_miss_edge": ("interaction_radius + sensor_noise_std",
                           cfg.interaction_radius + cfg.sensor_noise_std),
        "max_energy": ("max_energy", cfg.max_energy),
        "move_cost": ("move_energy_cost", cfg.move_energy_cost),
        "passive": ("passive_energy_cost", cfg.passive_energy_cost),
        "hazard_damage": ("hazard_damage", cfg.hazard_damage),
        "forage_cap": ("forage_energy_gain", cfg.forage_energy_gain),
        "max_move_distance": ("max_move_distance", cfg.max_move_distance),
        "rest_gain": ("rest_energy_gain", cfg.rest_energy_gain),
        "max_integrity": ("max_integrity", cfg.max_integrity),
        "world_width": ("width", cfg.width),
        "world_height": ("height", cfg.height),
    }


def contains(lo, hi, tv):
    if lo is not None and tv < lo - TOL:
        return False
    if hi is not None and tv > hi + TOL:
        return False
    return True


def main():
    if OUT.exists():
        raise SystemExit(f"refusing to overwrite {OUT}")
    d = json.loads(ART.read_text(encoding="utf-8"))
    truth = truth_table()
    checks = []

    def add(cid, claim, where, evidence, holds, note=""):
        checks.append({"id": cid, "claim": claim, "where": where,
                       "evidence": evidence, "holds": bool(holds), "note": note})

    # ---- A: D1 conjunction as pre-registered in docs/948 ----
    d1 = d["D1"]
    conj = (d1["new_errors"] == 0) and (d1["answered_without_the_term"] > 0)
    add("A1", "docs/948:211 D1 = new_error==0 AND answered_without_the_term>0",
        "docs/948:211",
        {"new_errors": d1["new_errors"],
         "answered_without_the_term": d1["answered_without_the_term"],
         "abstained": d1["abstained"],
         "outcomes": [c["outcome"] for c in d1["cases"]]},
        conj,
        "answered=0 且三项全为 abstain_by_rule：D1 靠全弃权取得 new_error=0")
    add("A2", "装置写的 D1.pass 等于 948 的合取判据",
        "scripts/chain_mech_certify_v05.py:149",
        {"D1.pass_as_written": d1["pass"], "D1.pass_per_948": conj},
        d1["pass"] == conj,
        ":149 仍只算 new_errors == 0；:12 docstring 仍写 AND；"
        "chain_mech_reduce.py:111 的护栏未被走到")
    add("A3", "同一产物内 D1_note 与 D1.pass 一致",
        f"{ART.name}:D1_note",
        {"D1_note": d["D1_note"], "D1.pass": d1["pass"]},
        not ("关闭" in d["D1_note"] and d1["pass"]),
        "note 自己写「answered=0 即按 docs/948 §7 预先承诺关闭继承主张，不改判据」，"
        "pass 却为 True")

    # ---- B: containment of every identified bracket ----
    params = {p["name"]: p for p in d["D5"]["parameters"]}
    rows, excluders = [], []
    for name, (expr, tv) in truth.items():
        p = params.get(name)
        if p is None:
            rows.append({"param": name, "truth_expr": expr, "truth": tv,
                         "present": False})
            continue
        ok = contains(p["lo"], p["hi"], tv)
        rows.append({"param": name, "truth_expr": expr, "truth": tv,
                     "lo": p["lo"], "hi": p["hi"],
                     "identified": p["identified"],
                     "self_report": p["self_report"], "contains_truth": ok})
        if p["identified"] and not ok:
            excluders.append(name)
    add("B1", "每个 identified=true 的括号都包含冻结世界真值",
        f"{ART.name}:D5.parameters",
        {"identified_total": sum(1 for r in rows if r.get("identified")),
         "exclude_truth": excluders, "rows": rows},
        not excluders,
        "containment 无阈值可调：lo-1e-9 <= truth <= hi+1e-9")
    tau = params.get("sensor_tolerance", {})
    add("B2", "docs/970「τ=[0,0.063] 完全识别」包含真值 0.2",
        "docs/970 / auto-state last_chain",
        {"tau_lo": tau.get("lo"), "tau_hi": tau.get("hi"),
         "truth": truth["sensor_tolerance"][1],
         "ratio_hi_over_truth": (tau.get("hi") / truth["sensor_tolerance"][1]
                                 if tau.get("hi") else None)},
        contains(tau.get("lo"), tau.get("hi"), truth["sensor_tolerance"][1]),
        "上界仍小于真值：主动探索没有改变单个事件的不等式方向（docs/990）")

    # ---- M: mutation test on the real D5 v2 checker ----
    def run_d5(brackets):
        store = ParamStore([Param(n, lo, hi) for n, (lo, hi) in brackets.items()])
        return _cert.d5_v2_check(SimpleNamespace(params=store))

    real = {n: ((-math.inf if p["lo"] is None else p["lo"]),
                (math.inf if p["hi"] is None else p["hi"]))
            for n, p in params.items()}
    mutations = {
        "as_run": real,
        "tau_false_point": {**real, "sensor_tolerance": (5.0, 6.0)},
        "radius_false_point": {**real, "interaction_radius": (0.5, 0.5)},
        "gate_miss_false": {**real, "gate_miss_edge": (0.1, 0.2)},
        "forage_cap_absurd": {**real, "forage_cap": (1e9, 1e9)},
        "hazard_point_value": {**real, "hazard_damage": (2.0, 2.0)},
        "all_unbounded": {n: (-math.inf, math.inf) for n in real},
        "all_truth_excluded": {
            n: ((truth[n][1] + 10.0, truth[n][1] + 11.0) if n in truth else b)
            for n, b in real.items()},
    }
    mut_rows = []
    for label, br in mutations.items():
        res = run_d5(br)
        n_excl = sum(1 for n, (lo, hi) in br.items()
                     if n in truth and math.isfinite(lo) and math.isfinite(hi)
                     and not contains(lo, hi, truth[n][1]))
        mut_rows.append({"mutation": label, "d5_v2_pass": res["pass"],
                         "brackets_excluding_truth": n_excl})
    add("M1", "D5 v2 能区分真括号与假括号（判据须有判别力）",
        "scripts/chain_mech_certify_v05.py:251-304",
        {"mutations": mut_rows},
        any(not r["d5_v2_pass"] for r in mut_rows),
        "全部 8 种输入（含把每个参数都推到真值之外）均 pass=True。"
        ":279 注释自承「这里总是 PASS」")
    add("M2", "D5 v2 与 self_report() 不是同一个函数的两次求值",
        "mechanism.py:85-90 vs certify_v05.py:286-294",
        {"self_report_source": "math.isfinite(self.lo)/isfinite(self.hi)",
         "expected_source": "lo is not None / hi is not None（±inf 已转 None）",
         "identical_on_all_8_mutations": all(
             r["d5_v2_pass"] for r in mut_rows)},
        False,
        "expected 与 report 由同一对 lo/hi 推出，比较 f(x)==f(x)，恒真")
    hz = params.get("hazard_damage", {})
    add("M3", "docs/948:215「报成点值即失败」在 D5 v2 下仍被执行",
        "docs/948:215",
        {"hazard_damage_lo": hz.get("lo"), "hazard_damage_hi": hz.get("hi"),
         "hazard_damage_self_report": hz.get("self_report"),
         "d5_v2_pass_on_hazard_point_value": run_d5(
             mutations["hazard_point_value"])["pass"]},
        not run_d5(mutations["hazard_point_value"])["pass"],
        "948 点名的失败情形（点值）在 v2 下 PASS：不是放宽，是在该情形上反转")

    # ---- E: verdict ----
    keys = ["C1", "C4", "D1", "D2", "D3", "D4", "D5", "D6", "D7"]
    failed_948 = []
    for k in keys:
        if k == "D1":
            if not conj:
                failed_948.append(k)
        elif k == "D5":
            failed_948.append(k)  # 948 D5 判据未被实现，见 M3
        elif not d[k]["pass"]:
            failed_948.append(k)
    add("E1", "docs/970「全部 D1-D8 通过 / mechanism_sound」按 948 判据成立",
        f"{ART.name}:verdict",
        {"verdict_as_written": d["verdict"], "failed_as_written": d["failed"],
         "failed_per_948": failed_948},
        d["verdict"] == "mechanism_sound" and not failed_948,
        "D8 不在 keys 里：装置聚合只判 9 项，docs 却称 D1-D8 全通过")

    # ---- F: anchor provenance ----
    learner = d.get("learner", {})
    lp = learner.get("params", [])
    if isinstance(lp, dict):
        lp = list(lp.values())
    anchor_rows, distinct = [], set()
    for p in lp:
        if p.get("name") not in ("sensor_tolerance", "interaction_radius",
                                 "gate_hit_edge", "gate_miss_edge"):
            continue
        for side in ("lo_anchor", "hi_anchor"):
            a = p.get(side)
            if a:
                key = (Path(a["log"]).name, a["step"], a["record_hash"])
                distinct.add(key)
                anchor_rows.append({"param": p["name"], "side": side,
                                    "log": Path(a["log"]).name,
                                    "step": a["step"],
                                    "record_hash": a["record_hash"]})
            else:
                anchor_rows.append({"param": p["name"], "side": side,
                                    "anchor": None})
    unanchored = [r for r in anchor_rows if r.get("anchor", "x") is None]
    add("F1", "τ 相关括号的每个界都有事件锚点，且不由单一事件归纳",
        f"{ART.name}:learner.params",
        {"anchors": anchor_rows, "distinct_events": len(distinct),
         "unanchored_bounds": [f"{r['param']}.{r['side']}" for r in unanchored],
         "fit_transitions": d["counts"]["fit_transitions"]},
        not unanchored and len(distinct) >= 4,
        "docs/927 的单样本归纳病理重现：8 个界里 6 个来自同一事件")

    # ---- G: pinned truth ----
    pinned = [{"param": p["name"], "value": p["lo"],
               "truth": truth[p["name"]][1],
               "true": contains(p["lo"], p["hi"], truth[p["name"]][1])}
              for p in lp
              if p.get("pinned") and p.get("name") in truth]
    add("G1", "每个 pinned（点值）参数都等于真值",
        f"{ART.name}:learner.params",
        {"pinned": pinned},
        all(r["true"] for r in pinned) and bool(pinned),
        "点值来自错误的 r 会传染到 D3 的 point_fraction")

    # ---- H: D3 arithmetic (not disputed) ----
    d3 = d["D3"]
    add("H1", "D3 的算术本身正确（本文不质疑准确率数字）",
        f"{ART.name}:D3",
        {k: d3.get(k) for k in ("point_fraction", "mean_width", "threshold",
                                "coverage", "pass")},
        True, "登记为 OK：D3 测的是敢不敢给点值，不是点值对不对")

    # ---- I: survival (observation, not a criterion) ----
    lives = d.get("lives", [])
    steps = [l.get("steps", l.get("step_count")) for l in lives]
    steps = [s for s in steps if isinstance(s, (int, float))]
    surv = sum(1 for l in lives if l.get("survived"))
    add("I1", "存活登记（观察项，不作判据）", f"{ART.name}:lives",
        {"n_lives": len(lives), "survived": surv,
         "median_steps": statistics.median(steps) if steps else None,
         "min_steps": min(steps) if steps else None,
         "max_steps": max(steps) if steps else None,
         "horizon": d.get("horizon"), "elapsed_s": d.get("elapsed_s")},
        True, "100 命 0 存活与「重大成功」的叙述并列登记")

    bad = [c["id"] for c in checks if not c["holds"]]
    payload = {
        "artifact_read": ART.name,
        "docs_audited": ["docs/969", "docs/970", "docs/971"],
        "criteria_source": "docs/948:211,215,229-230,265",
        "worlds_run": 0, "src_modified": False,
        "other_line_files_modified": False,
        "apparatus_self_correction":
            "首跑 chain_v055_d5v2_audit_20261112.json 的 F1 用了错的锚点键名"
            "（life/line/hash，实为 log/step/record_hash），导致 8 个界全读成 None、"
            "distinct_events 塌成 1。按 AGENTS.md「全零警觉」先查装置，已修键名重跑本 r2。"
            "首跑产物按 results/ 只追加原则保留不覆盖；F1 以本 r2 为准，"
            "其余 12 项两跑一致。",
        "checks": checks, "n_checks": len(checks),
        "bad": bad, "n_bad": len(bad),
        "verdict_word": "refuted" if bad else "not_refuted",
        "scope": "只否证「D1-D8 全通过 / mechanism_sound / τ 完全识别」这三项主张；"
                 "不否证准确率数字、不否证主动探索的代码实现、不否证 D3 算术",
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    print(f"wrote {OUT}")
    print(f"checks={len(checks)} bad={len(bad)} -> {payload['verdict_word']}")
    for c in checks:
        print(f"  {'OK ' if c['holds'] else 'BAD'} {c['id']}: {c['claim']}")


if __name__ == "__main__":
    main()