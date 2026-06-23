"""Run read-only audit commands for selected devices and save logs.

Usage:
    python scripts/audit_devices.py 4-13
    python scripts/audit_devices.py 4 5 9
"""
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from netconn import ENV_PATH, get_device, load_env  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT_ROOT = ROOT / "docs" / "audits"


def parse_indexes(args):
    result = []
    for arg in args:
        if "-" in arg:
            start, end = arg.split("-", 1)
            result.extend(range(int(start), int(end) + 1))
        else:
            result.append(int(arg))
    return sorted(dict.fromkeys(result))


def slug(text):
    text = re.sub(r"[^A-Za-z0-9._-]+", "-", text.strip())
    return text.strip("-").lower() or "device"


def main():
    indexes = parse_indexes(sys.argv[1:] or ["1-99"])
    env = load_env(ENV_PATH)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = OUT_ROOT / stamp
    out_dir.mkdir(parents=True, exist_ok=True)

    summary = [
        f"# Network Audit {stamp}",
        "",
        "Read-only commands via `scripts/netconn.py`. Credentials are not printed.",
        "",
        "| DEV | Name | Host | Type | Result | Log |",
        "|---:|---|---|---|---|---|",
    ]

    for idx in indexes:
        dev = get_device(env, idx)
        if not dev["host"] and not dev["name"]:
            continue
        name = dev["name"] or f"DEV{idx}"
        log_path = out_dir / f"DEV{idx:02d}-{slug(name)}.log"
        cmd = [sys.executable, str(ROOT / "scripts" / "netconn.py"), str(idx)]

        try:
            proc = subprocess.run(
                cmd,
                cwd=ROOT,
                text=True,
                encoding="utf-8",
                errors="replace",
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=90,
            )
            output = proc.stdout
            result = "OK" if proc.returncode == 0 else f"FAIL rc={proc.returncode}"
        except subprocess.TimeoutExpired as exc:
            output = (exc.stdout or "") + "\nERROR: audit timeout after 90s\n"
            result = "FAIL timeout"

        log_path.write_text(output, encoding="utf-8")
        rel_log = log_path.relative_to(ROOT).as_posix()
        dtype = dev["type"] or ""
        summary.append(
            f"| DEV{idx} | {name} | {dev['host']} | {dtype} | {result} | `{rel_log}` |"
        )

    summary_path = out_dir / "summary.md"
    summary_path.write_text("\n".join(summary) + "\n", encoding="utf-8")
    print(f"Saved audit summary: {summary_path}")


if __name__ == "__main__":
    main()
