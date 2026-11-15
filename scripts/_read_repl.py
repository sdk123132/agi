import json
from pathlib import Path
d = json.loads(Path('results/headroom_noseal_replicate_20261114.json').read_text(encoding='utf-8'))
for band, p in d['per_band'].items():
    print('=== band', band, 'verdict', p['verdict'], 'full_base_err', p['full_baseline_err'],
          'ceiling', p['ceiling'], 'cov_ok', p['noseal_cov_ok'], 'err_ok', p['noseal_err_ok'])
    for arm, a in p['arms'].items():
        print('  %s: f_err=%s f_cov=%s width=%s claims=%s' % (
            arm, a['forage_errors'], a['forage_coverage'], a['width'], a['n_claims']))