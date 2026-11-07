"""docs/264: complete the adoption-card triage with a format-aware parser.

The package mixes three formats:
  - bullet status lines:  "- **卡 1（P2 卫生修复）**：..." and grouped "卡 2/3/4/7"
  - section cards:        "### 卡 33（P0 候选，新增）combo_mp ..."
  - change cards:         "#### 变更卡 A|..."

This parser walks all three, attaches the body text to every card number it names,
and classifies by evidence type. Output keeps per-card provenance so coverage is
auditable rather than asserted.

output: results/adoption_triage_v2_20261107.json
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "algo_lab" / "docs" / "AL19_ADOPTION_PACKAGE_v3.md"
OUT = ROOT / "results" / "adoption_triage_v2_20261107.json"

BULLET = re.compile(r"^-\s*\*\*卡\s*([\d/\u3001,\s]+?)\s*(?:（[^）]*）)?\*\*\s*[:：]?(.*)$")
SECTION = re.compile(r"^#{3,4}\s*卡\s*(\d+)")

MARKERS = {
    "engine_lives": ["引擎命", "命级", "逐命", "lives", "× 80", "× 32", "× 64", "局/格"],
    "simulation": ["纯模拟", "万次模拟", "零引擎命", "模拟级"],
    "theory": ["理论", "定理", "公式", "证明"],
    "lab_band": ["911", "974", "590", "910"],
}
# status already settled by mainline replication (docs/250-262)
SETTLED = {
    33: "replicated -> FAILED (docs/251)",
    35: "replicated -> PASSED (docs/256/258, card docs/262)",
    36: "consumed by mainline (docs/244/250), one correction logged",
}


def card_numbers(token: str) -> list[int]:
    out = []
    for part in re.split(r"[/\u3001,\s]+", token):
        part = part.strip()
        if part.isdigit():
            n = int(part)
            if 1 <= n <= 44:
                out.append(n)
    return out


def main() -> int:
    lines = DOC.read_text(encoding="utf-8").splitlines()
    bodies: dict[int, list[str]] = {}
    i = 0
    while i < len(lines):
        line = lines[i]
        nums: list[int] = []
        m_sec = SECTION.match(line)
        m_bul = BULLET.match(line)
        if m_sec:
            nums = [int(m_sec.group(1))]
            j = i + 1
            body = [line]
            while j < len(lines) and not lines[j].startswith("#"):
                body.append(lines[j])
                j += 1
            for n in nums:
                bodies.setdefault(n, []).extend(body)
            i = j
            continue
        if m_bul:
            nums = card_numbers(m_bul.group(1))
            j = i + 1
            body = [line]
            while j < len(lines) and lines[j].startswith(("  ", "\t")):
                body.append(lines[j])
                j += 1
            for n in nums:
                bodies.setdefault(n, []).extend(body)
            i = j
            continue
        i += 1

    cards = []
    for n in range(1, 45):
        body = "\n".join(bodies.get(n, []))
        flags = {k: any(mk in body for mk in v) for k, v in MARKERS.items()}
        if n in SETTLED:
            risk = SETTLED[n]
        elif flags["engine_lives"] and not flags["simulation"]:
            risk = "high: lab-band engine lives, no mainline replication"
        elif flags["simulation"] or flags["theory"]:
            risk = "low: no engine lives"
        elif body:
            risk = "unknown: evidence type not stated in the entry"
        else:
            risk = "not found by parser"
        cards.append({"card": n, "found": bool(body),
                      "chars": len(body), "flags": flags, "risk": risk})

    found = [c for c in cards if c["found"]]
    high = [c for c in cards if c["risk"].startswith("high")]
    payload = {
        "source": str(DOC.relative_to(ROOT)),
        "coverage": {"cards": 44, "found": len(found)},
        "counts": {
            "high": len(high),
            "low": sum(1 for c in cards if c["risk"].startswith("low")),
            "unknown": sum(1 for c in cards if c["risk"].startswith("unknown")),
            "settled": len(SETTLED),
            "not_found": sum(1 for c in cards if not c["found"]),
        },
        "high_risk": [c["card"] for c in high],
        "cards": cards,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("coverage", payload["coverage"], payload["counts"])
    print("high risk cards:", payload["high_risk"])
    missing = [c["card"] for c in cards if not c["found"]]
    print("not found:", missing)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
