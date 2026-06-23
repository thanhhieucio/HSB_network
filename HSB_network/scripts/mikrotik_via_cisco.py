"""Survey MikroTik CRS328 at 192.168.88.1 through Cisco Core DEV3.

The CRS328 factory-side address only replies to the Cisco Core path in this
environment, so this helper opens a nested SSH session from DEV3.

Usage:
    python scripts/mikrotik_via_cisco.py

This script is intentionally survey-only. Do config changes manually with the
backup-before-modify procedure from CLAUDE.md.
"""
import sys
import time
from pathlib import Path

import paramiko

ENV_PATH = Path(__file__).resolve().parent.parent / ".netdevices.env"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from netconn import get_device, load_env  # noqa: E402

env = load_env(ENV_PATH)
cisco = get_device(env, 3)

print(f"[1/3] Connect Cisco Core {cisco['host']} ...")
client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(
    hostname=cisco["host"],
    port=cisco["port"],
    username=cisco["user"],
    password=cisco["password"],
    look_for_keys=False,
    allow_agent=False,
    timeout=30,
    banner_timeout=30,
    auth_timeout=30,
)
chan = client.invoke_shell()
chan.settimeout(60)


def read_until_idle(seconds_idle=2.0, max_wait=20.0):
    """Read from channel until no data arrives for `seconds_idle` seconds."""
    buf = b""
    last_recv = time.time()
    start = time.time()
    while time.time() - start < max_wait:
        if chan.recv_ready():
            chunk = chan.recv(65535)
            buf += chunk
            last_recv = time.time()
            if b"--More--" in chunk:
                chan.send(b" ")
        else:
            if time.time() - last_recv > seconds_idle:
                break
            time.sleep(0.1)
    return buf.decode(errors="replace")


def send(line, idle=2.0, max_wait=20.0):
    chan.send(line + "\n")
    return read_until_idle(idle, max_wait)


print(read_until_idle(2.0, 5.0))
print(send("terminal length 0"))

print("\n[2/3] Nested SSH to MikroTik 192.168.88.1 (survey-only) ...")
chan.send("ssh -l admin 192.168.88.1\n")
banner = read_until_idle(seconds_idle=3.0, max_wait=25.0)
print("=== nested-ssh open ===")
print(banner)

if "yes/no" in banner.lower() or "continue connecting" in banner.lower():
    chan.send("yes\n")
    print(read_until_idle(2.0, 10.0))

if "assword" in banner:
    chan.send("\n")
    print(read_until_idle(2.5, 12.0))

chan.send("n\n")
print(read_until_idle(2.0, 8.0))


def mt(cmd, idle=2.0, max_wait=15.0):
    print(f"\n--- MT: {cmd} ---")
    chan.send(cmd + "\n")
    out = read_until_idle(idle, max_wait)
    print(out)
    return out


for command in [
    "/system identity print",
    "/system resource print",
    "/interface print",
    "/interface bridge print",
    "/interface bridge port print",
    "/interface vlan print",
    "/ip address print",
    "/ip route print",
    "/user print",
]:
    mt(command)

print("\n[3/3] survey mode - no changes applied.")
chan.send("/quit\n")
print(read_until_idle(2.0, 8.0))
chan.send("exit\n")
time.sleep(1)
client.close()
print("\n=== done ===")
