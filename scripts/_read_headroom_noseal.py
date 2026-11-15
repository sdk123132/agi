import json
from pathlib import Path
d = json.loads(Path('results/headroom_noseal_20261114.json').read_text(encoding='utf-8'))
for bk, p in d['per_band'].items():
    print('===', bk, 'verdict', p['verdict'])
    for arm in ['headroom_seal', 'headroom_noseal', 'full_noseal']:
        a = p[arm]
        print('  %s: f_err=%s f_cov=%s width=%s claims=%s carves=%s' % (
            arm, a['forage_errors'], a['forage_coverage'], a['width'],
            a['n_claims'], a['n_seal_carves']))
    print('  noseal cov_ratio=%s err_ratio=%s' % (p['noseal_cov_ratio'], p['noseal_err_ratio']))