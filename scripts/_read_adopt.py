import json
from pathlib import Path
d = json.loads(Path('results/r5c_adoption_newbands_20261114.json').read_text(encoding='utf-8'))
for band, p in d['per_band'].items():
    print('=== band', band, 'base_dead', p['base_dead'], 'base_z', p['base_z'],
          'base_alive', p['base_alive_n'], 'r4x_baseline', p['r4x_chaos_baseline'])
    for arm, a in p['arms'].items():
        print('  %s: dead=%s net=%s Z=%s resc=%s regs=%s regs_z=%s reg_rate=%s ci=%s' % (
            arm, a['dead'], a['net_deaths'], a['z_count'], a['rescued'],
            a['regressed'], a['regs_z'], a['reg_rate'], a['ci95']))