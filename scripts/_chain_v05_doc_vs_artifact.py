"""docs/992 offline audit: do docs/963 and docs/965 match their own artifact?

Runs no worlds, modifies no src, touches no other line's files. Every check
below quotes a pre-registered criterion or a literal claim line, then compares
it against the value the device actually wrote. Nothing here is a new criterion.

Checks
  A  D1 conjunction as pre-registered in docs/948 (new_error == 0 AND answered > 0)
  B  containment of every `identified` bracket against the frozen world's truth
  C  docs/965's "完全识别" wording vs the device's own D5 status strings
  D  docs/965's k_ge_2_events number vs the artifact's
  E  the device's verdict word vs the doc's headline
  F  how many distinct events support the tau-related brackets
  G  which `pinned` parameters are actually true
  H  D3 arithmetic recheck on the same band's paired v0.3 width
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.episode import make_world  # noqa: E402

TOL = 1e-9
ART = ROOT / "results" / "chain_mech_2196000_v055_20261112.json"
OUT = ROOT / "results" / "chain_v05_doc_vs_artifact_20261112.json"
DOC965 = "docs/965_v055最终认证_D3通过.md"
DOC948 = "docs/948 (预注册判据表)"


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


def anchor_key(a):
    if not a:
        return None
    return (pathlib.Path(a["log"]).name, a["step"], a["record_hash"])


def main():
    if OUT.exists():
        raise SystemExit(f"refusing to overwrite {OUT.name}")
    d = json.loads(ART.read_text(encoding="utf-8"))
    ps = d["learner"]["params"]
    tt = truth_table()
    checks = []

    def add(cid, claim, claim_src, artifact_value, holds, note=""):
        checks.append({"id": cid, "claim": claim, "claim_source": claim_src,
                       "artifact_value": artifact_value, "holds": holds,
                       "note": note})

    # ---- A  D1 as pre-registered -------------------------------------------
    d1 = d["D1"]
    conj = (d1["new_errors"] == 0) and (d1["answered_without_the_term"] > 0)
    add("A1", "D1 通过条件 = new_error == 0 且 answered_without_the_term > 0",
        f"{DOC948} 判据表 D1 行；同文『地板效应预先警告』段",
        {"new_errors": d1["new_errors"],
         "answered_without_the_term": d1["answered_without_the_term"],
         "abstained": d1["abstained"], "terms_tested": d1["terms_tested"],
         "all_outcomes": sorted({c["outcome"] for c in d1["cases"]})},
        conj,
        "answered=0 ⇒ 按 948 §7 预先承诺，机制路线的继承主张关闭，不是通过")
    add("A2", "docs/965:48 把 D1 记为 ✅ PASS", f"{DOC965}:48",
        {"D1.pass_as_written": d1["pass"], "D1.pass_per_948": conj},
        d1["pass"] == conj,
        "装置 chain_mech_certify_v05.py:149 只算 new_errors == 0，"
        "丢了 answered > 0 这一合取项；chain_mech_reduce.py:111 仍有该护栏")
    add("A3", "装置自报的 D1_note 与 D1.pass 一致", "artifact D1_note",
        {"D1_note": d["D1_note"], "D1.pass": d1["pass"]},
        not (d1["answered_without_the_term"] == 0 and d1["pass"]),
        "note 说 answered=0 即关闭主张，pass 却写 true —— 装置内部自相矛盾")

    # ---- B  containment ----------------------------------------------------
    bad = []
    for name, (src, tv) in tt.items():
        p = ps.get(name)
        if p is None:
            continue
        ok = contains(p["lo"], p["hi"], tv)
        if not ok:
            bad.append({"param": name, "truth_source": src, "truth": tv,
                        "lo": p["lo"], "hi": p["hi"],
                        "claimed_identified": p["identified"],
                        "pinned": p["pinned"],
                        "truth_over_claimed_hi": (tv / p["hi"]) if p["hi"] else None})
    add("B1", "docs/963『τ 识别成功』/ docs/965:172『τ 完全识别 [0, 0.063]』",
        f"docs/963 §核心结果；{DOC965}:66,172",
        {"n_excludes_truth": len(bad), "rows": bad},
        not bad,
        "containment: lo-1e-9 <= truth <= hi+1e-9，真值取自冻结 make_world")
    add("B2", "被宣称 identified 的括号必须含真值", "健全性定义（docs/955 §7）",
        {"n_excludes_truth_AND_identified":
             sum(1 for r in bad if r["claimed_identified"])},
        not any(r["claimed_identified"] for r in bad))

    # ---- C  device's own D5 status vs the doc's wording --------------------
    d5map = {u["name"]: u for u in d["D5"]["unidentified"]}
    wording = []
    for name, line in (("sensor_tolerance", 75), ("interaction_radius", 61),
                       ("gate_hit_edge", 62), ("gate_miss_edge", 63)):
        u = d5map.get(name)
        p = ps[name]
        wording.append({
            "param": name, "doc_line": line,
            "doc_claim": "完全识别 ✅",
            "device_D5_status": u["status"] if u else "(不在 D5 名单)",
            "device_D5_reason": u.get("reason") if u else None,
            "device_param_note": p.get("note"),
            "identified_flag": p["identified"], "pinned_flag": p["pinned"],
            "contains_truth": contains(p["lo"], p["hi"], tt[name][1]),
        })
    add("C1", "docs/965:61-63,75 把 τ / r / gate 四项记为『完全识别 ✅』",
        f"{DOC965}:61,62,63,75",
        wording,
        all(w["contains_truth"] for w in wording),
        "装置自己在 D5 里把 sensor_tolerance 报为『只有下界』、"
        "interaction_radius 报为『条件识别』——文档与自己的产物相反")

    # ---- D  k_ge_2_events --------------------------------------------------
    k_art = d5map["hazard_stacking"]["k_ge_2_events"]
    add("D1num", "docs/965:52,82 写 k_ge_2_events = 9", f"{DOC965}:52,82",
        {"artifact_k_ge_2_events": k_art, "doc_k_ge_2_events": 9},
        k_art == 9,
        "D5 判决方向不变（非 0 即失败），但引用的计数与产物不符")

    # ---- E  verdict word ---------------------------------------------------
    add("E1", "docs/965:169『取得重大成功』/ auto-state『D1/D2/D3/D4/D6/D7 全部通过』",
        f"{DOC965}:169；auto-state-agi.md docs_cursor / next_chain / last_chain",
        {"device_verdict": d["verdict"], "device_failed": d["failed"],
         "failed_per_948_D1": sorted(set(d["failed"]) | ({"D1"} if not conj else set()))},
        d["verdict"] == "mechanism_sound",
        "装置自己写的是 refuted；按 948 的 D1 合取项，failed 至少是 [D1, D5]")

    # ---- F  anchor provenance ---------------------------------------------
    tau_params = ("sensor_tolerance", "interaction_radius",
                  "gate_hit_edge", "gate_miss_edge")
    prov, distinct = [], set()
    for name in tau_params:
        p = ps[name]
        ks = [anchor_key(p.get("lo_anchor")), anchor_key(p.get("hi_anchor"))]
        for k in ks:
            if k:
                distinct.add(k)
        prov.append({"param": name, "lo_anchor": ks[0], "hi_anchor": ks[1],
                     "identified": p["identified"], "pinned": p["pinned"]})
    add("F1", "τ 相关括号的每个界都有事件锚点，且不由单一事件归纳",
        "健全性：单样本归纳不得写成无条件（docs/927 负结果）",
        {"n_distinct_anchor_events": len(distinct),
         "anchors": sorted(f"{a}:{s}" for a, s, _ in distinct),
         "fit_transitions": d["counts"]["fit_transitions"],
         "per_param": prov},
        len(distinct) >= 2 and ps["sensor_tolerance"]["lo_anchor"] is not None,
        "sensor_tolerance.lo=0.0 无锚点；r 与两个 gate 边界共用同一事件；"
        "全部证据来自 4418 个拟合转移中的 2 个")

    # ---- G  pinned params --------------------------------------------------
    pinned = []
    for name, p in sorted(ps.items()):
        if not p["pinned"]:
            continue
        tv = tt.get(name, (None, None))[1]
        pinned.append({"param": name, "lo": p["lo"], "hi": p["hi"], "truth": tv,
                       "true": (tv is not None and contains(p["lo"], p["hi"], tv)),
                       "note": p.get("note")})
    add("G1", "pinned（钉死）的参数必须为真", "健全性定义",
        {"n_pinned": len(pinned), "rows": pinned,
         "n_pinned_false": sum(1 for r in pinned if r["true"] is False)},
        all(r["true"] is not False for r in pinned),
        "interaction_radius 被钉成点值 0.9198，真值 1.0；"
        "其 note 自陈『条件于 sensor_tolerance，非独立钉死』，pinned 却为 true")

    # ---- H  D3 arithmetic --------------------------------------------------
    v03w = d["D3"]["v03_mean_width"]
    thr = 1.5 * v03w
    d3ok = (d["D3"]["point_fraction"] >= 0.50) and (d["D3"]["mean_width"] <= thr)
    add("H1", "D3 = point_fraction >= 0.50 且 mean_width <= 1.5 × 同带 v0.3",
        f"{DOC948} 判据表 D3 行",
        {"point_fraction": d["D3"]["point_fraction"],
         "mean_width": d["D3"]["mean_width"], "v03_mean_width_same_band": v03w,
         "threshold": thr, "coverage_v05": d["validation"]["coverage"],
         "coverage_v03": d["v03_paired"]["coverage"],
         "recomputed_pass": d3ok, "pass_as_written": d["D3"]["pass"]},
        d3ok == d["D3"]["pass"],
        "同带配对成立（两侧 coverage 均 3188），D3 的算术本文不反对；"
        "但 point_fraction 的分母里含由假 r 派生的点预测")

    n_false = sum(1 for c in checks if not c["holds"])
    payload = {
        "audit": "docs/992 — do docs/963 and docs/965 match their own artifact?",
        "artifact": ART.name,
        "artifact_mtime": ART.stat().st_mtime,
        "ground_truth_source": "src/viability_agi/episode.py make_world(2196060)",
        "criteria_source": "docs/948 预注册判据表（未改一字）+ docs/955 §7 健全性定义",
        "worlds_run": 0, "src_modified": False, "other_line_files_modified": False,
        "n_checks": len(checks), "n_checks_failing": n_false,
        "checks": checks,
        "verdict": ("doc_and_artifact_disagree" if n_false else "consistent"),
        "headline": (
            "docs/965 的『D1 ✅ PASS』按 docs/948 预注册合取项不成立（answered=0）；"
            "『τ / r 完全识别』被装置自己的 D5 状态字符串与冻结真值双重否证；"
            "装置自报 verdict=refuted。" if n_false else "一致"),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"=== docs/992 offline audit of {ART.name}")
    for c in checks:
        print(f"  [{'OK ' if c['holds'] else 'BAD'}] {c['id']:6s} {c['claim'][:64]}")
    print(f"\n  checks={len(checks)} failing={n_false}  verdict={payload['verdict']}")
    print(f"  D1: answered={d1['answered_without_the_term']} "
          f"new_errors={d1['new_errors']} abstained={d1['abstained']} "
          f"pass_written={d1['pass']} pass_per_948={conj}")
    print(f"  excludes truth: {[r['param'] for r in bad]}")
    print(f"  k_ge_2_events artifact={k_art} doc=9")
    print(f"  distinct tau anchors={len(distinct)} "
          f"of {d['counts']['fit_transitions']} fit transitions")
    print(f"  pinned false: {[r['param'] for r in pinned if r['true'] is False]}")
    print(f"wrote {OUT.name}")


if __name__ == "__main__":
    main()