"""Quick test: chỉ run `ssh -l admin 192.168.88.1` rồi đợi 30s xem có output không."""
import sys
import time
from pathlib import Path
import paramiko

sys.path.insert(0, str(Path(__file__).resolve().parent))
from netconn import load_env, get_device

env = load_env(Path(__file__).resolve().parent.parent / ".netdevices.env")
cisco = get_device(env, 3)

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(cisco["host"], cisco["port"], cisco["user"], cisco["password"],
          look_for_keys=False, allow_agent=False, timeout=20)
chan = c.invoke_shell()
chan.settimeout(45)

time.sleep(2)
while chan.recv_ready():
    print(chan.recv(65535).decode(errors="replace"), end="")

chan.send("terminal length 0\n")
time.sleep(1.5)
while chan.recv_ready():
    print(chan.recv(65535).decode(errors="replace"), end="")

print("\n>>> sending: ssh -l admin 192.168.88.1")
chan.send("ssh -l admin 192.168.88.1\n")

# Stream output for 40 seconds
end = time.time() + 40
got_password_prompt = False
sent_password = False
while time.time() < end:
    if chan.recv_ready():
        chunk = chan.recv(65535)
        text = chunk.decode(errors="replace")
        print(text, end="", flush=True)
        if not sent_password and ("assword:" in text or "Password" in text):
            time.sleep(0.5)
            chan.send("\n")  # empty password
            sent_password = True
            print("\n>>> sent: <Enter> for empty password")
    else:
        time.sleep(0.2)

print("\n=== done streaming ===")
c.close()
