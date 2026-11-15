"""docs/147 follow-up diagnostic (read-only): where does the registered-artifact drift live?

Writes logs/_drift2.json. Touches nothing under results/.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_registered import collect, MANIFEST  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "logs" / "_drift2.json"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def variants(path: Path, want: str) -> dict:
    raw = path.read_bytes()
    tries = {"raw": raw}
    if b"\r\n" in raw:
        tries["lf"] = raw.replace(b"\r\n", b"\n")
    if b"\r\n" not in raw and b"\n" in raw:
        tries["crlf"] = raw.replace(b"\n", b"\r\n")
    tries["strip_nl"] = raw.rstrip(b"\r\n")
    tries["bs"] = raw.replace(str(ROOT).encode() + b"\\", b"")
    hit = [k for k, v in tries.items() if sha(v) == want]
    return {"size": len(raw), "match_variants": hit,
            "has_crlf": b"\r\n" in raw}


def main() -> int:
    cur = collect()
    rec = json.loads(MANIFEST.read_text(encoding="utf-8"))["frozen"]
    changed = [k for k in rec if k in cur and cur[k] != rec[k]]
    deleted = [k for k in rec if k not in cur]
    added = [k for k in cur if k not in rec]

    by_dir = Counter()
    for k in changed:
        parts = k.split("/")
        by_dir["/".join(parts[:2]) if len(parts) > 1 else parts[0]] += 1
    by_ext = Counter(Path(k).suffix for k in changed)
    days = Counter()
    recent = []
    now = time.time()
    for k in changed:
        p = ROOT / k
        try:
            m = p.stat().st_mtime
        except OSError:
            continue
        days[time.strftime("%Y-%m-%d", time.localtime(m))] += 1
        if now - m < 36 * 3600:
            recent.append([k, time.strftime("%Y-%m-%d %H:%M", time.localtime(m))])

    samples = {}
    for k in changed[:3]:
        samples[k] = variants(ROOT / k, rec[k])

    res = {
        "checked": len(rec),
        "changed": len(changed),
        "deleted": len(deleted),
        "added": len(added),
        "added_list": added[:15],
        "top_dirs": by_dir.most_common(15),
        "ext": by_ext.most_common(8),
        "mtime_days": days.most_common(12),
        "modified_within_36h": len(recent),
        "recent_sample": recent[:10],
        "variant_samples": samples,
        "manifest_mtime": time.strftime("%Y-%m-%d %H:%M",
                                        time.localtime(MANIFEST.stat().st_mtime)),
    }
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("checked", "changed", "deleted", "added",
                                          "modified_within_36h", "mtime_days",
                                          "top_dirs")},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
