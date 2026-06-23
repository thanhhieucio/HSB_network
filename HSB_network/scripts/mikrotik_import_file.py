"""Upload a local RouterOS .rsc file and import it on a MikroTik device.

Usage:
    python scripts/mikrotik_import_file.py <DEV_INDEX> <local_rsc> [remote_name]
"""
import sys
from pathlib import Path

import paramiko

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from netconn import ENV_PATH, get_device, load_env, normalize_type  # noqa: E402


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    idx = int(sys.argv[1])
    local = Path(sys.argv[2])
    if not local.exists() or local.stat().st_size <= 0:
        raise SystemExit(f"Missing/empty local file: {local}")
    remote = sys.argv[3] if len(sys.argv) > 3 else local.name

    dev = get_device(load_env(ENV_PATH), idx)
    if normalize_type(dev["type"]) != "mikrotik":
        raise SystemExit(f"DEV{idx} is not mikrotik: {dev['type']}")

    t = paramiko.Transport((dev["host"], dev["port"]))
    t.connect(username=dev["user"], password=dev["password"])
    sftp = paramiko.SFTPClient.from_transport(t)
    try:
        sftp.put(str(local), remote)
    finally:
        sftp.close()
        t.close()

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
    try:
        print(f"Importing {remote} on DEV{idx}...")
        stdin, stdout, stderr = c.exec_command(f"/import file-name={remote}", timeout=120)
        out = stdout.read().decode(errors="replace")
        err = stderr.read().decode(errors="replace")
        if out.strip():
            print(out, end="" if out.endswith("\n") else "\n")
        if err.strip():
            print(err, file=sys.stderr, end="" if err.endswith("\n") else "\n")
            raise SystemExit(1)
    finally:
        c.close()


if __name__ == "__main__":
    main()
