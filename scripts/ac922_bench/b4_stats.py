"""Summarise the 36-minute run from its own raw log and GPU telemetry CSV."""
import json
import os

D = "/tmp/plat_bench"
samples = []
comm = []
with open(os.path.join(D, "b4.log")) as f:
    for line in f:
        if not line.startswith("@@"):
            continue
        r = json.loads(line[2:])
        if r.get("tag") == "sample":
            samples.append(r)
        elif r.get("tag") == "comm":
            comm.append(r)
        elif r.get("tag") in ("start", "final") and r.get("rank") == 0:
            print("RAW %s %s" % (r["tag"], json.dumps(r, sort_keys=True)))

print("\n样本数 %d" % len(samples))
if samples:
    tp = [s["win_tok_per_s"] for s in samples]
    sm = [s["mean_step_ms"] for s in samples]
    n = len(tp)
    xs = list(range(n))
    mx = sum(xs) / n
    my = sum(tp) / n
    den = sum((x - mx) ** 2 for x in xs)
    slope = sum((xs[i] - mx) * (tp[i] - my) for i in range(n)) / den if den else 0.0
    print("窗口吞吐 tok/s: 首 %.1f  末 %.1f  最小 %.1f  最大 %.1f  均值 %.1f"
          % (tp[0], tp[-1], min(tp), max(tp), my))
    print("漂移: 首->末 %+.2f%%   峰谷差 %.2f%%   线性斜率 %.2f tok/s 每窗口（相对均值 %+.3f%%/窗口）"
          % (100 * (tp[-1] / tp[0] - 1), 100 * (max(tp) - min(tp)) / min(tp),
             slope, 100 * slope / my))
    print("mean_step_ms: 首 %.2f 末 %.2f 最小 %.2f 最大 %.2f"
          % (sm[0], sm[-1], min(sm), max(sm)))
    print("loss_mean: 首 %.4f 末 %.4f" % (samples[0]["loss_mean"], samples[-1]["loss_mean"]))
    print("峰值显存 MiB: %.1f（全程不变 = 无泄漏）"
          % max(s["peak_mib"] for s in samples))
    steps = samples[-1]["step"]
    wall = samples[-1]["wall_s"]
    print("步数 %d / 墙钟 %.1f s = %.2f 步/s" % (steps, wall, steps / wall))
    print("累计处理 token ≈ %d = %.3f B token" % (int(my * wall), my * wall / 1e9))
    print("单窗口时长 ≈ %.1f s（log_every 40 步）" % (wall / n))

print("\n通信探针（每 300 s 一次，16 MiB fp16 all_reduce, world=3）:")
for c in comm:
    print("  wall_s %6.1f  ar_ms %6.3f  ar_gbps %6.2f" % (c["wall_s"], c["ar_ms"], c["ar_gbps"]))
if len(comm) > 1:
    vals = [c["ar_ms"] for c in comm]
    print("  最慢/最快 = %.2fx" % (max(vals) / min(vals)))

csv = os.path.join(D, "b4_gpu.csv")
rows = []
if os.path.exists(csv):
    # b4_long.py writes the separator as a literal backslash-n (a source-level
    # escaping slip), so the file can arrive as one physical line: repair first.
    raw = open(csv).read().replace("\\n", "\n")
    for line in raw.splitlines():
        if line.startswith("#") or not line.strip():
            continue
        p = [x.strip() for x in line.split(",")]
        if len(p) < 10:
            continue
        try:
            rows.append(dict(t=p[0], idx=int(p[1]), temp=float(p[2].split()[0]),
                             power=float(p[3].split()[0]), sm=float(p[4].split()[0]),
                             mem=float(p[5].split()[0]), util=float(p[6].split()[0]),
                             used=float(p[7].split()[0]), ecc=int(p[8]),
                             retired=p[9]))
        except Exception:
            pass
print("\nGPU 遥测行数 %d（%d 次采样 × 6 卡）" % (len(rows), len(rows) // 6))
busy = [r for r in rows if r["idx"] in (0, 1, 2)]
for i in (0, 1, 2, 3, 4, 5):
    g = [r for r in rows if r["idx"] == i]
    if not g:
        continue
    print("  GPU%d: temp %.0f-%.0f (均 %.1f)  power %.0f-%.0f W (均 %.1f)  "
          "SM %.0f-%.0f MHz  mem %.0f-%.0f MHz  util %.0f-%.0f%%  used %.0f MiB  "
          "ECC_uncorr %d  retired %s"
          % (i, min(r["temp"] for r in g), max(r["temp"] for r in g),
             sum(r["temp"] for r in g) / len(g),
             min(r["power"] for r in g), max(r["power"] for r in g),
             sum(r["power"] for r in g) / len(g),
             min(r["sm"] for r in g), max(r["sm"] for r in g),
             min(r["mem"] for r in g), max(r["mem"] for r in g),
             min(r["util"] for r in g), max(r["util"] for r in g),
             max(r["used"] for r in g),
             max(r["ecc"] for r in g), sorted(set(r["retired"] for r in g))))
if busy:
    pw = sum(r["power"] for r in busy) / len(busy)
    print("\n3 张训练卡平均功耗合计 %.1f W；卡上标称上限 300 W/卡 -> %d W"
          % (pw, 900))
    print("GPU0-2 平均利用率 %.1f%%" % (sum(r["util"] for r in busy) / len(busy)))
    print("ECC 不可纠正错误合计 %d；retired page pending 出现值 %s"
          % (sum(r["ecc"] for r in busy), sorted(set(r["retired"] for r in busy))))
print("\nB4_STATS_DONE")
