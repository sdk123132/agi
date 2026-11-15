from pathlib import Path
import json
j = json.loads((Path('inbox/glm_v16_nfb_out_20261115') / 'glm_v16_enum_20261115.json').read_text(encoding='utf-8'))
print('=== expectation_verdicts ===')
print(json.dumps(j['expectation_verdicts'], ensure_ascii=False, indent=1))
print('=== CE1 ===', {k: j['CE1_ulp'][k] for k in ['n_evals', 'n_straddle', 'straddle_rate', 'tol_1e9_flips']})
print('=== CE8b hash seed ===')
print(json.dumps(j.get('CE8b_hash_seed'), ensure_ascii=False)[:300])
print('elapsed', j['elapsed_s'])