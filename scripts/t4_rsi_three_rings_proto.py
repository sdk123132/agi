"""docs/1213: T4 RSI closed-loop missing three rings — scripts-layer prototype.

Ring 1: epoch domain chapter into chain claim (epoch-driven revocation vs time TTL).
Ring 2: use-time check gate (chain enters decision path, not bypass).
Ring 3: negative conditional edge (W5 [B] split-driven + BB counterexample self-check).

Runtime predicate injection (W5 mode), src/ untouched. Synthetic demo worlds,
zero new band. Smoke checks R1/R2/R3 + verdict tree P1/P2/P3 + src upgrade design.

Run: .venv/Scripts/python.exe scripts/t4_rsi_three_rings_proto.py
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import io
import json
import sys
import time
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import ChainLearner, score_chain  # noqa: E402
from viability_agi.chain import predicates as P  # noqa: E402
from viability_agi.chain.chain import CausalChain  # noqa: E402
from viability_agi.chain.types import Anchor, Claim, Effect, Transition  # noqa: E402
from viability_agi.environment import Action, ActionType, Observation, ObservedEntity  # noqa: E402

TOL = 1e-9
SUMMARY = {}

# ---- runtime predicate injection (W5 mode; src/ bytes untouched) ------------
_EPOCH_CTX: dict[int, int] = {}
_CERT_CTX: dict[int, str] = {}

def set_epoch(obs, e): _EPOCH_CTX[obs.step] = e
def set_cert(obs, c): _CERT_CTX[obs.step] = c
def clear_ctx(): _EPOCH_CTX.clear(); _CERT_CTX.clear()

def _mk_epoch_pred(e):
    def test(obs): return _EPOCH_CTX.get(obs.step, -1) == e
    return test

def _mk_cert_pred(want):
    def test(obs): return _CERT_CTX.get(obs.step, "amb") == want
    return test

for e in (0, 1):
    P.REGISTRY[f"epoch_is_{e}"] = _mk_epoch_pred(e)
P.REGISTRY["认证IN"] = _mk_cert_pred("in")
P.REGISTRY["认证OUT"] = _mk_cert_pred("out")
if ("认证IN", "认证OUT") not in P.EXCLUSIVE:
    P.EXCLUSIVE = P.EXCLUSIVE + (("认证IN", "认证OUT"),)
P.ENTAILS["认证IN"] = ("有粮可见",)
P.ENTAILS["认证OUT"] = ("有粮可见",)
VOCAB = tuple(sorted(set(P.VOCABULARIES["full"]) | {"认证IN", "认证OUT", "epoch_is_0", "epoch_is_1"}))


def mk_obs(step, x, y, energy, res_xy, rem=None):
    ents = tuple(ObservedEntity(f"r{i}", "resource", rx, ry,
                                None if rem is None else rem[i])
                 for i, (rx, ry) in enumerate(res_xy))
    return Observation((x, y), energy, 100.0, step, True, ents, ())


def feed(learner, step, cert, d_energy, epoch=None, pre_energy=100.0):
    pre = mk_obs(step, 5.0, 5.0, pre_energy, [(5.5, 5.5)], rem=[10.0])
    set_cert(pre, cert)
    if epoch is not None:
        set_epoch(pre, epoch)
    post = mk_obs(step + 1, 5.0, 5.0, pre_energy + d_energy, [(5.5, 5.5)], rem=[0.0])
    tr = Transition(pre, Action.forage(), post, {"energy_gained": d_energy},
                    Anchor("proto", step, f"proto#{step:04d}"))
    learner.observe_fit(tr)
    return pre


# ==== Ring 3: negative conditional edge (W5 [B] split-driven) ================
def ring3():
    clear_ctx()
    learner = ChainLearner(vocabulary=VOCAB)
    learner.max_width = 2.5
    feed(learner, 1, "in", 24.0)
    for s in range(2, 12):
        feed(learner, s, "in", 24.0)
    root = learner.chain.active()[0]
    feed(learner, 12, "out", 0.0)
    split_children = [c.new_claim.when for c in learner._pending if c.kind == "split"]
    has_cert_out = any("认证OUT" in w for w in split_children)
    # validation: 认证OUT region old root predicts +24 but actual 0 ⇒ accept split
    for s in range(100, 108):
        pre = mk_obs(s, 5.0, 5.0, 100.0, [(5.5, 5.5)], rem=[10.0])
        set_cert(pre, "out")
        post = mk_obs(s + 1, 5.0, 5.0, 100.0, [(5.5, 5.5)], rem=[0.0])
        learner.observe_validation(Transition(pre, Action.forage(), post,
                                              {"energy_gained": 0.0},
                                              Anchor("val", s, f"val#{s:04d}")))
    entries = learner.revise()
    accepts = [e for e in entries if e["kind"] == "accept"]
    neg_edges = [c for c in learner.chain.active()
                 if c.when and c.then.energy_hi <= TOL and c.do == ActionType.FORAGE]
    # predict on OUT vs IN obs
    obs_out = mk_obs(200, 5.0, 5.0, 100.0, [(5.5, 5.5)], rem=[10.0]); set_cert(obs_out, "out")
    obs_in = mk_obs(201, 5.0, 5.0, 100.0, [(5.5, 5.5)], rem=[10.0]); set_cert(obs_in, "in")
    pred_out = learner.chain.predict(obs_out, ActionType.FORAGE)
    pred_in = learner.chain.predict(obs_in, ActionType.FORAGE)
    r3_ok = (len(neg_edges) >= 1 and pred_out is not None and pred_out.effect.energy_hi <= TOL
             and pred_in is not None and pred_in.effect.energy_hi > TOL)
    SUMMARY["ring3"] = {
        "root_support": len(root.support), "cert_out_proposed_separator": has_cert_out,
        "accepts": len(accepts), "neg_cond_edges_live": len(neg_edges),
        "neg_edge_whens": [list(c.when) for c in neg_edges],
        "pred_out_hi": (pred_out.effect.energy_hi if pred_out else None),
        "pred_in_hi": (pred_in.effect.energy_hi if pred_in else None),
        "R3_pass": r3_ok,
    }
    return learner, r3_ok


# ==== Ring 1: epoch domain chapter into claim (epoch-driven revocation) ======
def ring1():
    clear_ctx()
    learner = ChainLearner(vocabulary=VOCAB)
    learner.max_width = 2.5
    # epoch 0: forage +24 support, claim when=(epoch_is_0,)
    for s in range(1, 12):
        feed(learner, s, "in", 24.0, epoch=0)
    # manually build an epoch-scoped claim to demonstrate epoch-driven applies
    epoch_claim = Claim(id="E0", when=("epoch_is_0",), do=ActionType.FORAGE,
                        then=Effect(24.0, 24.0, 0.0, 0.0),
                        support=[Anchor("proto", s, f"proto#{s:04d}") for s in range(1, 12)],
                        origin="epoch_demo")
    learner.chain.add(epoch_claim)
    # epoch 0 obs: claim applies
    obs_e0 = mk_obs(300, 5.0, 5.0, 100.0, [(5.5, 5.5)], rem=[10.0]); set_epoch(obs_e0, 0)
    applies_e0 = epoch_claim.applies(obs_e0)
    # epoch 1 obs: epoch_is_0 False ⇒ claim does NOT apply (epoch-driven, immediate)
    obs_e1 = mk_obs(301, 5.0, 5.0, 100.0, [(5.5, 5.5)], rem=[10.0]); set_epoch(obs_e1, 1)
    applies_e1 = epoch_claim.applies(obs_e1)
    # time-driven contrast: a TTL-only claim (no epoch in when) still applies at epoch 1
    ttl_claim = Claim(id="T0", when=(), do=ActionType.FORAGE,
                      then=Effect(24.0, 24.0, 0.0, 0.0),
                      support=[Anchor("proto", 1, "proto#0001")], origin="ttl_demo")
    ttl_applies_e1 = ttl_claim.applies(obs_e1)  # no epoch condition ⇒ still applies
    r1_ok = applies_e0 and (not applies_e1) and ttl_applies_e1
    SUMMARY["ring1"] = {
        "epoch_claim_when": list(epoch_claim.when),
        "applies_epoch0": applies_e0, "applies_epoch1": applies_e1,
        "ttl_claim_applies_epoch1": ttl_applies_e1,
        "epoch_driven_immediate_revocation": (not applies_e1),
        "R1_pass": r1_ok,
    }
    return r1_ok


# ==== Ring 2: use-time check gate (chain enters decision path) ===============
def ring2(learner):
    # use the Ring3 learner which has a negative (认证OUT) edge
    obs_out = mk_obs(400, 5.0, 5.0, 100.0, [(5.5, 5.5)], rem=[10.0]); set_cert(obs_out, "out")
    intended = Action.forage()

    def bypass_act(obs, action):
        # chain is bypass: predict called but does not gate action
        _ = learner.chain.predict(obs, action.kind)
        return action

    def use_check_act(obs, action):
        pred = learner.chain.predict(obs, action.kind)
        if pred is not None and pred.effect.energy_hi <= TOL:
            return Action.rest()  # veto: negative edge ⇒ do not forage
        return action

    a_bypass = bypass_act(obs_out, intended)
    a_usecheck = use_check_act(obs_out, intended)
    r2_ok = (a_bypass.kind == ActionType.FORAGE and a_usecheck.kind == ActionType.REST)
    SUMMARY["ring2"] = {
        "bypass_action": a_bypass.kind.value, "use_check_action": a_usecheck.kind.value,
        "chain_gates_decision": r2_ok, "R2_pass": r2_ok,
    }
    return r2_ok


def main():
    t0 = time.time()
    learner, r3 = ring3()
    r1 = ring1()
    r2 = ring2(learner)
    n_pass = sum([r1, r2, r3])
    verdict = "P1_three_rings_demonstrated" if n_pass == 3 else (
        "P2_partial" if n_pass >= 1 else "P3_device_failure")
    src_upgrade_design = {
        "ring1_epoch": [
            "types.py: Claim 增 optional epoch 字段（或 when 含 epoch_is_k 谓词，本轮原型用后者，src 可不改字段）",
            "predicates.py: epoch_is_k 谓词入 REGISTRY（需 epoch 上下文来源：env phase 或 agent 内部 epoch 计数）",
            "chain.py: applies 已按 when 谓词判定，epoch 谓词注入后自动 epoch 驱动作废，无需改 applies",
            "关键缺口：epoch 上下文须由 env/agent 提供（当前原型用 _EPOCH_CTX 注入；升格须接 env phase 信号）",
        ],
        "ring2_use_check": [
            "agent act(): 在返回 action 前插 use_time_check(obs, action) 调 chain.predict 门控",
            "须默认关闭 flag（use_time_check=False），默认分支逐位复现上一版",
            "与决策层否决（Stage12/1210）区别：use-check 是链入决策路径的通用门，非仅 energy_hi<=TOL 否决",
            "关键缺口：1210 已证 energy_hi<=TOL 否决误否率 97–99%；use-check 须更细判据（contradictions/置信度）非简单负边否决",
        ],
        "ring3_neg_edge": [
            "chain learn.py: 分裂驱动已能长负条件边（W5 [B]/本轮实证），src 机制本身不缺",
            "关键缺口：1140 short6 holdout strong 失败 100% only_pos ⇒ 负边在 strong 留出泛化差，须测负边泛化非仅机制存在",
            "升格须配契约测试：负边在认证 OUT 预测正确 + 在认证 IN 不误伤",
        ],
        "纪律": "src 改动须硬规则1（默认关flag+契约测试+默认分支逐位复现+零漂移+落编号文档）；本轮只设计不执行",
    }
    payload = {"summary": SUMMARY, "n_rings_pass": n_pass, "verdict": verdict,
               "src_upgrade_design": src_upgrade_design,
               "elapsed_s": round(time.time() - t0, 2)}
    dst = ROOT / "results/t4_rsi_three_rings_proto_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Ring1 epoch: R1={r1} | Ring2 use-check: R2={r2} | Ring3 neg-edge: R3={r3}")
    print(f"n_pass={n_pass}/3 VERDICT={verdict} elapsed={payload['elapsed_s']}s -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())