"""docs/263: triage the adoption package by evidence type.

Only cards whose evidence is engine lives on lab bands are exposed to the failure
mode that killed combo_mp (lab two-band agreement, mainline band reversed). Theory
and pure-simulation cards are not exposed the same way.

Reads AL19_ADOPTION_PACKAGE_v3.md; writes one table.

output: results/adoption_triage_20261107.json
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "algo_lab" / "docs" / "AL19_ADOPTION_PACKAGE_v3.md"
OUT = ROOT / "results" / "adoption_triage_20261107.json"

CARD_RE = re.compile(r"^#{3,4}\s*卡\s*(\d+)[^\n]*$", re.M)

MARKERS = {
    "engine_lives": ["引擎命", "命级", "逐命", "lives", "局/带", "× 80", "× 32", "× 64"],
    "simulation": ["纯模拟", "模拟级", "万次模拟", "零引擎命"],
    "theory": ["理论", "定理", "公式", "证明"],
    "lab_band": ["911", "974", "590", "910", "带号", "band"],
    "mainline_done": ["docs/250", "docs/251", "docs/256", "docs/258", "docs/262", "主线已复现"],
}


def main() -> int:
    text = DOC.read_text(encoding="utf-8")
    hits = [(int(m.group(1)), m.start(), m.group(0).strip()) for m in CARD_RE.finditer(text)]
    cards = []
    for i, (num, start, title) in enumerate(hits):
        end = hits[i + 1][1] if i + 1 < len(hits) else len(text)
        body = text[start:end]
        flags = {k: any(mk in body for mk in v) for k, v in MARKERS.items()}
        if flags["engine_lives"] and not flags["mainline_done"]:
            risk = "high (lab-band engine lives, no mainline replication)"
        elif flags["simulation"] or flags["theory"]:
            risk = "low (no engine lives)"
        else:
            risk = "unknown (evidence type not detected)"
        cards.append({"card": num, "title": title.lstrip("# ").strip()[:90],
                      "flags": flags, "risk": risk})

    high = [c for c in cards if c["risk"].startswith("high")]
    payload = {
        "source": str(DOC.relative_to(ROOT)),
        "cards_found": len(cards),
        "high_risk": [{"card": c["card"], "title": c["title"]} for c in high],
        "counts": {
            "high": len(high),
            "low": sum(1 for c in cards if c["risk"].startswith("low")),
            "unknown": sum(1 for c in cards if c["risk"].startswith("unknown")),
        },
        "cards": cards,
        "note": ("classification is keyword-based on each card's section; it ranks "
                 "what to replicate first, it does not judge correctness"),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("cards", len(cards), payload["counts"])
    for c in high:
        print(f"  HIGH card {c['card']:>2}: {c['title'][:70]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
