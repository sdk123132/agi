"""Idealized static-memory budget for mixed-precision AdamW on 6x V100 16 GiB.

Assumptions per trainable parameter:
- FP16 weight: 2 bytes
- FP16 gradient: 2 bytes
- FP32 master weight: 4 bytes
- FP32 first and second Adam moments: 8 bytes
Total: 16 bytes per trainable parameter, excluding activations, temporary
buffers, communication buffers, CUDA context, and allocator fragmentation.
"""

BYTES_PER_PARAMETER = 16
GPU_COUNT = 6
PER_GPU_GIB = 16
RESERVED_PER_GPU_GIB = 3
PARAMETERS_B = [0.5, 1, 2, 3, 7]

assert BYTES_PER_PARAMETER == 2 + 2 + 4 + 8
assert GPU_COUNT > 0
assert 0 < RESERVED_PER_GPU_GIB < PER_GPU_GIB
assert all(p > 0 for p in PARAMETERS_B)

aggregate_gib = GPU_COUNT * PER_GPU_GIB
usable_gib = GPU_COUNT * (PER_GPU_GIB - RESERVED_PER_GPU_GIB)

def static_gib(parameters_b: float) -> float:
    return parameters_b * 1e9 * BYTES_PER_PARAMETER / 1024**3

assert static_gib(0) == 0
assert static_gib(1) > 0

print("假设：混合精度 AdamW 静态状态为 16 字节/可训练参数，不含激活和运行时缓冲。")
print(f"聚合物理显存：{aggregate_gib} GiB；每卡预留 {RESERVED_PER_GPU_GIB} GiB 后，聚合可用：{usable_gib} GiB。")
print("参数量(B) | 静态总量(GiB) | 六卡理想均摊/卡(GiB) | 预留后余量/卡(GiB)")
for parameters_b in PARAMETERS_B:
    total = static_gib(parameters_b)
    per_gpu = total / GPU_COUNT
    remaining = PER_GPU_GIB - RESERVED_PER_GPU_GIB - per_gpu
    print(f"{parameters_b:>9.1f} | {total:>14.2f} | {per_gpu:>21.2f} | {remaining:>20.2f}")

physical_max_b = aggregate_gib * 1024**3 / BYTES_PER_PARAMETER / 1e9
reserved_max_b = usable_gib * 1024**3 / BYTES_PER_PARAMETER / 1e9
print(f"仅按静态状态计算：96 GiB 理想上限 {physical_max_b:.2f}B 参数；每卡预留 3 GiB 后理想上限 {reserved_max_b:.2f}B 参数。")
print("注意：理想均摊要求优化器状态、梯度和参数有效分片；不代表数据并行，也未计入吞吐和通信成本。")
