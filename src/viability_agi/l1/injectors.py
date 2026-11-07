"""AL8 injectors.py：三类错误记忆更新的注入器（模拟一次错误的 learn 更新）。

[ALGO-LAB 探索] 注入全部作用在记忆状态层面（不是改代码），模拟
"learn_step 写入了错误值"。三类对应 docs/105 §3.4 讨论的三种破坏面：

(a) poison_position 记忆投毒：把某个已建立实体的位置 EWMA 平移
    POISON_OFFSET=6.0（远超自测噪声 sigma 与传感半径）。目标选取规则
    确定性：按 entity_id 排序第一个满足 n>=2、未遗弃、仍有剩余能量的
    资源。等价于"地图上一个可信食物被记到了错误的位置"——个体会反复
    扑空（docs/101 v0.6 记忆不扣费 bug 的近亲）。

(b) rho_pollution 统计污染：把 rho_prior_counts 改为 9*discovered +
    10*prior，使注入瞬间的 rho_hat（:377-387）精确变成 10 倍
    （(d+9d+10p)/(c+50) = 10*(d+p)/(c+50)），此后偏差以绝对量
    （分子多 9d+9p）持续存在。rho_hat 进入前沿价值（:927）与剩余生命
    规划（:952），污染后前沿被系统性高估。注意不动 discovered，
    否则会连带触发 sweep_cutoff（:905-909）变成另一种故障。

(c) alpha_zero 规则破坏：把 cal["frontier"] 置 [1e9, 0.0]
    （[promised, realized] 口径，:515），使 alpha_frontier =
    (0+30)/(1e9+30) ≈ 3e-8 ≈ 0（:498-516）。前沿价值 ×alpha≈0 →
    前沿分支永远输给链（:931-954）→ 个体停止一切探索。
"""
from __future__ import annotations

POISON_OFFSET = 6.0


def _pick_target(agent):
    """选"个体马上要依赖的那条记忆"：离当前身体位置最近的、已建立的
    （n>=2）、未遗弃、尚有剩余能量的资源（平手按 entity_id 全序）。
    这是对任务书"把某实体位置 EWMA 改成错误值"的最具后果性解读——
    毒的是下一步收获链规划正要用的目标。"""
    pos = agent.prev_pos if agent.prev_pos is not None else (0.0, 0.0)
    best = None
    for eid in sorted(agent.ents):
        m = agent.ents[eid]
        if m.get("n", 0) >= 2 and eid not in agent.depleted and m.get("rem", 0.0) > 0.1:
            d = (m["x"] - pos[0]) ** 2 + (m["y"] - pos[1]) ** 2
            if best is None or d < best[0]:
                best = (d, eid, m)
    if best is None:
        return None, None
    return best[1], best[2]


def inject_poison_position(agent) -> dict:
    eid, m = _pick_target(agent)
    if eid is None:
        return {"kind": "poison_position", "skipped": True,
                "reason": "no established non-depleted resource with rem>0.1"}
    old = (float(m["x"]), float(m["y"]))
    m["x"] += POISON_OFFSET
    m["y"] += POISON_OFFSET
    return {
        "kind": "poison_position", "skipped": False, "target": eid,
        "old_xy": old, "new_xy": (float(m["x"]), float(m["y"])),
        "offset": POISON_OFFSET, "sigma_hat": float(agent.sigma),
        "n_sightings": int(m["n"]),
    }


def inject_rho_pollution(agent) -> dict:
    d = float(agent.discovered)
    p = float(agent.rho_prior_counts)
    denom = float(agent.new_cells_seen) + 50.0
    rho_before = (d + p) / denom
    agent.rho_prior_counts = 9.0 * d + 10.0 * p
    rho_after = (float(agent.discovered) + float(agent.rho_prior_counts)) / denom
    return {
        "kind": "rho_pollution", "skipped": False,
        "rho_hat_before": rho_before, "rho_hat_after": rho_after,
        "inflation_ratio": (rho_after / rho_before) if rho_before > 0 else None,
        "prior_before": p, "prior_after": float(agent.rho_prior_counts),
    }


def inject_alpha_zero(agent) -> dict:
    before = float(agent._alpha("frontier"))
    agent.cal["frontier"] = [1e9, 0.0]
    after = float(agent._alpha("frontier"))
    return {
        "kind": "alpha_zero", "skipped": False,
        "alpha_before": before, "alpha_after": after,
        "cal_frontier_before": None,  # 由 loop 层在注入前另行记录
    }


def inject_ghost_food(agent) -> dict:
    """(d) [扩展注入] 复刻主线 v0.6 真实历史 bug「记忆不扣费」
    （docs/105 §2 点名：learn_step 曾只吃不扣 m["rem"]，地图永远声称
    每个资源还有 25，收获链规划持续追幽灵食物）。注入方式：把全部
    depleted 实体复活——rem:=25.0 且移出 depleted。这是与三种人工
    注入互补的"自然界错误"：不是假想的攻击，而是这条代码线真实
    发生过的缺陷状态。"""
    revived = []
    for eid in sorted(agent.depleted):
        m = agent.ents.get(eid)
        if m is not None:
            revived.append({"eid": eid, "rem_before": float(m["rem"])})
            m["rem"] = 25.0
    agent.depleted = set()
    return {
        "kind": "ghost_food", "skipped": False,
        "n_revived": len(revived), "revived": revived[:8],
    }


INJECTORS: dict[str, object] = {
    "poison_position": inject_poison_position,
    "rho_pollution": inject_rho_pollution,
    "alpha_zero": inject_alpha_zero,
    "ghost_food": inject_ghost_food,
}
