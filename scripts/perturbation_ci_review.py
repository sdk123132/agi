import json
import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
data = json.loads((ROOT / "results/phase1_perturbations/summary.json").read_text(encoding="utf-8"))
summary = data["summary"]
z = 1.959963985

print(f"{'condition':20s}{'cand':>8}{'A':>8}{'delta':>8}{'rel':>8}{'SE':>7}{'CI95 low':>10}{'CI95 high':>10}{'verdict':>14}")
rows = []
for condition, methods in summary.items():
    candidate = methods["candidate"]
    reflex = methods["reflex"]
    delta = candidate["mean_steps"] - reflex["mean_steps"]
    se = math.sqrt(
        (candidate.get("sd_steps", 0.0) ** 2) / candidate.get("episodes", 80)
        + (reflex.get("sd_steps", 0.0) ** 2) / reflex.get("episodes", 80)
    )
    low, high = delta - z * se, delta + z * se
    relative = delta / reflex["mean_steps"] if reflex["mean_steps"] else 0.0
    # Registered verdict (docs/09 E1: Holm significance OR effect >= 20%).
    if relative >= 0.20 and low > 0:
        verdict = "pass(effect)"
    elif high < 0.20 * reflex["mean_steps"]:
        verdict = "fail(CI excl 20%)"
    else:
        verdict = "indeterminate"
    rows.append(
        (condition, candidate["mean_steps"], reflex["mean_steps"], delta, relative, se, low, high, verdict)
    )
    print(
        f"{condition:20s}{candidate['mean_steps']:>8.1f}{reflex['mean_steps']:>8.1f}"
        f"{delta:>8.1f}{relative:>7.1%}{se:>7.2f}{low:>10.1f}{high:>10.1f}{verdict:>14}"
    )

print()
print("power at the observed A-sd, for a 20% effect (docs/09 uses the 20% branch):")


def phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def power(delta, sd, n):
    ncp = delta / (sd * math.sqrt(2.0 / n))
    return phi(ncp - z) + phi(-ncp - z)


def n_for(delta, sd, target=0.8):
    n = 4
    while power(delta, sd, n) < target and n < 4000:
        n += 2
    return n


for condition, _, reflex_steps, _, _, _, _, _, _ in rows:
    sd = max(summary[condition]["candidate"].get("sd_steps", 0.0), summary[condition]["reflex"].get("sd_steps", 0.0))
    target = 0.20 * reflex_steps
    print(
        f"  {condition:20s} 20% = {target:6.1f} steps, sd {sd:6.1f} -> power@80 {power(target, sd, 80):.3f}, n for 0.8 = {n_for(target, sd)}"
    )
