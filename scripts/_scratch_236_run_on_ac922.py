"""Run the interface probe on ac922 over paramiko and pull the result back.

ssh.exe is unusable in this runtime, so transport is paramiko/SFTP. The bundle is
the same zip that was staged for SCNet, so the code and coefficients are identical
to the local run (coefficient md5 is re-verified inside the probe itself).

usage: python _scratch_236_run_on_ac922.py [--workers 6]
"""
import json
import os
import posixpath
import sys
import time

import paramiko

HOST, PORT, USER = "192.168.1.243", 22, "debian"
KEY = os.path.expanduser("~/.ssh/id_rsa")
LOCAL_ZIP = r"C:\Users\MR\.sclaw\workspace\outputs\probe_bundle_posix.zip"
REMOTE_BASE = "agi_probe"
LOCAL_OUT = r"C:\Users\MR\Desktop\论文\11_具身自学习AGI\results\interface_probe_ac922_20261107.json"


def main() -> int:
    workers = "6"
    if "--workers" in sys.argv:
        workers = sys.argv[sys.argv.index("--workers") + 1]
    stamp = time.strftime("%H%M%S")
    remote_dir = posixpath.join(REMOTE_BASE, f"run_{stamp}")

    cli = paramiko.SSHClient()
    cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    cli.connect(HOST, port=PORT, username=USER,
                pkey=paramiko.RSAKey.from_private_key_file(KEY), timeout=10,
                banner_timeout=15, auth_timeout=15)

    def run(cmd, timeout=1800):
        _, out, err = cli.exec_command(cmd, timeout=timeout)
        o = out.read().decode(errors="replace")
        e = err.read().decode(errors="replace")
        rc = out.channel.recv_exit_status()
        return rc, o, e

    rc, o, e = run(f"mkdir -p ~/{remote_dir} && echo ok")
    print("mkdir:", rc, o.strip(), e.strip()[:200])

    sftp = cli.open_sftp()
    sftp.put(LOCAL_ZIP, posixpath.join(remote_dir, "bundle.zip"))
    sftp.close()
    print("uploaded bundle")

    cmd = (f"cd ~/{remote_dir} && "
           f"python3 -c \"import zipfile; zipfile.ZipFile('bundle.zip').extractall('.')\" && "
           f"python3 scripts/interface_probe.py --workers {workers} && "
           f"ls -l results/")
    t0 = time.time()
    rc, o, e = run(cmd, timeout=3600)
    print("---- remote stdout ----")
    print(o.strip()[-3000:])
    if e.strip():
        print("---- remote stderr ----")
        print(e.strip()[-1500:])
    print(f"rc={rc} seconds={time.time() - t0:.1f}")

    rc2, o2, _ = run(f"cd ~/{remote_dir} && cat results/interface_probe_2*.json")
    if rc2 != 0 or not o2.strip():
        print("!! could not read result json")
        cli.close()
        return 1
    data = json.loads(o2)
    data["_executed_on"] = f"ac922 ({HOST}, ppc64le, python3.11)"
    with open(LOCAL_OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print("rate", data["action_change_rate"],
          "per_cell", {k: round(v["change_rate"], 4) for k, v in data["per_cell"].items()})
    print("wrote", LOCAL_OUT)
    cli.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
