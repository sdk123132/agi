"""docs/375 helper: route the planner's entity-energy reads through _rem_of().

Only `min(m["rem"], ...)` gain expressions are touched; the recorded value, the
depletion checks and the state updates are left alone (bucketing those would break
the depleted logic).
"""
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "scripts" / "curiosity_exploration.py"
t = P.read_text(encoding="utf-8")
needle = 'min(m["rem"],'
n = t.count(needle)
t = t.replace(needle, "min(self._rem_of(m),")
P.write_text(t, encoding="utf-8")
print("replaced", n)
