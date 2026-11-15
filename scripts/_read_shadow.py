import json
from pathlib import Path
d = json.loads(Path('results/shadow_budget_probe_20261114.json').read_text(encoding='utf-8'))
print('n', d['n_budget_locked'], 'preview_alive', d['n_preview_alive'], 'verdict', d['verdict'])
s = d['sample']
n_known0 = sum(1 for r in s if r['n_known'] == 0)
sim_none = sum(1 for r in s if r['sim_end_energy'] is None)
sim_vals = [r['sim_end_energy'] for r in s if r['sim_end_energy'] is not None]
print('sample n', len(s), 'n_known0', n_known0, 'sim_none', sim_none)
print('sim_end vals', sorted(sim_vals)[:20])
for r in s[:6]:
    print('  seed', r['seed'], 'death', r['death_step'], 'probe', r['probe_step'],
          'n_known', r['n_known'], 'sim_end', r['sim_end_energy'], 'sim_gained', r['sim_gained'])