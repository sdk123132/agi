"""docs/1024 contract for the frontier_rho_prior flag (direction 3).

Minimal contract (added by the docs/1024 round, 2026-11-12):
  1. `frontier_rho_prior` defaults to "none" -- the v0.11 anchor default
     construction must stay untouched (hard rule 1, docs/273).
  2. Default-branch bit-exact reproduction: explicit "none" must reproduce the
     docs/1019 archive rows (v0.14 / v0.15 / v0.11) on sampled lives, i.e. the
     new parameter changes nothing unless set to "pos" (full-band anchor
     reproduction is the Stage-B C0 job; here we fail fast).
  3. The pos prior is inert through the value/whether path: pick="cells" with
     frontier_rho_prior="pos" must be bit-identical to the plain arm (the flag
     may only act through the field_cells ranking keys, docs/1024 §2.3).
  4. The pos arm runs a full life without exception (empty-field path is
     exercised at the start of every life: field is empty until the first
     discovery -- the docs/1021 `_rl` lambda bug class) and differs from hf on
     the clustered world (micro-smoke of the G1 outlet).
  5. `_s_eff()` is a verbatim copy of the _rho_field discriminator: identical
     values on synthetic clustered/uniform/cold states, and _rho_field's own
     output is consistent with the same s_eff (triangle check).
"""
import inspect
import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import (  # noqa: E402
    CuriosityAgent, HORIZON, KERNEL_SIGMA, FIELD_SHRINK, FIELD_RATIO_CAP)
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

ARCHIVE = ROOT / "results/harvest_first_confirm_off0.json"
V014 = dict(plan=True, marginal_pricing=True, frontier_pick="cells")
V015 = dict(V014, harvest_first=True)
V011 = dict(plan=True)
FIELDS_INT = ("surv", "death_step", "moves_total", "moves_harvest",
              "moves_explore", "bites", "discovered", "blocks")
FIELDS_FLOAT = ("end_energy", "gained", "coverage_end")
SAMPLE = (("p_body", 900), ("p_resource_layout", 500), ("p_vision", 700))


def _run_life(cond, seed, kwargs):
    from viability_agi.environment import ActionType
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **kwargs)
    ag.reset()
    obs = env.reset()
    acts = []
    moves_total = moves_harvest = moves_explore = bites = 0
    gained = 0.0
    HAR = ("target_chain", "gamble_entity", "move_full")
    EXP = ("target_frontier", "deep_sweep", "escape", "self_pred_follow")
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        acts.append((a.kind.value, a.dx, a.dy))
        if a.kind is ActionType.MOVE:
            branch = (ag.last_focus or {}).get("branch", "?")
            moves_total += 1
            moves_harvest += branch in HAR
            moves_explore += branch in EXP
        r = env.step(a)
        g = r.info.get("energy_gained", 0.0) or 0.0
        gained += g
        bites += g > 0
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    import hashlib
    return dict(
        surv=int(bool(obs.alive)), death_step=obs.step,
        end_energy=obs.energy, moves_total=moves_total,
        moves_harvest=moves_harvest, moves_explore=moves_explore,
        bites=bites, gained=gained, discovered=ag.discovered,
        blocks=ag.census.get("harvest_first_block", 0),
        coverage_end=len(ag.obs_cells) / 400.0,
        action_digest=hashlib.sha256(repr(acts).encode()).hexdigest())


def _archive_rows():
    import json
    data = json.loads(ARCHIVE.read_text(encoding="utf-8"))
    return {(r["cond"], r["seed"], r["arm"]): r for r in data["per_life"]}


def test_rho_prior_flag_default_none():
    sig = inspect.signature(CuriosityAgent.__init__)
    assert sig.parameters["frontier_rho_prior"].default == "none"


def test_explicit_none_matches_docs1019_archive():
    """Passing frontier_rho_prior="none" explicitly must change nothing:
    the default branch reproduces v0.14 / v0.15(hf) / v0.11 bit-exactly."""
    old = _archive_rows()
    for cond, seed in SAMPLE:
        for kwargs, arch_arm in ((V014, "v014"),
                                 (dict(V015, frontier_rho_prior="none"),
                                  "harvest_first"),
                                 (dict(V011, frontier_rho_prior="none"),
                                  "v011")):
            got = _run_life(cond, seed, kwargs)
            want = old[(cond, seed, arch_arm)]
            for f in FIELDS_INT:
                assert got[f] == want[f], (cond, seed, arch_arm, f)
            for f in FIELDS_FLOAT:
                assert abs(got[f] - want[f]) < 1e-12, (cond, seed, arch_arm, f)


def test_pos_flag_inert_through_cells_pick():
    """The prior may only act through the field_cells ranking keys. With
    frontier_pick="cells" the flag must be bit-inert (value/whether path
    untouched -- docs/1024 §2.3 channel isolation)."""
    for cond, seed in SAMPLE:
        base = _run_life(cond, seed, V015)
        pos = _run_life(cond, seed,
                        dict(V015, frontier_rho_prior="pos"))
        assert base["action_digest"] == pos["action_digest"], (cond, seed)


def test_pos_arm_runs_and_differs_on_layout():
    """G1 micro-smoke: the pos arm completes a full life (empty-field path
    included) and moves at least one action differently from hf on the
    clustered world. Clean life must also complete without exception."""
    hf = _run_life("p_resource_layout", 500, V015)
    pos = _run_life("p_resource_layout", 500,
                    dict(V015, frontier_pick="field_cells",
                         frontier_rho_prior="pos"))
    assert pos["surv"] in (0, 1) and pos["death_step"] >= 1
    assert hf["action_digest"] != pos["action_digest"]
    clean = _run_life("clean", 0,
                      dict(V015, frontier_pick="field_cells",
                           frontier_rho_prior="pos"))
    assert clean["surv"] in (0, 1) and clean["death_step"] >= 1


def _mk_agent_with_state(ents, field):
    cfg = perturbed_world("clean", 0)
    ag = CuriosityAgent(cfg, plan=True)
    ag.reset()
    ag.ents = ents
    ag.field = field
    ag.discovered = len(ents)
    return ag


def _verbatim_s_eff(ents):
    """The _rho_field discriminator, verbatim (docs/1024 §2.2)."""
    n = len(ents)
    s_eff = 0.0
    if n >= 2:
        pts = [(m["x"], m["y"]) for m in ents]
        d_nn = statistics.fmean(min(
            math.hypot(p[0] - b[0], p[1] - b[1])
            for b in pts if b is not p) for p in pts)
        d_exp = 0.5 * math.sqrt(400.0 / n)
        s_eff = FIELD_SHRINK * min(1.0, max(0.0, d_exp / max(d_nn, 1e-9) - 1.0))
    s_eff *= min(1.0, n / 6.0)
    return s_eff


def test_s_eff_matches_verbatim_discriminator():
    clustered = [{"x": 2.0 + 0.1 * i, "y": 3.0 + 0.1 * i, "n": 2,
                  "rem": 10.0, "seen": 0, "misses": 0} for i in range(7)]
    uniform = [{"x": 2.0 + 7.0 * (i % 3), "y": 3.0 + 6.0 * (i // 3), "n": 2,
                "rem": 10.0, "seen": 0, "misses": 0} for i in range(7)]
    single = clustered[:1]
    for ents in (clustered, uniform, single, []):
        ag = _mk_agent_with_state({i: dict(m) for i, m in enumerate(ents)}, {})
        assert ag._s_eff() == _verbatim_s_eff(ents), len(ents)
    # clustered with enough discoveries must actually discriminate (>0),
    # and reach the FIELD_SHRINK cap once n >= 6 and d_nn << d_exp
    assert _verbatim_s_eff(clustered) > 0.0
    assert _verbatim_s_eff(clustered) <= FIELD_SHRINK


def test_s_eff_consistent_with_rho_field_output():
    """Triangle: _rho_field's own output must equal rho_g*((1-s)+s*ratio)
    with the SAME s_eff that _s_eff() reports (the pos prior relies on it)."""
    ents = [{"x": 2.0 + 0.1 * i, "y": 3.0 + 0.1 * i, "n": 2,
             "rem": 10.0, "seen": 0, "misses": 0} for i in range(7)]
    emap = {i: dict(m) for i, m in enumerate(ents)}
    field = {(4, 4): 2.0, (10, 10): 0.5, (6, 5): 1.0}
    ag = _mk_agent_with_state(emap, field)
    rho_g = ag.rho_value()
    out = ag._rho_field()
    assert set(out) == set(field)
    s = ag._s_eff()
    e_mean = statistics.fmean(field.values())
    for cell, e in field.items():
        ratio = min(FIELD_RATIO_CAP, e / e_mean)
        assert abs(out[cell] - rho_g * ((1 - s) + s * ratio)) < 1e-12, cell


def test_cold_start_paths_return_safe_degeneracy():
    """Empty field -> _rho_field() == {} and _s_eff() == 0.0: with no
    evidence the pos gate (`and _fld`) is False and the key degenerates to
    the pre-1024 constant lambda (docs/1024 §2.3)."""
    ag = _mk_agent_with_state({}, {})
    assert ag._rho_field() == {}
    assert ag._s_eff() == 0.0
    one = _mk_agent_with_state({0: {"x": 2.0, "y": 3.0, "n": 1,
                                    "rem": 10.0, "seen": 0, "misses": 0}},
                               {(2, 3): 1.0})
    assert one._s_eff() == 0.0  # n < 2: trust no shape
