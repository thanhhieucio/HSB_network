"""Dump raw output các lệnh show trên Ruijie DEV9 để debug regex."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from netconn import ENV_PATH, get_device, load_env  # noqa: E402
from find_remote_access import _ruijie_shell  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main():
    env = load_env(ENV_PATH)
    dev = get_device(env, 9)
    print(f"--- DEV9 {dev['name']} ({dev['host']}) ---\n")
    for cmd in [
        "show version",
        "show ip arp",
        "show arp",
        "show ip dhcp binding",
        "show ip dhcp snooping binding",
    ]:
        print(f"\n========== {cmd!r} ==========")
        try:
            out = _ruijie_shell(dev, [cmd], wait_after=4.0)
            print(out[:3000])
        except Exception as e:
            print(f"[ERR] {e}")


if __name__ == "__main__":
    main()
