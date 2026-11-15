import re
from pathlib import Path
t = Path('src/viability_agi/chain/predicates.py').read_text(encoding='utf-8')
print('oil predicates:', re.findall(r'"油[^"]+"', t))
print('liang predicates:', re.findall(r'"粮余[^"]+"', t))
for n in ['1270', '1271']:
    print(n, [p.name[:38] for p in Path('docs').glob(n + '_*')])
print('dst', Path('results/headroom_bin_20261114.json').exists())
t2 = Path('scripts/fine_grain_bin_experiment.py').read_text(encoding='utf-8')
m = re.search(r'FINE_CUTS.*?FINE_VOCAB\s*=.*', t2, re.S)
print('inject pattern:', m.group(0)[:300] if m else 'NA')