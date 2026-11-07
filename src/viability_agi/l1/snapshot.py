"""AL8 snapshot.py：CuriosityAgent 记忆状态的完整快照（候选版本的数据基底）。

[ALGO-LAB 探索] 只读包装主仓库 scripts/curiosity_exploration.py 的
CuriosityAgent（md5 9fc40712bb3dc28510ccb7abcaf49c0a，git 2ab8353d…）。

设计依据（主仓库更新路径逐一核对的 file:line，见 AL8 报告 §2）：
  _perceive（scripts/curiosity_exploration.py:333-375）
    - ents[eid] 位置 EWMA λ=0.3（:352-353）、n/rem/seen/misses（:339-357）
    - sigma 残差 EWMA 0.1，夹 [0.05,1.5]（:347-351）
    - discovered 计数（:344）、field 高斯核沉积 _deposit（:389-402）
    - hazs[eid] 危险位置 EWMA（:359-366）
    - obs_cells/frontier/new_cells_seen 增量维护 _mark_cells（:313-331）
  learn_step（:1085-1171）
    - sense_lo/sense_hi/sensor_r（_measure_sense :437-461）
    - passive_est/move_est 身体成本 EWMA 0.3（:1094-1102）
    - reach_lo/reach_hi/attempts/probes/probe_hits（:1109-1139）
    - seg_gain、_close_segment→cal["frontier"]（α 记账，:1140-1143、:518-530）
    - depleted（扑空遗弃 :1144-1145、:1170-1171）
    - ents[eid]["rem"] 扣减（:1146-1156）、misses/cool（:1158-1171）
  其他逐步变化：stride（_measure_stride :587-604）、heading/intended/
  blocked/prev_pos（act 内）、census/trace（审计）、t（:334）。

派生量 rho_hat（:377-387）与 alpha（:498-516）不单独存快照——它们由
discovered/new_cells_seen/rho_prior_counts 与 cal 决定，快照覆盖底层量。

快照 = 这些字段的规范化 JSON + SHA-256 摘要。往返稳定（encode→decode→
encode 摘要不变），恢复等价性由 a8_selfcheck.py 用逐位动作序列检验。
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from collections import Counter
from dataclasses import dataclass
from typing import Any

SCHEMA = "curiosity_v011_state_v1"

# 参与版本化的全部可变状态字段（与 reset()/__init__ 的可变量一一对应）。
STATE_FIELDS: tuple[str, ...] = (
    # 实体级记忆
    "ents", "hazs", "depleted",
    # 空间覆盖与前沿
    "obs_cells", "frontier", "new_cells_seen",
    # 密度证据（rho_hat 的底层量）
    "discovered", "field", "rho_prior_counts",
    # 自测噪声
    "sigma",
    # 时钟与运动簿记
    "t", "heading", "prev_pos", "intended", "blocked",
    # 审计轨迹（不改行为，但属于"历史可恢复"的一部分）
    "census", "trace",
    # 觅食簿记
    "_last_forage_id",
    # reach 自校准
    "reach_lo", "reach_hi", "probes", "attempts", "probe_hits",
    "_probe", "_last_forage_d",
    # 步长自校准（cal_stride 会改 stride）
    "stride_measured", "_stride_lb", "stride",
    # 传感半径自校准（cal_sense 会改 sensor_r）
    "sense_lo", "sense_hi", "sensor_r",
    # 内部预测器 / focus（审计）
    "self_pred", "self_pred_events", "focus_hist", "last_focus",
    # α 分段记账（cal = {"chain": [promised, realized], "frontier": [...]}）
    "cal", "seg_type", "seg_start", "seg_promised", "seg_gain",
    # 身体成本估计
    "passive_est", "move_est", "prev_energy",
)

_INF = "__inf__"
_NINF = "__neg_inf__"


# -- 规范化（Python 对象 → JSON 可序列化且键序确定的结构） --------------------

def _normalize(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        if math.isinf(value):
            return _INF if value > 0 else _NINF
        return value  # json.dumps 用最短往返 repr，确定性
    if isinstance(value, tuple):
        return [_normalize(v) for v in value]
    if isinstance(value, list):
        return [_normalize(v) for v in value]
    if isinstance(value, (set, frozenset)):
        return sorted(_normalize(v) for v in value)
    if isinstance(value, Counter):
        return {str(k): value[k] for k in sorted(value, key=str)}
    if isinstance(value, dict):
        if any(isinstance(k, tuple) for k in value):
            # tuple 键字典（obs_cells/field）→ 确定序的 [key,value] 对列表
            return sorted([list(k), _normalize(v)] for k, v in value.items())
        return {str(k): _normalize(value[k]) for k in sorted(value, key=str)}
    raise TypeError(f"cannot normalize {type(value)!r}")


def _decode_specials(value: Any) -> Any:
    """把 _normalize 的 token（inf/嵌套结构）转回 Python 对象。"""
    if value == _INF:
        return math.inf
    if value == _NINF:
        return -math.inf
    if isinstance(value, list):
        return [_decode_specials(v) for v in value]
    if isinstance(value, dict):
        return {k: _decode_specials(v) for k, v in value.items()}
    return value


def _pair_key(item: Any) -> str:  # noqa: 保留给调试
    return ",".join(str(x) for x in item)



# 字段级解码器：把 JSON 结构还原为与活体 agent 完全一致的类型。

def _dec_ents(v):
    return {eid: {k: _decode_specials(m[k]) for k in m} for eid, m in v.items()}


def _dec_obs_cells(v):
    return {tuple(int(x) for x in k): int(n) for k, n in v}


def _dec_field(v):
    return {tuple(int(x) for x in k): float(n) for k, n in v}


def _dec_frontier(v):
    return {tuple(int(x) for x in k) for k in v}


def _dec_depleted(v):
    return set(v)


def _dec_heading(v):
    return (float(v[0]), float(v[1]))


def _dec_prev_pos(v):
    return None if v is None else (float(v[0]), float(v[1]))


def _dec_census(v):
    return Counter({k: int(n) for k, n in v.items()})


def _dec_probes(v):
    return [(float(d), float(g)) for d, g in v]


def _dec_attempts(v):
    return [(float(d), bool(paid)) for d, paid in v]


def _dec_probe(v):
    return None if v is None else (float(v[0]), str(v[1]))


def _dec_cal(v):
    return {k: [float(x[0]), float(x[1])] for k, x in v.items()}


def _dec_or_none(dec):
    def wrapper(v):
        return None if v is None else dec(v)
    return wrapper


# 大多数字段：JSON 类型保持（int/float/str/bool/None），只需 inf token 还原。
_DECODERS: dict[str, Any] = {
    "ents": _dec_ents,
    "hazs": _dec_ents,
    "depleted": _dec_depleted,
    "obs_cells": _dec_obs_cells,
    "frontier": _dec_frontier,
    "field": _dec_field,
    "heading": _dec_heading,
    "prev_pos": _dec_prev_pos,
    "census": _dec_census,
    "probes": _dec_probes,
    "attempts": _dec_attempts,
    "_probe": _dec_probe,
    "cal": _dec_cal,
    "_last_forage_id": _dec_or_none(str),
    "seg_type": _dec_or_none(str),
    "self_pred": _dec_or_none(_decode_specials),
    "last_focus": _dec_or_none(_decode_specials),
}


@dataclass
class MemorySnapshot:
    """一份完整可回滚的记忆快照（候选版本的内容基底）。"""

    fields: dict[str, Any]
    digest: str
    meta: dict[str, Any]  # 展示用摘要（t/discovered/rho_hat 等），不进哈希

    def to_jsonable(self) -> dict:
        return {
            "schema": SCHEMA,
            "digest": self.digest,
            "meta": self.meta,
            "fields": _normalize(self.fields),
        }

    @classmethod
    def from_jsonable(cls, obj: dict) -> "MemorySnapshot":
        if obj.get("schema") != SCHEMA:
            raise ValueError(f"snapshot schema mismatch: {obj.get('schema')!r}")
        fields = {}
        for name, value in obj["fields"].items():
            dec = _DECODERS.get(name)
            fields[name] = dec(value) if dec else _decode_specials(value)
        snap = cls(fields=fields, digest=obj["digest"], meta=obj.get("meta", {}))
        if recompute_digest(fields) != snap.digest:
            raise ValueError("snapshot digest mismatch after decode")
        return snap


def recompute_digest(fields: dict[str, Any]) -> str:
    canonical = json.dumps(
        {"schema": SCHEMA, "fields": _normalize(fields)},
        ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _meta_of(agent) -> dict[str, Any]:
    return {
        "t": int(agent.t),
        "discovered": int(agent.discovered),
        "new_cells_seen": int(agent.new_cells_seen),
        "rho_hat": float(agent.rho_hat()),
        "sigma_hat": float(agent.sigma),
        "alpha_frontier": float(agent._alpha("frontier")),
        "n_ents": len(agent.ents),
        "n_depleted": len(agent.depleted),
        "passive_est": float(agent.passive_est),
        "move_est": float(agent.move_est),
    }


def capture(agent) -> MemorySnapshot:
    """从活体 agent 抓取完整记忆快照。

    deepcopy 隔离：快照与活体的可变容器（ents/field/frontier/…）互不
    别名——否则活体后续 learn_step 会"穿透"改写已存快照，候选版本
    与现任版本都会被污染。
    """
    fields = {name: copy.deepcopy(getattr(agent, name)) for name in STATE_FIELDS}
    return MemorySnapshot(
        fields=fields,
        digest=recompute_digest(fields),
        meta=_meta_of(agent),
    )


def restore(agent, snap: MemorySnapshot) -> None:
    """把快照整体写回 agent（= 回滚 / 或把候选版装进验证命）。

    同样 deepcopy 隔离：多个验证命从同一份快照装填时互不串扰，
    验证命的在线学习也不会改写快照本体。
    """
    missing = [name for name in STATE_FIELDS if name not in snap.fields]
    if missing:
        raise ValueError(f"snapshot missing fields: {missing}")
    for name in STATE_FIELDS:
        setattr(agent, name, copy.deepcopy(snap.fields[name]))


def snapshot_diff(a: MemorySnapshot, b: MemorySnapshot) -> dict[str, Any]:
    """两份快照的字段级差异摘要（诊断用，不改行为）。"""
    changed = []
    for name in STATE_FIELDS:
        da = _normalize(a.fields[name])
        db = _normalize(b.fields[name])
        if da != db:
            changed.append(name)
    return {"changed_fields": changed, "n_changed": len(changed)}
