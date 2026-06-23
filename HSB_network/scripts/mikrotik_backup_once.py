"""One-shot MikroTik backup: export .rsc + binary .backup and fetch via SFTP.

Usage:
    python scripts/mikrotik_backup_once.py <DEV_INDEX> <tag>
"""
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import paramiko

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from netconn import ENV_PATH, get_device, load_env, normalize_type  # noqa: E402


def slug(text: str) -> str:
    text = re.sub(r"[^A-Za-z0-9._-]+", "-", text.strip())
    return text.strip("-").lower() or "device"


def ssh_client(dev):
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(
        hostname=dev["host"],
        port=dev["port"],
        username=dev["user"],
        password=dev["password"],
        look_for_keys=False,
        allow_agent=False,
        timeout=30,
        banner_timeout=30,
        auth_timeout=30,
    )
    return c


def run(c, cmd, timeout=90):
    stdin, stdout, stderr = c.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode(errors="replace")
    err = stderr.read().decode(errors="replace")
    if err.strip():
        raise RuntimeError(f"{cmd}: {err.strip()}")
    return out


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)

    idx = int(sys.argv[1])
    tag = slug(sys.argv[2])
    env = load_env(ENV_PATH)
    dev = get_device(env, idx)
    dtype = normalize_type(dev["type"])
    if dtype != "mikrotik":
        raise SystemExit(f"DEV{idx} is not mikrotik: {dev['type']}")

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    base = f"{stamp}-{tag}"
    out_dir = ROOT / "backups" / slug(dev["name"])
    out_dir.mkdir(parents=True, exist_ok=True)

    c = ssh_client(dev)
    try:
        print(f"Creating RouterOS export: {base}.rsc")
        run(c, f"/export file={base}", timeout=90)
        print(f"Creating RouterOS binary backup: {base}.backup")
        run(c, f"/system backup save name={base}", timeout=90)
        time.sleep(3)
        # RouterOS can wrap long file names in `/file print`, so avoid exact
        # string validation here. The following SFTP get is the real check.
        run(c, f"/file print where name~\"{base}\"", timeout=30)
    finally:
        c.close()

    t = paramiko.Transport((dev["host"], dev["port"]))
    t.connect(username=dev["user"], password=dev["password"])
    sftp = paramiko.SFTPClient.from_transport(t)
    try:
        fetched = []
        for ext in ("rsc", "backup"):
            remote = f"{base}.{ext}"
            local = out_dir / remote
            sftp.get(remote, str(local))
            size = local.stat().st_size
            if size <= 0:
                raise RuntimeError(f"Fetched backup is empty: {local}")
            fetched.append((local, size))
    finally:
        sftp.close()
        t.close()

    for local, size in fetched:
        print(f"{local} {size} bytes")


if __name__ == "__main__":
    main()
