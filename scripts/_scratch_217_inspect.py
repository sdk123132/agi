import json

d = json.load(open('results/uv5_injection_allcond_20261107.json', encoding='utf-8'))
print('Q3', d['Q3'])
print('Q4', d['Q4'])
print('scale', d['scale'])
print('failures:')
for r in d['rows']:
    if not r['q3_detected_rolled_back_and_r4']:
        keys = ('condition', 'seed', 'injection_rejected', 'n_rejects_injection',
                'steps_inj', 'steps_sham', 'n_events_inj', 'n_events_sham',
                'protocol_mismatch', 'q4_digest_equal_to_sham')
        print({k: r[k] for k in keys})
print('by condition:')
conds = {}
for r in d['rows']:
    c = conds.setdefault(r['condition'], [0, 0, [], []])
    c[0] += 1
    c[3].append(r['steps_inj'])
    if r['q3_detected_rolled_back_and_r4']:
        c[1] += 1
    else:
        c[2].append(r['seed'])
for k, (n, ok, bad, steps) in conds.items():
    print('  ', k, ok, '/', n, 'bad=', bad, 'steps=', steps)
