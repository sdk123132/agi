"""1316: H2 use-time check independent-band replication (chain, new bands 2268000/2268100).

Replicate 1289 H2 discrimination on two new independent bands (hard rule 3, adoption prereq).
Runtime-set H2.BAND (no inbox source modification). hyb_ref OFF vs ON epoch_strict, S protocol,
100 lives/family. Recompute discrimination from out_rows audit (used out/amb, wrong).
src/ untouched, results/ append-only.
"""
from __future__ import annotations
import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)
import argparse, json, sys, time
from multiprocessing import Pool
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "inbox"))
import glm_h2_use_time_wiring as H2

OUT = ROOT / "results" / "h2_replicate_20261115.json"
BANDS = (2_268_000, 2_268_100)
N = 100


def band_worker(band):
    H2.BAND = band  # runtime override, no source modification
    out = {}
    for tag, mode in [("off", ("off", "hyb_ref")), ("on", ("on", "hyb_ref", "epoch_strict"))]:
        used = used_wrong = down = down_wrong = 0
        alive = 0
        for fam in H2.FAMS:
            for s in range(N):
                row, out_rows, in_cnt = H2.run_life(mode, fam, s, "S")
                alive += row["alive"]
                for r in out_rows:
                    u = r.get("used", ""); w = r.get("wrong", 0)
                    if u == "out":
                        used += 1; used_wrong += w
                    elif u == "amb":
                        down += 1; down_wrong += w
        out[tag] = {"used": used, "used_wrong": used_wrong, "down": down, "down_wrong": down_wrong,
                    "alive": alive,
                    "used_wrong_rate": round(used_wrong / used, 4) if used else None,
                    "down_wrong_rate": round(down_wrong / down, 4) if down else None}
    return band, out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    if OUT.exists():
        print("REFUSING to overwrite", OUT); return 2
    t0 = time.time()
    with Pool(args.workers) as pool:
        results = pool.map(band_worker, list(BANDS))
    per_band = {}
    for band, out in results:
        off = out["off"]; on = out["on"]
        # H1: ON used wrong 0 + downgraded all wrong + OFF used_wrong > 0
        on_used_clean = (on["used"] > 0 and on["used_wrong"] == 0)
        on_down_allwrong = (on["down"] > 0 and on["down_wrong"] == on["down"])
        off_has_wrong = (off["used_wrong"] > 0)
        no_event = (on["used"] == 0 and on["down"] == 0)
        if no_event or not off_has_wrong:
            v = "H4_no_event"
        elif on_used_clean and on_down_allwrong:
            v = "H1_replicated"
        elif on["used_wrong"] > 0 or (on["down"] > 0 and on["down_wrong"] < on["down"]):
            v = "H3_not_replicated"
        else:
            v = "H4_no_event"
        per_band[str(band)] = {"off": off, "on": on, "verdict": v}
    vs = [p["verdict"] for p in per_band.values()]
    if all(v == "H1_replicated" for v in vs):
        overall = "H1_replicated"
    elif all(v == "H3_not_replicated" for v in vs):
        overall = "H3_not_replicated"
    elif all(v == "H4_no_event" for v in vs):
        overall = "H4_no_event"
    elif "H1_replicated" in vs:
        overall = "H2_partial"
    else:
        overall = "H2_partial"
    payload = {"probe": "h2_replicate", "date": "2026-11-15", "docs": "1316/1317",
               "bands": list(BANDS), "n_per_family": N, "per_band": per_band,
               "overall_verdict": overall, "elapsed_s": round(time.time() - t0, 1)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("overall", overall, flush=True)
    for band, p in per_band.items():
        print(band, p["verdict"], "OFF used/wrong", p["off"]["used"], p["off"]["used_wrong"],
              "ON used/wrong", p["on"]["used"], p["on"]["used_wrong"],
              "ON down/wrong", p["on"]["down"], p["on"]["down_wrong"], flush=True)
    print("wrote", OUT, "elapsed", payload["elapsed_s"], flush=True)


if __name__ == "__main__":
    main()