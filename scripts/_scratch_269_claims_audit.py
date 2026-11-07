"""docs/269: self-audit of today's claims against the JSONs they came from.

For every headline number asserted in docs/250-268, pull the value back out of the
result file and print both. Read-only; no lives.

output: results/today_claims_audit_20261107.json
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"

# (doc, claim text, file, extractor path)
CLAIMS = [
    ("docs/251", "registered band N gate combo_mp-combo", "combo_mp_judgment_20261107.json",
     ("results", "registered", "N_gate", "delta")),
    ("docs/251", "independent band N gate", "combo_mp_judgment_20261107.json",
     ("results", "independent", "N_gate", "delta")),
    ("docs/251", "registered band mp total", "combo_mp_judgment_20261107.json",
     ("results", "registered", "arms", "v011_combo_mp", "total_mean")),
    ("docs/251", "independent band mp total", "combo_mp_judgment_20261107.json",
     ("results", "independent", "arms", "v011_combo_mp", "total_mean")),
    ("docs/256", "S1 registered all zero", "selector_s1_recalc_v2_20261107.json",
     ("per_band", "registered", "all_zero")),
    ("docs/256", "S1 independent all zero", "selector_s1_recalc_v2_20261107.json",
     ("per_band", "independent", "all_zero")),
    ("docs/255", "S2 pass", "selector_replication_v2_20261107.json", ("S2", "pass")),
    ("docs/255", "S3 pass", "selector_replication_v2_20261107.json", ("S3", "pass")),
    ("docs/258", "AL50 D1 wins", "al50_replication_20261107.json", ("summary", "wins")),
    ("docs/258", "AL50 D1 losses", "al50_replication_20261107.json", ("summary", "losses")),
    ("docs/261", "D2 fails count", "al50_d2_replication_v2_20261107.json",
     ("summary", "fails")),
    ("docs/266", "card34 R1 naive final", "bandit_replay_mainline_20261107.json",
     ("q1_T80", "eps_greedy_naive", "final_true_mean")),
    ("docs/266", "card34 R2 4arm naive final", "bandit_replay_mainline_20261107.json",
     ("q2_4arm", "eps_greedy_naive", "final_true_mean")),
    ("docs/268", "W ts_beta", "bandit_replay_mainline_20261107.json",
     ("q1_T80", "ts_beta", "catastrophic_share")),
    ("docs/268", "W naive", "bandit_replay_mainline_20261107.json",
     ("q1_T80", "eps_greedy_naive", "catastrophic_share")),
]


def get(doc, path):
    cur = doc
    for k in path:
        if isinstance(cur, dict) and k in cur:
            cur = cur[k]
        else:
            return f"<missing:{k}>"
    if isinstance(cur, list) and cur and isinstance(cur[0], str):
        return cur
    return cur


def main() -> int:
    cache = {}
    rows = []
    for doc, claim, fname, path in CLAIMS:
        p = R / fname
        if fname not in cache:
            cache[fname] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
        d = cache[fname]
        val = "<no file>" if d is None else get(d, path)
        rows.append({"doc": doc, "claim": claim, "file": fname, "json": val})

    out = R / "today_claims_audit_20261107.json"
    out.write_text(json.dumps({"rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in rows:
        v = r["json"]
        if isinstance(v, list):
            v = f"[{len(v)} items]"
        print(f"{r['doc']:9s} {r['claim'][:44]:46s} {v}")
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
