"""Capture FortiGate IPS update debug logs over a longer window."""
import sys, time
from pathlib import Path
import paramiko

ENV = Path(__file__).resolve().parent.parent / ".netdevices.env"
env = {}
for line in ENV.read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.strip().startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()

host = env["DEV1_HOST"]
port = int(env.get("DEV1_PORT", 22))
user = env["DEV1_USER"]
pw = env["DEV1_PASS"]

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(host, port=port, username=user, password=pw, look_for_keys=False, allow_agent=False, timeout=10)
chan = c.invoke_shell()
chan.settimeout(60)
time.sleep(1.5)
while chan.recv_ready():
    chan.recv(65535)

def send(cmd, wait=1.0):
    chan.send(cmd + "\n")
    time.sleep(wait)

# Enable debug capture
send("diagnose debug reset", 0.5)
send("diagnose debug console timestamp enable", 0.5)
send("diagnose debug application update -1", 0.5)
send("diagnose debug enable", 0.5)
send("execute update-ips", 0.5)

# Drain output for ~40 seconds
out = b""
end = time.time() + 40
while time.time() < end:
    if chan.recv_ready():
        out += chan.recv(65535)
    else:
        time.sleep(0.5)

send("diagnose debug disable", 0.5)
send("diagnose debug reset", 0.5)
time.sleep(1)
while chan.recv_ready():
    out += chan.recv(65535)

print(out.decode(errors="replace"))
chan.close()
c.close()
