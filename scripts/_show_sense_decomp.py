"""Estimate -> survival curve from the decomposition run (per-world sensors)."""
import json

d = json.load(open("results/l2real_sense_decomp.json", encoding="utf-8"))
for kind in d["families"]:
    for band in d["families"][kind]:
        for arm in ("tfit", "tfrz"):
            b = d["families"][kind][band][arm]
            pairs = sorted(zip(b["sensors"], b["steps"]), key=lambda x: x[0])
            print("%-12s %s %-5s n=%d  sensor mean %.2f" % (kind, band, arm, len(pairs), b["sensor_mean"]))
            # quintiles by estimated radius
            n = len(pairs)
            for q in range(4):
                seg = pairs[q * n // 4:(q + 1) * n // 4]
                if not seg:
                    continue
                xs = [s for s, _ in seg]
                ys = [st for _, st in seg]
                print("   q%d est %.2f-%.2f alive %.3f mean_steps %.1f" % (
                    q + 1, xs[0], xs[-1], sum(1 for y in ys if y >= 300) / len(ys),
                    sum(ys) / len(ys)))
