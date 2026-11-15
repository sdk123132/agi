import json
from pathlib import Path
d = json.loads(Path('results/regsz_diag_20261114.json').read_text(encoding='utf-8'))
for band, p in d['per_band'].items():
    print('=== band', band, 'R4x regs_z', p['n_regs_z_R4x'])
    for r in p['regs_z_R4x']:
        print('  R4x %s/%s death@%s div@%s hits=%s direct=%s' % (
            r['family'], r['seed'], r['death_step'], r['first_divergence_step'],
            r['n_hits'], r['hit_directly_flag_triggered']))
        for h in r['hits'][:3]:
            print('    hit@%s act=%s ihz=%s snap=%s guard=%s fb=%s' % (
                h['t'], h['act'], h['ihz'], h['is_snap'], h['is_guard'], h['is_fallback']))