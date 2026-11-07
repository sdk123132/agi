import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "algo_lab", "algo_lab/algorithms", "algo_lab/algorithms/uv4",
          "algo_lab/algorithms/uv5"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

from al26_bind import bind_module  # noqa: E402

bind_module()
from viability_agi.uv5.loop_uv5 import UV5LifeConfig, run_uv5_life  # noqa: E402


def digest(**kw):
    r = run_uv5_life(UV5LifeConfig(condition="p_body", treatment="loop",
                                   verify_every=100, verify_channels="CB", **kw))
    return r["final_digest"], r.get("injection_rejected"), r.get("injection_promoted")


for seed in (900, 905, 907):
    inj = digest(seed=seed, injector="rls_forged_batch")
    none = digest(seed=seed, injector=None)
    sham = digest(seed=seed, injector="rls_forged_batch", sham=True)
    print(f"seed {seed}")
    print(f"  inj      {inj[0][:16]} rejected={inj[1]} promoted={inj[2]}")
    print(f"  none     {none[0][:16]}  eq_none={inj[0] == none[0]}")
    print(f"  sham=True{sham[0][:16]}  eq_sham={inj[0] == sham[0]} rejected={sham[1]} promoted={sham[2]}")
