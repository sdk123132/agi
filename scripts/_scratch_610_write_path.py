"""docs/610: exercise the v1 adoption/write path without touching configs/.

Loads the smoke result, forces the adopt flag on one family in memory, and asks
self_loop.adopt(..., dry=True) for the v11 payload it *would* write.  Prints the
family entry and the provenance block; writes nothing.
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import scripts.self_loop as loop                      # noqa: E402


class Args:
    train = 0
    val = 0


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        ROOT, "results", "selfloop_v1_20261109_192231.json")
    out = json.load(open(path, encoding="utf-8"))
    out["families"]["sparse_mid6"]["adopt"] = True        # in-memory only
    out["families"]["sparse_mid6"]["winner"] = "rate"
    changed, payload = loop.adopt(out, Args, path, dry=True)
    print(json.dumps({"changed": changed,
                      "entry": payload["per_family"]["sparse_mid6"],
                      "provenance": payload["provenance"]},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
