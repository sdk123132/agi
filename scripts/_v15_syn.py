from pathlib import Path
import json
kg = json.loads((Path('inbox') / 'glm_v15_eh71_kgrid_20261115.json').read_text(encoding='utf-8'))
syn = kg['synthetic']
print('synthetic type', type(syn).__name__)
if isinstance(syn, dict):
    print('keys', list(syn.keys()))
    print('SYN1', json.dumps(syn.get('SYN1'), ensure_ascii=False)[:400])
elif isinstance(syn, list):
    print('len', len(syn))
    for s in syn[:2]:
        print(json.dumps(s, ensure_ascii=False)[:400])