from pathlib import Path
import re, json
t = (Path('inbox') / 'glm_v15_verify_cert.py').read_text(encoding='utf-8')
print('=== verify_cert inputs ===')
for m in re.finditer(r'.*(read_text|json\.load|SRC|IN_|STREAMS|KGRID|load).*', t):
    s = m.group(0).strip()
    if len(s) < 100 and ('json' in s or 'read' in s or 'SRC' in s or 'IN_' in s or 'load' in s):
        print(s)
print('=== streams json keys ===')
j = json.loads((Path('inbox') / 'glm_v15_eh71_streams_20261115.json').read_text(encoding='utf-8'))
print(type(j).__name__, list(j.keys())[:10] if isinstance(j, dict) else len(j))
print('=== kgrid json keys ===')
k = json.loads((Path('inbox') / 'glm_v15_eh71_kgrid_20261115.json').read_text(encoding='utf-8'))
print(type(k).__name__, list(k.keys())[:12] if isinstance(k, dict) else len(k))