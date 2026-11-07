"""docs/223 read-only audit: recompute docs/222's numbers from the stored rows and
break the gate effect down by condition. No lives are run here.
"""
import json
from collections import defaultdict

import numpy as np


def boot(d, n=20000, seed=20261107):
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(n, len(d)))
    m = d[idx].mean(axis=1)
    return float(d.mean()), (float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975)))


d = json.load(open('results/uv5_ablate_gate_20261107.json', encoding='utf-8'))
rows = d['rows']
print('units', len(rows), 'lives', len(rows) * 4)
counts = {c: sum(r[c] for r in rows) for c in ('v011', 'uv4v2', 'uv5_gate', 'uv5_nogate')}
print('recomputed counts', counts, '| stored', d['counts'], '| match',
      counts == {k: v for k, v in d['counts'].items()})

for a, b in (('uv5_gate', 'v011'), ('uv5_gate', 'uv5_nogate'),
             ('uv5_nogate', 'v011'), ('uv5_nogate', 'uv4v2')):
    arr = np.array([r[a] - r[b] for r in rows], dtype=float)
    m, ci = boot(arr)
    print(f'{a:10s} - {b:10s} {m:+.4f} CI[{ci[0]:+.4f},{ci[1]:+.4f}]')

total = np.mean([r['uv5_gate'] - r['v011'] for r in rows])
gate = np.mean([r['uv5_gate'] - r['uv5_nogate'] for r in rows])
selfm = np.mean([r['uv5_nogate'] - r['v011'] for r in rows])
print('total', round(total, 4), 'gate', round(gate, 4), 'self', round(selfm, 4),
      'gate share', round(gate / total, 4))

print('\nper condition (n=80 each):')
by = defaultdict(list)
for r in rows:
    by[r['condition']].append(r)
for c, rs in by.items():
    g = np.mean([r['uv5_gate'] - r['uv5_nogate'] for r in rs])
    s = np.mean([r['uv5_nogate'] - r['v011'] for r in rs])
    t = np.mean([r['uv5_gate'] - r['v011'] for r in rs])
    gci = boot(np.array([r['uv5_gate'] - r['uv5_nogate'] for r in rs], dtype=float))[1]
    print(f'  {c:18s} total={t:+.4f} gate={g:+.4f} CI[{gci[0]:+.4f},{gci[1]:+.4f}] self={s:+.4f}')

print('\nidentity mismatch count:', d['A3_identity_uv5nolate_vs_uv4v2'])
print('R1:', d['R1_reproduction'])
print('engine:', d['engine_binding'])
