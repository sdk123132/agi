"""Independent single-writer lock for 14_条件承接RSI."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import uuid

ROOT = Path(__file__).resolve().parents[1]
LOG_DIR = ROOT / "logs" / "automation"
LOCK = LOG_DIR / "round.lock"
STOP = ROOT / "STOP"
STALE_SECONDS = 660


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).astimezone()


def iso(value: dt.datetime) -> str:
    return value.isoformat(timespec="seconds")


def parse_time(value: str) -> dt.datetime:
    parsed = dt.datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=now().tzinfo)
    return parsed


def save_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def read_lock() -> dict | None:
    if not LOCK.exists():
        return None
    try:
        raw = json.loads(LOCK.read_text(encoding="utf-8"))
        timestamp = parse_time(raw["ts"])
        return {
            "token": raw["token"],
            "ts": raw["ts"],
            "pid": raw.get("pid"),
            "age_seconds": (now() - timestamp).total_seconds(),
        }
    except (OSError, KeyError, ValueError, json.JSONDecodeError):
        return {"token": None, "ts": None, "pid": None, "age_seconds": float("inf")}


def create_lock(token: str) -> bool:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(
        {"token": token, "ts": iso(now()), "pid": os.getpid()},
        ensure_ascii=False,
    ) + "\n"
    try:
        fd = os.open(LOCK, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return False
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(payload)
        handle.flush()
        os.fsync(handle.fileno())
    return True


def acquire() -> str | None:
    if STOP.exists():
        print("STOP_FIRE — root STOP exists; refusing to acquire")
        return None
    current = read_lock()
    if current and current["age_seconds"] < STALE_SECONDS:
        print(f"SKIP_FIRE — active lock {current['token']} age={current['age_seconds']:.1f}s")
        return None
    if current is not None:
        stale = LOCK.with_name(f"round.lock.stale.{uuid.uuid4().hex}")
        try:
            os.replace(LOCK, stale)
        except OSError:
            print("SKIP_FIRE — stale lock moved concurrently")
            return None
    token = uuid.uuid4().hex
    if not create_lock(token):
        print("SKIP_FIRE — lock created concurrently")
        return None
    print(f"TOKEN {token}")
    return token


def require_owner(token: str | None) -> None:
    current = read_lock()
    if not token or not current or current["token"] != token:
        raise PermissionError("token does not own the lock")


def heartbeat(token: str) -> None:
    require_owner(token)
    save_json(LOCK, {"token": token, "ts": iso(now()), "pid": os.getpid()})


def release(token: str) -> None:
    require_owner(token)
    LOCK.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    sub.add_parser("acquire")
    p_heart = sub.add_parser("heartbeat")
    p_heart.add_argument("--token", required=True)
    p_release = sub.add_parser("release")
    p_release.add_argument("--token", required=True)
    args = parser.parse_args(argv)

    if args.command == "status":
        current = read_lock()
        if current is None:
            print("IDLE — no lock")
            return 0
        print(json.dumps(current, ensure_ascii=False, sort_keys=True))
        return 0
    if args.command == "acquire":
        return 0 if acquire() else 2
    try:
        if args.command == "heartbeat":
            heartbeat(args.token)
            print("HEARTBEAT_OK")
            return 0
        if args.command == "release":
            release(args.token)
            print("RELEASE_OK")
            return 0
    except PermissionError as exc:
        print(f"REFUSED — {exc}")
        return 2
    raise AssertionError("unreachable")


if __name__ == "__main__":
    raise SystemExit(main())