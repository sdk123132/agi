"""docs/224 (P3, read-only): effective-denominator audit.

docs/223 showed that two of the seven registered conditions contribute nothing on
band 960100-960179 (p_scarcity 0/80 on all arms, p_body 2-3/80). Since the ablation
rows reproduce the judgment's new-band counts exactly (R1), they can serve as the
per-condition view of that band. This script quantifies how much of the headline
delta rests on cells where nothing survives.

No lives are run. Descriptive only - the re-weighted numbers are NOT a new verdict.
"""
import json

import numpy as np

ABL = 'results/uv5_ablate_gate_20261107.json'
INJ = 'results/uv5_injection_allcond_20261107.json'
OUT = 'results/uv5_effective_denominator_20261107.json'

ARMS = ('v011', 'uv4v2', 'uv5_gate', 'uv5_nogate')
CONDITIONS = ('clean', 'p_resource_layout', 'p_dynamics', 'p_vision', 'p_hazard',
              'p_body', 'p_scarcity')


def boot(d, n=20000, seed=20261107):
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(n, len(d)))
    m = d[idx].mean(axis=1)
    return float(d.mean()), [float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))]


def main():
    abl = json.load(open(ABL, encoding='utf-8'))
    rows = abl['rows']

    per_cond = {}
    for c in CONDITIONS:
        rs = [r for r in rows if r['condition'] == c]
        per_cond[c] = {
            'n': len(rs),
            **{a: sum(r[a] for r in rs) for a in ARMS},
            'max_rate': max(sum(r[a] for r in rs) / len(rs) for a in ARMS),
            'any_survivor': sum(1 for r in rs if any(r[a] for a in ARMS)),
        }

    dead = [c for c in CONDITIONS if per_cond[c]['max_rate'] <= 0.05]
    live = [c for c in CONDITIONS if c not in dead]

    def deltas(subset_rows):
        out = {}
        for a, b in (('uv5_gate', 'v011'), ('uv5_gate', 'uv5_nogate'),
                     ('uv5_nogate', 'v011')):
            arr = np.array([r[a] - r[b] for r in subset_rows], dtype=float)
            m, ci = boot(arr)
            out[f'{a}_minus_{b}'] = {'mean': m, 'ci': ci, 'n': len(subset_rows)}
        return out

    all_d = deltas(rows)
    live_d = deltas([r for r in rows if r['condition'] in live])

    # injection side: how many of the 56 injection lives sit in dead conditions
    inj_side = None
    try:
        inj = json.load(open(INJ, encoding='utf-8'))
        irs = inj['rows']
        inj_side = {
            'lives': len(irs),
            'in_dead_conditions': sum(1 for r in irs if r['condition'] in dead),
            'fired_in_dead_conditions': sum(1 for r in irs
                                            if r['condition'] in dead and r.get('n_events_inj')),
        }
    except FileNotFoundError:
        pass

    payload = {
        'source': ABL,
        'note': 'descriptive; re-weighted numbers are not a registered estimand',
        'band': abl['design']['band'],
        'per_condition': per_cond,
        'dead_conditions': dead,
        'live_conditions': live,
        'effective_units': {'all': len(rows),
                            'with_any_survivor': sum(1 for r in rows
                                                     if any(r[a] for a in ARMS)),
                            'live_conditions_only': sum(1 for r in rows
                                                        if r['condition'] in live)},
        'deltas_all_conditions': all_d,
        'deltas_live_conditions_only': live_d,
        'injection_lives_in_dead_conditions': inj_side,
        'headline_note': ('the 7x80 grid is nominal: on this band '
                          f'{len(dead)} condition(s) never produce a survivor on any arm'),
    }
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print('dead:', dead, 'live:', live)
    print('effective units', payload['effective_units'])
    for k in ('uv5_gate_minus_v011', 'uv5_gate_minus_uv5_nogate', 'uv5_nogate_minus_v011'):
        a = all_d[k]
        b = live_d[k]
        print(f'{k:28s} all {a["mean"]:+.4f} CI[{a["ci"][0]:+.4f},{a["ci"][1]:+.4f}]'
              f'  | live-only {b["mean"]:+.4f} CI[{b["ci"][0]:+.4f},{b["ci"][1]:+.4f}]')
    print('injection in dead conditions:', inj_side)
    print('wrote', OUT)


if __name__ == '__main__':
    main()
