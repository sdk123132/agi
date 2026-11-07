"""docs/237 (P1): attribute uv4v2 - v011 from AL20 data only. No lives are run.

Shape of al20_*.json: results[condition][arm] = {survival, mean_steps, per_seed[]}.
Score = sum over the 7 conditions of survival, i.e. the AL20 0..7 total, so the
anchor numbers (v011 = 3.0125 etc.) can be checked directly.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "algo_lab" / "results" / "uv4"
OUT = ROOT / "results" / "uv4v2_attribution_20261107.json"

FILES = {
    "reg80": "al20_reg80.json",
    "ind40": "al20_ind40.json",
    "reg80_amd1": "al20_reg80amd1.json",
    "ind40_amd1": "al20_ind40amd1.json",
}


def scores(doc):
    res = doc["results"]
    conds = list(res)
    arms = sorted({a for c in conds for a in res[c]})
    out = {}
    for a in arms:
        vals = [res[c][a]["survival"] for c in conds if a in res[c]]
        out[a] = {"score": sum(vals) / 7 * 7 / 7 * 7 if False else sum(vals),
                  "n_cond": len(vals),
                  "per_cond": {c: res[c][a]["survival"] for c in conds if a in res[c]}}
    return conds, out


def main():
    payload = {"purpose": "zero-experiment attribution of uv4v2 - v011 (AL20)",
               "source": str(SRC.relative_to(ROOT)), "bands": {}}
    for tag, name in FILES.items():
        p = SRC / name
        if not p.exists():
            payload["bands"][tag] = "missing"
            continue
        doc = json.loads(p.read_text(encoding="utf-8"))
        conds, sc = scores(doc)
        payload["bands"][tag] = {"n_seeds": doc.get("n_seeds"),
                                 "seed_offset": doc.get("seed_offset"),
                                 "conditions": conds,
                                 "scores": sc}

    # decomposition on whichever band has uv4v2 (amd1 files carry the amendment)
    dec = {}
    for tag, b in payload["bands"].items():
        if not isinstance(b, dict):
            continue
        s = b["scores"]
        need = ["v011", "uv3", "uv4", "uv4_gateoff"]
        if not all(a in s for a in need):
            continue
        d = {
            "v011": s["v011"]["score"],
            "uv3": s["uv3"]["score"],
            "uv4": s["uv4"]["score"],
            "uv4_gateoff(uv4v2 pre-amd1)": s["uv4_gateoff"]["score"],
            "uv3_minus_v011 (unified value layer)": s["uv3"]["score"] - s["v011"]["score"],
            "uv4_minus_uv3 (additions)": s["uv4"]["score"] - s["uv3"]["score"],
            "gateoff_minus_uv4 (removing gate)": s["uv4_gateoff"]["score"] - s["uv4"]["score"],
        }
        if "uv4v2" in s:
            d["uv4v2"] = s["uv4v2"]["score"]
            d["uv4v2_minus_gateoff (probe_anchor=estimate)"] = s["uv4v2"]["score"] - s["uv4_gateoff"]["score"]
            d["uv4v2_minus_v011"] = s["uv4v2"]["score"] - s["v011"]["score"]
        if "uv4_kappaoff" in s:
            d["kappaoff_minus_uv4"] = s["uv4_kappaoff"]["score"] - s["uv4"]["score"]
        if "uv4_norls" in s:
            d["norls_minus_uv4"] = s["uv4_norls"]["score"] - s["uv4"]["score"]
        dec[tag] = d
    payload["decomposition"] = dec

    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for tag, d in dec.items():
        print("==", tag)
        for k, v in d.items():
            print(f"   {k:42s} {v:+.4f}" if isinstance(v, float) else f"   {k:42s} {v}")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
