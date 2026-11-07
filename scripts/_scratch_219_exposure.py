import json
from collections import Counter

d = json.load(open('results/uv5_injection_tinject_20261107.json', encoding='utf-8'))
rows = d['rows']
for t in (80, 30):
    rs = [r for r in rows if r['t_inject'] == t and r['injection_fired']]
    exp = sorted(r['steps_inj'] - t for r in rs)
    print(f't_inject={t}: fired={len(rs)}  exposure(after inj) min={exp[0]} p25={exp[len(exp)//4]} '
          f'median={exp[len(exp)//2]} max={exp[-1]}')
    print('   exposure<5:', sum(1 for e in exp if e < 5), ' <10:', sum(1 for e in exp if e < 10))
    c = Counter()
    for r in rs:
        c[r['condition']] += 1
    tiny = [(r['condition'], r['seed'], r['steps_inj'] - t) for r in rs if r['steps_inj'] - t < 5]
    print('   tiny:', tiny)
print('A_80', d['A_80']['shortest_fired_life'], d['A_80']['longest_unfired_life'])
print('B_30', d['B_30']['shortest_fired_life'], d['B_30']['longest_unfired_life'])
print('C4', d['C4_replication'])
print('q4_vs_bare armB:', sum(1 for r in rows if r['t_inject'] == 30 and r['q4_vs_bare']),
      '/', sum(1 for r in rows if r['t_inject'] == 30))
