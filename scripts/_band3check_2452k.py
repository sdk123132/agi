"""Band three-check for candidate segment 2452000-2457999 (two bands x 2700 lives).

Precise band-declaration patterns only (avoids float-substring false hits).
Read-only: scans results/logs/docs/configs/auto-state, writes nothing.
"""
from __future__ import annotations

import glob
import io
import os
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

PATS = [
    r"245[2-7]000\s*[-\u2013]\s*245[2-7]999",
    r'"band"\s*:\s*245[2-7]000',
    r'"band_start"\s*:\s*245[2-7]000',
    r"band\s*=\s*245[2-7]000",
    r"BAND\s*=\s*2_?45[2-7]_?000",
    r"seed\s*[=:]\s*245[2-7]0\d\d\b",
    r"245[2-7]000/245[2-7]000",
]

hits = []
for root in ("results", "logs", "docs", "configs", "registered_configs"):
    for f in glob.glob(root + "/**/*", recursive=True):
        if not os.path.isfile(f) or os.path.getsize(f) > 60_000_000:
            continue
        try:
            t = open(f, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for p in PATS:
            m = re.search(p, t)
            if m:
                hits.append((f, m.group(0)[:50]))
                break

print("precise band-declaration hits:", len(hits))
for f, s in hits[:20]:
    print("  ", f, "|", s)

t = open("auto-state-agi.md", encoding="utf-8").read()
ah = []
for p in PATS:
    for m in re.finditer(p, t):
        ah.append(m.group(0)[:60])
print("auto-state hits:", len(ah))
for s in ah[:10]:
    print("  ", s)

print("VERDICT:", "FREE" if not hits and not ah else "OCCUPIED_OR_DECLARE")