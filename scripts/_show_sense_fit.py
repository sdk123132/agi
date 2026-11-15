import json

for path in ("results/l2real_sense.json", "results/l2real_sense_fit.json"):
    d = json.load(open(path, encoding="utf-8"))
    print("###", path, d.get("bands"), "n=", d.get("n"))
    for k, v in d["families"].items():
        for b, c in v.items():
            for arm, a in c.items():
                if isinstance(a, dict) and "alive" in a:
                    print("  %-12s %s %-14s alive=%.3f steps=%.1f sensor=%.3f" % (
                        k, b, arm, a["alive"], a["mean_steps"], a["sensor_mean"]))
                    for cmp_name in ("vs_dflt", "vs_oracle", "vs_bounds"):
                        p = a.get(cmp_name)
                        if p:
                            print("        %-9s dAlive=%+.3f steps=%+.1f CI[%+.1f,%+.1f]" % (
                                cmp_name, p["delta_alive"], p["mean"], p["ci"][0], p["ci"][1]))
