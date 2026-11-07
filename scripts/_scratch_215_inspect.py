import json

d = json.load(open('results/q4_diff_20261107.json', encoding='utf-8'))
for r in d['cases']:
    ch = r['diff'].get('changed_fields') or []
    n = r['diff'].get('n_changed')
    keys = [k for k in ('attempt_log', '_n_log_seen', '_rls_state', 't', 'census') if k in ch]
    print(r['condition'], r['seed'], 'equal=', r['digest_equal'], 'n_changed=', n, 'keys=', keys)
    print('   first12:', ch[:12])
