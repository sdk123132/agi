#!/usr/bin/env python3
"""
探针：能否从原始事件数据中自动发现机制方程？

目标：给定 (pre_energy, action, post_energy) 数据，能否通过搜索恢复出
MOVE 机制方程 delta = max(0, max(0, E-1.0) - 1.5) - E ？

方法：
1. 从事件日志提取原始转移数据
2. 定义基础操作符库（+, -, *, /, max, min, clamp）
3. 定义常数候选（0, 0.5, 1.0, 1.5, 2.0, 2.5, ...）
4. 暴力搜索能完美拟合数据的方程形式
5. 检查搜索到的方程是否就是已知的机制方程

这是对 931 §8 机制边路线可行性的直接测试。
"""

import json
import sys
from pathlib import Path
from itertools import product

sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

# Extract raw transition data
log_dir = Path('logs/chain_2190000_v030_full')
move_transitions = []

for life_file in sorted(log_dir.glob('life_2190*.jsonl'))[:3]:
    with open(life_file, encoding='utf-8') as f:
        lines = f.readlines()
    
    prev_energy = None
    for line in lines:
        record = json.loads(line)
        if record['event_type'] == 'reset':
            prev_energy = record['payload']['observation']['energy']
            continue
        if record['event_type'] != 'step':
            continue
        if prev_energy is None:
            continue
        
        action = record['payload']['action']['kind']
        post_e = record['payload']['observation']['energy']
        
        if action == 'move':
            delta = post_e - prev_energy
            move_transitions.append((prev_energy, delta))
        
        prev_energy = post_e

print(f'Extracted {len(move_transitions)} MOVE transitions')
print()

# Sample unique (pre_energy, delta) pairs
unique_pairs = {}
for e, d in move_transitions:
    e_round = round(e, 2)
    d_round = round(d, 2)
    unique_pairs[e_round] = d_round

print(f'Unique (E, delta) pairs: {len(unique_pairs)}')
print()
print('Sample data:')
for e in sorted(unique_pairs.keys())[:15]:
    print(f'  E={e:6.2f} -> delta={unique_pairs[e]:+7.2f}')
print('  ...')
print()

# Analyze the data structure
print('=' * 70)
print('Data structure analysis')
print('=' * 70)
print()

# Group by delta value
delta_groups = {}
for e, d in unique_pairs.items():
    delta_groups.setdefault(d, []).append(e)

print('Delta values observed:')
for d in sorted(delta_groups.keys()):
    energies = sorted(delta_groups[d])
    print(f'  delta={d:+6.2f}: E in [{energies[0]:.2f}, {energies[-1]:.2f}] (n={len(energies)})')

print()
print('Key observations:')
print(f'  - Most common delta: {max(delta_groups, key=lambda d: len(delta_groups[d])):+.2f}')
print(f'  - Number of distinct deltas: {len(delta_groups)}')
print(f'  - Energy range: [{min(unique_pairs.keys()):.2f}, {max(unique_pairs.keys()):.2f}]')
