"""docs/1054 C0 gates.  Logic verbatim from kb1052_c0.py; only the prereg path
and the output artifact name change.  Uses ONLY already-registered band3 seeds
(arb1045 layout), so no new band is consumed here.  Any red => stop.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
import time
from multiprocessing import Pool

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import kb1054_device as K  # noqa: E402
import kb1052_device as K2  # noqa: E402
import multitrig1039_device as D  # noqa: E402
from arb1045_run import N_GLOBAL, layout_of  # noqa: E402

OUT = os.path.join(ROOT, "results", "kb1054_c0.json")
ARCHIVE = os.path.join(ROOT, "results", "arb1045_main.json")
PREREG = os.path.join(ROOT, "docs", K.PREREG_NAME)
WORKERS = 6


def _annot(row, gs, seg, local_s):
    row = dict(row)
    row["global_s"] = gs
    row["segment"] = seg["name"]
    row["band_used"] = seg["band"]
    row["stride_used"] = seg["stride"]
    return row


def _canon(row, cell, arm):
    row = dict(row)
    row["cell"] = cell
    row["arm"] = arm
    return json.dumps(row, sort_keys=True, ensure_ascii=False)


def worker(task):
    mode, fam, gs = task
    seg, local_s = layout_of(gs)
    if mode == "a":
        row = K2.run_life(fam, local_s, "kb3_S", band=seg["band"], stride=seg["stride"])
        mine = _canon(_annot(row, gs, seg, local_s), "v015t_S", "v015t")
        return ("a", fam, gs, mine)
    if mode == "b":
        row = K2.run_life(
            fam, local_s, "v015_S", band=seg["band"], stride=seg["stride"],
            agent_override=lambda cfg: K2.KBTriggerAgent(
                cfg, memory_reset_trigger="none", k_b=3, **K2.V015))
        mine = _canon(_annot(row, gs, seg, local_s), "v015_S", "v015")
        return ("b", fam, gs, mine)
    raise ValueError(mode)


def apparatus_worker(task):
    fam, gs, kb = task
    seg, local_s = layout_of(gs)
    row = K2.run_life(fam, local_s, f"kb{kb}_S", band=seg["band"], stride=seg["stride"])
    return (fam, gs, kb, row["trig_fired_total"], row["alive"], row["steps"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pytest-exit", type=int, default=1)
    ap.add_argument("--workers", type=int, default=WORKERS)
    args = ap.parse_args()
    assert args.workers <= 6, "resources: local only, workers <= 6"
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    assert os.path.exists(PREREG), "hard rule 2: docs/1054 must be on disk first"

    t0 = time.time()
    gates = {}
    gates["C0d_device_sha"] = {
        "pass": K.device_anchor_ok(), "expected": K.DEVICE_SHA,
        "actual": K.sha256_file(os.path.join(ROOT, "scripts", "multitrig1039_device.py"))}
    gates["C0e_l3"] = {"pass": bool(K.check_l3())}
    gates["C0c_pytest"] = {"pass": args.pytest_exit == 0, "exit": args.pytest_exit}

    from viability_agi.perturbations import transfer_world
    a = D.TriggerAgent(transfer_world(D.FAMILIES[0], D.BAND),
                       memory_reset_trigger=D.TRIGGER_NAME, **D.V015)
    a.discovered, a.new_cells_seen = 7, 42
    a.clear_world_content()
    gates["C0f_clear_semantics"] = {
        "pass": bool(a.discovered == 0 and a.new_cells_seen == 0 and not a.ents)}
    b = K.KBTriggerAgent(transfer_world(D.FAMILIES[0], D.BAND),
                         memory_reset_trigger=K.TRIGGER_NAME if hasattr(K, "TRIGGER_NAME")
                         else D.TRIGGER_NAME, k_b=1, **K.V015)
    b.discovered, b.new_cells_seen = 7, 42
    b.clear_world_content()
    gates["C0f_clear_semantics_kb1"] = {
        "pass": bool(b.discovered == 0 and b.new_cells_seen == 0 and not b.ents),
        "inherited_not_overridden": "clear_world_content" not in K.KBTriggerAgent.__dict__}
    gates["C0f_inheritance"] = {
        "pass": all(n not in K.KBTriggerAgent.__dict__
                    for n in ("_perceive", "_trig_fire", "clear_world_content")),
        "overridden": sorted(n for n in K.KBTriggerAgent.__dict__
                             if not n.startswith("__"))}

    arch = json.load(open(ARCHIVE, encoding="utf-8"))
    ref = {}
    for r in arch["seed_rows"]:
        if r["cell"] in ("v015t_S", "v015_S"):
            ref[(r["cell"], r["family"], r["global_s"])] = json.dumps(
                r, sort_keys=True, ensure_ascii=False)
    print(f"archive reference rows: {len(ref)}")

    tasks = [(m, fam, gs) for m in ("a", "b")
             for fam in K.FAMILIES for gs in range(N_GLOBAL)]
    with Pool(args.workers) as pool:
        got = pool.map(worker, tasks, chunksize=8)
    got.sort(key=lambda x: (x[0], x[1], x[2]))

    res = {}
    for mode, cell in (("a", "v015t_S"), ("b", "v015_S")):
        bad, n = [], 0
        for m, fam, gs, mine in got:
            if m != mode:
                continue
            n += 1
            want = ref[(cell, fam, gs)]
            if mine != want:
                mw, ww = json.loads(mine), json.loads(want)
                diff = sorted(k for k in set(mw) | set(ww) if mw.get(k) != ww.get(k))
                bad.append({"family": fam, "global_s": gs, "fields": diff[:12]})
        res[f"C0{mode}"] = {"pass": not bad, "n": n, "mismatch": len(bad),
                            "examples": bad[:5], "cell": cell,
                            "comparison": "full-row json, sort_keys"}
        gates[f"C0{mode}_bitexact"] = res[f"C0{mode}"]
        print(f"C0{mode} {cell}: {n - len(bad)}/{n} bit-exact, mismatch {len(bad)}")
        if bad:
            print("   examples:", json.dumps(bad[:3], ensure_ascii=False))

    probe_gs = list(range(0, 60))
    atasks = [(fam, gs, kb) for fam in K.FAMILIES for gs in probe_gs for kb in (1, 3)]
    with Pool(args.workers) as pool:
        arows = pool.map(apparatus_worker, atasks, chunksize=4)
    arows.sort()
    idx = {(f, g, kb): (tf, al, st) for f, g, kb, tf, al, st in arows}
    changed = [{"family": f, "global_s": g,
                "kb3_fires": idx[(f, g, 3)][0], "kb1_fires": idx[(f, g, 1)][0],
                "kb3_alive": idx[(f, g, 3)][1], "kb1_alive": idx[(f, g, 1)][1]}
               for f in K.FAMILIES for g in probe_gs
               if idx[(f, g, 1)][0] != idx[(f, g, 3)][0]]
    gates["C0g_apparatus_wired"] = {
        "pass": len(changed) > 0, "n_probe_lives": len(atasks),
        "n_lives_where_kb1_fires_differ": len(changed), "examples": changed[:8]}
    print(f"C0g apparatus: {len(changed)}/{len(probe_gs) * len(K.FAMILIES)} lives "
          f"change fire count when K_B 3->1")

    allpass = all(g["pass"] for g in gates.values())
    out = {"doc": "docs/1054 C0 gates", "prereg": os.path.relpath(PREREG, ROOT),
           "new_band_consumed": 0, "band_used": "arb1045 band3 (already registered)",
           "n_lives_C0a": res["C0a"]["n"], "n_lives_C0b": res["C0b"]["n"],
           "gates": gates, "pass": allpass, "seconds": round(time.time() - t0, 2)}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\nC0 overall:", "PASS" if allpass else "RED - STOP, do not run Stage B")
    print("wrote", os.path.relpath(OUT, ROOT), f"({out['seconds']}s)")
    return 0 if allpass else 1


if __name__ == "__main__":
    raise SystemExit(main())