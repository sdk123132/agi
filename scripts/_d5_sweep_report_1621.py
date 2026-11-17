import json
from pathlib import Path

d = json.loads(Path("results/d5_sweep_1621.json").read_text(encoding="utf-8"))
R = d["results"]
M = (0, 5, 10, 15, 20, 25, 30, 40, 60)
order = ["neither", "R1only"] + [f"both@{m}" for m in M] + [f"R3only@{m}" for m in M]

print("=== full matrix ===")
for k in order:
    s = R[k]["score"]
    print("%-12s net=%+4d per80=%+6.2f pass=%d neg=%d stable=%-5s dose=%d" % (
        k, s["total_net"], s["total_net_per_80"], len(s["pass_bands"]),
        len(s["neg_bands"]), str(s["stable_pass"]), s["dose"]))

print()
print("=== stable_pass configs, per band ===")
for k in d["stable_pass_configs"]:
    print(k)
    for b, v in R[k]["score"]["bands"].items():
        print("   %-22s net=%+3d per80=%+6.2f" % (b, v["net"], v["net_per_80"]))

print()
print("=== neighbour stability (both family) ===")
for i, m in enumerate(M):
    k = f"both@{m}"
    s = R[k]["score"]
    nb = []
    for j in (i - 1, i + 1):
        if 0 <= j < len(M):
            nk = f"both@{M[j]}"
            nb.append((M[j], R[nk]["score"]["total_net_per_80"],
                       R[nk]["score"]["stable_pass"]))
    print("margin %2d per80=%+6.2f stable=%-5s neighbours=%s" % (
        m, s["total_net_per_80"], str(s["stable_pass"]), nb))

print()
print("verdict:", d["verdict"])
print("gates:", d["gate1_neither_vs_base"], d["gate2_both25_vs_1620"])
print("n_lives_total:", d["n_lives_total"], "elapsed_s:", d["elapsed_s"])