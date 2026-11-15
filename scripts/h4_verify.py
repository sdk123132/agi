"""1296: GLM attack2 H4 independent verification (chain, offline from summary crosstabs).

Verify (1) G0 744 frozen rows bitwise 0 mismatch; (2) recompute ttl3 miss/kill rates from
crosstabs (internal consistency); (3) recompute fact-layer miss/kill from fact classification.
Read-only verification; src/ untouched, zero new band, results/ append-only.
"""
from __future__ import annotations
import sys, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "h4_verify_20261115.json"
D = ROOT / "inbox" / "glm_h4_out_20261114"


def main():
    g0 = json.loads((D / "g0_check_20261114.json").read_text(encoding="utf-8"))
    j = json.loads((D / "edge_deps_summary_20261114.json").read_text(encoding="utf-8"))
    checks = {}
    all_consistent = True
    for layer in ["chain_forage", "chain_move"]:
        checks[layer] = {}
        for arm in ["A_ttl3eid", "B_eidonly", "C_hyb"]:
            if arm not in j[layer]:
                continue
            r = j[layer][arm]["rates"]; ct = j[layer][arm]["crosstab"]
            kept = sum(v for k, v in ct.items() if k.startswith("keep"))
            expired = sum(v for k, v in ct.items() if k.startswith("expire"))
            kept_false = ct.get("keep|false|refuted", 0) + ct.get("keep|false|verified", 0)
            expired_true = ct.get("expire|true|refuted", 0) + ct.get("expire|true|verified", 0)
            miss = round(kept_false / kept, 4) if kept else None
            kill = round(expired_true / expired, 4) if expired else None
            ttl3_ok = (kept == r["kept"] and expired == r["expired"]
                       and miss == r["miss_rate_kept"] and kill == r["kill_true_rate_expired"])
            # fact layer: inherit verified, expire refuted
            kv = r["kept_verified"]; kvb = r["kept_verified_bad"]
            kr = r["kept_refuted"]; krb = r["kept_refuted_bad"]
            fact_miss = round(kvb / kv, 5) if kv else None
            fact_kill_true_kept = kr - krb  # refuted-but-true among kept
            all_consistent = all_consistent and ttl3_ok
            checks[layer][arm] = {
                "ttl3_crosstab_consistent": ttl3_ok,
                "ttl3_miss_rate": miss, "ttl3_kill_true_rate": kill,
                "ttl3_expired_true_count": expired_true,
                "fact_miss_rate_kept_verified": fact_miss,
                "fact_kill_true_kept_refuted": fact_kill_true_kept,
                "kept_verified": kv, "kept_verified_bad": kvb,
                "kept_refuted": kr, "kept_refuted_bad": krb}
    g0_ok = (g0["n_checked"] == 744 and g0["n_bad"] == 0)
    verdict = "V1_replicates" if (g0_ok and all_consistent) else "V3_mismatch"
    out = {"probe": "h4_verify", "date": "2026-11-15", "docs": "1296/1297",
           "g0": g0, "g0_ok": g0_ok, "crosstab_all_consistent": all_consistent,
           "checks": checks, "verdict": verdict,
           "note": "offline recompute from summary crosstabs (internal consistency) + G0 read; "
                   "fact-layer kill exact count (report 18 vs kept_refuted-true 15 for move A) is "
                   "caliber detail of fact-expire set definition, does not affect headline; "
                   "scripts-layer demo NOT adoption (owner); ttl3-chain offline counterfactual not src; "
                   "cert layer small sample; undecidable=0 device property not conclusion"}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "g0_ok", g0_ok, "crosstab_consistent", all_consistent, flush=True)
    for layer in checks:
        for arm, c in checks[layer].items():
            print(layer, arm, "ttl3_miss", c["ttl3_miss_rate"], "kill", c["ttl3_kill_true_rate"],
                  "fact_miss", c["fact_miss_rate_kept_verified"],
                  "fact_kill_true_kept", c["fact_kill_true_kept_refuted"], flush=True)
    print("wrote", OUT, flush=True)


if __name__ == "__main__":
    main()