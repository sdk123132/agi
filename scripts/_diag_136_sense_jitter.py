"""docs/136 scratch: how jittery is the ONLINE sensing-radius estimate?

Read-only diagnostic. Runs the frozen main-experiment configuration
(cal_sense=True, sense_mode="fit", theta = the v0.11 stack) on a fresh band and
records, for every step of every life, what the estimator believed and what the
body showed. No mechanism change, no source edit.

Two questions:

1. Online.  Within one life the body's sensor_radius is constant, so any
   movement of the estimate is estimator noise, not a body change. How big is
   it, when does it happen, and is it correlated with how close the body is to
   dying?
2. Freeze.  If the estimate were taken once at the K-th visibility sample and
   held constant, would the constant sit above or below the truth? This is the
   offline answer that decides the expected direction of a frozen run; it does
   NOT simulate the frozen policy (a frozen sensor changes where the agent
   looks, so the later samples would differ).

Writes results/_scratch_136_jitter.json (traces + stats) and
results/_scratch_136_jitter_tables.md (the tables, verbatim, for the doc).

Usage:
    .\\.venv\\Scripts\\python.exe scripts\\_diag_136_sense_jitter.py
    .\\.venv\\Scripts\\python.exe scripts\\_diag_136_sense_jitter.py --n 4   # smoke
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
if os.path.join(ROOT, "src") not in sys.path:
    sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent          # noqa: E402
from viability_agi.environment import ViabilityEnv                   # noqa: E402
from viability_agi.perturbations import transfer_world               # noqa: E402

HORIZON = 300
THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
         "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}
FAMILIES = [("sense_short", 2.5), ("same_density", 4.0), ("sense_long", 6.0)]
BAND = 930_000
N_WORLDS = 40
PRIOR = 4.0
KS = (40, 120, 240)
JUMP = 0.5
LOW_E = 10.0          # 4 x step cost: "would die within ~4 steps"
CLAMP = 12.0          # _measure_sense clamps the estimate to this
EPOCHS = (("t<50", 0, 50), ("50<=t<150", 50, 150), ("t>=150", 150, 10 ** 9))
OUT_JSON = os.path.join("results", "_scratch_136_jitter.json")
OUT_TABLES = os.path.join("results", "_scratch_136_jitter_tables.md")


# ---------------------------------------------------------------- statistics
def rankdata(values: np.ndarray) -> np.ndarray:
    """Average ranks, ties shared (scipy-free Spearman)."""
    order = np.argsort(values, kind="mergesort")
    ranks = np.empty(len(values), dtype=float)
    sorted_vals = values[order]
    i = 0
    while i < len(values):
        j = i
        while j + 1 < len(values) and sorted_vals[j + 1] == sorted_vals[i]:
            j += 1
        ranks[order[i:j + 1]] = 0.5 * (i + j) + 1.0
        i = j + 1
    return ranks


def pearson(x: np.ndarray, y: np.ndarray) -> float | None:
    if len(x) < 3 or np.std(x) == 0 or np.std(y) == 0:
        return None
    return float(np.corrcoef(x, y)[0, 1])


def spearman(x: np.ndarray, y: np.ndarray) -> float | None:
    if len(x) < 3:
        return None
    return pearson(rankdata(x), rankdata(y))


def pctl(values, ps=(50, 90, 99)) -> dict:
    if not len(values):
        return {f"p{p}": None for p in ps} | {"max": None, "n": 0}
    arr = np.asarray(values, dtype=float)
    out = {f"p{p}": float(np.percentile(arr, p)) for p in ps}
    out["max"] = float(arr.max())
    out["n"] = int(arr.size)
    return out


def ms(values) -> dict:
    if not len(values):
        return {"n": 0}
    arr = np.asarray(values, dtype=float)
    return {"n": int(arr.size), "mean": float(arr.mean()),
            "median": float(np.median(arr)), "sd": float(arr.std()),
            "min": float(arr.min()), "max": float(arr.max())}


def centred_within(x: np.ndarray, y: np.ndarray, gid: np.ndarray) -> tuple:
    """Remove per-life means from both series (Simpson guard)."""
    xc, yc = x.copy(), y.copy()
    for g in np.unique(gid):
        m = gid == g
        xc[m] -= x[m].mean()
        yc[m] -= y[m].mean()
    return xc, yc


# ------------------------------------------------------------------ one life
def run_life(kind: str, truth: float, seed: int) -> dict:
    cfg = transfer_world(kind, int(seed))
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=PRIOR,
                           cal_sense=True, sense_mode="fit")
    agent.reset()
    obs = env.reset()
    steps = []
    freeze: dict[str, dict] = {}
    while True:
        r_pre = agent.sensor_r
        action = agent.act(obs)
        res = env.step(action)
        agent.learn_step(action, res.info, res.observation)
        obs = res.observation
        window = agent.sense_samples
        ns = len(window)
        n_neg = sum(1 for _d, vis in window if not vis)
        ds = [d for d, _ in window]
        steps.append([int(obs.step), int(ns), int(n_neg),
                      round(max(ds), 3) if ds else None,
                      round(min(ds), 3) if ds else None,
                      round(float(agent.sensor_r), 4),
                      bool(obs.alive), round(float(obs.energy), 2),
                      round(float(r_pre), 4)])
        for k in KS:
            key = str(k)
            if key not in freeze and ns >= k:
                freeze[key] = {"t": int(obs.step), "value": round(float(agent.sensor_r), 4),
                               "n_neg": int(n_neg)}
        if not obs.alive or obs.step >= HORIZON:
            break
    return {"family": kind, "truth": truth, "seed": int(seed),
            "n_steps": len(steps), "died": not steps[-1][6],
            "freeze": freeze, "steps": steps}


# ------------------------------------------------------------------ summaries
def family_stats(lives: list[dict], truth: float) -> dict:
    est_all, nsteps = [], []
    finals, life_means, life_sds, post_means, post_sds = [], [], [], [], []
    diffs, jump_rows = [], []
    epoch = {name: {"est": [], "err": []} for name, _a, _b in EPOCHS}
    clamp_steps = 0
    zero_sample_lives = 0
    total_steps = 0
    regime_n = regime_zero_neg = regime_all_neg = 0
    eq_max = eq_min = 0
    cap_steps = cap_zero_neg = cap_all_neg = 0
    cap_est: list = []
    pre_cap_est: list = []
    all_est, all_energy, all_low, all_die_next, all_gid = [], [], [], [], []
    life_rho = []
    last5_vs_rest = []
    for li, life in enumerate(lives):
        rows = life["steps"]
        if not rows:
            continue
        est = np.array([r[5] for r in rows], dtype=float)
        ns = np.array([r[1] for r in rows], dtype=int)
        energy = np.array([r[7] for r in rows], dtype=float)
        alive = np.array([r[6] for r in rows], dtype=bool)
        est_all.extend(est.tolist())
        total_steps += len(rows)
        nsteps.append(len(rows))
        finals.append(float(est[-1]))
        life_means.append(float(est.mean()))
        life_sds.append(float(est.std()))
        post = est[ns >= 6]
        if len(post):
            post_means.append(float(post.mean()))
            post_sds.append(float(post.std()))
        clamp_steps += int(np.sum(est >= CLAMP - 1e-9))
        if ns.max() == 0:
            zero_sample_lives += 1
        t = np.array([r[0] for r in rows])
        for name, lo, hi in EPOCHS:
            m = (t >= lo) & (t < hi)
            if m.any():
                epoch[name]["est"].extend(est[m].tolist())
                epoch[name]["err"].extend((est[m] - truth).tolist())
        if len(est) > 1:
            d = np.diff(est)
            diffs.extend(np.abs(d).tolist())
            for i, delta in enumerate(d):
                if abs(delta) > JUMP:
                    back = est[i + 1:i + 6]
                    reverted = bool(len(back) and np.min(np.abs(back - est[i])) <= 0.25)
                    jump_rows.append({
                        "life": li, "seed": life["seed"],
                        "t": int(rows[i + 1][0]),
                        "ns": int(ns[i + 1]), "n_neg": int(rows[i + 1][2]),
                        "before": float(est[i]), "after": float(est[i + 1]),
                        "delta": float(delta), "at_cap": bool(ns[i + 1] >= 240),
                        "reverted_5": reverted,
                    })
        # regime mix: does the fit degenerate to "max seen" or "min seen"?
        for r in rows:
            if r[1] < 6:
                continue
            regime_n += 1
            if r[2] == 0:
                regime_zero_neg += 1
            if r[2] == r[1]:
                regime_all_neg += 1
            if r[3] is not None and abs(r[5] - r[3]) < 1e-3:
                eq_max += 1
            if r[4] is not None and abs(r[5] - r[4]) < 1e-3:
                eq_min += 1
            if r[1] >= 240:
                cap_est.append(r[5])
                cap_steps += 1
                if r[2] == 0:
                    cap_zero_neg += 1
                if r[2] == r[1]:
                    cap_all_neg += 1
            else:
                pre_cap_est.append(r[5])
        # same-step association
        die_next = np.zeros(len(rows), dtype=float)
        die_next[:-1] = (~alive[1:]).astype(float)
        low = (energy < LOW_E).astype(float)
        all_est.extend(est.tolist())
        all_energy.extend(energy.tolist())
        all_low.extend(low.tolist())
        all_die_next.extend(die_next.tolist())
        all_gid.extend([li] * len(rows))
        if len(rows) >= 20 and np.std(est) > 0 and np.std(energy) > 0:
            r = spearman(est, energy)
            if r is not None:
                life_rho.append(r)
        if len(est) >= 10:
            last5_vs_rest.append(float(est[-5:].mean() - est[:-5].mean()))

    est_arr = np.asarray(est_all, dtype=float)
    out: dict = {
        "truth": truth, "n_lives": len(lives),
        "steps_total": int(total_steps),
        "steps_per_life": ms(nsteps),
        "final_est": ms(finals),
        "final_bias": ms([f - truth for f in finals]),
        "life_step_mean": ms(life_means),
        "life_step_sd": ms(life_sds),
        "post_warmup_mean": ms(post_means),
        "post_warmup_sd": ms(post_sds),
        "abs_delta": pctl(diffs),
        "abs_delta_mean": float(np.mean(diffs)) if diffs else None,
        "jumps": {
            "threshold": JUMP,
            "total": len(jump_rows),
            "lives_with_jump": int(len({j["life"] for j in jump_rows})),
            "per_life": ms([sum(1 for j in jump_rows if j["life"] == i)
                            for i in range(len(lives))]),
            "per_life_p90": float(np.percentile(
                [sum(1 for j in jump_rows if j["life"] == i)
                 for i in range(len(lives))], 90)) if lives else None,
            "reverted_within_5_frac": (float(np.mean([j["reverted_5"] for j in jump_rows]))
                                       if jump_rows else None),
            "per_step_rate": (len(jump_rows) / len(diffs)) if diffs else None,
            "n_samples_at_jump": pctl([j["ns"] for j in jump_rows]),
            "n_samples_cap_frac": (float(np.mean([j["at_cap"] for j in jump_rows]))
                                   if jump_rows else None),
            "neg_in_window_frac_zero": (float(np.mean([j["n_neg"] == 0 for j in jump_rows]))
                                        if jump_rows else None),
            "up": int(sum(1 for j in jump_rows if j["delta"] > 0)),
            "down": int(sum(1 for j in jump_rows if j["delta"] < 0)),
            "up_mag": ms([j["delta"] for j in jump_rows if j["delta"] > 0]),
            "down_mag": ms([abs(j["delta"]) for j in jump_rows if j["delta"] < 0]),
            "top": sorted(jump_rows, key=lambda j: -abs(j["delta"]))[:8],
        },
        "epochs": {},
        "clamp_frac": clamp_steps / total_steps if total_steps else None,
        "zero_sample_lives": zero_sample_lives,
        "regime": {
            "n_steps_post_warmup": int(regime_n),
            "frac_zero_neg": regime_zero_neg / regime_n if regime_n else None,
            "frac_all_neg": regime_all_neg / regime_n if regime_n else None,
            "frac_est_eq_window_max": eq_max / regime_n if regime_n else None,
            "frac_est_eq_window_min": eq_min / regime_n if regime_n else None,
            "cap_steps": int(cap_steps),
            "cap_zero_neg_frac": cap_zero_neg / cap_steps if cap_steps else None,
            "cap_all_neg_frac": cap_all_neg / cap_steps if cap_steps else None,
            "est_at_cap": ms(cap_est),
            "est_before_cap": ms(pre_cap_est),
        },
        "freeze": {},
    }
    for name, lo, hi in EPOCHS:
        e = np.asarray(epoch[name]["err"], dtype=float)
        s = np.asarray(epoch[name]["est"], dtype=float)
        out["epochs"][name] = {
            "n_steps": int(len(e)),
            "mean_est": float(s.mean()) if len(s) else None,
            "mean_signed_bias": float(e.mean()) if len(e) else None,
            "mean_abs_bias": float(np.abs(e).mean()) if len(e) else None,
            "sd_est": float(s.std()) if len(s) else None,
        }
    for k in KS:
        vals = [life["freeze"][str(k)] for life in lives if str(k) in life["freeze"]]
        bias = [v["value"] - truth for v in vals]
        out["freeze"][str(k)] = {
            "n_lives": len(vals),
            "coverage": len(vals) / len(lives) if lives else None,
            "value": ms([v["value"] for v in vals]),
            "bias": ms(bias),
            "bias_p10_p90": [float(np.percentile(bias, 10)),
                             float(np.percentile(bias, 90))] if bias else None,
            "frac_over": float(np.mean([b > 0 for b in bias])) if bias else None,
            "frac_within_half": float(np.mean([abs(b) <= 0.5 for b in bias])) if bias else None,
            "n_neg_at_freeze": ms([v["n_neg"] for v in vals]),
        }
    # association block
    E = np.asarray(all_est, dtype=float)
    EN = np.asarray(all_energy, dtype=float)
    LOW = np.asarray(all_low, dtype=float)
    DIE = np.asarray(all_die_next, dtype=float)
    G = np.asarray(all_gid, dtype=int)
    Ec, ENc = centred_within(E, EN, G)
    _, LOWc = centred_within(E, LOW, G)
    _, DIEc = centred_within(E, DIE, G)
    low_mask, norm_mask = LOW > 0.5, LOW < 0.5
    out["assoc"] = {
        "spearman_est_energy_pooled": spearman(E, EN),
        "pearson_est_energy_within_life": pearson(Ec, ENc),
        "spearman_est_energy_per_life": ms(life_rho),
        "pointbiserial_est_lowE_pooled": pearson(E, LOW),
        "pointbiserial_est_lowE_within_life": pearson(Ec, LOWc),
        "pointbiserial_est_die_next_pooled": pearson(E, DIE),
        "pointbiserial_est_die_next_within_life": pearson(Ec, DIEc),
        "est_low_energy_steps": ms(E[low_mask]),
        "est_normal_steps": ms(E[norm_mask]),
        "n_low_energy_steps": int(low_mask.sum()),
        "n_normal_energy_steps": int(norm_mask.sum()),
        "last5_minus_rest": ms(last5_vs_rest),
        "n_steps": int(len(E)),
    }
    return out


# ------------------------------------------------------------------- markdown
def f(x, nd=3):
    if x is None:
        return "n/a"
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    return f"{x:.{nd}f}"


def pct3(x):
    if x is None:
        return "n/a"
    return f"{100.0 * x:.1f}%"


def build_tables(all_stats: dict) -> str:
    L = []
    a = L.append
    a("### T1 每族估计值分布（每命一个数，跨 40 世界）\n")
    a("| 族 | 真值 | 命数 | 步数/命 中位 | 末值 mean | 末值 SD | 步加权均值 mean | 步加权均值 SD | 命内 SD mean | 命内 SD max |")
    a("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for kind, s in all_stats.items():
        a(f"| `{kind}` | {f(s['truth'],2)} | {s['n_lives']} | {f(s['steps_per_life']['median'],1)} | "
          f"{f(s['final_est']['mean'],2)} | {f(s['final_est']['sd'],2)} | "
          f"{f(s['life_step_mean']['mean'],2)} | {f(s['life_step_mean']['sd'],2)} | "
          f"{f(s['life_step_sd']['mean'],2)} | {f(s['life_step_sd']['max'],2)} |")
    a("")
    a("### T2 |Δest| 分布（命内相邻步，步级汇总）\n")
    a("| 族 | n | mean | p50 | p90 | p99 | max |")
    a("|---|---:|---:|---:|---:|---:|---:|")
    for kind, s in all_stats.items():
        d = s["abs_delta"]
        a(f"| `{kind}` | {d['n']} | {f(s['abs_delta_mean'],3)} | {f(d['p50'],3)} | "
          f"{f(d['p90'],3)} | {f(d['p99'],3)} | {f(d['max'],3)} |")
    a("")
    a("### T3 跳变事件（|Δest| > 0.5）\n")
    a("| 族 | 跳变数 | 发生命占比 | 每命次数 mean | 每命次数 p90 | 每步发生率 | 5 步内回到跳前±0.25 | ns@p50 | ns@p90 | ns=240 占比 | 窗口无负样本占比 | 上跳 | 下跳 | 平均上跳 | 平均下跳 |")
    a("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for kind, s in all_stats.items():
        j = s["jumps"]
        a(f"| `{kind}` | {j['total']} | {pct3(j['lives_with_jump'] / s['n_lives'])} | "
          f"{f(j['per_life']['mean'],2)} | {f(j['per_life_p90'],0)} | {pct3(j['per_step_rate'])} | "
          f"{pct3(j['reverted_within_5_frac'])} | "
          f"{f(j['n_samples_at_jump']['p50'],1)} | {f(j['n_samples_at_jump']['p90'],1)} | "
          f"{pct3(j['n_samples_cap_frac'])} | {pct3(j['neg_in_window_frac_zero'])} | "
          f"{j['up']} | {j['down']} | {f(j['up_mag']['mean'],2)} | {f(j['down_mag']['mean'],2)} |")
    a("")
    a("### T4 偏差随时间（est − 真值）\n")
    a("| 族 | 时段 | 步数 | mean est | 平均有符号偏差 | 平均绝对偏差 | est SD |")
    a("|---|---|---:|---:|---:|---:|---:|")
    for kind, s in all_stats.items():
        for name, _lo, _hi in EPOCHS:
            e = s["epochs"][name]
            a(f"| `{kind}` | {name} | {e['n_steps']} | {f(e['mean_est'],2)} | "
              f"{f(e['mean_signed_bias'],2)} | {f(e['mean_abs_bias'],2)} | {f(e['sd_est'],2)} |")
    a("")
    a("### T5 估计高低 vs 当步能量/低能量/下一步死亡（仅相关）\n")
    a("| 族 | ρ(est,E) 合并 | r(est,E) 命内去均值 | ρ 每命中位 | r_lowE 合并 | r_lowE 命内 | r_die_next 合并 | r_die_next 命内 | est@低能量 | est@正常 |")
    a("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for kind, s in all_stats.items():
        q = s["assoc"]
        a(f"| `{kind}` | {f(q['spearman_est_energy_pooled'],2)} | "
          f"{f(q['pearson_est_energy_within_life'],2)} | "
          f"{f(q['spearman_est_energy_per_life']['median'],2)} | "
          f"{f(q['pointbiserial_est_lowE_pooled'],2)} | "
          f"{f(q['pointbiserial_est_lowE_within_life'],2)} | "
          f"{f(q['pointbiserial_est_die_next_pooled'],2)} | "
          f"{f(q['pointbiserial_est_die_next_within_life'],2)} | "
          f"{f(q['est_low_energy_steps']['mean'],2)} | {f(q['est_normal_steps']['mean'],2)} |")
    a("")
    a("低能量/正常步数（用于判断 T5 组均值的样本支撑）：" + "；".join(
        f"`{k}` {v['assoc']['n_low_energy_steps']}/{v['assoc']['n_normal_energy_steps']}"
        for k, v in all_stats.items()))
    a("")
    a("### T6 冻结到第 K 个样本时的常数偏差（K 取自同一批未冻结轨迹）\n")
    a("| 族 | K | 命数覆盖 | 常数 mean | 偏差 mean | 偏差 p10 | 偏差 p90 | 偏差 SD | 偏高占比 | \\|偏差\\|≤0.5 占比 | 冻结时窗口负样本中位 |")
    a("|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for kind, s in all_stats.items():
        for k in KS:
            z = s["freeze"][str(k)]
            a(f"| `{kind}` | {k} | {z['n_lives']}/{s['n_lives']} ({pct3(z['coverage'])}) | "
              f"{f(z['value'].get('mean'),2)} | {f(z['bias'].get('mean'),2)} | "
              f"{f(z['bias_p10_p90'][0],2) if z['bias_p10_p90'] else 'n/a'} | "
              f"{f(z['bias_p10_p90'][1],2) if z['bias_p10_p90'] else 'n/a'} | "
              f"{f(z['bias'].get('sd'),2)} | {pct3(z['frac_over'])} | "
              f"{pct3(z['frac_within_half'])} | {f(z['n_neg_at_freeze'].get('median'),1)} |")
    a("")
    a("### T7 诊断计数\n")
    a("| 族 | 总步数 | est 顶到 clamp(12.0) 的步占比 | 整命 0 样本的命数 |")
    a("|---|---:|---:|---:|")
    for kind, s in all_stats.items():
        a(f"| `{kind}` | {s['steps_total']} | {pct3(s['clamp_frac'])} | {s['zero_sample_lives']} |")
    a("")
    a("### T9 拟合退化的直接证据（仅统计 n_samples>=6 的步）\n")
    a("| 族 | 步数 | 窗口零负样本占比 | 窗口全负样本占比 | est=窗口最大距离占比 | est=窗口最小距离占比 | 窗口满 240 步数 | 满窗时零负样本 | 满窗时全负样本 | est@满窗 mean (SD) | est@未满窗 mean (SD) |")
    a("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for kind, s in all_stats.items():
        g = s["regime"]
        a(f"| `{kind}` | {g['n_steps_post_warmup']} | {pct3(g['frac_zero_neg'])} | "
          f"{pct3(g['frac_all_neg'])} | {pct3(g['frac_est_eq_window_max'])} | "
          f"{pct3(g['frac_est_eq_window_min'])} | {g['cap_steps']} | "
          f"{pct3(g['cap_zero_neg_frac'])} | {pct3(g['cap_all_neg_frac'])} | "
          f"{f(g['est_at_cap'].get('mean'),2)} ({f(g['est_at_cap'].get('sd'),2)}) | "
          f"{f(g['est_before_cap'].get('mean'),2)} ({f(g['est_before_cap'].get('sd'),2)}) |")
    a("")
    a("### T8 每族最大 5 次跳变\n")
    a("| 族 | seed | t | ns | 窗口负样本 | 跳前 | 跳后 | Δ | 窗口已满 240 |")
    a("|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for kind, s in all_stats.items():
        for j in s["jumps"]["top"][:5]:
            a(f"| `{kind}` | {j['seed']} | {j['t']} | {j['ns']} | {j['n_neg']} | "
              f"{f(j['before'],2)} | {f(j['after'],2)} | {f(j['delta'],2)} | "
              f"{'是' if j['at_cap'] else '否'} |")
    a("")
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=N_WORLDS)
    ap.add_argument("--band", type=int, default=BAND)
    ap.add_argument("--out", default=OUT_JSON)
    ap.add_argument("--tables", default=OUT_TABLES)
    args = ap.parse_args()

    all_stats, traces = {}, {}
    print(f"band {args.band}  n={args.n}  horizon {HORIZON}", flush=True)
    for kind, truth in FAMILIES:
        lives = []
        for i in range(args.n):
            lives.append(run_life(kind, truth, args.band + i))
        stats = family_stats(lives, truth)
        stats["lives"] = [{"seed": l["seed"], "n_steps": l["n_steps"],
                           "died": l["died"], "freeze": l["freeze"]} for l in lives]
        all_stats[kind] = stats
        traces[kind] = lives
        j = stats["jumps"]
        print(f"  {kind:13s} lives={stats['n_lives']:3d} "
              f"final={f(stats['final_est']['mean'],2)} "
              f"(sd {f(stats['final_est']['sd'],2)}) "
              f"jumps/life={f(j['per_life']['mean'],2)} "
              f"|d|max={f(stats['abs_delta']['max'],2)} "
              f"clamp={pct3(stats['clamp_frac'])}", flush=True)

    payload = {
        "meta": {"band": args.band, "n_worlds": args.n, "horizon": HORIZON,
                 "theta": THETA, "prior": PRIOR, "families": FAMILIES,
                 "sense_freeze": 0, "cal_sense": True, "sense_mode": "fit",
                 "jump_threshold": JUMP, "low_energy": LOW_E, "ks": list(KS),
                 "source": "scripts/_diag_136_sense_jitter.py",
                 "step_fields": ["t", "n_samples", "n_neg", "window_max_d",
                                 "window_min_d", "sensor_r_post", "alive",
                                 "energy", "sensor_r_used"]},
        "families": all_stats,
        "traces": traces,
    }
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False)
    with open(args.tables, "w", encoding="utf-8") as fh:
        fh.write(build_tables(all_stats))
    print("wrote", args.out, os.path.getsize(args.out), "bytes")
    print("wrote", args.tables)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
