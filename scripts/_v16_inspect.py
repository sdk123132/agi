from pathlib import Path
import re
print('=== out dir ===')
d = Path('inbox/glm_v16_nfb_out_20261115')
for p in sorted(d.glob('*')):
    print(p.name, p.stat().st_size)
print('=== enum write behavior ===')
t = (Path('inbox') / 'glm_v16_nfb_enum.py').read_text(encoding='utf-8')
for m in re.finditer(r'.*(write_text|json\.dump\(|OUT|open\([^)]*["\']w|__main__|def main).*', t):
    s = m.group(0).strip()
    if len(s) < 95:
        print(s)
print('=== enum console KEY/verdict lines ===')
c = (Path('inbox') / 'glm_v16_nfb_out_20261115_console.txt').read_text(encoding='utf-8')
for l in c.split('\n'):
    if any(x in l for x in ['CE-', 'PASS', 'FAIL', '8/8', 'EXPECT', '翻转', 'flip', '3219', '75000']):
        print(l[:160])