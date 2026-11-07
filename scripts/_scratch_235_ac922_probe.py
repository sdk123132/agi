"""Probe the ac922 hosts over paramiko (ssh.exe is unusable in this runtime)."""
import os
import socket
import sys

import paramiko

KEY = os.path.expanduser("~/.ssh/id_rsa")
TARGETS = [
    ("ac922", "192.168.1.243", 22, "debian"),
    ("ac922-bmc", "192.168.1.200", 2200, "root"),
]
CMD = "hostname; uname -m; python3 -V; python3 -c 'import numpy;print(\"numpy\",numpy.__version__)' 2>&1 | tail -1; nproc"


def try_host(name, host, port, user, timeout=8):
    out = {"name": name, "host": host, "port": port, "user": user}
    sock = None
    try:
        sock = socket.create_connection((host, port), timeout=timeout)
        out["tcp"] = "open"
    except Exception as e:
        out["tcp"] = f"closed ({type(e).__name__})"
        return out
    finally:
        if sock:
            sock.close()

    cli = paramiko.SSHClient()
    cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    key = None
    for cand in (KEY, KEY + ".pub"):
        if os.path.exists(cand) and not cand.endswith(".pub"):
            try:
                key = paramiko.RSAKey.from_private_key_file(cand)
                break
            except Exception as e:
                out["key_error"] = f"{type(e).__name__}: {e}"
    try:
        cli.connect(hostname=host, port=port, username=user, pkey=key,
                    timeout=timeout, allow_agent=True, look_for_keys=True,
                    banner_timeout=timeout, auth_timeout=timeout)
        _, stdout, stderr = cli.exec_command(CMD, timeout=15)
        out["auth"] = "ok"
        out["out"] = stdout.read().decode(errors="replace").strip()
        out["err"] = stderr.read().decode(errors="replace").strip()[:200]
    except Exception as e:
        out["auth"] = f"{type(e).__name__}: {e}"
    finally:
        cli.close()
    return out


for t in TARGETS:
    r = try_host(*t)
    print("=" * 60)
    for k, v in r.items():
        print(f"{k}: {v}")
