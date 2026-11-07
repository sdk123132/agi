import json
from collections import defaultdict

d = json.load(open('results/uv5_ablate_gate_20261107.json', encoding='utf-8'))
rows = d['rows']
by = defaultdict(list)
for r in rows:
    by[r['condition']].append(r)
print('condition            v011  uv4v2  gate  nogate   (of 80)')
for c, rs in by.items():
    print(f'{c:20s} ' + ' '.join(f'{sum(r[a] for r in rs):5d}'
                                 for a in ('v011', 'uv4v2', 'uv5_gate', 'uv5_nogate')))
# how many units where at least one arm survives
n_any = sum(1 for r in rows if any(r[a] for a in ('v011', 'uv4v2', 'uv5_gate', 'uv5_nogate')))
print('units with >=1 survivor:', n_any, '/', len(rows))
print('units where gate changes outcome vs nogate:',
      sum(1 for r in rows if r['uv5_gate'] != r['uv5_nogate']))
print('  of those, gate turns death->survival:',
      sum(1 for r in rows if r['uv5_gate'] == 1 and r['uv5_nogate'] == 0),
      '| survival->death:', sum(1 for r in rows if r['uv5_gate'] == 0 and r['uv5_nogate'] == 1))
