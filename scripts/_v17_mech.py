from pathlib import Path
import json
j = json.loads((Path('inbox') / 'glm_v17_analyze_20261115.json').read_text(encoding='utf-8'))
print('=== mechanism_ctour ===')
print(json.dumps(j['mechanism_ctour'], ensure_ascii=False)[:500])
print('=== ctour_vs_u2_boot ===')
print(json.dumps(j['ctour_vs_u2_boot'], ensure_ascii=False)[:300])
print('=== residual ===')
print(json.dumps(j['residual'], ensure_ascii=False)[:400])
print('=== per-life structure ===')
b = json.loads((Path('inbox') / 'glm_v17_ctour_20261115.json').read_text(encoding='utf-8'))
print('type', type(b).__name__)
if isinstance(b, dict):
    ks = [k for k in b if k.isdigit()]
    print('digit keys', len(ks), 'non-digit', [k for k in b if not k.isdigit()][:3])
    print('row0', json.dumps(b[ks[0]], ensure_ascii=False)[:250])