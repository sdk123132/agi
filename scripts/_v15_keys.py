from pathlib import Path
for nm in ['glm_v15_recon_out_20261115.txt', 'glm_v15_kgrid_out_20261115.txt', 'glm_v15_verify_out_20261115.txt']:
    print('===', nm, '===')
    t = (Path('inbox') / nm).read_text(encoding='utf-8')
    for l in t.split('\n'):
        if l.startswith('KEY'):
            print(l[:170])