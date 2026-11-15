"""Independent recomputation of the docs/129 judgments from the saved JSON."""
import json
import numpy as np

d = json.load(open("results/l2real_radius_reg.json", encoding="utf-8"))
H = d["horizon"]
ok = True
for kind, fam in d["families"].items():
    for band, b in fam.items():
        s = {a: np.array(b[a]["steps"], dtype=float) for a in ("dflt", "oracle_cfg", "selfcal")}
        so = s["selfcal"] - s["oracle_cfg"]
        sd = s["selfcal"] - s["dflt"]
        od = s["oracle_cfg"] - s["dflt"]
        alive = {a: float((v >= H).mean()) for a, v in s.items()}
        print("%-12s %s alive %.3f/%.3f/%.3f  o-d %+5.1f  s-o %+5.1f  s-d %+5.1f  reach %.2f" % (
            kind, band, alive["dflt"], alive["oracle_cfg"], alive["selfcal"],
            od.mean(), so.mean(), sd.mean(), b["selfcal"]["reach_mean"]))
        # the registered criteria, recomputed
        head = alive["oracle_cfg"] - alive["dflt"] >= 0.05
        print("               headroom %.3f (>=5pp? %s)  reach_err %.3f" % (
            alive["oracle_cfg"] - alive["dflt"], head, abs(
                b["selfcal"]["reach_mean"] - {"reach_tight": 0.55, "same_density": 1.0,
                                              "reach_wide": 1.4}[kind])))
print("\nJSON judgments:", json.dumps(d["P"], indent=1, ensure_ascii=False))
print("P0:", d["P0"])
