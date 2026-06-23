"""
find_mac_port.py — Lookup MAC → switch port trên cả Cisco Core (Toà 1) và Ruijie
Core (Toà 2). Read-only.

Usage:
    python scripts/find_mac_port.py <MAC>                       # 1 MAC
    python scripts/find_mac_port.py aa:bb:cc:dd:ee:ff           # mọi format ok
    python scripts/find_mac_port.py aabb.ccdd.eeff 11:22:...    # nhiều MAC
    python scripts/find_mac_port.py --cisco-idx 3 --ruijie-idx 9 <MAC>
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from netconn import ENV_PATH, get_device, load_env, normalize_type  # noqa: E402
from find_remote_access import _ios_shell, _ruijie_shell  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def normalize_mac_dotted(s: str) -> str:
    """Mọi format → aabb.ccdd.eeff (lowercase, dotted theo IOS/RGOS)."""
    hex_only = re.sub(r"[^0-9a-fA-F]", "", s).lower()
    if len(hex_only) != 12:
        raise ValueError(f"MAC không hợp lệ (cần 12 hex digits): {s!r}")
    return f"{hex_only[0:4]}.{hex_only[4:8]}.{hex_only[8:12]}"


# Cisco IOS:  "Vlan  MAC              Type     Ports"
#   10    aabb.ccdd.eeff   DYNAMIC  Gi1/0/24
# Ruijie:    "Vlan  MAC              Type     Interface          Live Time"
#   20    aabb.ccdd.eeff   DYNAMIC  AggregatePort 2    0d 01:39:32
# Khác biệt: Ruijie có "AggregatePort 2" (space giữa) + cột Live Time đuôi.
PORT_RE = re.compile(
    r"^\s*(\d+)\s+"
    r"([0-9a-fA-F]{4}\.[0-9a-fA-F]{4}\.[0-9a-fA-F]{4})\s+"
    r"(\S+)\s+"                       # type
    r"([A-Za-z][\w/-]*(?:\s+\d[\w/-]*)?)"  # port (cho phép space giữa, vd "AggregatePort 2")
)


def lookup_cisco(dev: dict, mac_dot: str) -> list:
    out = _ios_shell(dev, [f"show mac address-table address {mac_dot}"])
    return _parse_mac_table(out, mac_dot)


def lookup_ruijie(dev: dict, mac_dot: str) -> list:
    # RGOS dùng `mac-address-table` (có gạch nối). Một số version còn `show mac-address`.
    out = _ruijie_shell(dev, [
        f"show mac-address-table address {mac_dot}",
        f"show mac-address address {mac_dot}",
    ])
    return _parse_mac_table(out, mac_dot)


def _parse_mac_table(out: str, mac_dot: str) -> list:
    seen = set()
    hits = []
    for ln in out.splitlines():
        m = PORT_RE.match(ln)
        if not m or m.group(2).lower() != mac_dot:
            continue
        port = re.sub(r"\s+", " ", m.group(4)).strip()
        key = (m.group(1), m.group(3), port)
        if key in seen:
            continue
        seen.add(key)
        hits.append({"vlan": m.group(1), "type": m.group(3), "port": port})
    return hits


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("macs", nargs="+", help="MAC address(es) cần tra")
    ap.add_argument("--cisco-idx", type=int, default=3, help="DEV index Cisco Core (0 để bỏ)")
    ap.add_argument("--ruijie-idx", type=int, default=9, help="DEV index Ruijie Core (0 để bỏ)")
    args = ap.parse_args()

    env = load_env(ENV_PATH)
    cisco = ruijie = None
    if args.cisco_idx > 0:
        c = get_device(env, args.cisco_idx)
        if normalize_type(c["type"]) == "cisco_ios":
            cisco = c
        else:
            print(f"[!] DEV{args.cisco_idx} không phải cisco_ios — bỏ Cisco.")
    if args.ruijie_idx > 0:
        r = get_device(env, args.ruijie_idx)
        if normalize_type(r["type"]) == "ruijie":
            ruijie = r
        else:
            print(f"[!] DEV{args.ruijie_idx} không phải ruijie — bỏ Ruijie.")

    if not (cisco or ruijie):
        sys.exit("ERROR: không có core nào để query.")

    # Normalize trước, fail sớm nếu sai format
    targets = []
    for raw in args.macs:
        try:
            targets.append((raw, normalize_mac_dotted(raw)))
        except ValueError as e:
            print(f"[skip] {e}")

    header = ["MAC (input)", "MAC (dotted)", "Core", "VLAN", "Type", "Port"]
    rows = []
    for raw, mac_dot in targets:
        found_any = False
        if cisco:
            try:
                for h in lookup_cisco(cisco, mac_dot):
                    rows.append([raw, mac_dot, f"Cisco T1 ({cisco['host']})",
                                 h["vlan"], h["type"], h["port"]])
                    found_any = True
            except Exception as e:
                print(f"[!] Cisco lookup {mac_dot} fail: {e}", file=sys.stderr)
        if ruijie:
            try:
                for h in lookup_ruijie(ruijie, mac_dot):
                    rows.append([raw, mac_dot, f"Ruijie T2 ({ruijie['host']})",
                                 h["vlan"], h["type"], h["port"]])
                    found_any = True
            except Exception as e:
                print(f"[!] Ruijie lookup {mac_dot} fail: {e}", file=sys.stderr)
        if not found_any:
            rows.append([raw, mac_dot, "—", "—", "—", "không thấy ở 2 core"])

    widths = [max(len(str(c)) for c in col) for col in zip(header, *rows)]
    fmt = "  ".join(f"{{:<{w}}}" for w in widths)
    print()
    print(fmt.format(*header))
    print(fmt.format(*["-" * w for w in widths]))
    for row in rows:
        print(fmt.format(*row))
    print(f"\nTổng: {len(rows)} dòng từ {len(targets)} MAC input.")
    print("Tip: nếu port là uplink (Te/Po/AggregatePort) → MAC ở switch access bên dưới.")


if __name__ == "__main__":
    main()
