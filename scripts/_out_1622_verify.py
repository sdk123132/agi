import json
import sys
from pathlib import Path

ROOT = Path(".").resolve()
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

d = json.loads(Path("results/out_variants_1622_r3.json").read_text(encoding="utf-8"))

print("=== gained / lost per arm per band (why VB's CI includes 0) ===")
for arm in ("VA", "VB", "VC", "ALL"):
    for b in ("J", "K"):
        base = {r["seed"]: r for r in d["rows"][b]["base"]}
        var = {r["seed"]: r for r in d["rows"][b][arm]}
        g = sum(1 for s in base if var[s]["surv"] and not base[s]["surv"])
        l = sum(1 for s in base if base[s]["surv"] and not var[s]["surv"])
        print("%-4s band%s gained=%3d lost=%3d net=%+3d" % (arm, b, g, l, g - l))

print()
print("=== historical anchor: does base reproduce docs/1420's device? ===")
hist_path = ROOT / "results" / "d1_exit_family_probe_1419.json"
if hist_path.exists():
    h = json.loads(hist_path.read_text(encoding="utf-8"))
    print("top keys:", list(h.keys())[:12])
    for k in ("rows", "units", "results", "by_seed"):
        if k in h:
            v = h[k]
            print(k, type(v).__name__, len(v) if hasattr(v, "__len__") else "")
            if isinstance(v, list) and v:
                print("  sample:", json.dumps(v[0], ensure_ascii=False)[:300])
            elif isinstance(v, dict):
                kk = list(v.keys())[:3]
                for x in kk:
                    print("  ", x, json.dumps(v[x], ensure_ascii=False)[:250])
            break
else:
    print("historical product not found")