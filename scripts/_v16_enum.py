from pathlib import Path
import json, re
j = json.loads((Path('inbox/glm_v16_nfb_out_20261115') / 'glm_v16_enum_20261115.json').read_text(encoding='utf-8'))
print('enum keys', list(j.keys()))
print(json.dumps(j, ensure_ascii=False, indent=1)[:1800])
print('=== OUT definition in enum ===')
t = (Path('inbox') / 'glm_v16_nfb_enum.py').read_text(encoding='utf-8')
i = t.find('OUT =')
print(t[i:i+120])
# how main uses OUT (global?)
print('=== main head ===')
i = t.find('def main')
print(t[i:i+300])