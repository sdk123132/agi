"""docs/437: reproduce the two decompositions AL140 asked for.

F220: docs/435 quoted 6.79 = 1.89 x 1.92, which does not close (3.63). The three
      numbers came from different statistics. Here both consistent versions are
      computed from the same rows:
        median estimator : median(total) ratio = median(steps) ratio x median(rate) ratio
        mean estimator   : mean(total)   ratio = mean(steps)   ratio x mean(rate)   ratio

F221: +1.77pp is T-M and +3.65pp is T-C; they are different contrast arms, not the
      ends of one effect-size range. Both are re-read here from their own JSONs.

output: results/decomp_checks_20261112.json
"""
from __future__ import annotations

import json
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"


def main() -> int:
    out_path = R / "decomp_checks_20261112.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2

    rows = json.loads((R / "income_probe_20261111.json").read_text(encoding="utf-8"))["rows"]
    s = [r for r in rows if r["alive"]]
    d = [r for r in rows if not r["alive"]]

    def med(xs):
        return st.median(xs)

    # median estimator
    m_for_s, m_for_d = med([r["forage"] for r in s]), med([r["forage"] for r in d])
    m_st_s, m_st_d = med([r["steps"] for r in s]), med([r["steps"] for r in d])
    m_rt_s = m_for_s / m_st_s
    m_rt_d = m_for_d / m_st_d
    median_est = {"total": m_for_s / m_for_d, "lifespan": m_st_s / m_st_d,
                  "rate": m_rt_s / m_rt_d}
    median_est["product"] = median_est["lifespan"] * median_est["rate"]

    # mean estimator
    a_for, a_for_d = sum(r["forage"] for r in s) / len(s), sum(r["forage"] for r in d) / len(d)
    a_st, a_st_d = sum(r["steps"] for r in s) / len(s), sum(r["steps"] for r in d) / len(d)
    a_rt = (sum(r["forage"] for r in s) / sum(r["steps"] for r in s)) / \
           (sum(r["forage"] for r in d) / sum(r["steps"] for r in d))
    mean_est = {"total": a_for / a_for_d, "lifespan": a_st / a_st_d, "rate": a_rt}
    mean_est["product"] = mean_est["lifespan"] * mean_est["rate"]

    # F221: the two contrasts, from their own files
    d410 = json.loads((R / "split3b_20261111.json").read_text(encoding="utf-8"))
    f221 = {"T_minus_M_15blocks": d410["T_minus_M"]["mean"],
            "T_minus_C_15blocks": d410["T_minus_C"]["mean"],
            "note": "different control arms, not a range"}

    out = {"registry": "docs/437", "median_estimator": median_est,
           "mean_estimator": mean_est, "F221": f221}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    for name, v in (("median", median_est), ("mean", mean_est)):
        print("%-6s total %.2f | lifespan %.2f | rate %.2f | product %.2f | closes %s"
              % (name, v["total"], v["lifespan"], v["rate"], v["product"],
                 abs(v["product"] - v["total"]) < 0.05))
    print("F221: T-M %.4f vs T-C %.4f (different arms)"
          % (f221["T_minus_M_15blocks"], f221["T_minus_C_15blocks"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
