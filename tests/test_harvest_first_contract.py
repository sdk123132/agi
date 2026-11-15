"""docs/1022/1023 adoption contract for v0.15 (harvest_first).

Minimal contract (added by the docs/1022 adoption round, 2026-11-12/13):
  1. `harvest_first` / `explore_first` default to False — the v0.11 anchor
     default construction must stay untouched (hard rule 1, docs/273).
  2. Sampled per-life bit-exact reproduction against the docs/1019 archive
     (results/harvest_first_confirm_off0.json) for the v0.14 baseline config,
     the v0.15 adoption config (= the archive's harvest_first arm), and the
     v0.11 default construction. Full-band anchor reproduction is the nightly
     C0 job (results/hf_adop1022_c0.json); here we pin the contract on
     sampled lives so a default-value or flag-wiring regression fails fast.
"""
import inspect
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world

ARCHIVE = ROOT / "results/harvest_first_confirm_off0.json"
V014 = dict(plan=True, marginal_pricing=True, frontier_pick="cells")
V015 = dict(V014, harvest_first=True)
V011 = dict(plan=True)
FIELDS_INT = ("surv", "death_step", "moves_total", "moves_harvest",
              "moves_explore", "bites", "discovered", "blocks")
FIELDS_FLOAT = ("end_energy", "gained", "coverage_end")
SAMPLE = (("p_body", 900), ("p_body", 901), ("p_resource_layout", 500))


def _archive_rows():
    import json
    data = json.loads(ARCHIVE.read_text(encoding="utf-8"))
    return {(r["cond"], r["seed"], r["arm"]): r for r in data["per_life"]}


def _run_life(cond, seed, kwargs):
    from viability_agi.environment import ActionType
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **kwargs)
    ag.reset()
    obs = env.reset()
    moves_total = moves_harvest = moves_explore = bites = 0
    gained = 0.0
    HAR = ("target_chain", "gamble_entity", "move_full")
    EXP = ("target_frontier", "deep_sweep", "escape", "self_pred_follow")
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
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
    return dict(surv=int(bool(obs.alive)), death_step=obs.step,
                end_energy=obs.energy, moves_total=moves_total,
                moves_harvest=moves_harvest, moves_explore=moves_explore,
                bites=bites, gained=gained,
                discovered=ag.discovered,
                blocks=ag.census.get("harvest_first_block", 0),
                coverage_end=len(ag.obs_cells) / 400.0)


def test_harvest_first_flags_default_false():
    sig = inspect.signature(CuriosityAgent.__init__)
    assert sig.parameters["harvest_first"].default is False
    assert sig.parameters["explore_first"].default is False


def test_sample_lives_match_docs1019_archive():
    old = _archive_rows()
    for cond, seed in SAMPLE:
        for arm_name, kwargs, arch_arm in (("v014", V014, "v014"),
                                           ("v015", V015, "harvest_first"),
                                           ("v011", V011, "v011")):
            got = _run_life(cond, seed, kwargs)
            want = old[(cond, seed, arch_arm)]
            for f in FIELDS_INT:
                assert got[f] == want[f], (arm_name, cond, seed, f)
            for f in FIELDS_FLOAT:
                assert abs(got[f] - want[f]) < 1e-12, (arm_name, cond, seed, f)


def test_v015_blocks_only_when_flag_on():
    # the gate must fire for v0.15 and never for v0.14 on the same lives
    for cond, seed in SAMPLE:
        cfg = perturbed_world(cond, seed)
        ag14 = CuriosityAgent(cfg, **V014)
        ag15 = CuriosityAgent(cfg, **V015)
        for ag in (ag14, ag15):
            ag.reset()
        env14, env15 = ViabilityEnv(cfg), ViabilityEnv(cfg)
        o14, o15 = env14.reset(), env15.reset()
        for _ in range(60):
            if not (o14.alive and o15.alive):
                break
            a14 = ag14.act(o14)
            r14 = env14.step(a14)
            ag14.learn_step(a14, r14.info, r14.observation)
            o14 = r14.observation
            a15 = ag15.act(o15)
            r15 = env15.step(a15)
            ag15.learn_step(a15, r15.info, r15.observation)
            o15 = r15.observation
        assert ag14.census.get("harvest_first_block", 0) == 0
        assert ag15.census.get("harvest_first_block", 0) > 0
