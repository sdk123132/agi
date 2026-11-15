"""One-off: planning step counts use stride_plan, movement keeps stride."""
import io
import re

p = "scripts/curiosity_exploration.py"
s = io.open(p, encoding="utf-8").read()
pat = r"math\.ceil\(([^)]*)/ self\.stride\)"
n = len(re.findall(pat, s))
s = re.sub(pat, r"math.ceil(\1/ self.stride_plan)", s)
io.open(p, "w", encoding="utf-8", newline="\n").write(s)
print("replaced", n, "| stride_plan occurrences", s.count("stride_plan"))
