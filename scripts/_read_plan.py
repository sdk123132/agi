import re
from pathlib import Path
t = Path('inbox/glm_ba_optimal.py').read_text(encoding='utf-8')
i = t.find('def plan_actions')
seg = t[i:i + 4000]
# print lines mentioning sim keys / energy / gained / moves
for ln in seg.splitlines():
    if any(k in ln for k in ['sim[', 'sim =', '"gained"', '"moves"', '"e_end"', '"end_e"',
                             '"energy"', '"survive"', '"alive"', 'return', 'window', 'e_now', 'e_end']):
        print(ln.rstrip()[:100])