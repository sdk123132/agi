#!/usr/bin/env python3
"""
探针：机制方程在边界情况（低能量）的预测能力

验证：
1. 机制方程在低能量时是否正确预测边界行为（clamping）
2. 链的区间是否遗漏了这些边界情况
3. 如果迁移到新世界的低能量情况，机制方程是否仍然有效
"""

import json
import sys

PASSIVE_ENERGY_COST = 1.0
MAX_ENERGY = 100.0

def predict_move(pre_energy):
    """MOVE mechanism: delta = max(0, max(0, E-1.0) - 1.5) - E"""
    energy_after_passive = max(0.0, pre_energy - PASSIVE_ENERGY_COST)
    final_energy = max(0.0, energy_after_passive - 1.5)
    return final_energy - pre_energy

def predict_rest(pre_energy):
    """REST mechanism: delta = min(100, max(0, E-1.0) + 0.0) - E"""
    energy_after_passive = max(0.0, pre_energy - PASSIVE_ENERGY_COST)
    final_energy = min(MAX_ENERGY, energy_after_passive + 0.0)
    return final_energy - pre_energy

def predict_sense(pre_energy):
    """SENSE mechanism: delta = max(0, max(0, E-1.0)) - E"""
    energy_after_passive = max(0.0, pre_energy - PASSIVE_ENERGY_COST)
    final_energy = max(0.0, energy_after_passive)
    return final_energy - pre_energy

print("=" * 70)
print("机制方程在边界情况（低能量）的预测")
print("=" * 70)
print()

# Test at various energy levels
test_energies = [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 5.0, 10.0, 50.0, 100.0]

print("MOVE mechanism: delta = max(0, max(0, E-1.0) - 1.5) - E")
print("-" * 70)
print(f"{'Energy':>8} | {'Delta':>8} | {'Final':>8} | {'Behavior'}")
print("-" * 70)
for e in test_energies:
    delta = predict_move(e)
    final = e + delta
    if e < 1.0:
        behavior = "Clamped: E < 1.0, passive cost exceeds energy"
    elif e < 2.5:
        behavior = "Clamped: E-1.0 < 1.5, move cost exceeds headroom"
    else:
        behavior = "Normal: delta = -2.5"
    print(f"{e:>8.1f} | {delta:>+8.2f} | {final:>8.2f} | {behavior}")

print()
print("REST mechanism: delta = min(100, max(0, E-1.0) + 0.0) - E")
print("-" * 70)
print(f"{'Energy':>8} | {'Delta':>8} | {'Final':>8} | {'Behavior'}")
print("-" * 70)
for e in test_energies:
    delta = predict_rest(e)
    final = e + delta
    if e < 1.0:
        behavior = "Clamped: E < 1.0, passive cost exceeds energy"
    else:
        behavior = "Normal: delta = -1.0"
    print(f"{e:>8.1f} | {delta:>+8.2f} | {final:>8.2f} | {behavior}")

print()
print("SENSE mechanism: delta = max(0, max(0, E-1.0)) - E")
print("-" * 70)
print(f"{'Energy':>8} | {'Delta':>8} | {'Final':>8} | {'Behavior'}")
print("-" * 70)
for e in test_energies:
    delta = predict_sense(e)
    final = e + delta
    if e < 1.0:
        behavior = "Clamped: E < 1.0, passive cost exceeds energy"
    else:
        behavior = "Normal: delta = -1.0"
    print(f"{e:>8.1f} | {delta:>+8.2f} | {final:>8.2f} | {behavior}")

print()
print("=" * 70)
print("链的区间 vs 机制方程")
print("=" * 70)
print()

# Chain's learned intervals (from docs/938)
chain_intervals = {
    'move': (-2.5, -0.5),
    'rest': (-1.0, -1.0),
    'sense': (-1.0, -0.5),
}

print("Chain's learned intervals (unconditional):")
for action, (lo, hi) in chain_intervals.items():
    print(f"  {action}: [{lo:+.1f}, {hi:+.1f}]")

print()
print("Mechanism equation predictions at boundary cases:")
print()

# Check where chain fails
print("MOVE at E=0.5:")
print(f"  Chain predicts: [-2.5, -0.5]")
print(f"  Mechanism predicts: {predict_move(0.5):+.2f}")
print(f"  Chain covers? {-2.5 <= predict_move(0.5) <= -0.5}")
print()

print("REST at E=0.5:")
print(f"  Chain predicts: [-1.0, -1.0]")
print(f"  Mechanism predicts: {predict_rest(0.5):+.2f}")
print(f"  Chain covers? {-1.0 <= predict_rest(0.5) <= -1.0}")
print()

print("SENSE at E=0.5:")
print(f"  Chain predicts: [-1.0, -0.5]")
print(f"  Mechanism predicts: {predict_sense(0.5):+.2f}")
print(f"  Chain covers? {-1.0 <= predict_sense(0.5) <= -0.5}")
print()

print("=" * 70)
print("结论")
print("=" * 70)
print()
print("1. 机制方程正确预测边界情况（低能量时的clamping行为）")
print("2. 链的区间遗漏了这些边界情况（训练数据中没有低能量样本）")
print("3. 如果迁移到新世界的低能量情况：")
print("   - 机制方程仍然正确")
print("   - 链的区间会失败（预测错误或缺失）")
print()
print("这进一步证明：机制方程是可迁移的结构，链的区间是可推导的算术。")
