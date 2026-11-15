from pathlib import Path
import re
t = (Path('scripts') / 'stage2_anchor_age_patch.py').read_text(encoding='utf-8')
i = t.find('def main')
print('=== main ===')
print(t[i:i+1400])
print('=== worker ===')
i = t.find('def worker')
print(t[i:i+300])
print('=== run_v06_age head ===')
i = t.find('def run_v06_age')
print(t[i:i+500])
import sys
sys.path.insert(0, 'scripts'); sys.path.insert(0, 'src')
import stage2_v06_survival as S2
print('S2.BAND', S2.BAND, 'STRIDE', S2.STRIDE, 'N', S2.N)
print('S2 FAMS', getattr(S2, 'FAMILIES', getattr(S2, 'FAMS', 'NA')))