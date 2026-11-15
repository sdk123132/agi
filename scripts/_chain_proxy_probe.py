"""docs/928 pre-registration evidence: what is C26 actually tracking?

Reads the 927 artifacts and their anchored logs, and reports the nearest visible
resource's remaining energy at every support anchor of the FORAGE edges. Also
computes the 927 leave-one-out baseline that 928 must beat.

Read-only on results/ and logs/. Writes one new probe artifact.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BANDS = (2190000, 2191000)


def nearest_remaining(record):
    payload = record["payload"]
    obs = payload.get("observation") or payload.get("post") or {}
    visible = obs.get("visible_resources") or []
    if not visible:
        return None
    pos = obs["position"]
    near = min(visible, key=lambda e: (e["x"] - pos[0]) ** 2 + (e["y"] - pos[1]) ** 2)
    return near.get("remaining_energy")


def main():
    out = {"bands": {}}
    for band in BANDS:
        path = ROOT / "results" / f"chain_certify_{band}_20261112.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        logs = {Path(l["log"]).name: l["log"] for l in data["lives"]}
        cache: dict[str, dict[int, dict]] = {}

        def record(name, step):
            if name not in cache:
                cache[name] = {
                    r["step"]: r
                    for r in map(json.loads, Path(logs[name]).read_text(encoding="utf-8").splitlines())
                }
            return cache[name].get(step)

        edges = {}
        for claim in data["chain"]["claims"]:
            if claim["do"] != "forage":
                continue
            rems = []
            for anchor in claim["support"]:
                rec = record(Path(anchor["log"]).name, anchor["step"])
                if rec is None:
                    continue
                value = nearest_remaining(rec)
                if value is not None:
                    rems.append(value)
            if not rems:
                continue
            edges[claim["id"]] = {
                "when": claim["when"],
                "then": claim["then"],
                "support_total": len(claim["support"]),
                "support_with_resource_visible": len(rems),
                "remaining_min": min(rems),
                "remaining_median": statistics.median(rems),
                "remaining_max": max(rems),
                "all_full": all(v == max(rems) for v in rems),
            }

        c3 = data["C3"]
        answered = c3["answered_without_the_edge"]
        correct = c3["correct_without_the_edge"]
        out["bands"][str(band)] = {
            "forage_edges": edges,
            "leave_one_out": {
                "queries": c3["queries"],
                "answered": answered,
                "correct": correct,
                "wrong": answered - correct,
                "abstained": c3["queries"] - answered,
                "correct_rate_of_answered": round(correct / answered, 6) if answered else None,
            },
            "validation": data["C5"]["real"],
        }

    dest = ROOT / "results" / "chain_proxy_probe_20261112.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    for band, block in out["bands"].items():
        print(f"=== band {band}")
        for cid, e in block["forage_edges"].items():
            print(f"  {cid:5s} {'/'.join(e['when']) or '无条件':32s} "
                  f"余量 min {e['remaining_min']:5.1f} 中位 {e['remaining_median']:5.1f} "
                  f"max {e['remaining_max']:5.1f}  n={e['support_with_resource_visible']}"
                  f"/{e['support_total']}")
        lo = block["leave_one_out"]
        print(f"  留一: 查询 {lo['queries']}  仍答 {lo['answered']}  答对 {lo['correct']}  "
              f"答错 {lo['wrong']}  弃权 {lo['abstained']}  "
              f"答对率 {lo['correct_rate_of_answered']:.4%}")
        print(f"  验证: {block['validation']}")
    print("out:", dest)


if __name__ == "__main__":
    sys.exit(main())