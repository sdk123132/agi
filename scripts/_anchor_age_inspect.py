from pathlib import Path
import re, json
t = (Path('scripts') / 'stage2_anchor_age_patch.py').read_text(encoding='utf-8')
print('=== script head/params ===')
for m in re.finditer(r'^(BAND|def |import|from|OUT|N_|FIT|VAL|TTL|.*argparse.*|.*add_argument.*).*', t, re.M):
    s = m.group(0).strip()
    if len(s) < 95:
        print(s)
print('=== v2 product ===')
j = json.loads((Path('results') / 'stage2_anchor_age_2200040_20261114_v2.json').read_text(encoding='utf-8'))
print('keys', list(j.keys()))
print(json.dumps(j, ensure_ascii=False, indent=1)[:1500])