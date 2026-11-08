"""docs/327 client: bundle the needed files, run on ac922 over paramiko, pull the JSON back.

POSIX zip entries (docs/235 lesson), dependency chain included, configs/ included.
"""
from __future__ import annotations

import json
import os
import posixpath
import sys
import time
import zipfile
from pathlib import Path

import paramiko

ROOT = Path(r"C:\Users\MR\Desktop\论文\11_具身自学习AGI")
HOST, PORT, USER = "192.168.1.243", 22, "debian"
KEY = os.path.expanduser("~/.ssh/id_rsa")
REMOTE_BASE = "agi_repl"
FILES = [
    "scripts/curiosity_exploration.py",
    "scripts/l2real_neural_transfer.py",
    "scripts/neural_carrier.py",
    "scripts/seg_stats.py",
    "scripts/_scratch_327_ac922_replicate.py",
]
DIRS = ["src/viability_agi", "configs"]
OUT_REMOTE = "results/ac922_replication_20261108.json"
OUT_LOCAL = ROOT / "results" / "ac922_replication_20261108.json"


def build_zip(path: Path) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        # all top-level harness modules: the import chain has bitten three times
        # (floor_feasibility / pvision_structure / episodic_action_probe, docs/235)
        for p in sorted((ROOT / "scripts").glob("*.py")):
            z.write(p, p.relative_to(ROOT).as_posix())
        for d in DIRS:
            base = ROOT / d
            if not base.exists():
                continue
            for p in base.rglob("*"):
                if p.is_file() and "__pycache__" not in p.parts:
                    z.write(p, p.relative_to(ROOT).as_posix())
    print("zip bytes", path.stat().st_size)


def main() -> int:
    zip_path = ROOT / "results" / "_ac922_repl_bundle.zip"
    build_zip(zip_path)

    stamp = time.strftime("%H%M%S")
    remote_dir = posixpath.join(REMOTE_BASE, f"run_{stamp}")
    cli = paramiko.SSHClient()
    cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    cli.connect(HOST, port=PORT, username=USER,
                pkey=paramiko.RSAKey.from_private_key_file(KEY), timeout=15,
                banner_timeout=20, auth_timeout=20)

    def run(cmd, timeout=3600):
        _, out, err = cli.exec_command(cmd, timeout=timeout)
        o = out.read().decode(errors="replace")
        e = err.read().decode(errors="replace")
        return out.channel.recv_exit_status(), o, e

    rc, o, e = run(f"mkdir -p ~/{remote_dir}/results && echo ok")
    print("mkdir", rc, o.strip()[:80], e.strip()[:120])

    sftp = cli.open_sftp()
    sftp.put(str(zip_path), posixpath.join(remote_dir, "bundle.zip"))
    sftp.close()
    print("uploaded")

    cmd = (f"cd ~/{remote_dir} && python3 -c \"import zipfile;zipfile.ZipFile('bundle.zip').extractall('.')\" && "
           f"python3 -c 'import numpy,sys;print(numpy.__version__, sys.platform)' && "
           f"AC922_WORKERS=6 python3 scripts/_scratch_327_ac922_replicate.py")
    t0 = time.time()
    rc, o, e = run(cmd, timeout=3600)
    print("---- remote rc", rc, "seconds", round(time.time() - t0, 1))
    print(o.strip()[-2000:])
    if e.strip():
        print("---- stderr ----")
        print(e.strip()[-1500:])

    if rc != 0:
        print("REMOTE FAILED")
        return 3

    sftp = cli.open_sftp()
    sftp.get(posixpath.join(remote_dir, OUT_REMOTE), str(OUT_LOCAL))
    sftp.close()
    cli.close()
    print("pulled", OUT_LOCAL, OUT_LOCAL.stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
