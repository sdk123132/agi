"""One-off: reconstruct the accidentally overwritten smoke r1 artifact.

Incident (self-reported in docs/1023): the first smoke execution wrote
results/hf_adop1022_smoke.json with a buggy checker (the archive-side arm
mapping was applied but the lookup key was not, so every v015 row was scored
missing_in_archive); the fixed rerun OVERWROTE the same filename, violating
append-only. The engine rows are deterministic (Pool(3), chunksize=4, sorted
reduction), so r1 is rebuilt byte-faithfully here: same engine rows, checker
reproduced with the original bug verbatim. The canonical smoke artifact is
r2 content under the bare name; r1 is kept for the record only.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
r2 = json.loads((ROOT / "results/hf_adop1022_smoke.json").read_text(encoding="utf-8"))
rows = r2["per_life"]

prev = json.loads((ROOT / "results/harvest_first_confirm_off0.json").read_text(encoding="utf-8"))
old = {(r["cond"], r["seed"],
        "harvest_first" if r["arm"] == "v015" else r["arm"]): r
       for r in prev["per_life"] if r["arm"] in ("v014", "harvest_first")}
FIELDS = ("surv", "death_step", "end_energy", "moves_total",
          "moves_harvest", "moves_explore", "bites", "gained",
          "coverage_end", "discovered", "blocks")
bad = []
n = 0
for r in rows:
    k = (r["cond"], r["seed"], r["arm"])          # original bug: no arm mapping
    o = old.get(k)
    if o is None:
        bad.append(f"{k}|missing_in_archive"); continue
    n += 1
    for f in FIELDS:
        a, b = r[f], o[f]
        ok = abs(float(a) - float(b)) < 1e-12 if isinstance(a, float) or isinstance(b, float) else a == b
        if not ok:
            bad.append(f"{k}|{f}|{a}!={b}")
v015_rows = [r for r in rows if r["arm"] == "v015"]
sc = {"n_compared": n, "n_fields": len(FIELDS), "n_mismatched": len(bad),
      "mismatched": bad[:40], "archive_match": not bad,
      "any_v015_blocks_gt0": any(r["blocks"] > 0 for r in v015_rows),
      "any_v015_explore_moves_gt1": any(r["moves_explore"] > 1 for r in v015_rows),
      "v015_blocks_total": sum(r["blocks"] for r in v015_rows),
      "v014_blocks_total": sum(r["blocks"] for r in rows if r["arm"] == "v014"),
      "closures": r2["smoke_check"]["closures"],
      "pass": bool(not bad and any(r["blocks"] > 0 for r in v015_rows)
                   and any(r["moves_explore"] > 1 for r in v015_rows)
                   and r2["smoke_check"]["closures"]["headroom_violations"] == 0)}
out = {"mode": "smoke", "arms": r2["arms"], "kwargs": r2["kwargs"],
       "smoke_n": r2["smoke_n"], "smoke_check": sc, "sums": r2["sums"],
       "conds": r2["conds"], "per_life": rows,
       "_rebuild_note": "r1 reconstructed after accidental overwrite; "
                        "checker bug (unmapped v015 lookup key) reproduced "
                        "verbatim; engine rows identical to r2 (deterministic)"}
dst = ROOT / "results/hf_adop1022_smoke_r1.json"
dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
print("rebuilt ->", dst, "n_compared", n, "n_bad", len(bad), "pass", sc["pass"])
