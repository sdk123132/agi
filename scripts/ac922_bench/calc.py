"""Derive every reported number from the raw benchmark outputs.

Nothing here is typed by hand except the raw measured values below, which are
copied verbatim from /tmp/plat_bench/*.log on the host. Run on the host
(/home/debian/venv1cat/bin/python) so the arithmetic is executable, not mental.
"""
MIB = 2 ** 20
GIB = 2 ** 30

# ---------------- raw measurements (copied from host logs) ----------------
B1 = {
    "amp": dict(params=106249728, fwd_ms=17.46, bwd_ms=35.81, opt_ms=12.882,
                step_ms=66.15, tok_s=61919.9, samples_s=120.94, tflops6n=39.47,
                params_mib=405.3, grads_mib=405.3, optim_mib=810.6,
                act_fwd_mib=426.4, peak_mib=2265.8, steady_peak_mib=3086.9,
                bpp=16.0, ckpt_mib=1216.0, save_ms=[1884.4, 8419.8], load_ms=[458.9, 449.1],
                grad_finite=0.203627, scale0=65536.0, scale1=32768.0,
                loss_first=10.5469, loss_last=10.5234),
    "fp16": dict(params=106249728, fwd_ms=16.49, bwd_ms=33.34, opt_ms=5.721,
                 step_ms=55.55, tok_s=73737.7, samples_s=144.02, tflops6n=47.01,
                 params_mib=202.7, grads_mib=202.7, optim_mib=405.3,
                 act_fwd_mib=229.5, peak_mib=1899.1, steady_peak_mib=2317.5,
                 bpp=8.0, ckpt_mib=608.1, save_ms=[857.1], load_ms=[290.2],
                 loss_first=float("nan"), loss_last=float("nan")),
}

B3_MODEL = dict(params=476126720, gpu_total_mib=16128.0, param_mib=1816.3,
                grad_mib=1816.3, optim_mib=3632.6, static_mib=7265.1)
B3_ROWS = [
    dict(batch=1, seq=128, act=998.2, alloc_fwd=2814.5, alloc_bwd=3722.8,
         alloc_step=7436.0, peak=9292.9, transient=2027.8, logits=7.8,
         headroom=6835.1, pbp=20.466, total_bpp=16.0),
    dict(batch=1, seq=256, act=1132.6, alloc_fwd=2948.9, alloc_bwd=3728.8,
         alloc_step=7450.2, peak=9307.2, transient=2042.0, logits=15.6,
         headroom=6820.8, pbp=20.497, total_bpp=16.0),
    dict(batch=1, seq=512, act=1389.2, alloc_fwd=3205.4, alloc_bwd=3733.1,
         alloc_step=7449.9, peak=9306.8, transient=2041.7, logits=31.2,
         headroom=6821.2, pbp=20.496, total_bpp=16.0),
    dict(batch=2, seq=256, act=1416.7, alloc_fwd=3233.0, alloc_bwd=3735.3,
         alloc_step=7448.1, peak=9305.0, transient=2039.9, logits=31.2,
         headroom=6823.0, pbp=20.493, total_bpp=16.0),
    dict(batch=2, seq=512, act=1924.4, alloc_fwd=3740.7, alloc_bwd=3735.8,
         alloc_step=7448.4, peak=9304.7, transient=2039.5, logits=62.5,
         headroom=6823.3, pbp=20.492, total_bpp=16.0),
    dict(batch=4, seq=512, act=2989.5, alloc_fwd=4805.8, alloc_bwd=3741.1,
         alloc_step=7453.6, peak=9309.9, transient=2044.8, logits=125.0,
         headroom=6818.1, pbp=20.503, total_bpp=16.0),
]

DDP = [
    dict(world=1, gpus="0",       step_ms=45.59,  tok_s=44923.5,  tflops=28.64,
         peak_mib=3058.1, ar16_ms=0.053,  ar16_gbps=0.0),
    dict(world=2, gpus="0,1",     step_ms=50.91,  tok_s=80453.6,  tflops=51.29,
         peak_mib=2650.7, ar16_ms=0.483,  ar16_gbps=32.37),
    dict(world=3, gpus="0,1,2",   step_ms=49.65,  tok_s=123745.2, tflops=78.89,
         peak_mib=2650.7, ar16_ms=0.348,  ar16_gbps=59.86),
    dict(world=4, gpus="0,1,2,5", step_ms=180.29, tok_s=45441.5,  tflops=28.97,
         peak_mib=2652.0, ar16_ms=5.789,  ar16_gbps=4.05),
]
FSDP4 = dict(world=4, gpus="0,1,2,5", step_ms=269.55, tok_s=30452.0,
             tflops=19.41, peak_mib=1265.6)

AR = {
    "nv2_0_1": [(4, 0.156, 25.11), (16, 0.502, 31.10), (64, 1.900, 32.89),
                (256, 7.071, 35.35)],
    "sys_0_5": [(4, 0.453, 8.62), (16, 1.769, 8.83), (64, 6.914, 9.04),
                (256, 27.397, 9.13)],
    "mixed_4": [(4, 0.894, 6.55), (16, 3.415, 6.86), (64, 13.508, 6.94),
                (256, 53.900, 6.96)],
}

# 6 x V100-SXM2-16GB, GPU3/4 held by the root llama-server (pid 2908)
GPU_TOTAL_MIB = 16384.0
N_GPU = 6
LLAMA_MIB = 12496 + 12470          # nvidia-smi --query-compute-apps
FREE_GPUS = 4

print("=" * 78)
print("A. 单卡 FP16 前向/反向/优化器：实测与派生")
print("=" * 78)
for mode, b in B1.items():
    n = b["params"]
    tok = 8 * 512
    step_s = b["step_ms"] / 1000.0
    print(f"\n[{mode}] params={n/1e9:.4f}B  batch=8 seq=512  tokens/step={tok}")
    print(f"  fwd {b['fwd_ms']:.2f} ms | bwd {b['bwd_ms']:.2f} ms | "
          f"opt {b['opt_ms']:.3f} ms | step {b['step_ms']:.2f} ms")
    print(f"  分相占比: fwd {100*b['fwd_ms']/b['step_ms']:.1f}%  "
          f"bwd {100*b['bwd_ms']/b['step_ms']:.1f}%  "
          f"opt {100*b['opt_ms']/b['step_ms']:.1f}%")
    print(f"  吞吐 重算: {tok/step_s:.1f} tok/s (报告 {b['tok_s']}), "
          f"{8/step_s:.2f} sample/s (报告 {b['samples_s']})")
    print(f"  TFLOP/s (6N 近似): 重算 {6*n*tok/step_s/1e12:.2f} (报告 {b['tflops6n']})")
    print(f"  显存: param {b['params_mib']:.1f} + grad {b['grads_mib']:.1f} + "
          f"optim {b['optim_mib']:.1f} = "
          f"{b['params_mib']+b['grads_mib']+b['optim_mib']:.1f} MiB "
          f"({b['bpp']:.2f} B/param)")
    print(f"  激活(前向后) {b['act_fwd_mib']:.1f} MiB -> "
          f"占静态状态 {100*b['act_fwd_mib']/(b['params_mib']+b['grads_mib']+b['optim_mib']):.1f}%")
    print(f"  峰值 {b['peak_mib']:.1f} MiB (稳态循环峰值 {b['steady_peak_mib']:.1f} MiB)")
    save_mibs = [b['ckpt_mib']/(s/1000.0) for s in b["save_ms"]]
    load_mibs = [b['ckpt_mib']/(s/1000.0) for s in b["load_ms"]]
    print(f"  ckpt {b['ckpt_mib']:.1f} MiB: 写 {b['save_ms']} ms -> "
          f"{[round(x,1) for x in save_mibs]} MiB/s; 读 {b['load_ms']} ms -> "
          f"{[round(x,1) for x in load_mibs]} MiB/s")
print("\n区别：amp 的 16.0 B/param 与 scripts/ac922_training_memory.py 的静态假设完全一致；")
print("      fp16 直跑是 8.0 B/param（梯度与 Adam 矩都是 fp16），但 20 步内 loss 变 NaN。")

print("\n" + "=" * 78)
print("B. 0.476B 模型显存扫描与静态估算对照")
print("=" * 78)
m = B3_MODEL
static_bpp = (m["param_mib"] + m["grad_mib"] + m["optim_mib"]) * MIB / m["params"]
print(f"模型 {m['params']/1e9:.4f}B  param {m['param_mib']} grad {m['grad_mib']} "
      f"optim {m['optim_mib']} => static {m['static_mib']} MiB")
print(f"实测静态 = {static_bpp:.3f} B/param；ac922_training_memory.py 假设 16 B/param "
      f"（差 {100*(static_bpp-16)/16:+.2f}%）")
print("\n batch x seq | 激活 MiB | 峰值 MiB | 峰值/para(B) | 相对静态膨胀 | 余量 MiB")
for r in B3_ROWS:
    infl = r["peak"] / m["static_mib"]
    print(f"  {r['batch']}x{r['seq']:<4} | {r['act']:>8.1f} | {r['peak']:>8.1f} | "
          f"{r['pbp']:>12.3f} | {infl:>11.3f}x | {r['headroom']:>7.1f}")
peak_vals = [r["peak"] for r in B3_ROWS]
print(f"\n扫描区间内峰值波动 {max(peak_vals)-min(peak_vals):.1f} MiB "
      f"({100*(max(peak_vals)-min(peak_vals))/min(peak_vals):.2f}%)：激活变 3.0x 但峰值几乎不动")
print(f"  => 峰值由 优化器状态(8 B/param) + 优化器步内临时缓冲 决定，不由激活决定；")
print(f"     激活 {min(r['act'] for r in B3_ROWS):.0f}-{max(r['act'] for r in B3_ROWS):.0f} MiB 只占峰值 "
      f"{100*min(r['act'] for r in B3_ROWS)/min(peak_vals):.1f}%-{100*max(r['act'] for r in B3_ROWS)/min(peak_vals):.1f}%")

print("\n单卡容量上界（16 GiB 卡，留 1 GiB 给 CUDA context/碎片）：")
for label, pbp, reserve in [("实测 20.5 B/param（0.48B 实测值）", 20.5, 1024),
                            ("静态 16.0 B/param（脚本假设）", 16.0, 1024)]:
    cap_b = (GPU_TOTAL_MIB - reserve) * MIB / pbp / 1e9
    print(f"  {label}: {cap_b:.2f}B 参数/卡")
util_mib = N_GPU * GPU_TOTAL_MIB
print(f"\n聚合物理显存 {util_mib/1024:.1f} GiB；llama-server 占用 {LLAMA_MIB} MiB "
      f"({LLAMA_MIB/1024:.2f} GiB)")
print(f"实际可用 {((util_mib-LLAMA_MIB)/1024):.2f} GiB / {FREE_GPUS} 张空卡")
ddp_cap = (GPU_TOTAL_MIB - 1024) * MIB / 20.5 / 1e9
print(f"DDP 不省显存：3 卡 DDP 与 1 卡上界相同 = {ddp_cap:.2f}B/卡")
for w in (2, 3, 4):
    shard_cap = (GPU_TOTAL_MIB - 1024) * MIB * w / 20.5 / 1e9
    print(f"  完全分片（FSDP/ZeRO-3 级）{w} 卡上界 ≈ {shard_cap:.2f}B "
          f"（乐观：未计分片重聚合开销）")
print("  FSDP 4 卡实测峰值 1265.6 MiB vs DDP 2652.0 MiB -> 实测降幅 "
      f"{100*(1-1265.6/2652.0):.1f}%")

print("\n" + "=" * 78)
print("C. 多卡并行：加速比、通信开销")
print("=" * 78)
base = DDP[0]["tok_s"]
print(" GPUs  world | step ms | 全局 tok/s | 加速比 | 每卡 tok/s | TFLOP/s | 峰值 MiB")
for d in DDP:
    print(f" {d['gpus']:<9} {d['world']} | {d['step_ms']:>7.2f} | {d['tok_s']:>10.1f} | "
          f"{d['tok_s']/base:>6.2f}x | {d['tok_s']/d['world']:>10.1f} | "
          f"{d['tflops']:>7.2f} | {d['peak_mib']:>8.1f}")
print(f" FSDP 4 卡 | {FSDP4['step_ms']:>7.2f} | {FSDP4['tok_s']:>10.1f} | "
      f"{FSDP4['tok_s']/base:>6.2f}x | {FSDP4['tok_s']/FSDP4['world']:>10.1f} | "
      f"{FSDP4['tflops']:>7.2f} | {FSDP4['peak_mib']:>8.1f}")
print(f"\n3 卡（同一 NVLink 组 0,1,2）并行效率 {100*DDP[2]['tok_s']/base/3:.1f}%  "
      f"-> 每卡速率 {100*DDP[2]['tok_s']/DDP[2]['world']/base:.1f}% 的单卡速率")
print(f"4 卡（0,1,2 + 跨 NUMA 的 5）并行效率 {100*DDP[3]['tok_s']/base/4:.1f}%，"
      f"比 3 卡绝对吞吐 {100*(DDP[3]['tok_s']/DDP[2]['tok_s']-1):+.1f}%")

grad_mib = B1["amp"]["params_mib"]        # fp32 grads: 405.3 MiB
print(f"\n梯度 all_reduce 体量 {grad_mib:.1f} MiB (fp32, DDP 默认)。按实测算术带宽：")
for name, bw in [("NV2 同组 2 卡", 31.10), ("SYS 跨 NUMA 2 卡", 8.83),
                 ("混合 4 卡", 6.86)]:
    eff = 2.0 * (2 - 1) / 2 * grad_mib
    print(f"  {name:<18} {bw:>6.2f} GB/s -> 一次 all_reduce ≈ "
          f"{eff/bw/1024*1000:.1f} ms（2 卡口径）")
eff4 = 2.0 * (4 - 1) / 4 * grad_mib
print(f"  混合 4 卡口径(w=4): {eff4/6.86/1024*1000:.1f} ms")
obs = DDP[3]["step_ms"] - DDP[0]["step_ms"]
print(f"  实测 4 卡 step 增量 = {obs:.2f} ms（45.59 -> 180.29），与上式同量级")
print(f"  实测 3 卡 step 增量 = {DDP[2]['step_ms']-DDP[0]['step_ms']:+.2f} ms（通信被计算掩盖）")

print("\nall_reduce 算术带宽（GB/s），按消息大小：")
print(f" {'拓扑':<14}" + "".join(f"{s}MiB".rjust(10) for s, _, _ in AR["mixed_4"]))
for k, v in AR.items():
    print(f" {k:<14}" + "".join(f"{g:>10.2f}" for _, _, g in v))
print(f"\n同组 NVLink/跨 NUMA 带宽比 = {35.35/9.13:.2f}x（256 MiB）")

print("\n" + "=" * 78)
print("D. 检查点代价外推")
print("=" * 78)
for name, params in [("B1 0.106B", 106249728), ("B3 0.476B", 476126720),
                     ("B6 0.052B", 51814400), ("假设 1B", 1000000000)]:
    ck_mib = params * 16 / MIB       # param fp32 + AdamW m,v fp32
    print(f" {name:<10} 全状态 ckpt ≈ {ck_mib:>8.1f} MiB = {ck_mib/1024:.2f} GiB"
          f"  (实测规则 16 B/param)")
rate = 1216.0 / (8419.8 / 1000)
rate_fast = 1216.0 / (1884.4 / 1000)
print(f" 实测落盘速率 1216.0 MiB / 1.884-8.420 s = {rate_fast:.1f}-{rate:.1f} MiB/s "
      f"（同一文件两次测量，方差来自页缓存/刷盘）")
print(f" 0.476B 模型每存一次约 {476126720*16/MIB/((rate+rate_fast)/2):.1f} s，"
      f"若每 50 步一存而单步仅 tens of ms，检查点会主导墙钟 -> 必须放大间隔或异步写")
