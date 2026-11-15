from pathlib import Path
import re
print('=== v15 products ===')
for p in sorted(Path('inbox').glob('glm_v15*')):
    print(p.name, p.stat().st_size)
for n in ['1320', '1321']:
    print(n, [p.name[:35] for p in Path('docs').glob(n + '_*')])
print('=== scripts write behavior ===')
for p in sorted(Path('inbox').glob('glm_v15*.py')):
    t = p.read_text(encoding='utf-8')
    writes = []
    for m in re.finditer(r'.*(write_text|json\.dump\(|np\.save|open\([^)]*["\']w).*', t):
        writes.append(m.group(0).strip()[:90])
    print(p.name, 'writes:', writes[:5] if writes else 'NONE(stdout only)')
print('=== KEY line counts in stdout products ===')
for p in sorted(Path('inbox').glob('glm_v15*out*.txt')):
    t = p.read_text(encoding='utf-8')
    keys = [l for l in t.split('\n') if l.startswith('KEY')]
    print(p.name, 'KEY lines', len(keys))