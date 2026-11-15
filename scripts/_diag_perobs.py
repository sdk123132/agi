import sys, json
from pathlib import Path
from collections import defaultdict
ROOT = Path('.').resolve()
for p in (ROOT, ROOT/'scripts', ROOT/'src'):
    sys.path.insert(0, str(p))
import fine_grain_bin_experiment as FG
import seal_repair_experiment as SR
from viability_agi.chain import ChainLearner, predicates as P
from viability_agi.chain.chain import CausalChain
from seal_perobs_experiment import SafeFallbackChain

d = json.loads(Path('results/seal_perobs_20261114.json').read_text(encoding='utf-8'))
for bk, p in d['per_band'].items():
    print(bk, 'baseline carves', p['baseline']['n_seal_carves'],
          'perobs carves', p['perobs_fallback']['n_seal_carves'],
          'perobs claims', p['perobs_fallback']['n_claims'])

# build baseline + perobs on stage6, count fallback triggers on lost transitions
log_dir, band = FG.BANDS['stage6']
ft, vt = FG.load_trans(log_dir, band)
def build(cls):
    ld = ChainLearner(vocabulary=FG.FINE_VOCAB)
    ld.chain = cls()
    for t in vt: ld.observe_validation(t)
    bl = defaultdict(list)
    for t in ft: bl[t.anchor.log if t.anchor else '?'].append(t)
    for lg, ts in bl.items():
        for t in ts: ld.observe_fit(t)
        ld.revise()
    return ld
base = build(CausalChain)
perobs = build(SafeFallbackChain)
print('chain types', type(base.chain).__name__, type(perobs.chain).__name__)
n_lost = n_fb_triggered = n_fb_safe = 0
for tr in vt:
    if tr.action.kind.value != 'forage': continue
    bp = base.chain.predict(tr.pre, tr.action.kind)
    pp = perobs.chain.predict(tr.pre, tr.action.kind)
    if bp is not None and pp is None:
        n_lost += 1
    # check perobs fallback path: matching empty but carved parents exist
    found = perobs.chain.matching(tr.pre, tr.action.kind)
    if not found:
        live = [c for c in perobs.chain.active() if c.do is tr.action.kind]
        cp = [c for c in live if all(P.holds(n, tr.pre) for n in c.when)
              and any(all(P.holds(n, tr.pre) for n in r) for r in c.exceptions)]
        if cp:
            n_fb_triggered += 1
            applicable = [c for c in live if all(P.holds(n, tr.pre) for n in c.when)
                          and not any(all(P.holds(n, tr.pre) for n in r) for r in c.exceptions)]
            if any(pp2.then.contains(c.then) for pp2 in cp for c in applicable):
                n_fb_safe += 1
print('stage6 lost(base!=None,perobs=None):', n_lost)
print('matching_empty_with_carved_parents:', n_fb_triggered, 'of_which_safe:', n_fb_safe)