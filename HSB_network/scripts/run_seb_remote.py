"""
Chạy find_seb_users.ps1 trên DEV16 qua SSH (paramiko), kéo CSV về local.

Usage CLI:
    python scripts/run_seb_remote.py [--hours N] [--out PATH] [--log-path SERVER_PATH]

Usage import (GUI):
    from run_seb_remote import fetch_seb_users
    rows = fetch_seb_users(hours=1, on_progress=print)

Yêu cầu:
    - DEV16 trong .netdevices.env có SSH key auth (port 2222, TYPE=linux, KEY=<path>).
    - OpenSSH Server trên DEV16 với DefaultShell=PowerShell.

Output:
    - CLI: in stdout, lưu CSV về scripts/seb_users_<ts>.csv (hoặc --out).
    - fetch_seb_users(): trả về list[dict] (mỗi dict = 1 SEB session group-by IP).
"""
from __future__ import annotations

import argparse
import csv
import io
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

import paramiko

from netconn import ENV_PATH, _connect, get_device, load_env

DEV16_INDEX = 16


def _ps_script_path() -> Path:
    """Path tới find_seb_users.ps1 — dev mode = cạnh .py; exe mode = trong _MEIPASS bundle."""
    here = Path(__file__).resolve().parent
    candidate = here / "find_seb_users.ps1"
    if candidate.exists():
        return candidate
    if getattr(sys, "frozen", False):
        meipass = Path(getattr(sys, "_MEIPASS", ""))
        for sub in ("", "scripts"):
            c = meipass / sub / "find_seb_users.ps1"
            if c.exists():
                return c
    return candidate  # fallback (raise sau)


LOCAL_PS = _ps_script_path()

# IP public của các WAN HSB — để classify on-campus/off-campus.
# Format: list[str], single IP hoặc CIDR (vd "118.69.x.0/24").
# Static seed (refresh bằng fetch_hsb_wan_ips() nếu PPPoE đổi IP).
# Nguồn: /ip address print trên DEV2 (MikroTik edge), interface chứa WAN/ppoe-out.
HSB_WAN_IPS: list[str] = [
    "101.96.122.185",    # NetNam FTTH (static)
    "119.17.206.186",    # NetNam Leaseline (static)
    "27.72.89.8",        # Viettel PPPoE (dynamic — fetch_hsb_wan_ips() để refresh)
    "42.119.152.48",     # FPT PPPoE (dynamic)
]


def fetch_hsb_wan_ips(on_progress: Optional[Callable[[str], None]] = None) -> list[str]:
    """Query DEV2 (MikroTik) để lấy current WAN IPs. Update HSB_WAN_IPS in-place.

    Bắt được cả static FTTH/Leaseline lẫn dynamic PPPoE (Viettel/FPT).
    """
    import re
    log = on_progress or (lambda _msg: None)

    env = load_env(ENV_PATH)
    dev = get_device(env, 2)
    log(f"Query WAN IPs từ {dev['name']}...")
    client = _connect(dev["host"], dev["port"], dev["user"], dev["password"], dev.get("key"))
    try:
        chan = client.get_transport().open_session()
        chan.exec_command("/ip address print without-paging")
        buf = []
        while True:
            if chan.recv_ready():
                buf.append(chan.recv(65536).decode("utf-8", errors="replace"))
            if chan.exit_status_ready():
                while chan.recv_ready():
                    buf.append(chan.recv(65536).decode("utf-8", errors="replace"))
                break
        output = "".join(buf)
    finally:
        client.close()

    ips: list[str] = []
    for line in output.splitlines():
        # Bỏ disabled (X flag), giữ active + dynamic (D)
        if " X " in line[:6]:
            continue
        m = re.search(r"(\d+\.\d+\.\d+\.\d+)/\d+", line)
        if not m:
            continue
        ip = m.group(1)
        # Lọc private ranges → chỉ giữ public
        first = int(ip.split(".")[0])
        if first in (10, 127, 169, 192, 172):
            second = int(ip.split(".")[1])
            if (first == 10) or (first == 127) or (first == 169 and second == 254) \
               or (first == 192 and second == 168) or (first == 172 and 16 <= second <= 31):
                continue
        if ip not in ips:
            ips.append(ip)

    HSB_WAN_IPS.clear()
    HSB_WAN_IPS.extend(ips)
    log(f"WAN IPs hiện tại: {', '.join(ips)}")
    return ips


def is_hsb_wan(ip: str) -> bool:
    """True nếu IP public match WAN HSB (on-campus)."""
    if not ip or not HSB_WAN_IPS:
        return False
    import ipaddress
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    for entry in HSB_WAN_IPS:
        try:
            if "/" in entry:
                if addr in ipaddress.ip_network(entry, strict=False):
                    return True
            elif str(addr) == entry:
                return True
        except ValueError:
            continue
    return False


# Cloudflare IPv4 edge ranges (https://www.cloudflare.com/ips-v4)
CF_EDGE_NETS = (
    "173.245.48.0/20", "103.21.244.0/22", "103.22.200.0/22", "103.31.4.0/22",
    "141.101.64.0/18", "108.162.192.0/18", "190.93.240.0/20", "188.114.96.0/20",
    "197.234.240.0/22", "198.41.128.0/17", "162.158.0.0/15", "104.16.0.0/13",
    "104.24.0.0/14", "172.64.0.0/13", "131.0.72.0/22",
)


def is_cf_edge(ip: str) -> bool:
    """True nếu IP nằm trong dải Cloudflare edge (= CF-Connecting-IP bị miss)."""
    if not ip:
        return False
    import ipaddress
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    for net in CF_EDGE_NETS:
        try:
            if addr in ipaddress.ip_network(net):
                return True
        except ValueError:
            continue
    return False


def classify_ip(ip: str) -> str:
    """Trả về 1 trong: 'on_campus', 'cf_edge', 'off_campus', 'unknown'."""
    if not ip:
        return "unknown"
    if is_cf_edge(ip):
        return "cf_edge"
    if HSB_WAN_IPS and is_hsb_wan(ip):
        return "on_campus"
    if HSB_WAN_IPS:
        return "off_campus"
    return "unknown"


def _upload(sftp: paramiko.SFTPClient, local: Path, remote: str, log) -> None:
    log(f"SFTP upload {local.name} → {remote}")
    sftp.put(str(local), remote)


def _download(sftp: paramiko.SFTPClient, remote: str, local: Path, log) -> None:
    log(f"SFTP download {remote} → {local.name}")
    sftp.get(remote, str(local))


def _exec_ps(client: paramiko.SSHClient, ps_command: str, timeout: int = 600) -> tuple[str, str, int]:
    """Chạy 1 PowerShell command qua exec_command. Trả về (stdout, stderr, exit_code)."""
    chan = client.get_transport().open_session()
    chan.exec_command(ps_command)
    out_buf = []
    err_buf = []
    deadline = time.time() + timeout
    while True:
        if chan.recv_ready():
            out_buf.append(chan.recv(65536).decode("utf-8", errors="replace"))
        if chan.recv_stderr_ready():
            err_buf.append(chan.recv_stderr(65536).decode("utf-8", errors="replace"))
        if chan.exit_status_ready():
            while chan.recv_ready():
                out_buf.append(chan.recv(65536).decode("utf-8", errors="replace"))
            while chan.recv_stderr_ready():
                err_buf.append(chan.recv_stderr(65536).decode("utf-8", errors="replace"))
            return "".join(out_buf), "".join(err_buf), chan.recv_exit_status()
        if time.time() > deadline:
            chan.close()
            raise TimeoutError(f"PowerShell command timeout sau {timeout}s")
        time.sleep(0.1)


def fetch_seb_users(
    hours: int = 1,
    on_progress: Optional[Callable[[str], None]] = None,
    log_path: str = "",
    save_csv_to: Optional[Path] = None,
    refresh_wan_ips: bool = True,
) -> list[dict]:
    """Chạy find_seb_users.ps1 trên DEV16 + parse CSV. Trả về list[dict].

    Mỗi dict gồm: srcip, request_cnt, last_seen, last_url, user_agent, cf_edge_ip,
    log_source, on_campus (True/False/None — None nếu HSB_WAN_IPS chưa cấu hình).
    """
    log = on_progress or (lambda _msg: None)

    if not LOCAL_PS.exists():
        raise FileNotFoundError(f"Không tìm thấy {LOCAL_PS}")

    if refresh_wan_ips:
        try:
            fetch_hsb_wan_ips(on_progress=log)
        except Exception as e:
            log(f"[!] Refresh WAN IPs fail (dùng static list): {e}")

    env = load_env(ENV_PATH)
    dev = get_device(env, DEV16_INDEX)
    if not dev["host"] or not dev["key"]:
        raise RuntimeError(f"DEV{DEV16_INDEX} thiếu HOST hoặc KEY trong {ENV_PATH}")

    log(f"Target: {dev['name']} ({dev['host']}:{dev['port']})")

    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    remote_ps = f"C:\\Windows\\Temp\\find_seb_users_{ts}.ps1"
    remote_csv = f"C:\\Windows\\Temp\\seb_users_{ts}.csv"

    log("SSH connecting...")
    client = _connect(dev["host"], dev["port"], dev["user"], dev["password"], dev["key"])
    try:
        sftp = client.open_sftp()
        try:
            _upload(sftp, LOCAL_PS, remote_ps, log)

            log_path_arg = f" -LogPath '{log_path}'" if log_path else ""
            invoke = (
                f"& '{remote_ps}' -Since (New-TimeSpan -Hours {hours}) "
                f"-OutCsv '{remote_csv}'{log_path_arg}"
            )
            log(f"Run on DEV16 (Since={hours}h)...")
            stdout, stderr, rc = _exec_ps(client, invoke)
            for line in stdout.splitlines():
                line = line.strip()
                if line and not line.startswith("---"):
                    log(line)
            if stderr.strip():
                log(f"[STDERR] {stderr.strip()[:300]}")
            if rc != 0:
                log(f"[!] script exit code = {rc}")

            try:
                sftp.stat(remote_csv)
            except FileNotFoundError:
                raise RuntimeError(f"CSV không được tạo trên server: {remote_csv}")

            # Đọc CSV về memory
            with sftp.open(remote_csv, "rb") as fh:
                csv_bytes = fh.read()
        finally:
            sftp.close()

        # Cleanup remote
        cleanup = (
            f"Remove-Item -LiteralPath '{remote_ps}','{remote_csv}' "
            f"-Force -ErrorAction SilentlyContinue"
        )
        _exec_ps(client, cleanup, timeout=30)
    finally:
        client.close()

    csv_text = csv_bytes.decode("utf-8-sig", errors="replace")
    if save_csv_to:
        save_csv_to.write_text(csv_text, encoding="utf-8-sig")
        log(f"Saved CSV → {save_csv_to}")

    rows: list[dict] = []
    reader = csv.DictReader(io.StringIO(csv_text))
    for r in reader:
        if not r.get("srcip"):
            continue
        cls = classify_ip(r["srcip"])
        r["classification"] = cls   # 'on_campus' | 'cf_edge' | 'off_campus' | 'unknown'
        r["on_campus"] = (cls == "on_campus") if cls != "unknown" and cls != "cf_edge" else None
        rows.append(r)
    rows.sort(key=lambda x: x.get("last_seen", ""), reverse=True)
    log(f"Parsed {len(rows)} SEB session(s)")
    return rows


def collect_internal_examtakers(
    on_progress: Optional[Callable[[str], None]] = None,
    exam_ips: Optional[list[str]] = None,
    max_logs: int = 500,
    do_nbt: bool = True,
) -> list[dict]:
    """Liệt kê IP nội bộ đang truy cập itest.hsb.edu.vn (CF edge + origin).

    Join FortiGate session log (dstip ∈ exam_ips) với ARP (MikroTik + Cisco +
    Ruijie) + DHCP lease + NetBIOS để ra MAC, vendor, hostname.

    Trả về list[dict]: {ip, mac, vendor, hostname, exam_hits, exam_last, source}
    sort theo exam_last desc.
    """
    import find_remote_access as fra
    from mac_vendor import annotate as _mac_vendor
    log = on_progress or (lambda _msg: None)

    env = load_env(ENV_PATH)
    devs = fra.resolve_devices(env, log=log)
    exam_ips = exam_ips or fra.DEFAULT_EXAM_IPS

    log(f"Query FortiGate session log cho exam IPs: {', '.join(exam_ips)}")
    data = fra.collect(
        devs["forti"], devs["mt"], devs["cisco"], devs["ruijie"],
        apps=[],                # KHÔNG cần app log — chỉ exam clients
        max_logs=max_logs,
        exam_ips=exam_ips, do_exam=True,
        do_nbt=False,           # NetBIOS tự gọi sau (chỉ cho exam IPs, không cho app rows)
        hours=0,
        on_progress=log,
    )
    exam_clients = data.get("exam_clients", {})
    arp_mt = data.get("arp", {})
    leases = data.get("leases", {})
    core_arp = data.get("core_arp", {})

    rows: list[dict] = []
    if not exam_clients:
        log("Không có internal IP nào hit exam server trong log gần đây.")
        return rows

    nbt = {}
    if do_nbt:
        ips = sorted(exam_clients.keys())
        log(f"NetBIOS lookup ({len(ips)} IPs)...")
        nbt = fra.netbios_hostnames(ips)
        log(f"→ {len(nbt)} hostname.")

    for ip, info in exam_clients.items():
        mac = core_arp.get(ip, "") or arp_mt.get(ip, "")
        vendor = _mac_vendor(mac) if mac else ""
        hostname = nbt.get(ip, "") or leases.get(mac.upper() if mac else "", "")
        rows.append({
            "ip": ip,
            "mac": mac or "",
            "vendor": vendor,
            "hostname": hostname,
            "exam_hits": info.get("count", 0),
            "exam_last": info.get("last", ""),
        })
    rows.sort(key=lambda r: r.get("exam_last", ""), reverse=True)
    log(f"Internal exam-takers: {len(rows)} IP.")
    return rows


def collect_exam_ssid_stations(
    exam_ssid: str = "HSB_TEST",
    on_progress: Optional[Callable[[str], None]] = None,
    internal_takers: Optional[list[dict]] = None,
) -> list[dict]:
    """Lấy station đang ở SSID thi từ Ruijie Cloud, join với internal exam-takers
    (FortiGate) để mark status 4-state.

    Returns list[dict] {ip, mac, vendor, hostname, ap, ssid, band, rssi,
    online_min, status} sort theo onlineTime desc.

    Status:
      'thi_ok'  — on SSID thi + IP có trong FortiGate exam log
      'idle'    — on SSID thi nhưng chưa hit itest
    """
    import ruijie_cloud as rc
    from mac_vendor import annotate as _mac_vendor
    log = on_progress or (lambda _m: None)

    try:
        all_stations = rc.fetch_online_stations(on_progress=log)
    except Exception as e:
        log(f"[!] Ruijie Cloud fail: {e}")
        return []

    matched = rc.filter_by_ssid(all_stations, exam_ssid)
    log(f"SSID '{exam_ssid}': {len(matched)} stations.")

    taker_ips = {t.get("ip", ""): t for t in (internal_takers or [])}

    out: list[dict] = []
    for s in matched:
        ip = s.get("ip", "")
        mac_norm = rc.normalize_mac(s.get("mac", ""))
        vendor = _mac_vendor(mac_norm) or s.get("manufacturer", "") or ""
        hostname = s.get("userName") or ""
        online_sec = int(s.get("activeSec", 0))
        in_itest = ip in taker_ips
        status = "thi_ok" if in_itest else "idle"
        out.append({
            "ip": ip,
            "mac": mac_norm,
            "vendor": vendor,
            "hostname": hostname,
            "ap": s.get("deviceName", ""),
            "ssid": s.get("ssid", ""),
            "band": s.get("band", ""),
            "rssi": s.get("rssi", ""),
            "online_min": online_sec // 60,
            "os": s.get("staOs", ""),
            "status": status,
        })
    out.sort(key=lambda r: r.get("online_min", 0), reverse=True)
    return out


def find_bypass_ips(internal_takers: list[dict], exam_stations: list[dict]) -> list[dict]:
    """IP vào itest nhưng KHÔNG ở SSID thi (= bypass SSID, hoặc wired)."""
    exam_ips = {s.get("ip", "") for s in exam_stations}
    return [t for t in (internal_takers or []) if t.get("ip", "") not in exam_ips]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hours", type=int, default=1, help="Quét N giờ gần nhất (default 1)")
    ap.add_argument("--out", type=str, default="", help="Path file CSV local")
    ap.add_argument("--log-path", type=str, default="", help="Override log path trên server")
    args = ap.parse_args()

    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    local_out = Path(args.out) if args.out else LOCAL_PS.parent / f"seb_users_{ts}.csv"

    try:
        rows = fetch_seb_users(
            hours=args.hours,
            on_progress=lambda m: print(f"[+] {m}"),
            log_path=args.log_path,
            save_csv_to=local_out,
        )
    except Exception as e:
        sys.exit(f"[ERROR] {e}")

    print(f"\n[+] {len(rows)} IP dùng SEB trong {args.hours}h gần nhất:")
    markers = {"on_campus": " [ON-CAMPUS]", "off_campus": " [OFF-CAMPUS]",
               "cf_edge": " [CF-EDGE — CF-Connecting-IP missing]", "unknown": ""}
    for r in rows[:30]:
        marker = markers.get(r.get("classification", ""), "")
        print(f"  {r['srcip']:18}  cnt={r['request_cnt']:3}  last={r['last_seen']}  {r['last_url'][:50]}{marker}")


if __name__ == "__main__":
    main()
