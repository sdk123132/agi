"""One-off A5 self-audit: verify every headline number cited in
docs/1560-1569 against the artifacts (docs/1547 lesson).  Read-only;
prints PASS/FAIL per check.  Not a gate -- personal credibility ledger.
"""
import json
import math
import sys
import io
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                              errors="replace")

w4 = json.loads((ROOT / "results/d7_w4_passive_half_1556.json")
                .read_text(encoding="utf-8"))
ext = json.loads((ROOT / "results/d7_w4_nbuy_extension_1558_v2.json")
                 .read_text(encoding="utf-8"))
w4r = json.loads((ROOT / "results/d7_w4r_band3_1560.json")
                 .read_text(encoding="utf-8"))
w5 = json.loads((ROOT / "results/d7_w5_sigma_axis_1562.json")
                .read_text(encoding="utf-8"))
dec = json.loads((ROOT / "results/d7_chan_decomp_1564.json")
                 .read_text(encoding="utf-8"))
w3b = json.loads((ROOT / "results/d7_w3b_band2_1566.json")
                 .read_text(encoding="utf-8"))
w5r = json.loads((ROOT / "results/d7_w5r_band2_1568.json")
                 .read_text(encoding="utf-8"))

fails = []


def chk(doc, name, got, want, tol=0.0):
    ok = (abs(got - want) <= tol) if isinstance(want, float) else (got == want)
    print("%-5s %-38s got=%s want=%s %s"
          % (doc, name, got, want, "PASS" if ok else "FAIL"))
    if not ok:
        fails.append((doc, name, got, want))


# ---- 1561 (W4R) ----
chk("1561", "gate n_cert", w4r["gate"]["measured"]["n_cert"], 1941)
chk("1561", "gate n_wrong", w4r["gate"]["measured"]["n_wrong"], 43)
chk("1561", "gate alive", w4r["gate"]["measured"]["alive"], 78)
chk("1561", "band3 base cert", w4r["band3"]["n_cert_base"], 1517)
chk("1561", "band3 base wrong", w4r["band3"]["n_wrong_base"], 44)
chk("1561", "band3 alive", w4r["band3"]["alive_base"], 76)
g = w4r["band3"]["grid"]["b0.35_n8_k0.75"]
chk("1561", "J2cell wrong/cert", [g["n_wrong"], g["n_cert"]], [1, 1219])
chk("1561", "J2cell rate", g["rate"], 8.2034e-4, 1e-8)
chk("1561", "J2cell ret", g["retention"], 0.8036, 1e-4)
chk("1561", "J2cell surv", g["survival"], 0.9125, 1e-9)
g2 = w4r["band3"]["grid"]["b0.30_n8_k0.75"]
chk("1561", "samecell wrong/cert", [g2["n_wrong"], g2["n_cert"]], [2, 1231])
chk("1561", "samecell rate", g2["rate"], 1.6247e-3, 1e-7)
p = w4r["pooled_three_band"]["b0.35_n8_k0.75"]["pooled"]
chk("1561", "pooled b0.35", p, [20, 3561])
chk("1561", "pooled b0.35 rate", p[0] / p[1], 5.6164e-3, 1e-6)
p2 = w4r["pooled_three_band"]["b0.30_n8_k0.75"]["pooled"]
chk("1561", "pooled b0.30", p2, [22, 3597])
chk("1561", "pooled b0.30 rate", p2[0] / p[1 if False else 1], 6.1162e-3,
    1e-6) if False else chk("1561", "pooled b0.30 rate", p2[0] / p2[1],
                            6.1162e-3, 1e-6)
chk("1561", "3band j2 count", w4r["verdict_inputs"]["three_band_j2_count"], 2)
r1 = w4r["band3"]["grid"]["b0.30_n1_k0.50"]["rate"]
r32 = w4r["band3"]["grid"]["b0.30_n32_k0.50"]["rate"]
chk("1561", "n-resp n=1 rate", r1, 1.04e-2, 5e-5)
chk("1561", "n-resp n=32 rate", r32, 1.59e-3, 5e-6)
chk("1561", "n-resp ratio", r1 / r32, 6.5, 0.1)
chk("1561", "sigma/sqrt ratio n1->32", 0.2 / (0.2 / math.sqrt(32)),
    5.657, 0.001)

# ---- 1563 (W5) ----
b05 = w5["per_band"]["2412000"]
b10 = w5["per_band"]["2413000"]
chk("1563", "s05 base wrong/cert", [b05["n_wrong_base"], b05["n_cert_base"]],
    [2, 1399])
chk("1563", "s05 alive", b05["alive_base"], 78)
chk("1563", "s10 base wrong/cert", [b10["n_wrong_base"], b10["n_cert_base"]],
    [4, 1377])
chk("1563", "s10 alive", b10["alive_base"], 73)
c = b05["grid"]["b0.30_n1_k1.50"]
chk("1563", "s05 best wrong/cert", [c["n_wrong"], c["n_cert"]], [0, 1318])
chk("1563", "s05 best ret", c["retention"], 0.9421, 1e-4)
chk("1563", "s05 best surv", c["survival"], 0.9750, 1e-9)
chk("1563", "s05 best bought", c["bought_per_life"], 0.0)
c = b10["grid"]["b0.30_n1_k1.50"]
chk("1563", "s10 best wrong/cert", [c["n_wrong"], c["n_cert"]], [0, 1208])
chk("1563", "s10 best ret", c["retention"], 0.8773, 1e-4)
chk("1563", "s10 best surv", c["survival"], 0.9125, 1e-9)
j1 = [k for k, x in b05["grid"].items()
      if x["rate"] is not None and x["rate"] <= 1e-4
      and x["retention"] >= 0.80 and x["survival"] >= 0.90]
chk("1563", "s05 J1 cell count", len(j1), 81)
j1b = [k for k, x in b10["grid"].items()
       if x["rate"] is not None and x["rate"] <= 1e-4
       and x["retention"] >= 0.80 and x["survival"] >= 0.90]
chk("1563", "s10 J1 cell count", len(j1b), 48)
m1 = w5["mechanism_readings"]["M1_dose_response"]
chk("1563", "M1 s05", m1["sigma_0.05"], 7.2516e-4, 1e-8)
chk("1563", "M1 s10", m1["sigma_0.10"], 2.2745e-3, 1e-7)
chk("1563", "M1 s20 ref b1", m1["sigma_0.20_ref_band2401000"], 2.6182e-2,
    1e-6)
chk("1563", "M1 s20 ref b2", m1["sigma_0.20_ref_band2402000"], 8.7580e-3,
    1e-6)
chk("1563", "M1 ratio vs b2", m1["sigma_0.20_ref_band2402000"]
    / m1["sigma_0.05"], 12.1, 0.1)
chk("1563", "M1 ratio vs b1", m1["sigma_0.20_ref_band2401000"]
    / m1["sigma_0.05"], 36.1, 0.2)
p = w5["pooled_cross_band"]["b0.30_n1_k1.50"]
chk("1563", "pooled k1.50", p["pooled"], [9, 3985])
chk("1563", "pooled k1.50 rate", p["pooled"][0] / p["pooled"][1], 2.26e-3,
    1e-5)
pc = p["s0.05"][0] + p["s0.10"][0]
pcn = p["s0.05"][1] + p["s0.10"][1]
chk("1563", "sigma<=0.1 sum", [pc, pcn], [0, 2526])
chk("1563", "sigma=0.2 sum", [p["b2401000"][0] + p["b2402000"][0],
                              p["b2401000"][1] + p["b2402000"][1]], [9, 1459])
w18 = sum(1 for x in b05["grid"].values() if x["retention"] >= 0.80
          and x["survival"] < 0.90)
w36 = sum(1 for x in b10["grid"].values() if x["retention"] >= 0.80
          and x["survival"] < 0.90)
chk("1563", "wall cells s05", w18, 18)
chk("1563", "wall cells s10", w36, 36)
chk("1563", "M3 bought n8 s05",
    w5["mechanism_readings"]["M3_trigger_energy"]["2412000"]
    ["bought_per_life_n8"], 35.0875, 1e-3)
chk("1563", "M3 bought n8 s10",
    w5["mechanism_readings"]["M3_trigger_energy"]["2413000"]
    ["bought_per_life_n8"], 38.675, 1e-3)

# ---- 1565 (decomposition) ----
d = dec["decomposition"]
chk("1565", "pooled n1 wrong",
    d["2401000_n1"]["n_wrong"] + d["2402000_n1"]["n_wrong"], 42)
chk("1565", "pooled n8 wrong",
    d["2401000_n8"]["n_wrong"] + d["2402000_n8"]["n_wrong"], 22)
chk("1565", "pooled n32 wrong",
    d["2401000_n32"]["n_wrong"] + d["2402000_n32"]["n_wrong"], 20)
chk("1565", "b2401000 n1 wrong/cert",
    [d["2401000_n1"]["n_wrong"], d["2401000_n1"]["n_cert"]], [31, 1184])
chk("1565", "b2402000 n1 wrong/cert",
    [d["2402000_n1"]["n_wrong"], d["2402000_n1"]["n_cert"]], [11, 1256])
wf = sum(d[k]["wrong_fact_only"] + d[k]["wrong_both"] for k in d)
chk("1565", "fact-channel wrongs all cells", wf, 0)
chk("1565", "fisher p", dec["fisher_descriptive"]["p_one_sided"], 1.2053e-4,
    1e-7)
chk("1565", "n1->8 drop", 1 - 22 / 42, 0.48, 0.01)
chk("1565", "n8->32 drop", 1 - 20 / 22, 0.09, 0.01)
chk("1565", "sigma drop n1", 1 - 1 / 42, 0.976, 0.001)

# ---- 1567 (W3b) ----
arms = w3b["arms"]
chk("1567", "N-s alive", arms["N-s"]["alive"], 40)
chk("1567", "N-s width", arms["N-s"]["width_median"], 5.5, 1e-9)
chk("1567", "N-s cert_nt", arms["N-s"]["cert_nt"], 619)
chk("1567", "N-s rate", arms["N-s"]["cert_rate"], 3.2310e-3, 1e-6)
chk("1567", "N-w alive", arms["N-w"]["alive"], 40)
chk("1567", "N-w cert_nt", arms["N-w"]["cert_nt"], 620)
chk("1567", "N-w rate", arms["N-w"]["cert_rate"], 4.8387e-3, 1e-6)
chk("1567", "P1 alive", arms["P1-w"]["alive"], 40)
chk("1567", "P1 width", arms["P1-w"]["width_median"], 2.0221, 1e-4)
chk("1567", "P1 cert_nt", arms["P1-w"]["cert_nt"], 646)
chk("1567", "P1 rate", arms["P1-w"]["cert_rate"], 0.0)
chk("1567", "P1 fired", arms["P1-w"]["fired"], 80)
chk("1567", "P1 meals", arms["P1-w"]["meals"], 3568)
chk("1567", "P2 alive", arms["P2-w"]["alive"], 32)
chk("1567", "P2 width", arms["P2-w"]["width_median"], 0.6459, 1e-4)
chk("1567", "P2 cert_nt", arms["P2-w"]["cert_nt"], 751)
chk("1567", "P2 rate", arms["P2-w"]["cert_rate"], 1.1984e-2, 1e-6)
chk("1567", "P2 fired", arms["P2-w"]["fired"], 309)
chk("1567", "P2 meals", arms["P2-w"]["meals"], 2636)
chk("1567", "N-w meals", arms["N-w"]["meals"], 3686)
chk("1567", "meals drop P1", 1 - 3568 / 3686, 0.032, 0.005)
chk("1567", "g1 all true", list(w3b["verdict_inputs"]
                                ["g1_three_conditions"].values()),
    [True, True, True])

# ---- 1569 (W5R) ----
bb = w5r["band"]
chk("1569", "band id", bb["band"], 2415000)
chk("1569", "base wrong/cert", [bb["n_wrong_base"], bb["n_cert_base"]],
    [0, 1371])
chk("1569", "base alive", bb["alive_base"], 77)
c = bb["grid"]["b0.30_n1_k0.50"]
chk("1569", "best wrong/cert", [c["n_wrong"], c["n_cert"]], [0, 1355])
chk("1569", "best ret", c["retention"], 0.9883, 1e-4)
chk("1569", "best surv", c["survival"], 0.9625, 1e-9)
chk("1569", "best bought", c["bought_per_life"], 0.0)
c = bb["grid"]["b0.30_n1_k1.50"]
chk("1569", "refcell wrong/cert", [c["n_wrong"], c["n_cert"]], [0, 1298])
chk("1569", "refcell ret", c["retention"], 0.9468, 1e-4)
chk("1569", "j1 cell count", len(w5r["verdict_inputs"]["j1_cells"]), 78)
chk("1569", "wall", w5r["verdict_inputs"]["wall"], True)
both0 = 0
g1562 = w5["per_band"]["2412000"]["grid"]
for k, x in bb["grid"].items():
    y = g1562[k]
    if (x["n_wrong"] == 0 and y["n_wrong"] == 0 and x["retention"] >= 0.80
            and y["retention"] >= 0.80 and x["survival"] >= 0.90
            and y["survival"] >= 0.90):
        both0 += 1
chk("1569", "both-band 0-wrong J1 cells", both0, 69)
pk = w5r["pooled_four_bands"]["b0.30_n1_k1.50"]
chk("1569", "pooled k1.50 two-band",
    [pk["b2415000"][0] + pk["b2412000"][0],
     pk["b2415000"][1] + pk["b2412000"][1]],
    [0, 2616])
chk("1569", "rule of three", 3 / 2616, 1.1468e-3, 1e-6)
pk = w5r["pooled_four_bands"]["b0.30_n1_k0.50"]
chk("1569", "pooled k0.50 two-band rate",
    (pk["b2415000"][0] + pk["b2412000"][0])
    / (pk["b2415000"][1] + pk["b2412000"][1]), 3.6576e-4, 1e-7)
chk("1569", "pooled k0.50 four-band", pk["pooled"], [43, 5174])
chk("1569", "pooled k0.50 four-band rate", pk["pooled"][0] / pk["pooled"][1],
    8.3108e-3, 1e-6)
pk = w5r["pooled_four_bands"]["b0.30_n1_k1.50"]
chk("1569", "pooled k1.50 four-band rate", pk["pooled"][0] / pk["pooled"][1],
    2.21e-3, 1e-5)

print()
if fails:
    print("FAILURES:", len(fails))
    for f in fails:
        print("  ", f)
    sys.exit(1)
print("ALL CHECKS PASS")
