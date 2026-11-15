"""Read-only opener: print live-state key fields (truncated) for round selection."""
import io
import re
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
t = (ROOT / "auto-state-agi.md").read_text(encoding="utf-8")

def field(name, n=200):
    m = re.search(r"^" + name + r":\s*(.*)$", t, re.M)
    return (m.group(1)[:n] if m else "<missing>")

for k in ["docs_cursor", "running", "round_line", "no_progress_streak"]:
    print(k, "=", field(k, 120))
print("--- resources ---")
print(field("resources", 400))
print("--- next_algorithm (head 1800) ---")
print(field("next_algorithm", 1800))
print("--- next_chain (head 1800) ---")
print(field("next_chain", 1800))
print("--- blocking (head 600) ---")
print(field("blocking", 600))
print("--- inbox recent files ---")
inbox = ROOT / "inbox"
items = sorted(inbox.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)[:8]
import datetime
for p in items:
    mt = datetime.datetime.fromtimestamp(p.stat().st_mtime).strftime("%m-%d %H:%M")
    print(mt, p.name)