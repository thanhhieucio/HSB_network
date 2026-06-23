"""Scheduled config backup for FortiGate + MikroTik.

Pull-based: SSH into each device, export running config, save to
``backups/<device-slug>/auto-<YYYYMMDD-HHMMSS>.<ext>``. Old auto-backups
beyond ``--retention-days`` are deleted.

Usage:
    python auto_backup.py                       # DEV1, DEV2, keep 30 days
    python auto_backup.py --devices 1,2 --retention-days 60
"""
import argparse
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import paramiko

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".netdevices.env"
BACKUP_ROOT = ROOT / "backups"


def load_env():
    env = {}
    for line in ENV.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()
    return env


def get_device(env, idx):
    p = f"DEV{idx}_"
    if p + "HOST" not in env:
        raise KeyError(f"DEV{idx} not in .netdevices.env")
    return {
        "idx": idx,
        "name": env.get(p + "NAME", f"dev{idx}"),
        "host": env[p + "HOST"],
        "port": int(env.get(p + "PORT", "22") or 22),
        "user": env[p + "USER"],
        "password": env.get(p + "PASS", ""),
        "type": env.get(p + "TYPE", "").lower(),
    }


def slug(name):
    s = name.lower().strip()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-") or "device"


def ssh_client(dev):
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(
        dev["host"], port=dev["port"], username=dev["user"],
        password=dev["password"], look_for_keys=False, allow_agent=False,
        timeout=15,
    )
    return c


def backup_fortinet(dev, out_file):
    """FortiGate: invoke shell, send `show full-configuration`, handle pagination."""
    c = ssh_client(dev)
    try:
        chan = c.invoke_shell()
        chan.settimeout(180)
        time.sleep(1.5)
        while chan.recv_ready():
            chan.recv(65535)

        chan.send("show full-configuration\n")

        # Done = config terminator `\nend\n` seen AND prompt returned to idle.
        END_MARKER = re.compile(rb"\nend\s*\r?\n[^\n]*#\s*$")
        buf = b""
        deadline = time.time() + 600
        last_data = time.time()
        done = False
        while time.time() < deadline:
            if chan.recv_ready():
                chunk = chan.recv(65535)
                buf += chunk
                last_data = time.time()
                if b"--More--" in chunk:
                    chan.send(b" ")
                # Check last 200 bytes for end-of-config + prompt
                if END_MARKER.search(buf[-200:]):
                    # Allow a brief grace for trailing bytes
                    time.sleep(0.5)
                    while chan.recv_ready():
                        buf += chan.recv(65535)
                    done = True
                    break
            else:
                if time.time() - last_data > 30:
                    break
                time.sleep(0.2)
        chan.close()
        if not done:
            print(f"  WARN: end-of-config marker not seen — backup may be truncated")
    finally:
        c.close()

    text = buf.decode(errors="replace")
    clean = []
    for line in text.splitlines():
        if "--More--" in line:
            line = line.split("--More--", 1)[1].lstrip()
            if not line:
                continue
        # Strip trailing prompt line ("FortiGate-200F # ") that follows `end`
        if re.match(r"^[\w\-]+\s*#\s*$", line):
            continue
        clean.append(line)
    out_file.write_text("\n".join(clean), encoding="utf-8")


def backup_mikrotik(dev, out_file):
    """MikroTik: trigger `/export file=`, SFTP the .rsc back, delete remote."""
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    remote_name = f"auto-{ts}"
    c = ssh_client(dev)
    try:
        stdin, stdout, stderr = c.exec_command(f"/export file={remote_name}", timeout=60)
        stdout.read()
        stderr.read()
        time.sleep(3)

        # Verify file exists on device before SFTP
        stdin, stdout, stderr = c.exec_command(
            f"/file print where name=\"{remote_name}.rsc\"", timeout=30
        )
        listing = stdout.read().decode(errors="replace")
        if f"{remote_name}.rsc" not in listing:
            raise RuntimeError(f"Export file not found on device: {remote_name}.rsc")

        t = paramiko.Transport((dev["host"], dev["port"]))
        t.connect(username=dev["user"], password=dev["password"])
        sftp = paramiko.SFTPClient.from_transport(t)
        try:
            sftp.get(f"{remote_name}.rsc", str(out_file))
        finally:
            sftp.close()
            t.close()

        # Cleanup remote file
        stdin, stdout, stderr = c.exec_command(
            f"/file remove [find name=\"{remote_name}.rsc\"]", timeout=30
        )
        stdout.read()
    finally:
        c.close()


DISPATCH = {
    "fortinet": backup_fortinet,
    "mikrotik": backup_mikrotik,
}

EXT = {"fortinet": "conf", "mikrotik": "rsc"}


def prune(dir_path, retention_days):
    if not dir_path.exists():
        return 0
    cutoff = datetime.now() - timedelta(days=retention_days)
    removed = 0
    for f in dir_path.glob("auto-*.*"):
        try:
            if datetime.fromtimestamp(f.stat().st_mtime) < cutoff:
                f.unlink()
                removed += 1
        except OSError:
            pass
    return removed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--devices", default="1,2", help="comma-separated DEV indices")
    ap.add_argument("--retention-days", type=int, default=30)
    args = ap.parse_args()

    env = load_env()
    indices = [int(x) for x in args.devices.split(",") if x.strip()]
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")

    print(f"=== auto_backup {ts} | devices={indices} | retention={args.retention_days}d ===")
    failures = 0
    for idx in indices:
        try:
            dev = get_device(env, idx)
        except KeyError as e:
            print(f"[DEV{idx}] SKIP: {e}")
            failures += 1
            continue

        handler = DISPATCH.get(dev["type"])
        if not handler:
            print(f"[DEV{idx}] SKIP: unsupported type '{dev['type']}'")
            continue

        sub = BACKUP_ROOT / slug(dev["name"])
        sub.mkdir(parents=True, exist_ok=True)
        out = sub / f"auto-{ts}.{EXT[dev['type']]}"

        print(f"[DEV{idx}] {dev['name']} ({dev['host']}) -> {out.name}")
        try:
            handler(dev, out)
            size = out.stat().st_size if out.exists() else 0
            if size <= 0:
                print(f"  FAIL: empty file ({size}B)")
                failures += 1
                if out.exists():
                    out.unlink()
                continue
            print(f"  OK: {size/1024:.1f} KB")
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            failures += 1
            if out.exists() and out.stat().st_size == 0:
                out.unlink()
            continue

        removed = prune(sub, args.retention_days)
        if removed:
            print(f"  pruned {removed} old backup(s)")

    print(f"=== done | failures={failures} ===")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
