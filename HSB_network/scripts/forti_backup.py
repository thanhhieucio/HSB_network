"""
forti_backup.py — Backup config FortiGate dạng plaintext về backups/fortinet/.

Read-only: chỉ chạy `show full-configuration` qua SSH, capture stdout, ghi file.
KHÔNG sửa cấu hình thiết bị.

Usage:
    python scripts/forti_backup.py                 # tag = pre, DEV1
    python scripts/forti_backup.py --tag post
    python scripts/forti_backup.py --dev 1 --tag pre
"""
import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from netconn import ENV_PATH, _connect, get_device, load_env, normalize_type  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

REPO_ROOT = Path(__file__).resolve().parent.parent


def _slug(name: str) -> str:
    keep = []
    for c in name.lower():
        if c.isalnum():
            keep.append(c)
        elif c in " -_":
            keep.append("-")
    s = "".join(keep)
    while "--" in s:
        s = s.replace("--", "-")
    return s.strip("-") or "fortinet"


def dump_config(dev: dict) -> str:
    client = _connect(dev["host"], dev["port"], dev["user"], dev["password"], dev["key"])
    chan = client.invoke_shell()
    chan.settimeout(60)
    time.sleep(1.5)
    while chan.recv_ready():
        chan.recv(65535)

    # Tắt pagination + vào global, dump
    cmds = [
        "config system console",
        "set output standard",
        "end",
        "config global",
        "show full-configuration",
        "end",
        "exit",
    ]
    for c in cmds:
        chan.send(c + "\n")
        time.sleep(0.4)

    buf = b""
    end = time.time() + 120
    while time.time() < end:
        if chan.recv_ready():
            chunk = chan.recv(65535)
            buf += chunk
            if b"--More--" in chunk:
                chan.send(" ")
            end = time.time() + 4
        else:
            time.sleep(0.3)
            if not chan.recv_ready():
                time.sleep(0.5)
                if not chan.recv_ready():
                    break

    chan.close()
    client.close()
    return buf.decode(errors="replace")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev", type=int, default=1, help="DEV index (default 1)")
    ap.add_argument("--tag", default="pre", help="pre / post / custom (default pre)")
    args = ap.parse_args()

    if not ENV_PATH.exists():
        sys.exit(f"ERROR: env file not found: {ENV_PATH}")

    env = load_env(ENV_PATH)
    dev = get_device(env, args.dev)
    if normalize_type(dev["type"]) != "fortinet":
        sys.exit(f"ERROR: DEV{args.dev} không phải fortinet (type={dev['type']})")

    slug = _slug(dev["name"])
    dest_dir = REPO_ROOT / "backups" / slug
    dest_dir.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_path = dest_dir / f"{ts}-{args.tag}.conf"

    print(f"[*] Backup {dev['name']} ({dev['host']}) → {out_path.relative_to(REPO_ROOT)}")
    text = dump_config(dev)

    out_path.write_text(text, encoding="utf-8")
    size = out_path.stat().st_size
    print(f"[+] Wrote {size:,} bytes")
    if size < 5000:
        sys.exit(f"ERROR: file quá nhỏ ({size} bytes) — backup có thể fail. Kiểm tra lại.")
    # Đếm số block để sanity check
    text_lower = text.lower()
    blocks = text_lower.count("\nconfig ") + text_lower.count("\nedit ")
    print(f"[+] {blocks:,} config blocks/entries phát hiện.")
    print(f"[OK] Backup hoàn tất: {out_path}")


if __name__ == "__main__":
    main()
