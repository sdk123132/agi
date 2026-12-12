"""Gate registry for 14_鏉′欢鎵挎帴RSI."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from research_lock import ROOT, iso, now, require_owner, save_json

GATES = ROOT / "gates.json"
ORDER = ("C0", "C1", "C2", "C3", "C4", "C5", "C5b", "C6", "C7", "C8")


def load() -> dict:
    return json.loads(GATES.read_text(encoding="utf-8"))


def save(payload: dict) -> None:
    save_json(GATES, payload)


def check(payload: dict, gate: str) -> tuple[bool, str]:
    if gate not in ORDER:
        raise ValueError(f"unknown gate {gate!r}")
    item = payload["gates"][gate]
    predecessor = item.get("predecessor")
    if predecessor:
        pred = payload["gates"][predecessor]
        if pred["status"] != "PASS":
            return False, f"{gate} blocked: predecessor {predecessor}={pred['status']}"
    return True, f"{gate} open (current={item['status']})"


def mark_pass(gate: str, evidence: str, scope: str, token: str) -> dict:
    require_owner(token)
    payload = load()
    ok, reason = check(payload, gate)
    if not ok:
        raise PermissionError(reason)
    payload["gates"][gate].update({
        "status": "PASS",
        "evidence": evidence,
        "scope": scope,
        "updated_at": iso(now()),
    })
    index = ORDER.index(gate)
    if index + 1 < len(ORDER):
        successor = ORDER[index + 1]
        if payload["gates"][successor]["status"].startswith("BLOCKED"):
            payload["gates"][successor]["status"] = "OPEN"
            payload["gates"][successor]["updated_at"] = iso(now())
    save(payload)
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    p_check = sub.add_parser("check")
    p_check.add_argument("--gate", required=True)
    p_pass = sub.add_parser("pass")
    p_pass.add_argument("--gate", required=True)
    p_pass.add_argument("--evidence", required=True)
    p_pass.add_argument("--scope", required=True)
    p_pass.add_argument("--token", required=True)
    args = parser.parse_args(argv)

    payload = load()
    if args.command == "status":
        for gate in ORDER:
            item = payload["gates"][gate]
            print(f"{gate} {item['status']} evidence={item.get('evidence')}")
        return 0
    if args.command == "check":
        ok, reason = check(payload, args.gate)
        print(("PASS " if ok else "BLOCKED ") + reason)
        return 0 if ok else 2
    if args.command == "pass":
        if not Path(args.evidence).exists():
            print(f"REFUSED 鈥?evidence missing: {args.evidence}")
            return 2
        try:
            updated = mark_pass(args.gate, args.evidence, args.scope, args.token)
        except PermissionError as exc:
            print(f"REFUSED 鈥?{exc}")
            return 2
        print(json.dumps(updated["gates"][args.gate], ensure_ascii=False, sort_keys=True))
        return 0
    raise AssertionError("unreachable")


if __name__ == "__main__":
    raise SystemExit(main())
