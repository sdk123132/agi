import json
from pathlib import Path
d = json.loads(Path('results/headroom_bin_20261114.json').read_text(encoding='utf-8'))
for bk, p in d['per_band'].items():
    print('===', bk, 'verdict', p['verdict'])
    for arm in ['baseline', 'headroom_bin', 'fine_liang']:
        a = p[arm]
        print('  %s: f_err=%s f_cov=%s width=%s claims=%s head_claims=%s' % (
            arm, a['forage_errors'], a['forage_coverage'], a['width'],
            a['n_claims'], a['n_headroom_claims']))
    print('  headroom err_ratio=%s cov_ratio=%s | fine err_ratio=%s' % (
        p['headroom_err_ratio'], p['headroom_cov_ratio'], p['fine_liang_err_ratio']))