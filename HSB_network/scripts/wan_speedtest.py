"""Per-WAN throughput probe via MikroTik /tool fetch + mangle output policy routing.

Resolves a public test URL, force-routes router-local fetch to each WAN via a
mangle output rule, captures duration → throughput. Full setup/teardown:
creates two temp routing tables (test_vt, test_fpt) and one mangle rule, then
removes everything in finally.

Usage:
    python wan_speedtest.py [test_url]
Default test URL: http://speedtest.tele2.net/10MB.zip
"""
import re
import sys
import time
import paramiko
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from netconn import ENV_PATH, get_device, load_env

TEST_URL = sys.argv[1] if len(sys.argv) > 1 else "http://speedtest.tele2.net/10MB.zip"
TEST_IP = "90.130.70.73"  # speedtest.tele2.net A
COMMENT = "wan-speedtest-tmp"

WANS = [
    ("Leaseline NetNam", "DiNetNam"),
    ("FTTH NetNam",      "FTTH_NETNAM"),
    ("Viettel PPPoE",    "test_vt"),
    ("FPT PPPoE",        "test_fpt"),
]


def ssh_open():
    env = load_env(ENV_PATH)
    dev = get_device(env, 2)
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(dev["host"], port=dev["port"], username=dev["user"],
              password=dev["password"], look_for_keys=False,
              allow_agent=False, timeout=15)
    return c


def run(c, cmd, timeout=120):
    stdin, stdout, stderr = c.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode(errors="replace")
    err = stderr.read().decode(errors="replace")
    return out + err


def setup(c):
    print("[setup] create test_vt, test_fpt routing tables + routes")
    for t, gw in [("test_vt", "pppoe-out2"), ("test_fpt", "pppoe-out3")]:
        run(c, f"/routing table add name={t} fib disabled=no")
        run(c, f"/ip route add dst-address=0.0.0.0/0 gateway={gw} "
               f"routing-table={t} comment=\"{COMMENT}\"")
    print("[setup] add mangle output rule (initially no routing-mark)")
    run(c, f"/ip firewall mangle add chain=output dst-address={TEST_IP} "
           f"action=mark-routing new-routing-mark=DiNetNam "
           f"passthrough=no comment=\"{COMMENT}\"")


def set_wan(c, table):
    run(c, f"/ip firewall mangle set [find comment=\"{COMMENT}\"] "
           f"new-routing-mark={table}")


def fetch_once(c, label):
    print(f"\n[{label}] fetching {TEST_URL} ...", flush=True)
    t0 = time.time()
    out = run(c, f"/tool fetch url={TEST_URL} keep-result=no", timeout=180)
    dt = time.time() - t0
    # Look for last "downloaded" + "finished" status lines
    finished = "status: finished" in out
    m = re.findall(r"downloaded:\s*(\d+)\s*KiB", out)
    final_kib = int(m[-1]) if m else 0
    if not finished:
        print(f"  FAIL: did not finish ({dt:.1f}s, last downloaded={final_kib}KiB)")
        return None
    mbps = (final_kib * 8) / 1000 / dt  # Mbit/s
    print(f"  OK: {final_kib}KiB in {dt:.1f}s -> {mbps:.1f} Mbit/s")
    return mbps


def teardown(c):
    print("\n[teardown] remove mangle + routes + tables")
    run(c, f"/ip firewall mangle remove [find comment=\"{COMMENT}\"]")
    run(c, f"/ip route remove [find comment=\"{COMMENT}\"]")
    for t in ("test_vt", "test_fpt"):
        run(c, f"/routing table remove [find name={t}]")


def main():
    c = ssh_open()
    results = {}
    try:
        setup(c)
        time.sleep(1)
        for name, table in WANS:
            set_wan(c, table)
            time.sleep(1)
            results[name] = fetch_once(c, name)
    finally:
        try:
            teardown(c)
        except Exception as e:
            print(f"[teardown] WARN: {e}")
        c.close()

    print("\n=== Per-WAN throughput ===")
    for name, _ in WANS:
        v = results.get(name)
        if v is None:
            print(f"  {name:24s} FAIL")
        else:
            print(f"  {name:24s} {v:6.1f} Mbit/s")


if __name__ == "__main__":
    main()
