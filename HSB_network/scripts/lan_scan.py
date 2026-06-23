"""LAN scan để detect máy đang chạy phần mềm remote-access.

Workflow:
  1. Ping sweep subnet (~1s cho /24, 64 workers parallel)
  2. Parse `arp -a` lấy MAC của các IP trả lời
  3. TCP probe các port "RA listen" (TeamViewer 5938, AnyDesk 7070/6568,
     UltraViewer 5500, RDP 3389, VNC 5900/5800)
  4. NetBIOS hostname lookup
  5. Cross-ref Ruijie Cloud (nếu có cookie) → thêm SSID/AP/RSSI

Output: list[{ip, mac, hostname, vendor_oui, ports_open, apps, ssid, ap, rssi}]

Chỉ detect được app đang **listen** trên port (incoming/peer-listen mode).
Outbound-only RA (TeamViewer client mode) cần DNS sniff hoặc FortiGate App Control.
"""
from __future__ import annotations

import ipaddress
import re
import socket
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import find_remote_access as fra  # noqa: E402  netbios_hostname

RA_PORTS: dict[int, str] = {
    5938: "TeamViewer",
    7070: "AnyDesk",
    6568: "AnyDesk",
    5500: "UltraViewer",
    3389: "RDP",
    5900: "VNC",
    5800: "VNC-web",
}

_NO_WIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)

_ARP_RE = re.compile(
    r"^\s*(\d{1,3}(?:\.\d{1,3}){3})\s+([0-9a-fA-F]{2}(?:[-:][0-9a-fA-F]{2}){5})\s+\w+",
    re.MULTILINE,
)


def detect_local_cidr() -> str:
    """Local /24 dựa trên interface tới gateway. Fallback empty string nếu fail."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(1.0)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        net = ipaddress.ip_network(f"{local_ip}/24", strict=False)
        return str(net)
    except OSError:
        return ""


def ping_once(ip: str, timeout_ms: int = 250) -> bool:
    try:
        r = subprocess.run(
            ["ping", "-n", "1", "-w", str(timeout_ms), ip],
            capture_output=True, text=True, timeout=2,
            creationflags=_NO_WIN,
        )
        return r.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return False


def ping_sweep(cidr: str, workers: int = 64,
               on_progress: Optional[Callable[[str], None]] = None) -> list[str]:
    log = on_progress or (lambda _m: None)
    net = ipaddress.ip_network(cidr, strict=False)
    hosts = [str(ip) for ip in net.hosts()]
    log(f"Ping sweep {cidr} ({len(hosts)} hosts, {workers} workers)...")
    alive: list[str] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(ping_once, ip): ip for ip in hosts}
        for fut in as_completed(futs):
            ip = futs[fut]
            try:
                if fut.result():
                    alive.append(ip)
            except Exception:
                pass
    log(f"  → {len(alive)} host trả lời ICMP")
    return sorted(alive, key=lambda x: tuple(int(p) for p in x.split(".")))


def read_arp_table() -> dict[str, str]:
    """Parse `arp -a` → {ip: mac_uppercase}. Chỉ entries trong CÙNG broadcast domain."""
    try:
        r = subprocess.run(["arp", "-a"], capture_output=True, text=True,
                           timeout=5, creationflags=_NO_WIN)
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return {}
    out = {}
    for m in _ARP_RE.finditer(r.stdout):
        ip, mac = m.group(1), m.group(2)
        out[ip] = mac.upper().replace("-", ":")
    return out


def tcp_probe(ip: str, port: int, timeout: float = 0.4) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            return s.connect_ex((ip, port)) == 0
    except OSError:
        return False


def scan_ports(ip: str, ports: list[int]) -> list[int]:
    return [p for p in ports if tcp_probe(ip, p)]


def scan(
    cidr: str = "",
    ports: Optional[dict[int, str]] = None,
    on_progress: Optional[Callable[[str], None]] = None,
    do_netbios: bool = True,
    do_ruijie: bool = True,
    workers: int = 64,
) -> list[dict]:
    """End-to-end scan. Return rows sorted by IP."""
    log = on_progress or (lambda _m: None)
    if not cidr:
        cidr = detect_local_cidr()
        if not cidr:
            raise RuntimeError("Không detect được local CIDR. Truyền cidr= thủ công.")
        log(f"Auto-detected CIDR: {cidr}")
    ports = ports or RA_PORTS
    port_list = sorted(ports.keys())

    alive = ping_sweep(cidr, workers=workers, on_progress=log)
    arp = read_arp_table()
    log(f"ARP table: {len(arp)} entries")

    log(f"TCP probe {len(alive)} hosts × {len(port_list)} ports...")
    open_map: dict[str, list[int]] = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(scan_ports, ip, port_list): ip for ip in alive}
        for fut in as_completed(futs):
            ip = futs[fut]
            try:
                op = fut.result()
                if op:
                    open_map[ip] = op
            except Exception:
                pass
    log(f"  → {len(open_map)} host có ít nhất 1 port RA mở")

    nbt = {}
    if do_netbios and alive:
        log(f"NetBIOS lookup {len(alive)} hosts...")
        nbt = fra.netbios_hostnames(alive, workers=8)
        log(f"  → {len(nbt)} hostname")

    rj_idx = {}
    if do_ruijie:
        try:
            import ruijie_cloud as rc
            stations = rc.fetch_online_stations(on_progress=log)
            rj_idx = rc.index_by_ip(stations)
            log(f"Ruijie Cloud: {len(rj_idx)} station với IP")
        except Exception as e:
            log(f"[warn] Ruijie skip: {e}")

    rows = []
    for ip in alive:
        mac = arp.get(ip, "")
        op = open_map.get(ip, [])
        apps = sorted({ports[p] for p in op})
        rj = rj_idx.get(ip, {})
        rows.append({
            "ip": ip,
            "mac": mac,
            "hostname": nbt.get(ip, "") or rj.get("userName", ""),
            "ports_open": ",".join(str(p) for p in op),
            "apps": ",".join(apps),
            "ssid": rj.get("ssid", ""),
            "ap": rj.get("deviceName", ""),
            "rssi": rj.get("rssi", ""),
            "band": rj.get("band", ""),
        })
    rows.sort(key=lambda r: tuple(int(p) for p in r["ip"].split(".")))
    return rows


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cidr", default="", help="vd 10.0.28.0/24. Bỏ trống = auto.")
    ap.add_argument("--no-netbios", action="store_true")
    ap.add_argument("--no-ruijie", action="store_true")
    ap.add_argument("--ra-only", action="store_true",
                    help="Chỉ in row có RA port mở")
    args = ap.parse_args()

    rows = scan(
        cidr=args.cidr,
        on_progress=lambda m: print(f"[+] {m}"),
        do_netbios=not args.no_netbios,
        do_ruijie=not args.no_ruijie,
    )
    print()
    for r in rows:
        if args.ra_only and not r["apps"]:
            continue
        flag = "!!" if r["apps"] else "  "
        print(f"{flag} {r['ip']:15} {r['mac']:18} {r['hostname']:20} "
              f"ports=[{r['ports_open']:20}] apps=[{r['apps']:25}] "
              f"ssid={r['ssid']:12} ap={r['ap']}")
