import json
from pathlib import Path
d = json.loads(Path('results/shadow_early_probe_20261114.json').read_text(encoding='utf-8'))
print('n', d['n_budget_locked'], 'preview_alive', d['n_preview_alive'],
      'sim_none', d['n_sim_none'], 'verdict', d['verdict'])
print('probe_energy', d['probe_energy_quantiles'])
for r in d['sample'][:8]:
    print('  seed', r['seed'], 'death', r['death_step'], 'probe', r['probe_step'],
          'energy', r['probe_energy'], 'n_known', r['n_known'],
          'sim_end', r['sim_end_energy'], 'sim_gained', r['sim_gained'],
          'rem', r['rem_sum'], 'deficit', r['deficit'])
# the 2 preview_alive
alive = [r for r in d['sample'] if r['preview_alive']]
print('preview_alive in sample:', [(r['seed'], r['sim_end_energy']) for r in alive])