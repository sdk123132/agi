import json
from pathlib import Path

d = json.loads(Path("results/d1_in_decision_exit_1414.json").read_text(encoding="utf-8"))
rows = d["rows"]
for np_ in (8, 32):
    print("=== n_poly", np_)
    for s in (1, 9):
        for c in ("base", "force_in", "force_amb", "force_out"):
            r = next(x for x in rows if x["n_poly"] == np_ and x["seed"] == s and x["cond"] == c)
            print("  s{} {:10s} steps={:3d} raw_in={:3d} raw_out={:2d} raw_amb={:3d} "
                  "cert_in={:3d} cert_out={:2d} veto={:2d} sha={}".format(
                      s, c, r["steps"], r["n_raw_in"], r["n_raw_out"], r["n_raw_amb"],
                      r["n_cert_in"], r["n_cert_out"], r["n_veto"], r["act_sha"][:8]))