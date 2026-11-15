import json
from pathlib import Path

d = json.loads(Path('results/stage7_overfit_diag_20261113.json').read_text(encoding='utf-8'))
claims = d['claims']
print('=== all claims (sorted by val_errors) ===')
for c in sorted(claims, key=lambda x: -x.get('val_errors', 0)):
    cid = c['id']
    err = c.get('val_errors', 0)
    cov = c.get('val_coverage', 0)
    sup = c.get('support', 0)
    w = c.get('width', 0)
    when = c.get('when')
    lo = c.get('energy_lo')
    hi = c.get('energy_hi')
    print(f"{cid:6} err={err:5} cov={cov:5} sup={sup:4} w={w:6} when={when} E[{lo},{hi}]")
print('=== reproduced_score ===', d['reproduced_score'])
print('=== by_action ===', d['by_action'])
# forage claims only
print('=== forage claims with 粮余 vs without ===')
for c in claims:
    if c.get('do') != 'forage':
        continue
    has_liang = any('粮余' in w for w in c.get('when', []))
    print(f"{c['id']:6} 粮余={has_liang} err={c.get('val_errors',0):5} sup={c.get('support',0):4} when={c.get('when')}")