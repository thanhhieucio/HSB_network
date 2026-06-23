"""Validate .netdevices.env without printing credentials.

Usage:
    python scripts/inventory_check.py
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from netconn import ENV_PATH, normalize_type  # noqa: E402

REQUIRED = ("NAME", "HOST", "PORT", "USER", "TYPE")
SECRET_SUFFIXES = ("PASS", "KEY")
SUPPORTED_TYPES = {
    "fortinet", "mikrotik", "linux", "openwrt", "ubiquiti",
    "cisco_ios", "ruijie", "draytek",
}


def parse_env(path: Path):
    entries = {}
    duplicates = {}
    non_assignments = []

    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            non_assignments.append((lineno, line))
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if key in entries:
            duplicates.setdefault(key, [entries[key][0]]).append(lineno)
        entries[key] = (lineno, value)

    return entries, duplicates, non_assignments


def main():
    if not ENV_PATH.exists():
        raise SystemExit(f"ERROR: env file not found: {ENV_PATH}")

    entries, duplicates, non_assignments = parse_env(ENV_PATH)
    indexes = sorted({
        int(m.group(1))
        for key in entries
        for m in [re.match(r"^DEV(\d+)_", key)]
        if m
    })

    print(f"Inventory: {ENV_PATH}")
    print(f"Device indexes: {', '.join(map(str, indexes)) or '(none)'}")

    ok = True
    if duplicates:
        ok = False
        for key, lines in sorted(duplicates.items()):
            print(f"ERROR duplicate key {key}: lines {', '.join(map(str, lines))}")

    for lineno, line in non_assignments:
        ok = False
        print(f"ERROR non-assignment line {lineno}: {line}")

    if indexes:
        missing_indexes = [i for i in range(min(indexes), max(indexes) + 1) if i not in indexes]
        for idx in missing_indexes:
            print(f"WARN missing DEV{idx}_ block")

    for idx in indexes:
        prefix = f"DEV{idx}_"
        values = {suffix: entries.get(prefix + suffix, (None, ""))[1] for suffix in REQUIRED + SECRET_SUFFIXES}
        for suffix in REQUIRED:
            if not values[suffix]:
                ok = False
                print(f"ERROR DEV{idx}_{suffix} is empty/missing")
        dtype = normalize_type(values["TYPE"])
        if dtype and dtype not in SUPPORTED_TYPES:
            ok = False
            print(f"ERROR DEV{idx}_TYPE unsupported: {values['TYPE']}")
        if not values["PASS"] and not values["KEY"]:
            print(f"WARN DEV{idx} has neither PASS nor KEY")

    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
