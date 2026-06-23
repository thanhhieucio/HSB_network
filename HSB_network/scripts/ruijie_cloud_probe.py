"""
ruijie_cloud_probe.py — Thử các pattern auth/endpoint phổ biến của Ruijie Cloud
OpenAPI để biết version nào account HSB đang dùng. Read-only.

Đọc creds từ .netdevices.env:
    RUIJIE_CLOUD_BASE, RUIJIE_CLOUD_APP_KEY, RUIJIE_CLOUD_APP_SECRET

Usage:
    python scripts/ruijie_cloud_probe.py
"""
import hashlib
import hmac
import json
import sys
import time
import uuid
from pathlib import Path

import urllib.request
import urllib.error

sys.path.insert(0, str(Path(__file__).resolve().parent))
from netconn import ENV_PATH, load_env  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def http(method: str, url: str, headers: dict = None, body: dict = None, timeout: int = 15):
    data = None
    h = {"Accept": "application/json", "User-Agent": "HSB-Audit/1.0"}
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")
    except Exception as e:
        return -1, str(e)


def _short(body: str) -> str:
    b = body.replace("\n", " ").strip()
    return b[:200]


def try_pattern_v1_body(base, key, secret):
    """Pattern 1: POST /service/api/open/v1/auth/token body {appKey, appSecret}"""
    url = f"{base}/service/api/open/v1/auth/token"
    code, body = http("POST", url, body={"appKey": key, "appSecret": secret})
    print(f"  [V1-body] POST {url} → {code}  {_short(body)}")


def try_pattern_oauth(base, key, secret):
    """Pattern 2: POST /service/api/open/oauth/token form-encoded"""
    url = f"{base}/service/api/open/oauth/token"
    data = f"grant_type=client_credentials&client_id={key}&client_secret={secret}"
    req = urllib.request.Request(
        url, data=data.encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            print(f"  [OAuth] POST {url} → {r.status} {_short(r.read().decode(errors='replace'))}")
    except urllib.error.HTTPError as e:
        print(f"  [OAuth] POST {url} → {e.code} {_short(e.read().decode(errors='replace'))}")
    except Exception as e:
        print(f"  [OAuth] POST {url} → ERR {e}")


def try_pattern_openapi_signed(base, key, secret):
    """Pattern 3: HMAC-SHA256 signature header pattern (OpenAPI v1 newer)."""
    ts = str(int(time.time() * 1000))
    nonce = uuid.uuid4().hex[:16]
    path = "/openapi/v1/customer/list"   # endpoint thường có sẵn để test auth
    sign_str = f"{ts}{nonce}{key}"
    sign = hmac.new(secret.encode(), sign_str.encode(), hashlib.sha256).hexdigest()
    url = f"{base}{path}"
    headers = {
        "X-Access-Key": key,
        "X-Sign": sign,
        "X-Timestamp": ts,
        "X-Nonce": nonce,
    }
    code, body = http("GET", url, headers=headers)
    print(f"  [Signed] GET {url} → {code}{body[:200]}")


def try_pattern_reyee(base, key, secret):
    """Pattern 4: Reyee Cloud /api/v1/oauth (SMB variant)."""
    url = f"{base}/api/v1/oauth/token"
    code, body = http("POST", url, body={"appKey": key, "appSecret": secret})
    print(f"  [Reyee] POST {url} → {code}{body[:200]}")


def try_pattern_login(base, key, secret):
    """Pattern 5: Some MACC versions: /service/api/open/login with username/password."""
    url = f"{base}/service/api/open/login"
    code, body = http("POST", url, body={"username": key, "password": secret})
    print(f"  [Login]  POST {url} → {code}{body[:200]}")


def main():
    env = load_env(ENV_PATH)
    base = env.get("RUIJIE_CLOUD_BASE", "").rstrip("/")
    key = env.get("RUIJIE_CLOUD_APP_KEY", "")
    secret = env.get("RUIJIE_CLOUD_APP_SECRET", "")
    if not (base and key and secret):
        sys.exit("ERROR: thiếu RUIJIE_CLOUD_BASE/APP_KEY/APP_SECRET trong .netdevices.env")
    print(f"Base: {base}")
    print(f"AppKey: {key}  Secret: {'*' * len(secret)}\n")

    # Thử nhiều base URL (Ruijie tách UI vs API ra các subdomain riêng theo region)
    candidate_bases = [
        base,
        "https://openapi.ruijienetworks.com",
        "https://open.ruijienetworks.com",
        "https://api-as.ruijienetworks.com",
        "https://api.ruijienetworks.com",
        "https://cloud-api.ruijienetworks.com",
        "https://noc-as.ruijienetworks.com",
    ]
    for b in candidate_bases:
        print(f"\n--- BASE: {b} ---")
        try_pattern_v1_body(b, key, secret)
        try_pattern_oauth(b, key, secret)
        try_pattern_openapi_signed(b, key, secret)
        try_pattern_reyee(b, key, secret)
        try_pattern_login(b, key, secret)

    print("\n→ Pattern nào trả 200 (hoặc JSON có accessToken/token) là pattern Ruijie")
    print("  dùng. Báo lại để code module ruijie_cloud_clients() chính xác.")


if __name__ == "__main__":
    main()
