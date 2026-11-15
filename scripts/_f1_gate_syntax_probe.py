"""One-off: inspect detector token/domain support before authoring a criterion schema."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
s = (ROOT / "inbox" / "glm_h8_criterion_detector.py").read_text(encoding="utf-8")
i = s.find("def tokenize")
print(s[i:i + 900])
print("=== domain kinds ===")
print(sorted(set(re.findall(r'kind["\']?\s*==\s*["\'](\w+)["\']', s))))
print("=== comparison ops ===")
print(sorted(set(re.findall(r'["\'](!=|>=|<=|==|>|<)["\']', s))))
print("=== verdict labels ===")
print(sorted(set(re.findall(r'["\'](healthy_reachable|tautology_always_true|unreachable_always_false|undecidable_out_of_scope)["\']', s))))