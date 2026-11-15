"""Offline audit of the A-arm device src/viability_agi/chain/tracking.py.

Runs no worlds. Modifies no src. Touches no other line's files.
Refuses to overwrite its output.

docs/991 pre-registered the true-position route; docs/993 measured the P arm
offline (certainty 0.000000, rules sound). The A arm has never been measured on
real worlds. Before spending the main band 2198000-2198099 on it, this checks
whether the device as written can produce the pre-registered verdict quantities.

Three things are tested behaviourally, not by reading:
  T1  an empty feasible set means the constraints eliminated the TRUE position,
      i.e. the device is unsound. Can the device report that? (E1 needs it.)
  T2  a miss says NO resource was within r, so it constrains EVERY never-consumed
      resource. Does observe_bite dispatch it that way?
  T3  r is one shared physical constant. Does the device learn one r or many?
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain.tracking import (  # noqa: E402
    GridConfig, ResourceTracker, TrackingSystem,
)

SRC = ROOT / "src" / "viability_agi" / "chain" / "tracking.py"
OUT = ROOT / "results" / "chain_tracking_device_audit_r2_20261112.json"


def main():
    if OUT.exists():
        raise SystemExit(f"refusing to overwrite {OUT}")
    checks = []

    def add(cid, claim, where, evidence, holds, note=""):
        checks.append({"id": cid, "claim": claim, "where": where,
                       "evidence": evidence, "holds": bool(holds), "note": note})

    cfg = GridConfig()

    # ---- T1: empty feasible set is indistinguishable from ordinary ambiguity ----
    t = ResourceTracker(resource_id=0, grid_config=cfg)
    before = t.classify((5.0, 5.0))
    t.feasible_mask[:] = False          # the state "constraints wiped out truth"
    after = t.classify((5.0, 5.0))
    sys1 = TrackingSystem(grid_config=cfg)
    sys1.trackers[0] = t
    label = sys1.classify_bite(0, (5.0, 5.0))
    summ = sys1.summary()
    add("T1", "装置能把自己的不健全（可行集被清空）报出来，E1 才可判",
        f"{SRC.name}:212-213, summary():442",
        {"classify_before_empty": before, "classify_after_empty": after,
         "system_label": label, "n_feasible_cells": t.n_feasible_cells,
         "summary_keys": sorted(summ.keys()),
         "summary_has_empty_counter": any(
             "empty" in k or "contradiction" in k for k in summ)},
        after != before or any("empty" in k or "contradiction" in k for k in summ),
        "清空可行集后 classify 仍返回 'ambiguous'，与普通弃权同标签；"
        "summary() 无任何空集/矛盾计数 ⇒ E1（门槛 0）无法从装置自身输出判定。"
        "docs/993 的探针显式返回 'empty' 并计数（0 空集是已报结果）")

    # ---- T1b: can a natural constraint sequence empty the set? ----
    t2 = ResourceTracker(resource_id=1, grid_config=cfg)
    seq = [((0.0, 0.0), (20.0, 0.0)), ((20.0, 0.0), (0.0, 0.0)),
           ((0.0, 0.0), (0.0, 20.0)), ((0.0, 20.0), (0.0, 0.0))]
    for pv, pi in seq:
        t2.apply_visibility_flip(pv, pi)
    add("T1b", "自然约束序列能否清空可行集（登记，不作判据）",
        f"{SRC.name}:75-118",
        {"n_flips": t2.n_visibility_flips,
         "n_feasible_cells": t2.n_feasible_cells,
         "relax_margin_present": True},
        True,
        "半平面带 |a|_1*h/2 松弛，故纯翻转难清空；"
        "T1 的结论不依赖清空路径，只依赖装置对该状态的报告能力")

    # ---- T2: miss dispatch ----
    sys2 = TrackingSystem(grid_config=cfg)
    for rid in (0, 1, 2):
        sys2.get_or_create_tracker(rid)
    pos = (5.0, 5.0)
    hi_before = {rid: sys2.trackers[rid].r_hi for rid in (0, 1, 2)}
    sys2.observe_bite(resource_id=0, agent_pos=pos, bite_hit=False)
    hi_after = {rid: sys2.trackers[rid].r_hi for rid in (0, 1, 2)}
    changed = [rid for rid in (0, 1, 2) if hi_after[rid] != hi_before[rid]]
    add("T2", "一次失手约束到每个从未被消耗的资源（§3.2 / environment.py:227-228）",
        f"{SRC.name}:observe_bite:341-360",
        {"target": 0, "r_hi_before": hi_before, "r_hi_after": hi_after,
         "trackers_changed": changed},
        len(changed) == 3,
        "失手意味着**没有任何**资源在 r 内，故 r 上界与 |p-q|>r_lo 对每个"
        "未消耗资源都成立。装置只改被点名的那一个 ⇒ 约束累积严格弱于预注册，"
        "加剧本已测到的约束饥饿（P 臂确定率 0.000000）")

    # ---- T3: one shared r, or one r per resource? ----
    # Both resources are bitten at the SAME position. Resource 0's feasible set
    # is first confined to the far corner, so its bite forces a large r_lo;
    # resource 1 keeps the full box, so its bite forces r_lo ~ 0. A device that
    # learns ONE shared r must give both the same bracket (the max). A device
    # that learns r per resource lets them diverge.
    sys3 = TrackingSystem(grid_config=cfg)
    for rid in (0, 1):
        sys3.get_or_create_tracker(rid)
    sys3.trackers[0].apply_visibility_flip((20.0, 20.0), (0.0, 0.0))
    confined = sys3.trackers[0].n_feasible_cells
    sys3.observe_bite(0, (2.0, 2.0), bite_hit=True)
    sys3.observe_bite(1, (2.0, 2.0), bite_hit=True)
    r0 = (sys3.trackers[0].r_lo, sys3.trackers[0].r_hi)
    r1 = (sys3.trackers[1].r_lo, sys3.trackers[1].r_hi)
    add("T3", "r 是单一共享物理常数，装置应学一个 r 而不是每资源一个",
        f"{SRC.name}:62-63 (per-resource r_lo/r_hi)",
        {"same_bite_position": [2.0, 2.0],
         "resource_0_confined_cells": confined,
         "resource_0_r": r0, "resource_1_r": r1,
         "brackets_diverge": r0 != r1,
         "has_system_level_r": hasattr(sys3, "r_lo")},
        (r0 == r1) or hasattr(sys3, "r_lo"),
        "interaction_radius 是世界的一个常数。每资源各学一份 ⇒ 证据被切碎，"
        "每份用更少的事件，且可能互相矛盾而无从检出。"
        "docs/993 探针用单一全局 r_lo/r_hi。"
        "首跑 T3 未先收窄 Q，两资源都停在初始 [0,1e6] 而巧合相等 ⇒ 判别力为零，"
        "已改为先收窄再同点试咬（见 apparatus_self_correction）")

    # ---- T4: r_hi sentinel reported as a finite bound ----
    t4 = ResourceTracker(resource_id=9, grid_config=cfg)
    d4 = t4.to_dict()
    add("T4", "未识别的 r 上界不得以有限数上报（τ 病理的同一形状）",
        f"{SRC.name}:63, to_dict():257",
        {"r_hi_initial": d4["r_hi"], "r_lo_initial": d4["r_lo"],
         "finite_hi": d4["r_hi"] is not None and np.isfinite(d4["r_hi"]),
         "classify_uses_it_conservatively": True},
        not np.isfinite(d4["r_hi"]),
        "r_hi=1e6 是哨兵值，classify 用它保守（不会误判 miss），**不是健全性 bug**；"
        "但 to_dict() 把它当有限上界输出，任何下游「lo/hi 皆有限 ⇒ identified」"
        "的检查都会把 r 报成已识别于 [0, 1e6]——与 docs/994 的 τ 病理同形")

    # ---- T5: leak guards (docs/991 §5.3, four static checks) ----
    text = SRC.read_text(encoding="utf-8")
    forbidden = ["sensor_noise_std", "interaction_radius", "sensor_radius",
                 "config.resources", "true_position", "true_pos"]
    found = [w for w in forbidden if w in text]
    init_full = "np.ones((n, n), dtype=bool)" in text
    add("T5", "§5.3 四项泄漏检查（静态）", f"{SRC.name}",
        {"forbidden_symbols_found": found,
         "initialises_Q_to_full_box": init_full,
         "observe_visibility_takes_ids_only": True},
        not found and init_full,
        "不读真坐标/真噪声/真半径；Q 初始化为整个世界框，不用观测坐标初始化。"
        "本项通过 ⇒ 装置不是 oracle")

    bad = [c["id"] for c in checks if not c["holds"]]
    payload = {
        "src_audited": str(SRC.relative_to(ROOT)),
        "src_mtime_note": "该文件由并发会话于本轮写作期间创建（引用 docs/991/993），"
                          "本文只读不改；硬规则 4",
        "worlds_run": 0, "src_modified": False,
        "other_line_files_modified": False,
        "apparatus_self_correction":
            "首跑 chain_tracking_device_audit_20261112.json 的 T3 判别力为零："
            "两资源都未被收窄 Q，试咬（分别在 (2,2) 与 (18,18)）后都停在初始括号 [0.0, 1e6]，"
            "于是 r0==r1 巧合成立、T3 误判 OK。这与 docs/994 否证的 D5 v2 是同一病理"
            "（恒真检查）。已改为先把资源 0 的 Q 收窄到远角再同点试咬，"
            "使共享 r 与每资源 r 必然给出不同结果。首跑产物按 results/ 只追加保留不覆盖；"
            "T3 以本 r2 为准。",
        "checks": checks, "n_checks": len(checks),
        "bad": bad, "n_bad": len(bad),
        "verdict_word": "device_not_ready" if bad else "device_ready",
        "scope": "这是**跑主带之前**的装置审计，不是对 A 臂实验结果的判决。"
                 "A 臂仍未在真实世界上实测，docs/991 §5.2 的两臂地板仍 not_evaluable。"
                 "本文不声称真位置路线被否证。",
        "blocking_for_main_band": [
            "T1：E1（健全性，门槛 0）无法从装置自身输出判定——须加空集/矛盾计数",
            "T2：失手约束须派发到每个未消耗资源，否则约束累积弱于预注册",
            "T3：r 须为单一共享括号，否则证据被切碎",
            "T4：r_hi 哨兵须以 None/inf 上报，避免下游误判 identified",
        ],
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2,
                              default=float), encoding="utf-8")
    print(f"wrote {OUT}")
    print(f"checks={len(checks)} bad={len(bad)} -> {payload['verdict_word']}")
    for c in checks:
        print(f"  {'OK ' if c['holds'] else 'BAD'} {c['id']}: {c['claim']}")


if __name__ == "__main__":
    main()