"""Independent recomputation of the docs/133 table from the saved JSON."""
import json

d = json.load(open("results/l2real_stride_reg.json", encoding="utf-8"))
H = d["horizon"]
TRUTH = {"stride_short": 0.7, "same_density": 1.0, "stride_long": 1.4}
print("bands:", d["bands"], "n:", d["n"])
for kind, fam in d["families"].items():
    for band, b in fam.items():
        cells = []
        for arm in ("dflt", "oracle_cfg", "selfcal"):
            v = b[arm]
            cells.append("%s %.3f/%.0f" % (arm[:6], v["alive"], v["mean_steps"]))
        so = b["selfcal_minus_oracle"]
        sd = b["selfcal_minus_dflt"]
        print("%-12s %s | %s | stride %.2f meas %.2f err %.3f | s-o %+.3f %+.1f[%+.1f,%+.1f] | "
              "s-d %+.3f %+.1f[%+.1f,%+.1f]" % (
                  kind, band, " | ".join(cells), b["selfcal"]["stride_mean"],
                  b["selfcal"]["measured_frac"],
                  abs(b["selfcal"]["stride_mean"] - TRUTH[kind]),
                  so["delta_alive"], so["mean"], so["ci"][0], so["ci"][1],
                  sd["delta_alive"], sd["mean"], sd["ci"][0], sd["ci"][1]))
print()
print("judgments:", json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "per_band"}
                                for k, v in d["P"].items()}, ensure_ascii=False))
print("P0:", d["P0"])
