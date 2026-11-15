from pathlib import Path

R = Path(__file__).resolve().parents[1]
s = (R / "scripts" / "v3_material_citation_audit.py").read_text(encoding="utf-8")
s = s.replace("v3_material_citation_audit_1405.json", "v3_material_citation_audit_1405_v2.json")
(R / "scripts" / "_v3audit_v2.py").write_text(s, encoding="utf-8")
print("v2 copy written")