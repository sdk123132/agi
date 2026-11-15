from pathlib import Path
import re, json
print('=== v17 products ===')
for p in sorted(Path('inbox').glob('glm_v17*')):
    print(p.name, p.stat().st_size)
for n in ['1328', '1329']:
    print(n, [p.name[:35] for p in Path('docs').glob(n + '_*')])
print('=== analyze keys ===')
ps = list(Path('inbox').glob('glm_v17_analyze*.json'))
if ps:
    j = json.loads(ps[0].read_text(encoding='utf-8'))
    print('keys', list(j.keys()))
    print(json.dumps(j, ensure_ascii=False, indent=1)[:1600])
print('=== device write behavior ===')
for p in sorted(Path('inbox').glob('glm_v17*.py')):
    t = p.read_text(encoding='utf-8')
    w = [m.group(0).strip()[:80] for m in re.finditer(r'.*(write_text|json\.dump\().*', t)]
    print(p.name, w[:3] if w else 'NONE(stdout)')