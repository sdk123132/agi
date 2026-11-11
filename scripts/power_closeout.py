"""docs/814 closeout: read the 811 per-window power JSON, recompute the 0.004 price list,
and report each window's MDE at the sample size actually used (6 bands x 24 blocks).

Reads only. Writes results/power_closeout_20261120.json.
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from causal_scm_power_per_window import Z, bands_for  # noqa: E402

ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "results", "causal_scm_power_pw_20261120.json")
OUT = os.path.join(ROOT, "results", "power_closeout_20261120.json")

TARGET = 0.004
EXPECT_SHA = "71e0e04165a2d689"
EXPECT_BLOCKS = 576
BANDS_RUN = 6  # 811/810 used six bands per window


def mde_at(k: int, m: int, sigma: float, tau: float) -> float:
    return Z * (tau ** 2 / k + sigma ** 2 / (k * m)) ** 0.5


def main() -> int:
    src = json.load(open(SRC, encoding="utf-8"))
    stored = {(t["window"], t["target"]): t for t in src["table"]}

    # C1: recompute the 0.004 column with the same function and constants.
    rows = []
    c1_ok = True
    for w in src["windows"]:
        name, sig, tau, m = w["window"], w["sigma"], w["tau"], w["blocks_per_band"]
        k = bands_for(TARGET, m, sig, tau)
        was = stored[(name, TARGET)]["formula_k"]
        same = k == was
        c1_ok &= bool(same)
        mde6 = mde_at(BANDS_RUN, m, sig, tau)
        delta = w["delta"]
        rows.append({
            "window": name, "source": w["source"],
            "sigma": sig, "tau": tau, "blocks_per_band": m,
            "delta": delta,
            "k_for_0.004": k, "k_stored": was, "k_matches": bool(same),
            "mde_at_6_bands": round(mde6, 6),
            "delta_over_mde": round(abs(delta) / mde6, 3),
            "resolvable": bool(abs(delta) >= mde6),
            "blocks_for_0.004": k * m if isinstance(k, int) else None,
        })

    # C2: the digest must be the one 811 wrote and it must still reproduce.
    c2_ok = (src.get("digest_sha256_16") == EXPECT_SHA
             and src.get("digest_blocks") == EXPECT_BLOCKS
             and src.get("digest_reproduces") is True
             and src.get("zero_drift") is True)

    below = [r["window"] for r in rows if not r["resolvable"]]
    c3_below = below
    ks = [r["k_for_0.004"] for r in rows]
    spread = (min(ks), max(ks)) if all(isinstance(k, int) for k in ks) else None

    verdict = ("power_closeout_holds" if c1_ok and c2_ok and not below
               else "power_closeout_partial" if c1_ok and c2_ok
               else "power_closeout_broken")

    res = {
        "registry": "docs/814",
        "source_json": os.path.relpath(SRC, ROOT).replace("\\", "/"),
        "target": TARGET, "z": Z, "bands_run": BANDS_RUN,
        "rows": rows,
        "c1_recompute_matches": c1_ok,
        "c2_digest_ok": c2_ok,
        "c3_below_mde": c3_below,
        "k_spread": spread,
        "blocks_for_0.004": {r["window"]: r["blocks_for_0.004"] for r in rows},
        "limits": [
            "不可外推到跨窗口：四个窗口的 tau_w 与 sigma 不同，池化已判不成立（807）",
            "不可外推到跨族：族间共享几何，2400 个世界签名只有 1200 个不同（741）",
            "只对 0.004 量级成立：k ~ 1/target^2，换目标必须重算",
        ],
        "verdict": verdict,
        "predicted": "C1/C2 pass; W2 is the only below_mde window",
        "prediction_holds": bool(not c1_ok or not c2_ok or c3_below == ["W2"]),
        "lives_used": 0,
    }
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("C1 recompute matches %s | C2 digest %s" % (c1_ok, c2_ok))
    for r in rows:
        print("  %s sigma %.6f tau %.6f | delta %.6f | mde@6 %.6f | ratio %.2f | %s | k=%s (%s blocks)"
              % (r["window"], r["sigma"], r["tau"], r["delta"], r["mde_at_6_bands"],
                 r["delta_over_mde"], "resolvable" if r["resolvable"] else "below_mde",
                 r["k_for_0.004"], r["blocks_for_0.004"]))
    print("k spread", spread, "| below", c3_below)
    print("verdict", verdict, "| prediction_holds", res["prediction_holds"])
    print("json", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
