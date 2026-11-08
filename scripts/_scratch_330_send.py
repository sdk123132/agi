"""docs/330 client: bundle everything, run a given remote script on ac922, pull its JSON."""
from __future__ import annotations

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
REMOTE_BASE = "agi_plan"


def build_zip(path: Path) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted((ROOT / "scripts").glob("*.py")):
            z.write(p, p.relative_to(ROOT).as_posix())
        for d in ("src/viability_agi", "configs"):
            base = ROOT / d
            if not base.exists():
                continue
            for p in base.rglob("*"):
                if p.is_file() and "__pycache__" not in p.parts:
                    z.write(p, p.relative_to(ROOT).as_posix())
    print("zip bytes", path.stat().st_size)


def main() -> int:
    script = sys.argv[1]
    out_name = sys.argv[2]
    zip_path = ROOT / "results" / "_ac922_plan_bundle.zip"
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
    print("mkdir", rc, o.strip()[:60], e.strip()[:120])
    sftp = cli.open_sftp()
    sftp.put(str(zip_path), posixpath.join(remote_dir, "bundle.zip"))
    sftp.close()

    cmd = (f"cd ~/{remote_dir} && python3 -c \"import zipfile;zipfile.ZipFile('bundle.zip').extractall('.')\" && "
           f"PLAN_WORKERS=6 python3 scripts/{script}")
    t0 = time.time()
    rc, o, e = run(cmd, timeout=3600)
    print("---- remote rc", rc, "seconds", round(time.time() - t0, 1))
    print(o.strip()[-2500:])
    if e.strip():
        print("---- stderr ----\n" + e.strip()[-1500:])
    if rc != 0:
        return 3

    local = ROOT / "results" / out_name
    sftp = cli.open_sftp()
    sftp.get(posixpath.join(remote_dir, "results", out_name), str(local))
    sftp.close()
    cli.close()
    print("pulled", local, local.stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
