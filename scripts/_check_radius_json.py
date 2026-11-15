import json

d = json.load(open("results/l2real_radius.json", encoding="utf-8"))
for kind in ("reach_tight", "same_density", "reach_wide"):
    print("==", kind)
    for band in ("reg", "ind"):
        b = d["families"][kind][band]
        def fmt(k):
            c = b[k]
            return "%+.3f alive / %+6.1f steps CI[%+.1f,%+.1f] W/L/T %d/%d/%d" % (
                c["delta_alive"], c["mean"], c["ci"][0], c["ci"][1],
                c["wins"], c["losses"], c["ties"])
        print("  [%s]" % band)
        print("    dflt     alive %.3f  steps %6.1f  reach %.2f" % (
            b["dflt"]["alive"], b["dflt"]["mean_steps"], b["dflt"]["reach_mean"]))
        print("    oracle   alive %.3f  steps %6.1f  reach %.2f" % (
            b["oracle_cfg"]["alive"], b["oracle_cfg"]["mean_steps"], b["oracle_cfg"]["reach_mean"]))
        print("    selfcal  alive %.3f  steps %6.1f  reach %.2f" % (
            b["selfcal"]["alive"], b["selfcal"]["mean_steps"], b["selfcal"]["reach_mean"]))
        print("    oracle-dflt :", fmt("oracle_minus_dflt"))
        print("    selfcal-dflt:", fmt("selfcal_minus_dflt"))
        print("    selfcal-orac:", fmt("selfcal_minus_oracle"))
