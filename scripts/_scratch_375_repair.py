"""docs/375 repair: _rem_of was inserted inside __init__, which orphaned the rest of
__init__ (attributes like forage_est stopped being set). Move it to class level.
"""
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "scripts" / "curiosity_exploration.py"
lines = P.read_text(encoding="utf-8").splitlines(keepends=True)

start = next(i for i, l in enumerate(lines) if l.strip().startswith("def _rem_of("))
end = start
while end < len(lines) and not (lines[end].rstrip().endswith("return (level + 0.5) * meal")):
    end += 1
block = lines[start:end + 1]
# drop the blank line that follows, if any
del lines[start:end + 1]
if start < len(lines) and lines[start].strip() == "":
    del lines[start]

block = [l if l.endswith("\n") else l + "\n" for l in block]
block.append("\n")

anchor = next(i for i, l in enumerate(lines) if l.startswith("    def reset(self"))
lines[anchor:anchor] = block

P.write_text("".join(lines), encoding="utf-8")
print("moved _rem_of to line", anchor + 1)
