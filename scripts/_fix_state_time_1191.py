"""One-shot: correct this round's time markers to real clock; diagnose band_cursor."""
import io
import re
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

# --- diagnose: what does the band_cursor line actually look like? ---
for line in text.splitlines():
    if line.startswith("band_cursor"):
        print("DIAG band_cursor line head:", line[:90])
        break
else:
    print("DIAG: no line starts with 'band_cursor'")

EDITS = [
    ("last_run: 2026-11-14 04:1x–04:2x（**手稿轮**",
     "last_run: 2026-11-14 04:04–04:0x（**手稿轮**"),
    ("next_chain: **⇒ 2026-11-14 04:2x（docs/1190/1191）：",
     "next_chain: **⇒ 2026-11-14 04:0x（docs/1190/1191）："),
]
for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)
F.write_text(text, encoding="utf-8")
print("OK: time markers corrected to real clock (round started 04:04:42, patched ~04:07)")

t2 = F.read_text(encoding="utf-8")
m = re.search(r"^docs_cursor:\s*(\d+)", t2, re.M)
print("cursor:", m.group(1) if m else "?")
m = re.search(r"band_cursor[:：]\s*(\d+)", t2)
print("band_cursor:", m.group(1) if m else "NOT MATCHED")
m = re.search(r"^running:\s*(\S+)", t2, re.M)
print("running:", m.group(1) if m else "?")
print("has_1191:", "1191" in t2)