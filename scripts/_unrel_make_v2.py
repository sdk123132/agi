from pathlib import Path

R = Path(__file__).resolve().parents[1]
s = (R / "scripts" / "unrel_decoupling_recheck.py").read_text(encoding="utf-8")
s = s.replace("unrel_decoupling_recheck_1403.json", "unrel_decoupling_recheck_1403_v2.json")
(R / "scripts" / "_unrel_v2.py").write_text(s, encoding="utf-8")
print("v2 copy written")