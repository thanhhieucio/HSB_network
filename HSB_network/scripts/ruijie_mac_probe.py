"""Dump raw Ruijie mac-address-table output."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from netconn import ENV_PATH, get_device, load_env  # noqa: E402
from find_remote_access import _ruijie_shell  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

env = load_env(ENV_PATH)
dev = get_device(env, 9)
print(f"--- DEV9 {dev['name']} ({dev['host']}) ---")
for cmd in [
    "show mac-address-table address 6699.d15d.c8d1",
    "show mac-address address 6699.d15d.c8d1",
    "show mac address-table address 6699.d15d.c8d1",
    "show mac-address-table | include 6699",
]:
    print(f"\n========== {cmd!r} ==========")
    try:
        print(_ruijie_shell(dev, [cmd], wait_after=3.0)[:1500])
    except Exception as e:
        print(f"[ERR] {e}")
