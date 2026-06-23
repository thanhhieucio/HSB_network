"""Dump full running-config from a FortiGate to a local file.

Usage:
    python backup_config.py <DEV_INDEX> [output_file]
"""
import sys, time
from pathlib import Path
from datetime import datetime
import paramiko

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".netdevices.env"

env = {}
for line in ENV.read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.strip().startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()

idx = int(sys.argv[1]) if len(sys.argv) > 1 else 1
p = f"DEV{idx}_"
host = env[p + "HOST"]
port = int(env.get(p + "PORT", "22") or 22)
user = env[p + "USER"]
pw = env[p + "PASS"]
name = env.get(p + "NAME", f"dev{idx}")

if len(sys.argv) > 2:
    out_file = Path(sys.argv[2])
else:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_file = ROOT / "backups" / f"{name}_{ts}.conf"

out_file.parent.mkdir(parents=True, exist_ok=True)

print(f"Connecting to {name} ({host}:{port}) as {user} ...")
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(host, port=port, username=user, password=pw,
          look_for_keys=False, allow_agent=False, timeout=10)

chan = c.invoke_shell()
chan.settimeout(180)
time.sleep(1.5)
while chan.recv_ready():
    chan.recv(65535)

chan.send("show full-configuration\n")

buf = b""
end = time.time() + 180  # hard cap 3 minutes
last_data = time.time()
while time.time() < end:
    if chan.recv_ready():
        chunk = chan.recv(65535)
        buf += chunk
        last_data = time.time()
        # Auto-press space for pagination
        if b"--More--" in chunk:
            chan.send(" ")
    else:
        # No new data for 4s after last receive → likely finished
        if time.time() - last_data > 4:
            break
        time.sleep(0.2)

chan.close()
c.close()

text = buf.decode(errors="replace")
# Strip --More-- artifacts and the trailing space-press echo
clean_lines = []
for line in text.splitlines():
    if "--More--" in line:
        # Sometimes the line is "--More--          actual config..."
        # Keep what's after the marker
        line = line.split("--More--", 1)[1].lstrip()
        if not line:
            continue
    clean_lines.append(line)

out_text = "\n".join(clean_lines)
out_file.write_text(out_text, encoding="utf-8")

size_kb = out_file.stat().st_size / 1024
line_count = out_text.count("\n")
print(f"Saved: {out_file}")
print(f"Size:  {size_kb:.1f} KB ({line_count} lines)")
