import json
from pathlib import Path
from collections import Counter

d = json.loads(Path('results/stage7_split_diag_20261114.json').read_text(encoding='utf-8'))
# propose_log_sample only has 30; need full log — re-run analysis from product if full not stored
pl = d['propose_log_sample']
print('NOTE: product stores only sample (30). high_err stats from full run:')
print('high_err:', d['high_err_propose'])
print('all_forage:', d['all_forage'])
print('val_err_by_claim:', d['val_err_by_claim'])
# The key: high_err n=2343, split=65, widen_only=5 => 2273 no-candidate.
# liang_in_seps=13 means 粮余 rarely a separator. liang_cut_lost=0 means when
# 粮余 IS a separator it never loses cut competition. So the issue is 粮余
# rarely qualifies as separator (cut=0 most times).
print()
print('Interpretation:')
he = d['high_err_propose']
n = he['n']
no_cand = n - he['split'] - he['widen_only']
print(f'  high-error counterexamples: {n}')
print(f'  split: {he["split"]} ({he["split"]/n:.1%})')
print(f'  widen_only: {he["widen_only"]} ({he["widen_only"]/n:.1%})')
print(f'  NO candidate (dropped): {no_cand} ({no_cand/n:.1%})')
print(f'  粮余 in separators: {he["liang_in_seps"]} ({he["liang_in_seps"]/n:.1%})')
print(f'  粮余 cut lost: {he["liang_cut_lost"]}')
print(f'  nearest!=consumed: {he["rem_mismatch"]} ({he["rem_mismatch"]/n:.1%})')