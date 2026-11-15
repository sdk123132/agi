"""Verify every load-bearing number in docs/955 and docs/956 against the artifacts.

The repo's check_doc_numbers.py is hardcoded to docs/04, so this is a targeted
check for the two new documents. Each assertion names the doc string it expects
and the artifact value it must equal. Nothing here is a judgment; it only catches
transcription drift between artifact and prose.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D955 = (ROOT / "docs/955_结果_v0.4机制边双带认证refuted_并查出门的确定性不健全.md"
        ).read_text(encoding="utf-8")
D956 = (ROOT / "docs/956_更正_并发线五处结论不成立_跨配置迁移fresh臂从未学习.md"
        ).read_text(encoding="utf-8")


def load(name):
    return json.loads((ROOT / "results" / name).read_text(encoding="utf-8"))


summary = load("chain_mech_summary_20261112.json")
probe = load("chain_mech_sound_gate_probe_20261112.json")
d3 = load("chain_mech_sound_gate_D3_20261112.json")
diag = load("chain_mech_cross_config_diagnostic_20261112.json")
xw = load("chain_mech_cross_world_transfer_20261112.json")
xc = load("chain_mech_cross_config_transfer_20261112.json")
resid = load("chain_mech_residual_errors_20261112.json")
norm = load("chain_mech_drift_normalized_20261112.json")

checks = []


def ck(doc, label, text, value, fmt="{}"):
    needle = fmt.format(value)
    checks.append((doc, label, needle, needle in text))


def assert_true(doc, label, ok):
    checks.append((doc, label, "True", bool(ok)))


for row in summary["rows"]:
    b = row["band"]
    for key in ("v04_correct", "v04_coverage", "v04_errors", "v03_correct", "v03_coverage",
                "v03_errors", "delta_v04_minus_v03", "C6_correct", "C7_correct", "C8_correct",
                "v04_minus_C6", "v04_minus_C7", "v04_minus_C8", "fit_transitions",
                "validation_transitions", "D1_terms_tested", "D1_answered", "D1_abstained",
                "k_ge_2_events", "accepts", "rollbacks"):
        ck("D955", f"{b}.{key}", D955, row[key])
    for key in ("point_fraction", "v04_mean_width", "v03_mean_width", "width_ratio"):
        ck("D955", f"{b}.{key}", D955, row[key], "{:.6f}")

for b, d in probe["bands"].items():
    for arm in ("as_registered", "sound_gate_probe"):
        for key in ("errors", "mean_width", "point_fraction"):
            ck("D955", f"{b}.{arm}.{key}", D955, d[arm][key],
               "{:.6f}" if key != "errors" else "{}")
    ck("D955", f"{b}.tau_lo", D955, round(d["sensor_tolerance"]["lo"], 7), "{:.7f}")

for b, d in d3.items():
    ck("D955", f"{b}.D3_limit", D955, d["D3_width_limit"], "{:.6f}")
    ck("D955", f"{b}.width_multiple", D955, d["width_multiple_of_v03"], "{:.3f}")

assert_true("D955", "drift.all_identical", norm["all_judgment_quantities_identical"])
ck("D955", "resid.n_2193000", D955, resid["2193000"]["n_errors"])
ck("D955", "resid.n_2194000", D955, resid["2194000"]["n_errors"])
assert_true("D955", "all residual widths are 0",
            all(r["width"] == 0.0 for b in resid.values() for r in b["errors"]))

b = diag["B_fresh_real_split"]["score_on_val"]
c = diag["C_carried_same_val"]["score_on_val"]
a = diag["A_published_fresh_reproduced"]
for label, val in (("fresh_correct", b["correct"]), ("carried_correct", c["correct"]),
                   ("val_coverage", b["coverage"]),
                   ("noop_correct", a["score_on_all"]["correct"]),
                   ("noop_coverage", a["score_on_all"]["coverage"]),
                   ("n_val", diag["n_val_transitions"]),
                   ("n_fit", diag["n_fit_transitions"])):
    ck("D956", label, D956, val)
ck("D956", "fresh_mean_width", D956, b["mean_width"], "{:.6f}")
ck("D956", "carried_mean_width", D956, c["mean_width"], "{:.6f}")
ck("D956", "corrected_ratio", D956, round(diag["carried_over_fresh_on_identical_val"], 5), "{:.5f}")
ck("D956", "noop_revise_entries", D956, a["revise_entries"])
ck("D956", "fresh_accepts", D956, diag["B_fresh_real_split"]["accepts"])
assert_true("D956", "noop reproduces published fresh exactly",
            a["score_on_all"]["correct"] == xc["fresh"]["correct"]
            and a["score_on_all"]["coverage"] == xc["fresh"]["coverage"])
ck("D956", "published_xconfig_ratio", D956, round(xc["transfer_ratio"] * 100, 1), "{:.1f}")
ck("D956", "published_xworld_ratio", D956, round(xw["transfer_ratio"] * 100, 3), "{:.3f}")
ck("D956", "xworld_carried", D956, xw["carried"]["correct"])
ck("D956", "xworld_fresh", D956, xw["fresh"]["correct"])

bad = [c for c in checks if not c[3]]
print(f"checks {len(checks)}  mismatches {len(bad)}")
for doc, label, needle, _ in bad:
    print(f"  MISSING in {doc}: {label} -> {needle!r}")
out = ROOT / "results/chain_mech_doc_number_check_20261112.json"
out.write_text(json.dumps({
    "n_checks": len(checks), "n_mismatches": len(bad),
    "mismatches": [{"doc": d, "label": l, "expected": n} for d, l, n, _ in bad],
}, ensure_ascii=False, indent=2), encoding="utf-8")
print("wrote", out.name)