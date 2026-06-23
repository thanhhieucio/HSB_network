"""Query Ruijie Cloud MACC (cloud-as.ruijienetworks.com) cho online stations.

Auth: session cookie copy từ browser (Chrome F12 → Application → Cookies).
Cookie expire ~8h — khi 401/403 thì re-copy + update DEV17_COOKIE_* trong
.netdevices.env.

Response endpoint /network/current/user/global/page trả {list, totalCount,...}
với mỗi station có {mac, ip, ssid, deviceName (AP), userName (hostname),
rssi, band, channel, manufacturer, staOs, onlineTime, ...}.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Callable, Optional

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from netconn import ENV_PATH, load_env  # noqa: E402

DEV17_INDEX = 17
DEFAULT_HOST = "cloud-as.ruijienetworks.com"
PROXY_PATH = "/webproxy/common/api"

_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/149.0.0.0 Safari/537.36")


def _read_cookie_from_env(env: dict) -> str:
    s = env.get("DEV17_COOKIE_SESSION", "").strip()
    lt = env.get("DEV17_COOKIE_LT_SESSION", "").strip()
    sv = env.get("DEV17_COOKIE_SERVERID", "").strip()
    if not s or not lt or not sv:
        raise RuntimeError(
            "Thiếu DEV17_COOKIE_SESSION / LT_SESSION / SERVERID trong .netdevices.env. "
            "Login MACC qua browser, F12 → Application → Cookies → copy 3 value."
        )
    return f"SESSION={s}; LT_SESSION={lt}; SERVERID={sv}"


def _read_group_id_from_env(env: dict) -> int:
    raw = env.get("DEV17_GROUP_ID", "").strip()
    if not raw:
        raise RuntimeError("Thiếu DEV17_GROUP_ID trong .netdevices.env (vd 6750590).")
    return int(raw)


def _post_proxy(cookie: str, api_path: str, querys: dict,
                method: str = "GET", module: str = "logbiz") -> dict:
    url = f"https://{DEFAULT_HOST}{PROXY_PATH}?{api_path}"
    body = {
        "api": api_path, "method": method,
        "querys": querys, "module": module,
        "authParams": {"api": api_path, "method": method},
    }
    headers = {
        "accept": "*/*",
        "content-type": "application/json",
        "origin": f"https://{DEFAULT_HOST}",
        "referer": f"https://{DEFAULT_HOST}/macc5/adminIntl/",
        "user-agent": _UA,
        "Cookie": cookie,
    }
    r = requests.post(url, headers=headers, data=json.dumps(body), timeout=20)
    if r.status_code in (401, 403):
        raise RuntimeError(
            f"Cookie expire/invalid (HTTP {r.status_code}). Re-copy cookie từ browser "
            "và update DEV17_COOKIE_* trong .netdevices.env."
        )
    r.raise_for_status()
    data = r.json()
    if data.get("code") != 0:
        raise RuntimeError(f"Ruijie API code={data.get('code')} msg={data.get('msg')!r}")
    return data


def normalize_mac(mac: str) -> str:
    """0214.c344.9d9a → 02:14:C3:44:9D:9A. Trả nguyên nếu không hợp lệ."""
    h = re.sub(r"[^0-9a-fA-F]", "", mac or "").upper()
    if len(h) != 12:
        return (mac or "").upper()
    return ":".join(h[i:i + 2] for i in range(0, 12, 2))


def fetch_online_stations(
    group_id: int = 0,
    cookie: Optional[str] = None,
    on_progress: Optional[Callable[[str], None]] = None,
    page_size: int = 200,
) -> list[dict]:
    """Lấy mọi station online. Auto paginate. Đọc cookie + group_id từ env nếu thiếu."""
    log = on_progress or (lambda _m: None)
    env = load_env(ENV_PATH)
    if cookie is None:
        cookie = _read_cookie_from_env(env)
    if not group_id:
        group_id = _read_group_id_from_env(env)

    log(f"Ruijie Cloud: query stations group_id={group_id}")
    stations: list[dict] = []
    page = 1
    while True:
        data = _post_proxy(cookie, "/network/current/user/global/page", {
            "group_id": group_id, "page_index": page, "page_size": page_size,
            "lang": "en",
        })
        chunk = data.get("list", []) or []
        total = int(data.get("totalCount", 0))
        stations.extend(chunk)
        log(f"  page {page}: +{len(chunk)} (running {len(stations)}/{total})")
        if not chunk or len(stations) >= total:
            break
        page += 1
        if page > 50:
            log("[!] Stop: page > 50 sanity limit")
            break
    log(f"Ruijie Cloud: {len(stations)} stations online tổng cộng.")
    return stations


def filter_by_ssid(stations: list[dict], ssid: str) -> list[dict]:
    target = (ssid or "").strip().lower()
    if not target:
        return []
    return [s for s in stations if (s.get("ssid") or "").strip().lower() == target]


def index_by_mac(stations: list[dict]) -> dict[str, dict]:
    """Return {normalized_mac: station_dict}."""
    return {normalize_mac(s.get("mac", "")): s for s in stations if s.get("mac")}


def index_by_ip(stations: list[dict]) -> dict[str, dict]:
    return {s.get("ip", ""): s for s in stations if s.get("ip") and s.get("ip") != "0.0.0.0"}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ssid", default="", help="Filter theo SSID (vd HSB_TEST)")
    ap.add_argument("--limit", type=int, default=20, help="In tối đa N row")
    args = ap.parse_args()

    try:
        rows = fetch_online_stations(on_progress=lambda m: print(f"[+] {m}"))
    except Exception as e:
        sys.exit(f"[ERROR] {e}")

    if args.ssid:
        rows = filter_by_ssid(rows, args.ssid)
        print(f"\nSSID '{args.ssid}': {len(rows)} stations")

    rows.sort(key=lambda r: r.get("onlineTime", 0), reverse=True)
    for s in rows[:args.limit]:
        mac = normalize_mac(s.get("mac", ""))
        print(f"  {mac}  ip={s.get('ip',''):15}  ssid={s.get('ssid',''):14}  "
              f"ap={s.get('deviceName',''):15}  host={s.get('userName','')}  "
              f"rssi={s.get('rssi','')}")
