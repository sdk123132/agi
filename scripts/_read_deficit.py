import json
from pathlib import Path
j = json.loads(Path('inbox/glm_t3_deficit_20261114.json').read_text(encoding='utf-8'))
print('type', type(j).__name__)
if isinstance(j, dict):
    ks = [k for k in j.keys() if not k.startswith('_')]
    print('n_seed_keys', len(ks), 'meta_keys', [k for k in j if k.startswith('_')])
    s = ks[0]
    print('sample seed', s, 'value:', json.dumps(j[s], ensure_ascii=False)[:600])
    if '_meta' in j:
        print('_meta:', json.dumps(j['_meta'], ensure_ascii=False)[:400])