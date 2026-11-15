import json
from pathlib import Path
d = json.loads(Path('results/seal_maxwidth_20261114.json').read_text(encoding='utf-8'))
for bk, p in d['per_band'].items():
    print('===', bk, 'verdict', p['verdict'])
    for arm, a in p['arms'].items():
        print('  %s: f_err=%s f_cov=%s total_err=%s width=%s claims=%s carves=%s' % (
            arm, a['forage_errors'], a['forage_coverage'], a['errors'],
            a['width'], a['n_claims'], a['n_seal_carves']))