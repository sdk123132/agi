"""One-shot: probe the local box (CUDA / VRAM / torch) into results/hw_probe_5070.json.

docs/0 of the standing brief asks for this at the start of a round.  Read-only: no installs,
no torch download, no driver change.  If torch is absent the field stays null and that is the
honest answer.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "results", "hw_probe_5070.json")


def main() -> int:
    out = {"probed_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "host": platform.node(), "platform": platform.platform(),
           "python": sys.version.split()[0],
           "python_exe": sys.executable,
           "nvidia_smi": None, "torch": None}
    smi = shutil.which("nvidia-smi")
    if smi:
        try:
            r = subprocess.run([smi, "--query-gpu=name,driver_version,memory.total,memory.used",
                                "--format=csv,noheader"], capture_output=True, text=True,
                               timeout=30)
            out["nvidia_smi"] = {"returncode": r.returncode,
                                 "rows": [x.strip() for x in r.stdout.splitlines() if x.strip()],
                                 "stderr": r.stderr.strip()[:400]}
        except Exception as exc:  # noqa: BLE001
            out["nvidia_smi"] = {"error": repr(exc)}
    else:
        out["nvidia_smi"] = {"error": "nvidia-smi not on PATH"}
    try:
        import torch  # noqa: PLC0415
        out["torch"] = {"version": torch.__version__,
                        "cuda_available": bool(torch.cuda.is_available()),
                        "cuda_device_count": int(torch.cuda.device_count()),
                        "cuda_version": getattr(torch.version, "cuda", None),
                        "bf16_supported": bool(torch.cuda.is_bf16_supported())
                        if torch.cuda.is_available() else None}
        if torch.cuda.is_available():
            p = torch.cuda.get_device_properties(0)
            out["torch"]["device0"] = {"name": p.name,
                                       "total_memory_gb": round(p.total_memory / 2 ** 30, 2),
                                       "capability": list(torch.cuda.get_device_capability(0))}
    except Exception as exc:  # noqa: BLE001
        out["torch"] = {"error": repr(exc)}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
