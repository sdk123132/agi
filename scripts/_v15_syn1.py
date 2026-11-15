from pathlib import Path
import json
kg = json.loads((Path('inbox') / 'glm_v15_eh71_kgrid_20261115.json').read_text(encoding='utf-8'))
s = kg['synthetic']['SYN1_square4_hit']
print(json.dumps(s, ensure_ascii=False, indent=1)[:600])