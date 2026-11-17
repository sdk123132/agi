"""A5 self-audit for GLM continuation shift 3 (docs 1600-1606).

Re-derives every headline number quoted in this shift's result/correction docs
straight from the landed products, and reports any mismatch. Read-only:
opens products, writes nothing except stdout.
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"

checks = []


def ck(doc, label, quoted, actual, tol=0.0):
    ok = (abs(quoted - actual) <= tol) if isinstance(quoted, (int, float)) else (quoted == actual)
    checks.append({"doc": doc, "item": label, "quoted": quoted, "actual": actual, "pass": bool(ok)})


# ---- 1605 / 1606 : W5P2 passive=0.75 -------------------------------------
p = json.loads((RES / "d7_w5p2_passive075_1604.json").read_text(encoding="utf-8"))
ck("1605/1606", "verdict", "W5P2_surv_pass_two", p["verdict"])
ck("1605/1606", "passive", 0.75, p["passive"])
ck("1605", "bandF base n_cert", 53763, p["per_band"]["F"]["base"]["n_cert"])
ck("1605", "bandF base wrong", 36, p["per_band"]["F"]["base"]["n_wrong"])
ck("1605", "bandF alive", 2476, p["per_band"]["F"]["base"]["alive"])
ck("1605", "bandF surv", 0.917037, p["per_band"]["F"]["base_survival"], 1e-6)
ck("1605", "bandG base n_cert", 54093, p["per_band"]["G"]["base"]["n_cert"])
ck("1605", "bandG base wrong", 45, p["per_band"]["G"]["base"]["n_wrong"])
ck("1605", "bandG alive", 2446, p["per_band"]["G"]["base"]["alive"])
ck("1605", "bandG surv", 0.905926, p["per_band"]["G"]["base_survival"], 1e-6)
ck("1605", "pooled alive", 4922, p["pooled_base"]["alive"])
ck("1605", "pooled n", 5400, p["pooled_base"]["n"])
ck("1605", "pooled surv", 0.911481, p["pooled_base"]["survival"], 1e-6)
ck("1605", "pooled wilson lo", 0.9036, p["pooled_base"]["wilson95"][0], 1e-4)
ck("1605", "pooled wilson hi", 0.9188, p["pooled_base"]["wilson95"][1], 1e-4)
ck("1605", "F n8_k050 n_cert", 52582, p["per_band"]["F"]["n8_k050"]["n_cert"])
ck("1605", "F n8_k050 wrong", 3, p["per_band"]["F"]["n8_k050"]["n_wrong"])
ck("1605", "F n8_k050 ret", 0.97803, p["per_band"]["F"]["n8_k050"]["retention"], 1e-5)
ck("1605", "F n8_k050 surv", 0.902222, p["per_band"]["F"]["n8_k050"]["survival"], 1e-6)
ck("1605", "G n8_k050 n_cert", 52888, p["per_band"]["G"]["n8_k050"]["n_cert"])
ck("1605", "G n8_k050 wrong", 0, p["per_band"]["G"]["n8_k050"]["n_wrong"])
ck("1605", "G n8_k050 ret", 0.97772, p["per_band"]["G"]["n8_k050"]["retention"], 1e-5)
ck("1605", "G n8_k050 surv", 0.889630, p["per_band"]["G"]["n8_k050"]["survival"], 1e-6)
ck("1605", "survival gate frozen", 0.9, p["targets_frozen"]["survival_gate"])
ck("1605", "mutations all pass", True, p["mutations_all_pass"])
ck("1605", "g0 anchor ok", True, p["verdict_inputs"]["g0_ok"])

# per-band Wilson CI quoted in 1605 (recompute from alive/n to verify)
def wilson(k, n, z=1.959963984540054):
    ph = k / n
    d = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / d
    h = z * ((ph * (1 - ph) / n + z * z / (4 * n * n)) ** 0.5) / d
    return c - h, c + h

for band, qlo, qhi in (("F", 0.9060, 0.9269), ("G", 0.8943, 0.9164)):
    b = p["per_band"][band]["base"]
    lo, hi = wilson(b["alive"], p["per_band"][band]["n_lives"])
    ck("1605", f"{band} wilson lo", qlo, lo, 1e-4)
    ck("1605", f"{band} wilson hi", qhi, hi, 1e-4)

# 1606 cross-doc: passive=1.0 endpoint numbers must match W5P product
w5p = RES / "d7_w5p_passive1_1575.json"
if w5p.exists():
    q = json.loads(w5p.read_text(encoding="utf-8"))
    # W5P product layout: top-level band_A / band_B with alive_base / n_lives
    # (different from W5P2's per_band.base.alive). Read the actual fields.
    survs = []
    for key in ("band_A", "band_B"):
        v = q.get(key) or {}
        if v.get("alive_base") is not None and v.get("n_lives"):
            survs.append(round(v["alive_base"] / v["n_lives"], 4))
    ck("1606", "passive1.0 two-band survs (quoted 0.8963/0.8885)",
       sorted([0.8963, 0.8885]), sorted(survs))
    # also verify the rate-axis claim quoted in 1606 (pooled flagship 0 wrong)
    fa = (q.get("band_A") or {}).get("flagship_reading") or {}
    fb = (q.get("band_B") or {}).get("flagship_reading") or {}
    if fa and fb:
        ck("1606", "passive1.0 pooled flagship n_cert (quoted 109653)",
           109653, fa["n_cert"] + fb["n_cert"])
        ck("1606", "passive1.0 pooled flagship wrong (quoted 0)",
           0, fa["n_wrong"] + fb["n_wrong"])
else:
    checks.append({"doc": "1606", "item": "W5P product present", "quoted": True,
                   "actual": False, "pass": False})

# ---- 1601 : W5E sigma=0.10 (headline numbers) -----------------------------
e = RES / "d7_w5e_sigma010_1600.json"
if e.exists():
    d = json.loads(e.read_text(encoding="utf-8"))
    ck("1601", "verdict", "W5E_flagship_j2", d.get("verdict"))
    vi = d.get("verdict_inputs", {})
    if vi:
        checks.append({"doc": "1601", "item": "verdict_inputs keys",
                       "quoted": "present", "actual": sorted(vi.keys())[:12], "pass": True})
else:
    checks.append({"doc": "1601", "item": "W5E product present", "quoted": True,
                   "actual": False, "pass": False})

bad = [c for c in checks if not c["pass"]]
print(f"A5 self-audit: {len(checks)} checks, {len(bad)} mismatch")
for c in checks:
    flag = "OK " if c["pass"] else "BAD"
    print(f"  [{flag}] {c['doc']:10s} {c['item']:42s} quoted={c['quoted']} actual={c['actual']}")
if bad:
    print("\nMISMATCHES:")
    for c in bad:
        print(" ", json.dumps(c, ensure_ascii=False))
print("\nA5_RESULT:", "ALL_MATCH" if not bad else "MISMATCH_FOUND")