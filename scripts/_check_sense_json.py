"""Independent recomputation of the docs/135 table from results/l2real_sense.json."""
import json

d = json.load(open("results/l2real_sense.json", encoding="utf-8"))
H = d["horizon"]
TRUTH = {"sense_short": 2.5, "same_density": 4.0, "sense_long": 6.0}
for kind, fam in d["families"].items():
    for band, b in fam.items():
        print("%-12s %s dflt %.3f oracle %.3f selfcal %.3f | sensor %.2f (err %+.2f) | "
              "o-d %+.3f | s-o %+.3f %+.1f[%+.1f,%+.1f] | s-d %+.3f %+.1f[%+.1f,%+.1f]" % (
                  kind, band, b["dflt"]["alive"], b["oracle_cfg"]["alive"], b["selfcal"]["alive"],
                  b["selfcal"]["sensor_mean"], b["selfcal"]["sensor_mean"] - TRUTH[kind],
                  b["oracle_minus_dflt"]["delta_alive"],
                  b["selfcal_minus_oracle"]["delta_alive"], b["selfcal_minus_oracle"]["mean"],
                  b["selfcal_minus_oracle"]["ci"][0], b["selfcal_minus_oracle"]["ci"][1],
                  b["selfcal_minus_dflt"]["delta_alive"], b["selfcal_minus_dflt"]["mean"],
                  b["selfcal_minus_dflt"]["ci"][0], b["selfcal_minus_dflt"]["ci"][1]))
print("judgments:", {k: {kk: vv for kk, vv in v.items() if kk != "per_band"} for k, v in d["P"].items()})
