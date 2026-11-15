import json
from pathlib import Path
d = json.loads(Path('results/forage_gain_model_20261114.json').read_text(encoding='utf-8'))
for bk, r in d['per_band'].items():
    print('===', bk, 'n_forage', r['n_forage_gained'], 'verdict', r['verdict'])
    print('  counts', r['class_counts'])
    print('  fracs', r['class_fracs'])
    print('  gain', r['gain_quantiles'], 'rem', r['remaining_quantiles'], 'head', r['headroom_quantiles'])