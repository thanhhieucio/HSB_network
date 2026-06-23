"""
find_remote_access.py — Tìm máy đang dùng AnyDesk/TeamViewer/UltraViewer/RustDesk/Splashtop.

Read-only: join nhiều nguồn, KHÔNG thay đổi cấu hình thiết bị.
  1. FortiGate (DEV1) traffic log (app=...)      → IP nguồn dùng remote-access
  2. MikroTik  (DEV2) ARP + DHCP lease           → MAC + hostname (WAN segment)
  3. Cisco    (DEV3) `show ip arp`               → MAC client thật (L3 gateway)
  4. NetBIOS  nbtstat -A                         → hostname Windows
  5. FortiGate traffic log (dstip=exam-server)   → IP đã truy cập web thi
     → cross-reference (1) ∩ (5) = GIAN LẬN khả nghi.

Yêu cầu trên FortiGate trước khi script ra dữ liệu:
  - Application Control profile có MONITOR cho category "Remote.Access"
    (hoặc các signature: AnyDesk, TeamViewer, UltraViewer, RustDesk, Splashtop).
  - Profile đã gắn vào firewall policy LAN→WAN.
  - Bật ít nhất "certificate-inspection" để FortiGate đọc SNI và phân loại TLS app.

Usage:
    python scripts/find_remote_access.py
    python scripts/find_remote_access.py --apps AnyDesk TeamViewer
    python scripts/find_remote_access.py --hours 24 --max 500
    python scripts/find_remote_access.py --forti-idx 1 --mt-idx 2
"""
import argparse
import re
import subprocess
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import paramiko

sys.path.insert(0, str(Path(__file__).resolve().parent))
from netconn import (  # noqa: E402
    ENV_PATH, _connect, _connect_legacy_transport, get_device, load_env, normalize_type,
)
from mac_vendor import annotate as mac_vendor  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

DEFAULT_APPS = ["AnyDesk", "TeamViewer", "UltraViewer", "RustDesk", "Splashtop"]

# Đích web thi itest.hsb.edu.vn. Cloudflare proxy ON → traffic client thực sự
# đi tới CF edge (104.21.71.159, 172.67.146.170) chứ không phải origin 103.82.21.102.
# Giữ luôn origin để cover trường hợp DNS đổi / CF tạm tắt proxy.
# (CF có ~15 dải /20-13; ở đây chỉ liệt kê 2 IP A-record phổ biến nhất cho
# itest.hsb.edu.vn — đủ để FortiGate filter `dstip` match.)
DEFAULT_EXAM_IPS = ["103.82.21.102", "104.21.71.159", "172.67.146.170"]

KV_RE = re.compile(r'([A-Za-z_][\w\-]*)=("([^"]*)"|(\S+))')


def kv_parse(line: str) -> dict:
    """Parse FortiGate / RouterOS key=value (with optional quoted) line."""
    out = {}
    for m in KV_RE.finditer(line):
        key = m.group(1)
        val = m.group(3) if m.group(3) is not None else m.group(4)
        out[key] = val
    return out


# ---------------------------------------------------------------------------
# FortiGate: query Application Control logs via interactive shell
# ---------------------------------------------------------------------------

def fortigate_query_logs(dev: dict, apps: list, hours: int, max_lines: int) -> list:
    """Return list of dicts with at least {srcip, app, dstip, time, user}."""
    client = _connect(dev["host"], dev["port"], dev["user"], dev["password"], dev["key"])
    chan = client.invoke_shell()
    chan.settimeout(15)
    time.sleep(1.5)
    while chan.recv_ready():
        chan.recv(65535)

    def send(cmd: str, wait: float = 1.0) -> str:
        chan.send(cmd + "\n")
        time.sleep(wait)
        buf = b""
        end = time.time() + 6
        while time.time() < end:
            if chan.recv_ready():
                chunk = chan.recv(65535)
                buf += chunk
                if b"--More--" in chunk:
                    chan.send(" ")
                end = time.time() + 1.5
            else:
                time.sleep(0.15)
                if not chan.recv_ready():
                    time.sleep(0.3)
                    if not chan.recv_ready():
                        break
        return buf.decode(errors="replace")

    # Đảm bảo ở root VDOM (nếu multi-VDOM thì user cần chỉnh tay).
    send("config global", wait=0.5)
    send("end", wait=0.5)

    # Query traffic log (category 0) — chứa sẵn field app/srcip/srcmac khi action=pass.
    # utm-appctrl (cat 2) chỉ ghi khi action=block, không phù hợp với mode monitor.
    results = []
    for app in apps:
        send("execute log filter reset", wait=0.3)
        send("execute log filter category 0", wait=0.3)
        send(f"execute log filter field app {app}", wait=0.3)
        send(f"execute log filter view-lines {max_lines}", wait=0.3)
        out = send("execute log display", wait=3.0)

        for ln in out.splitlines():
            if "srcip=" not in ln or "app=" not in ln:
                continue
            d = kv_parse(ln)
            srcip = d.get("srcip")
            app_name = d.get("app", "")
            if not srcip or not app_name:
                continue
            # Filter app name không match (vd traffic log có app=SSL_TLSv1.3)
            if app.lower() not in app_name.lower():
                continue
            results.append({
                "srcip": srcip,
                "app": app_name,
                "dstip": d.get("dstip", ""),
                "time": (d.get("date", "") + " " + d.get("time", "")).strip(),
                "user": d.get("user", ""),
                "srcmac": d.get("srcmac", ""),
                "srccountry": d.get("srccountry", ""),
                "policy": d.get("policyname", ""),
                "hostname_forti": d.get("srcname", "") or d.get("devname", ""),
            })

    chan.close()
    client.close()
    return results


def fortigate_exam_clients(dev: dict, exam_ips: list, max_lines: int) -> dict:
    """Return {srcip: {"count": N, "last": "date time"}} — IP nội bộ đang truy cập
    web thi (theo dstip)."""
    client = _connect(dev["host"], dev["port"], dev["user"], dev["password"], dev["key"])
    chan = client.invoke_shell()
    chan.settimeout(15)
    time.sleep(1.5)
    while chan.recv_ready():
        chan.recv(65535)

    def send(cmd: str, wait: float = 1.0) -> str:
        chan.send(cmd + "\n")
        time.sleep(wait)
        buf = b""
        end = time.time() + 6
        while time.time() < end:
            if chan.recv_ready():
                chunk = chan.recv(65535)
                buf += chunk
                if b"--More--" in chunk:
                    chan.send(" ")
                end = time.time() + 1.5
            else:
                time.sleep(0.15)
                if not chan.recv_ready():
                    time.sleep(0.3)
                    if not chan.recv_ready():
                        break
        return buf.decode(errors="replace")

    send("config global", wait=0.5)
    send("end", wait=0.5)

    out_by_ip: dict = {}
    for dip in exam_ips:
        send("execute log filter reset", wait=0.3)
        send("execute log filter category 0", wait=0.3)
        send(f"execute log filter field dstip {dip}", wait=0.3)
        send(f"execute log filter view-lines {max_lines}", wait=0.3)
        out = send("execute log display", wait=3.0)
        for ln in out.splitlines():
            if "srcip=" not in ln:
                continue
            d = kv_parse(ln)
            srcip = d.get("srcip")
            if not srcip:
                continue
            t = (d.get("date", "") + " " + d.get("time", "")).strip()
            slot = out_by_ip.setdefault(srcip, {"count": 0, "last": ""})
            slot["count"] += 1
            if t > slot["last"]:
                slot["last"] = t

    chan.close()
    client.close()
    return out_by_ip


# ---------------------------------------------------------------------------
# MikroTik: ARP + DHCP lease via exec channel
# ---------------------------------------------------------------------------

def _mt_exec(dev: dict, cmd: str) -> str:
    client = _connect(dev["host"], dev["port"], dev["user"], dev["password"], dev["key"])
    try:
        _, out, err = client.exec_command(cmd, timeout=20)
        text = out.read().decode(errors="replace")
        e = err.read().decode(errors="replace")
        if e.strip():
            print(f"[mikrotik stderr] {e}", file=sys.stderr)
        return text
    finally:
        client.close()


def mikrotik_arp(dev: dict) -> dict:
    """Return {ip: mac}. Dùng terse format để dễ parse."""
    text = _mt_exec(dev, "/ip arp print terse without-paging")
    table = {}
    for ln in text.splitlines():
        d = kv_parse(ln)
        ip = d.get("address")
        mac = d.get("mac-address")
        if ip and mac:
            table[ip] = mac.upper()
    return table


def mikrotik_dhcp_leases(dev: dict) -> dict:
    """Return {mac_upper: hostname}."""
    text = _mt_exec(dev, "/ip dhcp-server lease print terse without-paging")
    table = {}
    for ln in text.splitlines():
        d = kv_parse(ln)
        mac = d.get("mac-address")
        host = d.get("host-name") or d.get("comment") or ""
        if mac:
            table[mac.upper()] = host
    return table


# ---------------------------------------------------------------------------
# Cisco IOS: ARP table via interactive shell (DEV3 Switch Core, L3 gateway)
# ---------------------------------------------------------------------------

CISCO_MAC_RE = re.compile(r"^Internet\s+(\S+)\s+\S+\s+([0-9a-fA-F]{4}\.[0-9a-fA-F]{4}\.[0-9a-fA-F]{4})")
# Ruijie RGOS có cả format dotted (aabb.ccdd.eeff) lẫn colon (aa:bb:cc:dd:ee:ff)
RUIJIE_ARP_RE = re.compile(
    r"(\d+\.\d+\.\d+\.\d+)\s+\S+\s+"
    r"([0-9a-fA-F]{4}\.[0-9a-fA-F]{4}\.[0-9a-fA-F]{4}"
    r"|(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2})"
)


def _cisco_mac_norm(m: str) -> str:
    """aabb.ccdd.eeff hoặc aa:bb:cc:dd:ee:ff -> AA:BB:CC:DD:EE:FF"""
    h = m.replace(".", "").replace(":", "").upper()
    return ":".join(h[i:i + 2] for i in range(0, 12, 2))


NBT_NAME_RE = re.compile(r"^\s*(\S+)\s+<(00|20)>\s+UNIQUE", re.MULTILINE)

# Ẩn console flash của nbtstat.exe khi chạy từ GUI exe (windowed mode không có
# stdio để inherit → mỗi subprocess.run sẽ pop cửa sổ đen nếu không set cờ này).
_NBT_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def netbios_hostname(ip: str, timeout: int = 10) -> str:
    """Query NetBIOS workstation name via `nbtstat -A`. Windows only."""
    try:
        r = subprocess.run(["nbtstat", "-A", ip], capture_output=True,
                           text=True, timeout=timeout,
                           creationflags=_NBT_FLAGS)
        for m in NBT_NAME_RE.finditer(r.stdout):
            name = m.group(1).strip()
            # Bỏ qua tên kết thúc bằng $ (machine account) và tên trùng IP
            if name and not name.startswith("WORKGROUP") and name != ip:
                return name
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        pass
    return ""


def netbios_hostnames(ips: list, workers: int = 2) -> dict:
    """Concurrent NetBIOS lookup. Return {ip: hostname}."""
    out = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for ip, name in zip(ips, ex.map(netbios_hostname, ips)):
            if name:
                out[ip] = name
    return out


def _patch_paramiko_ssh_rsa():
    """Monkey-patch Transport._verify_key để bỏ verify khi host_key_type=ssh-rsa.

    Mục đích: Ruijie RGOS chỉ ký SHA-1 nhưng paramiko 3.x verification thất bại
    do format signature lệch. An toàn ở môi trường mạng nội bộ kết hợp password
    auth (man-in-the-middle phải kẹp được TCP nội bộ — rủi ro thấp).

    Chỉ patch 1 lần — flag _hsb_patched để idempotent.
    """
    if getattr(paramiko.Transport, "_hsb_patched", False):
        return
    orig = paramiko.Transport._verify_key
    def _verify_key(self, host_key, sig):
        if getattr(self, "host_key_type", "") == "ssh-rsa":
            return  # skip verify for ssh-rsa (legacy device fallback)
        return orig(self, host_key, sig)
    paramiko.Transport._verify_key = _verify_key
    paramiko.Transport._hsb_patched = True


def _ruijie_connect(dev: dict):
    """Connect Ruijie sau khi patch verify_key. Transport custom với KEX legacy."""
    _patch_paramiko_ssh_rsa()
    import socket as _sock
    sock = _sock.create_connection((dev["host"], dev["port"]), timeout=30)
    t = paramiko.Transport(sock)
    t.banner_timeout = 30
    t._preferred_keys = ("ssh-rsa",)
    t._preferred_pubkeys = ("ssh-rsa",)
    t._preferred_kex = (
        "curve25519-sha256@libssh.org", "curve25519-sha256",
        "ecdh-sha2-nistp256", "ecdh-sha2-nistp384", "ecdh-sha2-nistp521",
        "diffie-hellman-group-exchange-sha256",
        "diffie-hellman-group16-sha512", "diffie-hellman-group14-sha256",
        "diffie-hellman-group14-sha1", "diffie-hellman-group1-sha1",
        "diffie-hellman-group-exchange-sha1",
    )
    if dev.get("key"):
        key_obj = paramiko.RSAKey.from_private_key_file(dev["key"])
        t.connect(username=dev["user"], pkey=key_obj)
    else:
        t.connect(username=dev["user"], password=dev["password"])

    class _Wrap:
        def __init__(self, transport):
            self._t = transport
        def invoke_shell(self):
            chan = self._t.open_session()
            chan.get_pty()
            chan.invoke_shell()
            return chan
        def close(self):
            self._t.close()
    return _Wrap(t)


def _ruijie_shell(dev: dict, cmds: list, wait_after: float = 3.0) -> str:
    """Mở interactive shell trên Ruijie qua paramiko force-SHA1."""
    client = _ruijie_connect(dev)
    chan = client.invoke_shell()
    chan.settimeout(30)
    time.sleep(1.5)
    while chan.recv_ready():
        chan.recv(65535)

    def send(cmd: str, wait: float = 0.8) -> str:
        chan.send(cmd + "\n")
        time.sleep(wait)
        buf = b""
        end = time.time() + 8
        while time.time() < end:
            if chan.recv_ready():
                chunk = chan.recv(65535)
                buf += chunk
                if b"--More--" in chunk or b" --More-- " in chunk:
                    chan.send(" ")
                end = time.time() + 1.5
            else:
                time.sleep(0.15)
                if not chan.recv_ready():
                    time.sleep(0.3)
                    if not chan.recv_ready():
                        break
        return buf.decode(errors="replace")

    # Enable privileged mode (RGOS uses `enable` like Cisco; password thường trùng login)
    send("enable", wait=0.5)
    send(dev["password"], wait=0.5)
    send("terminal length 0", wait=0.3)
    out = ""
    for c in cmds:
        out += send(c, wait=wait_after)
    chan.close()
    client.close()
    return out


def _ios_shell(dev: dict, cmds: list, page_off: str = "terminal length 0",
               wait_after: float = 3.0) -> str:
    """Mở shell IOS-like (Cisco/Ruijie), tắt pagination, chạy danh sách lệnh."""
    client = _connect(dev["host"], dev["port"], dev["user"], dev["password"], dev["key"])
    chan = client.invoke_shell()
    chan.settimeout(30)
    time.sleep(1.5)
    while chan.recv_ready():
        chan.recv(65535)

    def send(cmd: str, wait: float = 0.8) -> str:
        chan.send(cmd + "\n")
        time.sleep(wait)
        buf = b""
        end = time.time() + 8
        while time.time() < end:
            if chan.recv_ready():
                chunk = chan.recv(65535)
                buf += chunk
                if b"--More--" in chunk or b" --More-- " in chunk:
                    chan.send(" ")
                end = time.time() + 1.5
            else:
                time.sleep(0.15)
                if not chan.recv_ready():
                    time.sleep(0.3)
                    if not chan.recv_ready():
                        break
        return buf.decode(errors="replace")

    if page_off:
        send(page_off, wait=0.3)
    out = ""
    for c in cmds:
        out += send(c, wait=wait_after)
    chan.close()
    client.close()
    return out


def cisco_arp(dev: dict) -> dict:
    """Return {ip: mac_upper} from Cisco IOS `show ip arp`."""
    out = _ios_shell(dev, ["show ip arp"])
    table = {}
    for ln in out.splitlines():
        m = CISCO_MAC_RE.match(ln.strip())
        if m:
            ip, mac = m.group(1), m.group(2)
            table[ip] = _cisco_mac_norm(mac)
    return table


def ruijie_arp(dev: dict) -> dict:
    """Return {ip: mac_upper} from Ruijie RGOS `show arp` (qua OpenSSH).

    Format RGOS thường:
      Protocol  Address       Age(min)  Hardware            Type   Interface
      Internet  10.0.16.10    5         aabb.ccdd.eeff      ARPA   Vlan20
    Một số RGOS dùng colon (aa:bb:..) → regex tolerant cả 2.
    """
    # RGOS hỗ trợ cả `show ip arp` và `show arp`. Thử cả 2.
    out = _ruijie_shell(dev, ["show ip arp", "show arp"])
    table = {}
    for ln in out.splitlines():
        m = RUIJIE_ARP_RE.search(ln)
        if m:
            ip, mac = m.group(1), m.group(2)
            table[ip] = _cisco_mac_norm(mac)
    return table


def ruijie_dhcp_hostnames(dev: dict) -> dict:
    """Best-effort hostname từ Ruijie DHCP binding.

    Ruijie RGOS 12.5 (`show ip dhcp binding`) chỉ có 4 cột:
      IP address | Hardware address | Lease expiration | Type
    → KHÔNG có cột hostname. Trả {} để render() vẫn show ARP.

    Nếu RGOS phiên bản khác có cột Client-Name → cần điều chỉnh parser.
    """
    return {}


# ---------------------------------------------------------------------------
# Join + render
# ---------------------------------------------------------------------------

TABLE_HEADER = ["⚠", "IP", "MAC (client)", "Vendor", "Hostname", "App", "Hits",
                "Last seen", "Exam hits", "Exam last seen", "Policy"]


def build_table(rows: list, arp: dict, leases: dict, cisco_arp_tbl: dict = None,
                nbt: dict = None, exam_clients: dict = None):
    """Gom log + ARP + NetBIOS thành bảng (IP × App). Trả (table, cheaters).

    Pure function — không print, GUI và CLI cùng dùng.
    """
    agg = defaultdict(lambda: {"count": 0, "last_time": "", "dstips": set(),
                                 "user": "", "hostname_forti": "", "srcmac": "",
                                 "policy": ""})
    for r in rows:
        k = (r["srcip"], r["app"])
        a = agg[k]
        a["count"] += 1
        if r["time"] > a["last_time"]:
            a["last_time"] = r["time"]
        if r["dstip"]:
            a["dstips"].add(r["dstip"])
        if r.get("user"):
            a["user"] = r["user"]
        if r.get("hostname_forti"):
            a["hostname_forti"] = r["hostname_forti"]
        if r.get("srcmac"):
            a["srcmac"] = r["srcmac"]
        if r.get("policy"):
            a["policy"] = r["policy"]

    cisco_arp_tbl = cisco_arp_tbl or {}
    nbt = nbt or {}
    exam_clients = exam_clients or {}
    table = []
    cheaters = set()
    for (srcip, app), a in sorted(agg.items()):
        client_mac = cisco_arp_tbl.get(srcip, "") or arp.get(srcip, "") or "—"
        host = nbt.get(srcip, "") or a["hostname_forti"] or leases.get(client_mac, "") or "—"
        exam = exam_clients.get(srcip)
        if exam:
            cheaters.add(srcip)
            flag = "!!"
            exam_hits = str(exam["count"])
            exam_last = exam.get("last") or "—"
        else:
            flag = ""
            exam_hits = "—"
            exam_last = "—"
        vendor = mac_vendor(client_mac) if client_mac and client_mac != "—" else "—"
        table.append([
            flag, srcip, client_mac, vendor, host, app,
            str(a["count"]), a["last_time"] or "—",
            exam_hits, exam_last, a["policy"] or "—",
        ])
    return table, cheaters


def render(rows: list, arp: dict, leases: dict, cisco_arp_tbl: dict = None,
           nbt: dict = None, exam_clients: dict = None):
    if not rows:
        print("\n[!] Không có log Application Control phù hợp.")
        print("    Kiểm tra: (1) profile App Control đã gắn policy LAN→WAN chưa,")
        print("              (2) SSL inspection ít nhất certificate-inspection,")
        print("              (3) đã có traffic gần đây của các app cần tìm.")
        return

    exam_clients = exam_clients or {}
    table, cheaters = build_table(rows, arp, leases, cisco_arp_tbl, nbt, exam_clients)
    widths = [max(len(str(c)) for c in col) for col in zip(TABLE_HEADER, *table)]
    fmt = "  ".join(f"{{:<{w}}}" for w in widths)
    print()
    print(fmt.format(*TABLE_HEADER))
    print(fmt.format(*["-" * w for w in widths]))
    for row in table:
        print(fmt.format(*row))
    print(f"\nTổng: {len(table)} dòng (IP × App) từ {len(rows)} log entries.")
    if exam_clients:
        print(f"Exam-server clients: {len(exam_clients)} IP đã truy cập web thi.")
        if cheaters:
            print(f"!!  GIAN LẬN khả nghi ({len(cheaters)} IP) — vừa dùng remote-access "
                  f"vừa vào web thi:")
            for ip in sorted(cheaters):
                ex = exam_clients[ip]
                print(f"    - {ip}  exam_hits={ex['count']}  last={ex['last']}")
        else:
            print("OK — không có IP nào trùng cả 2 list.")


def collect(forti, mt, cisco, ruijie, apps, max_logs, exam_ips=None,
            do_exam=True, do_nbt=True, hours=0,
            on_progress=None) -> dict:
    """Thu thập song song mọi nguồn, trả dict {rows, exam_clients, arp, leases,
    core_arp, nbt, errors, elapsed}. GUI và CLI cùng dùng.

    on_progress(msg) — callback in trạng thái (CLI dùng print, GUI dùng UI).
    """
    t0 = time.time()
    log = on_progress or (lambda _msg: None)
    errors = {}

    def safe(fn, *a, **kw):
        try:
            return fn(*a, **kw)
        except Exception as e:
            return e

    tasks = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        tasks["forti_apps"] = ex.submit(safe, fortigate_query_logs, forti,
                                        apps, hours, max_logs)
        if do_exam and exam_ips:
            tasks["forti_exam"] = ex.submit(safe, fortigate_exam_clients, forti,
                                            exam_ips, max_logs)
        tasks["mt_arp"] = ex.submit(safe, mikrotik_arp, mt)
        tasks["mt_dhcp"] = ex.submit(safe, mikrotik_dhcp_leases, mt)
        if cisco:
            tasks["cisco_arp"] = ex.submit(safe, cisco_arp, cisco)
        if ruijie:
            tasks["ruijie_arp"] = ex.submit(safe, ruijie_arp, ruijie)
        results = {k: t.result() for k, t in tasks.items()}

    def get(key, default):
        v = results.get(key)
        if isinstance(v, Exception):
            errors[key] = str(v)
            return default
        return v if v is not None else default

    rows = get("forti_apps", [])
    exam_clients = get("forti_exam", {}) if do_exam else {}
    arp = get("mt_arp", {})
    leases = get("mt_dhcp", {})
    core_arp = {}
    if cisco:
        core_arp.update(get("cisco_arp", {}))
    if ruijie:
        for ip, mac in get("ruijie_arp", {}).items():
            core_arp.setdefault(ip, mac)

    log(f"[stats] forti_apps={len(rows)}  exam_clients={len(exam_clients)}  "
        f"mt_arp={len(arp)}  core_arp={len(core_arp)}  ({time.time() - t0:.1f}s)")

    nbt = {}
    if rows and do_nbt:
        unique_ips = sorted({r["srcip"] for r in rows})
        log(f"  NetBIOS lookup ({len(unique_ips)} IPs) ...")
        nbt = netbios_hostnames(unique_ips)
        log(f"  → {len(nbt)} hostname.")

    return {
        "rows": rows, "exam_clients": exam_clients, "arp": arp, "leases": leases,
        "core_arp": core_arp, "nbt": nbt, "errors": errors,
        "elapsed": time.time() - t0,
    }


def resolve_devices(env: dict, forti_idx=1, mt_idx=2, cisco_idx=3, ruijie_idx=9,
                    log=None) -> dict:
    """Load + validate type của 4 thiết bị. Trả {forti, mt, cisco, ruijie}.
    cisco/ruijie có thể None nếu idx=0 hoặc type sai."""
    log = log or (lambda _m: None)
    forti = get_device(env, forti_idx)
    mt = get_device(env, mt_idx)
    if normalize_type(forti["type"]) != "fortinet":
        raise RuntimeError(f"DEV{forti_idx} không phải fortinet")
    if normalize_type(mt["type"]) != "mikrotik":
        raise RuntimeError(f"DEV{mt_idx} không phải mikrotik")
    cisco = ruijie = None
    if cisco_idx > 0:
        c = get_device(env, cisco_idx)
        if normalize_type(c["type"]) == "cisco_ios":
            cisco = c
        else:
            log(f"[!] DEV{cisco_idx} không phải cisco_ios — bỏ.")
    if ruijie_idx > 0:
        r = get_device(env, ruijie_idx)
        if normalize_type(r["type"]) == "ruijie":
            ruijie = r
        else:
            log(f"[!] DEV{ruijie_idx} không phải ruijie — bỏ.")
    return {"forti": forti, "mt": mt, "cisco": cisco, "ruijie": ruijie}


def _one_pass(args, env, forti, mt, cisco, ruijie):
    """Chạy 1 lần thu thập + render. Tách ra để loop mode tái sử dụng."""
    def progress(msg):
        print(msg)

    data = collect(
        forti, mt, cisco, ruijie,
        apps=args.apps, max_logs=args.max,
        exam_ips=args.exam_ips, do_exam=not args.no_exam,
        do_nbt=not args.no_nbt, hours=args.hours,
        on_progress=progress,
    )
    for k, err in data["errors"].items():
        print(f"  [!] {k} fail: {err}", file=sys.stderr)
    render(data["rows"], data["arp"], data["leases"], data["core_arp"],
           data["nbt"], data["exam_clients"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apps", nargs="+", default=DEFAULT_APPS,
                    help="Tên app FortiGuard (mặc định: %(default)s)")
    ap.add_argument("--hours", type=int, default=0,
                    help="(reserved) số giờ lùi về — hiện chỉ dùng max-lines")
    ap.add_argument("--max", type=int, default=200,
                    help="Số log tối đa mỗi app (default 200)")
    ap.add_argument("--forti-idx", type=int, default=1, help="DEV index của FortiGate")
    ap.add_argument("--mt-idx", type=int, default=2, help="DEV index của MikroTik")
    ap.add_argument("--cisco-idx", type=int, default=3,
                    help="DEV index Cisco Core Toà 1 (0 để bỏ)")
    ap.add_argument("--ruijie-idx", type=int, default=9,
                    help="DEV index Ruijie Core Toà 2 (0 để bỏ)")
    ap.add_argument("--no-nbt", action="store_true",
                    help="Bỏ qua NetBIOS hostname lookup")
    ap.add_argument("--exam-ips", nargs="+", default=DEFAULT_EXAM_IPS,
                    help="IP exam server itest.hsb.edu.vn (default: %(default)s)")
    ap.add_argument("--no-exam", action="store_true",
                    help="Bỏ qua truy traffic exam server")
    ap.add_argument("--loop", type=int, default=0, metavar="SECS",
                    help="Chạy lặp mỗi N giây (vd 180 = 3 phút). 0 = chạy 1 lần (default)")
    args = ap.parse_args()

    if not ENV_PATH.exists():
        sys.exit(f"ERROR: env file not found: {ENV_PATH}")

    env = load_env(ENV_PATH)
    try:
        devs = resolve_devices(env, args.forti_idx, args.mt_idx,
                                args.cisco_idx, args.ruijie_idx, log=print)
    except RuntimeError as e:
        sys.exit(f"ERROR: {e}")
    forti, mt, cisco, ruijie = devs["forti"], devs["mt"], devs["cisco"], devs["ruijie"]

    if args.loop <= 0:
        _one_pass(args, env, forti, mt, cisco, ruijie)
        return

    # Loop mode — chạy tới khi Ctrl+C
    iter_n = 0
    print(f"=== LOOP MODE — chạy mỗi {args.loop}s. Ctrl+C để dừng. ===")
    try:
        while True:
            iter_n += 1
            ts = time.strftime("%Y-%m-%d %H:%M:%S")
            print(f"\n{'#' * 70}\n# ITER {iter_n}  {ts}\n{'#' * 70}")
            try:
                _one_pass(args, env, forti, mt, cisco, ruijie)
            except Exception as e:
                print(f"[!] Iter {iter_n} fail: {e}", file=sys.stderr)
            print(f"\n[*] Đợi {args.loop}s tới lượt sau ...")
            time.sleep(args.loop)
    except KeyboardInterrupt:
        print(f"\n=== Dừng sau {iter_n} lượt. ===")


if __name__ == "__main__":
    main()
