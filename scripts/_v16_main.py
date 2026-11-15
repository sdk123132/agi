from pathlib import Path
import re
t = (Path('inbox') / 'glm_v16_nfb_enum.py').read_text(encoding='utf-8')
i = t.find('def main')
seg = t[i:]
# tail of main
print('=== main tail ===')
print(seg[-700:])
print('=== seedworker / subprocess refs ===')
for m in re.finditer(r'.*(seedworker|subprocess|PYTHONHASHSEED|Popen|run\().*', t):
    s = m.group(0).strip()
    if len(s) < 100:
        print(s)