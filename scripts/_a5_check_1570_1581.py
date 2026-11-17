# -*- coding: utf-8 -*-
"""docs/1570-1581 A5 self-audit: every headline number in tonight's result
docs re-derived from its artifact and compared bit-exact against the value
as written in the doc.  Any mismatch = P1 finding to correct in a note.

Checks (doc -> artifact):
  1572 -> results/d7_w5s_strict_cert_1570.json
  1573 -> results/d7_w5t_sigma002_1571_v2.json
  1576 -> results/d7_w5sr_band3_1574.json
  1577 -> results/d7_w5p_passive1_1575.json
  1579 -> results/w5sr_wrong_dissect_1578_v2.json
  1581 -> results/d7_w6_refuse_probe_1580.json
Plus: every new doc exists, carries gaps_considered, and no future dates.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from d7_w5s_strict_cert_1570 import cp_upper  # noqa: E402

OUT = ROOT / "results" / "a5_check_1570_1581.json"
fails = []
checks = 0


def ck(doc, label, got, want, tol=0.0):
    global checks
    checks += 1
    if isinstance(want, float) and tol:
        ok = abs(got - want) <= tol
    else:
        ok = got == want
    if not ok:
        fails.append({"doc": doc, "label": label, "artifact": got,
                      "doc_wrote": want})


def load(p):
    return json.loads((ROOT / "results" / p).read_text(encoding="utf-8"))


# ---- 1572 -------------------------------------------------------------
d = load("d7_w5s_strict_cert_1570.json")
ck("1572", "gate", [d["gate"]["measured"][k] for k in
                    ("n_cert", "n_wrong", "alive")], [1941, 43, 78])
ck("1572", "verdict", d["verdict"], "W5S_J1_strict_two_bands")
ck("1572", "A base", [d["band_A"]["n_cert_base"], d["band_A"]["n_wrong_base"],
                      d["band_A"]["alive_base"]], [47604, 46, 2535])
ck("1572", "B base", [d["band_B"]["n_cert_base"], d["band_B"]["n_wrong_base"],
                      d["band_B"]["alive_base"]], [47864, 41, 2530])
ck("1572", "strict A/B", [d["band_A"]["n_strict_cells"],
                          d["band_B"]["n_strict_cells"]], [51, 54])
ck("1572", "strict_common", len(d["strict_common_cells"]), 45)
fa = d["band_A"]["grid"]["b0.30_n1_k2.00"]
fb = d["band_B"]["grid"]["b0.30_n1_k2.00"]
ck("1572", "flagship A", [fa["n_wrong"], fa["n_cert"]], [0, 44170])
ck("1572", "flagship B", [fb["n_wrong"], fb["n_cert"]], [0, 44368])
ck("1572", "cp A", float("%.2e" % cp_upper(0, 44170)), 6.78e-05, tol=1e-15)
ck("1572", "cp B", float("%.2e" % cp_upper(0, 44368)), 6.75e-05, tol=1e-15)
ck("1572", "ret A", round(fa["retention"], 4), 0.9279, tol=5e-5)
ck("1572", "surv A", round(fa["survival"], 4), 0.9389, tol=5e-5)
p2 = d["pooled_two_sigma005_bands"]["b0.30_n1_k2.00"]
ck("1572", "pooled2 flagship", [p2["n_wrong"], p2["n_cert"]], [0, 88538])
ck("1572", "pooled2 cp", float("%.2e" % p2["cp_upper"]), 3.38e-05, tol=1e-15)
ck("1572", "n1 k0.50 wrongs A", d["band_A"]["grid"]["b0.30_n1_k0.50"]
   ["n_wrong"], 17)
ck("1572", "n8 wrongs A", d["band_A"]["grid"]["b0.30_n8_k0.50"]["n_wrong"], 0)
ck("1572", "n32 surv A", round(d["band_A"]["grid"]["b0.30_n32_k0.50"]
   ["survival"], 4), 0.5648, tol=5e-5)
ck("1572", "pooled6 flagship", d["pooled_six_bands"]["b0.30_n1_k2.00"],
   [6, 92036])
ck("1572", "bought n1 A", d["band_A"]["grid"]["b0.30_n1_k2.00"]
   ["bought_per_life"], 0.0)

# ---- 1573 -------------------------------------------------------------
d = load("d7_w5t_sigma002_1571_v2.json")
ck("1573", "verdict", d["verdict"], "W5T_above")
ck("1573", "C base", [d["per_band"]["2423000"]["n_cert_base"],
                      d["per_band"]["2423000"]["n_wrong_base"]],
   [1340, 0])
ck("1573", "D base", [d["per_band"]["2424000"]["n_cert_base"],
                      d["per_band"]["2424000"]["n_wrong_base"]],
   [1395, 0])
ck("1573", "alive", [d["per_band"]["2423000"]["alive_base"],
                     d["per_band"]["2424000"]["alive_base"]], [73, 70])
g = d["per_band"]["2412000" == "x" and "" or "2423000"]["grid"]
ck("1573", "D best cell surv", round(d["per_band"]["2424000"]["best"]
   ["survival"], 4), 0.875, tol=5e-5)
p3 = d["pooled_sigma_axis"]["b0.30_n1_k1.50"]
ck("1573", "pooled sigma002", p3["pooled_sigma002"], [0, 2663])

# ---- 1576 -------------------------------------------------------------
d = load("d7_w5sr_band3_1574.json")
ck("1576", "verdict", d["verdict"], "W5SR_strict_none")
ck("1576", "C base", [d["band_C"]["n_cert_base"], d["band_C"]["n_wrong_base"],
                      d["band_C"]["alive_base"]], [47340, 48, 2531])
fl = d["band_C"]["grid"]["b0.30_n1_k2.00"]
ck("1576", "flagship C", [fl["n_wrong"], fl["n_cert"]], [9, 43856])
ck("1576", "flagship C rate", round(fl["rate"], 6), 2.052e-4, tol=5e-7)
ck("1576", "cp C", float("%.3e" % cp_upper(9, 43856)), 3.581e-4, tol=1e-15)
ck("1576", "family hold", d["band_C"]["family45_hold"], 0)
ck("1576", "strict C", d["band_C"]["n_strict"], 0)
p3 = d["pooled_three_sigma005_bands"]["b0.30_n1_k2.00"]["pooled_three_sigma005"]
ck("1576", "pooled3 flagship", p3, [9, 132394])
ck("1576", "pooled3 cp", float("%.3e" % cp_upper(9, 132394)), 1.186e-4, tol=1e-15)
best = d["band_C"]["best"]
ck("1576", "best cell", [best["n_wrong"], best["n_cert"]], [7, 42119])
ck("1576", "best rate", round(best["rate"], 6), 1.66e-4, tol=5e-7)
wn = [d["band_C"]["grid"]["b0.30_n%d_k2.00" % n]["n_wrong"]
      for n in (1, 3, 4, 8, 16, 32)]
ck("1576", "k2.00 wrongs by n", wn, [9, 11, 9, 9, 9, 9])

# ---- 1577 -------------------------------------------------------------
d = load("d7_w5p_passive1_1575.json")
ck("1577", "verdict", d["verdict"], "W5P_surv_floor")
ck("1577", "A' base", [d["band_A"]["n_cert_base"], d["band_A"]["n_wrong_base"],
                       d["band_A"]["alive_base"]], [60067, 31, 2420])
ck("1577", "B' base", [d["band_B"]["n_cert_base"], d["band_B"]["n_wrong_base"],
                       d["band_B"]["alive_base"]], [60147, 39, 2399])
fa = d["band_A"]["grid"]["b0.30_n1_k2.00"]
fb = d["band_B"]["grid"]["b0.30_n1_k2.00"]
ck("1577", "flagship A'", [fa["n_wrong"], fa["n_cert"]], [0, 54829])
ck("1577", "flagship B'", [fb["n_wrong"], fb["n_cert"]], [0, 54824])
ck("1577", "surv A'", round(fa["survival"], 4), 0.8963, tol=5e-5)
ck("1577", "surv B'", round(fb["survival"], 4), 0.8885, tol=5e-5)
p2 = d["pooled_two_bands"]["b0.30_n1_k2.00"]
ck("1577", "pooled flagship", [p2["n_wrong"], p2["n_cert"]], [0, 109653])
ck("1577", "pooled cp", float("%.2e" % p2["cp_upper"]), 2.73e-05, tol=1e-15)
ck("1577", "strict A'/B'", [d["band_A"]["n_strict"],
                            d["band_B"]["n_strict"]], [0, 0])

# ---- 1579 -------------------------------------------------------------
d = load("w5sr_wrong_dissect_1578_v2.json")
w = d["wrongs"]
ck("1579", "n wrongs", len(w), 9)
ck("1579", "single event", len({(r["seed"], r["eid"]) for r in w}), 1)
ck("1579", "steps", [r["step"] for r in w], list(range(124, 133)))
ck("1579", "d_true", round(w[0]["d_true"], 3), 0.608, tol=5e-4)
ck("1579", "r_true", round(w[0]["r_true"], 3), 0.603, tol=5e-4)
ck("1579", "lo", round(w[0]["lo_act"], 4), 0.8137, tol=5e-5)
ck("1579", "clusters", d["agg_bandC_flagship9"]["clusters"],
   {"H_geo": 2, "H_noise": 0, "H_lo": 7, "H_mixed": 0})
ck("1579", "persist_n32", d["agg_bandC_flagship9"]["persist_n32"], 9)
ck("1579", "ctrl req_k median", round(d["agg_control_bandA9"]
   ["required_k_median"], 4), 0.0439, tol=5e-5)
ck("1579", "ctrl persist", d["agg_control_bandA9"]["persist_n32"], 0)
lo_hist = [e for e in d["case_life_lo_history"] if e["seed"] == 2425718]
first_lo = {}
for e in lo_hist:
    v = round(e["lo_act"], 4)
    first_lo.setdefault(v, e["step"])
ck("1579", "lo rise", [first_lo.get(0.6), first_lo.get(0.8137)], [12, 124])

# ---- 1581 -------------------------------------------------------------
d = load("d7_w6_refuse_probe_1580.json")
ck("1581", "verdict", d["verdict"], "W6_rescue_exists")
ck("1581", "g0", d["verdict_inputs"]["g0_ok"], True)
for b in ("2401000", "2402000"):
    pb = d["per_band"][b]
    ck("1581", b + " deltas", [pb["n_delta_cells"], pb["n_refused_cells"],
                               pb["n_surv_rescued"]], [90, 90, 36])
    ck("1581", b + " g0 bit", pb["g0_bit_exact"], True)
src1558 = load("d7_w4_nbuy_extension_1558_v2.json")
n_base_B = src1558["per_band"]["2402000"]["n_cert_base"]
dl = d["per_band"]["2402000"]["deltas"]["b0.30_n16_k1.00"]
ck("1581", "J2 cell rate", round(dl["rate_on"], 5), 8.64e-4, tol=5e-6)
ck("1581-corr", "ret_on k1.00 (=ncert_on/n_base)", round(dl["ncert_on"]
   / n_base_B, 4), 0.770, tol=5e-4)
ck("1581-corr", "ret_on k1.50", round(d["per_band"]["2402000"]["deltas"]
   ["b0.30_n16_k1.50"]["ncert_on"] / n_base_B, 4), 0.715, tol=5e-4)
ck("1581", "J2 cell surv", round(dl["surv_on"], 4), 0.95, tol=5e-5)
dl2 = d["per_band"]["2402000"]["deltas"]["b0.30_n32_k0.50"]
ck("1581", "n32 rate worse", round(dl2["rate_on"], 4), 5.66e-3, tol=5e-5)

# ---- doc hygiene ------------------------------------------------------
docs = sorted(ROOT.glob("docs/15[78][0-9]_*.md"))
future = []
no_gaps = []
for p in docs:
    t = p.read_text(encoding="utf-8", errors="replace")
    if not t.startswith("gaps_considered:"):
        no_gaps.append(p.name)
    for m in re.findall(r"2026-1[12]-\d\d", t):
        month, day = int(m[5:7]), int(m[8:10])
        if (month, day) > (11, 17):
            future.append((p.name, m))
ck("hygiene", "docs found", len(docs), 14)
ck("hygiene", "gaps_considered all", no_gaps, [])
ck("hygiene", "future dates", future, [])

payload = {"probe": "a5_check_1570_1581", "date": "2026-11-17",
           "n_checks": checks, "n_fail": len(fails), "fails": fails,
           "verdict": "A5_all_pass" if not fails else "A5_corrections_needed"}
OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
               encoding="utf-8")
print("verdict:", payload["verdict"], "| checks:", checks,
      "| fail:", len(fails))
for f in fails:
    print("  FAIL", f["doc"], f["label"], "artifact=", f["artifact"],
          "doc_wrote=", f["doc_wrote"])
print("wrote", OUT.name)
