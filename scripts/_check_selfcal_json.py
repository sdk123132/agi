import json

d = json.load(open("results/l2real_selfcal.json", encoding="utf-8"))
for band, blk in d["bands"].items():
    print(band)
    for arm in ("default", "oracle09", "selfcal", "selfcal_lo", "selfcal_hi", "selfcal_dp"):
        v = blk[arm]
        row = ("  %-11s alive %.3f steps %6.1f reach %.2f p10 %.2f probes %.1f" % (
            arm, v["alive"], v["mean_steps"], v["reach_lo_mean"], v["reach_lo_p10"], v["probes_mean"]))
        if "vs_default" in v:
            c = v["vs_default"]
            row += ("  dAlive %+.3f dSteps %+6.1f CI[%+.1f,%+.1f] W/L/T %d/%d/%d" % (
                c["delta_alive"], c["delta_steps"], c["ci"][0], c["ci"][1],
                c["wins"], c["losses"], c["ties"]))
        print(row)
same = {b: d["bands"][b]["selfcal"]["steps"] == d["bands"][b]["selfcal_dp"]["steps"]
        for b in d["bands"]}
print("selfcal == selfcal_dp per world:", same)
