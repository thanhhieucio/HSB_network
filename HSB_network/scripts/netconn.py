"""
Connect to a network device defined in ../.netdevices.env and run commands.

Usage:
    python netconn.py <DEV_INDEX> [command1] [command2] ...

Examples:
    python netconn.py 1                                    # interactive: run a default health-check
    python netconn.py 1 "get system status" "get system performance status"
"""
import os
import socket
import sys
import time
from pathlib import Path

import paramiko

# Force UTF-8 stdout (Windows default cp1252 mangles Vietnamese characters)
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# Monkey-patch paramiko 3.x to re-enable legacy ssh-rsa host key decoder
# (needed for old Ruijie/Huawei/H3C/Cisco devices).
if "ssh-rsa" not in paramiko.Transport._key_info:
    paramiko.Transport._key_info["ssh-rsa"] = paramiko.RSAKey

ENV_PATH = Path(__file__).resolve().parent.parent / ".netdevices.env"

TYPE_ALIASES = {
    "cisco": "cisco_ios",
    "ios": "cisco_ios",
    "cisco-ios": "cisco_ios",
    "fortigate": "fortinet",
}


def load_env(path: Path) -> dict:
    env = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()
    return env


def get_device(env: dict, idx: int) -> dict:
    p = f"DEV{idx}_"
    return {
        "name": env.get(p + "NAME", ""),
        "host": env.get(p + "HOST", ""),
        "port": int(env.get(p + "PORT", "22") or 22),
        "user": env.get(p + "USER", ""),
        "password": env.get(p + "PASS", ""),
        "key": env.get(p + "KEY", ""),
        "type": env.get(p + "TYPE", ""),
        "note": env.get(p + "NOTE", ""),
    }


def normalize_type(dtype: str) -> str:
    dtype = (dtype or "").strip().lower()
    return TYPE_ALIASES.get(dtype, dtype)


def _connect_legacy_transport(host, port, user, password, key=""):
    """Manual Transport with all legacy SSH algorithms enabled.

    Required for old Ruijie / Huawei / H3C devices that only offer ssh-rsa
    + diffie-hellman-group14-sha1 — paramiko 3.x removed these from defaults.
    Returns a wrapper that mimics SSHClient (has .exec_command, .invoke_shell, .close).
    """
    sock = socket.create_connection((host, port), timeout=30)
    t = paramiko.Transport(sock)
    t.banner_timeout = 30
    t._preferred_keys = (
        "ssh-rsa", "ssh-dss",
        "rsa-sha2-512", "rsa-sha2-256",
        "ssh-ed25519", "ecdsa-sha2-nistp256", "ecdsa-sha2-nistp384",
        "ecdsa-sha2-nistp521",
    )
    t._preferred_kex = (
        "curve25519-sha256@libssh.org", "curve25519-sha256",
        "ecdh-sha2-nistp256", "ecdh-sha2-nistp384", "ecdh-sha2-nistp521",
        "diffie-hellman-group-exchange-sha256",
        "diffie-hellman-group16-sha512", "diffie-hellman-group14-sha256",
        "diffie-hellman-group14-sha1", "diffie-hellman-group1-sha1",
        "diffie-hellman-group-exchange-sha1",
    )
    t._preferred_pubkeys = t._preferred_keys
    if key:
        key_obj = paramiko.RSAKey.from_private_key_file(key)
        t.connect(username=user, pkey=key_obj)
    else:
        t.connect(username=user, password=password)

    class _Wrap:
        def __init__(self, transport):
            self._t = transport
        def exec_command(self, cmd, timeout=15):
            chan = self._t.open_session(timeout=timeout)
            chan.settimeout(timeout)
            chan.exec_command(cmd)
            return None, chan.makefile("rb"), chan.makefile_stderr("rb")
        def invoke_shell(self):
            chan = self._t.open_session()
            chan.get_pty()
            chan.invoke_shell()
            return chan
        def close(self):
            self._t.close()
    return _Wrap(t)


def _connect(host, port, user, password, key=""):
    def _attempt(disabled_algorithms=None):
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        kwargs = dict(
            hostname=host, port=port, username=user,
            look_for_keys=False, allow_agent=False,
            timeout=30, banner_timeout=30, auth_timeout=30,
        )
        if key:
            kwargs["key_filename"] = key
        else:
            kwargs["password"] = password
        if disabled_algorithms:
            kwargs["disabled_algorithms"] = disabled_algorithms
        client.connect(**kwargs)
        return client
    try:
        return _attempt()
    except paramiko.ssh_exception.IncompatiblePeer:
        try:
            return _attempt({
                "pubkeys": ["rsa-sha2-512", "rsa-sha2-256"],
                "keys": ["rsa-sha2-512", "rsa-sha2-256"],
            })
        except paramiko.ssh_exception.IncompatiblePeer:
            return _connect_legacy_transport(host, port, user, password, key)
    except paramiko.SSHException as exc:
        msg = str(exc).lower()
        if "signature verification" in msg or "no acceptable host key" in msg:
            return _connect_legacy_transport(host, port, user, password, key)
        raise


def run_exec(host, port, user, password, commands, key=""):
    """Run each command as a separate SSH exec channel.

    Suitable for MikroTik RouterOS, Linux, OpenWrt — devices where the SSH
    server honors a per-command exec request and returns clean stdout.
    """
    client = _connect(host, port, user, password, key)
    try:
        for cmd in commands:
            print(f"\n--- CMD: {cmd} ---")
            _, out, err = client.exec_command(cmd, timeout=15)
            print(out.read().decode(errors="replace"), end="")
            e = err.read().decode(errors="replace")
            if e:
                print(f"[stderr] {e}", end="")
    finally:
        client.close()


def run_shell(host, port, user, password, commands, key="", prompt_wait=1.5):
    """Open an interactive shell (needed for FortiGate / Cisco-style CLI)."""
    client = _connect(host, port, user, password, key)
    chan = client.invoke_shell()
    chan.settimeout(10)
    time.sleep(prompt_wait)
    banner = b""
    while chan.recv_ready():
        banner += chan.recv(65535)
    print("--- BANNER ---")
    print(banner.decode(errors="replace"))

    for cmd in commands:
        print(f"\n--- CMD: {cmd} ---")
        chan.send(cmd + "\n")
        time.sleep(prompt_wait)
        out = b""
        # Read until no more data is ready (some FortiGate outputs paginate)
        end = time.time() + 8
        while time.time() < end:
            if chan.recv_ready():
                chunk = chan.recv(65535)
                out += chunk
                # If pagination prompt "--More--" appears, send space
                if b"--More--" in chunk:
                    chan.send(" ")
                end = time.time() + 2
            else:
                time.sleep(0.2)
                if not chan.recv_ready():
                    # extra grace
                    time.sleep(0.5)
                    if not chan.recv_ready():
                        break
        print(out.decode(errors="replace"))

    chan.close()
    client.close()


DEFAULTS = {
    "fortinet": [
        "config global",
        "get system status",
        "get system performance status",
        "diagnose sys top-summary",
        "end",
    ],
    "mikrotik": [
        "/system identity print",
        "/system resource print",
        "/interface print",
        "/ip address print",
    ],
    "linux": ["uname -a", "uptime", "ip -br a"],
    "openwrt": ["uname -a", "uptime", "ip -br a"],
    "cisco_ios": [
        "show version | include IOS|uptime|Model",
        "show ip interface brief",
        "show cdp neighbors detail",
        "show arp",
        "show ip dhcp binding",
        "show mac address-table count",
    ],
    "ruijie": [
        "show version",
        "show ip interface brief",
        "show lldp neighbor detail",
        "show arp",
        "show ip dhcp server binding",
        "show mac-address-table count",
    ],
    "draytek": [
        "show system",
        "show ip",
        "show interface",
        "show vlan",
    ],
}

EXEC_TYPES = {"mikrotik", "linux", "openwrt", "ubiquiti"}
IOS_LIKE_TYPES = {"cisco_ios", "ruijie", "draytek"}


def main():
    if not ENV_PATH.exists():
        sys.exit(f"ERROR: env file not found: {ENV_PATH}")

    if len(sys.argv) < 2:
        sys.exit(__doc__)

    idx = int(sys.argv[1])
    extra_cmds = sys.argv[2:]

    env = load_env(ENV_PATH)
    dev = get_device(env, idx)

    if not dev["host"] or not dev["user"]:
        sys.exit(f"ERROR: DEV{idx} thiếu HOST hoặc USER trong {ENV_PATH}")

    dtype = normalize_type(dev["type"])
    if not dtype:
        sys.exit(f"ERROR: DEV{idx} thiếu TYPE trong {ENV_PATH}")
    print(f"Connecting to {dev['name']} ({dev['host']}:{dev['port']}) as {dev['user']} [type={dtype}] ...")

    cmds = extra_cmds if extra_cmds else DEFAULTS.get(dtype, DEFAULTS["fortinet"])
    if dtype in IOS_LIKE_TYPES:
        cmds = ["terminal length 0"] + list(cmds)

    try:
        if dtype in EXEC_TYPES:
            run_exec(dev["host"], dev["port"], dev["user"], dev["password"], cmds, dev["key"])
        else:
            run_shell(dev["host"], dev["port"], dev["user"], dev["password"], cmds, dev["key"])
    except paramiko.AuthenticationException:
        sys.exit("ERROR: authentication failed (sai user/password hoặc trusted-host chặn IP)")
    except Exception as e:
        sys.exit(f"ERROR: {e}")


if __name__ == "__main__":
    main()
