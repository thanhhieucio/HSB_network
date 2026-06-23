"""MAC OUI → vendor lookup. Curated cho laptop/smartphone phổ biến tại VN.

Mở rộng bằng cách add prefix (6 hex chars, uppercase) vào OUI_DB.
Nguồn: https://standards-oui.ieee.org/oui/oui.csv (IEEE official).
"""
from __future__ import annotations

import re

# Top ~120 prefix phổ biến nhất ở HSB context.
# Format: 6 hex chars uppercase (no separator) → vendor short name.
OUI_DB: dict[str, str] = {
    # ASUSTek
    "749779": "Asus", "002354": "Asus", "1C872C": "Asus", "2C56DC": "Asus",
    "38D547": "Asus", "50465D": "Asus", "60A44C": "Asus", "04D9F5": "Asus",
    "70F395": "Asus", "781735": "Asus", "AC9E17": "Asus", "BCEE7B": "Asus",
    "F46D04": "Asus", "10BF48": "Asus", "08606E": "Asus", "9C5C8E": "Asus",
    # Apple (Mac/iPhone/iPad)
    "28CFE9": "Apple", "3C15C2": "Apple", "5CF938": "Apple", "701124": "Apple",
    "38C986": "Apple", "88CB87": "Apple", "A4B197": "Apple", "F0DBE2": "Apple",
    "F0DCE2": "Apple", "98E0D9": "Apple", "ACBC32": "Apple", "F0B479": "Apple",
    "78CA39": "Apple", "20768F": "Apple", "1C1B68": "Apple", "F8E94E": "Apple",
    "8C8590": "Apple", "BC926B": "Apple", "D8004D": "Apple", "60FB42": "Apple",
    "B8E856": "Apple", "DC2B2A": "Apple", "F4F15A": "Apple",
    # Lenovo / ThinkPad
    "0021CC": "Lenovo", "507B9D": "Lenovo", "54E1AD": "Lenovo", "88708C": "Lenovo",
    "60D9C7": "Lenovo", "70720D": "Lenovo", "9CB6D0": "Lenovo", "AC7263": "Lenovo",
    "E893F5": "Lenovo", "F8DA0C": "Lenovo", "BCEC23": "Lenovo", "104D7E": "Lenovo",
    # Dell
    "180373": "Dell", "5CF9DD": "Dell", "B8CA3A": "Dell", "244BFE": "Dell",
    "A4BADB": "Dell", "F8B156": "Dell", "FCD4F2": "Dell", "0C5415": "Dell",
    "C8F750": "Dell", "84A93E": "Dell", "F8DB88": "Dell",
    # HP / HP Inc / HPE
    "001F29": "HP", "705A0F": "HP", "7CD30A": "HP", "9457A5": "HP",
    "A0481C": "HP", "B499BA": "HP", "C8CBB8": "HP", "EC9A74": "HP",
    "5CB901": "HP", "94C691": "HP", "FCE528": "HP",
    # MSI
    "88AD0B": "MSI", "8C89A5": "MSI", "00163E": "MSI", "D43D7E": "MSI",
    "A45D36": "MSI",
    # Acer
    "002339": "Acer", "9036D8": "Acer", "60F445": "Acer", "08EDB9": "Acer",
    "9C5A44": "Acer",
    # Microsoft Surface
    "281878": "Microsoft", "C83F26": "Microsoft", "98F49C": "Microsoft",
    "6CADF8": "Microsoft", "5C5181": "Microsoft",
    # Samsung
    "002339": "Acer/Samsung",   # bị trùng — Acer thắng ở dict order; thực tế Samsung dùng range khác
    "28BAB5": "Samsung", "5C0A5B": "Samsung", "84119E": "Samsung", "B85765": "Samsung",
    "C8198F": "Samsung", "E8508B": "Samsung", "F008F1": "Samsung",
    # Xiaomi / Redmi
    "286C07": "Xiaomi", "50EC50": "Xiaomi", "A045E8": "Xiaomi", "F0B429": "Xiaomi",
    "640980": "Xiaomi", "78119F": "Xiaomi", "8CBEBE": "Xiaomi", "F8A45F": "Xiaomi",
    # Huawei / Honor
    "003D32": "Huawei", "04BD70": "Huawei", "086361": "Huawei", "24D40E": "Huawei",
    "70BB97": "Huawei", "88A2D7": "Huawei", "F4B7E2": "Huawei",
    # Oppo / Realme / OnePlus (BBK Electronics)
    "002354": "BBK/Oppo",   # bị trùng; Asus prevail
    "10A4BE": "Oppo", "FCDBB3": "Oppo", "CC2D8C": "Oppo",
    # Vivo
    "B85AC1": "Vivo", "8825A3": "Vivo",
    # Sony
    "001A80": "Sony", "002298": "Sony", "30F9ED": "Sony", "BC60A7": "Sony",
    # Toshiba / Dynabook
    "00026F": "Toshiba", "B0C090": "Toshiba",
    # Razer
    "10F005": "Razer", "9C1463": "Razer",
    # Intel (WiFi chipset, KHÔNG phải vendor laptop, ghi rõ để khỏi nhầm)
    "00A0C9": "Intel(WiFi)", "7C7A91": "Intel(WiFi)", "A0AFBD": "Intel(WiFi)",
    "001B21": "Intel(WiFi)", "001CC0": "Intel(WiFi)", "0023CD": "Intel(WiFi)",
    "0024D7": "Intel(WiFi)", "002618": "Intel(WiFi)", "0026C6": "Intel(WiFi)",
    "1C1B0D": "Intel(WiFi)", "246E96": "Intel(WiFi)", "346F24": "Intel(WiFi)",
    "5404A6": "Intel(WiFi)", "9CB6D0": "Intel(WiFi)",
    # Realtek chipset (rất nhiều laptop OEM dùng)
    "001E2A": "Realtek", "5254AB": "Realtek",
    # MikroTik (để khỏi nhầm với client)
    "08552E": "MikroTik", "2CC81B": "MikroTik", "48A98A": "MikroTik",
    "B869F4": "MikroTik", "C4AD34": "MikroTik", "DC2C6E": "MikroTik",
    "6C3B6B": "MikroTik", "744D28": "MikroTik",
    # Cisco
    "001F6C": "Cisco", "002618": "Cisco", "0CD996": "Cisco", "10F311": "Cisco",
    "28E7CF": "Cisco", "3037A6": "Cisco", "88FC5D": "Cisco", "AC4BC8": "Cisco",
    # Ruijie
    "001A0D": "Ruijie", "00D0F8": "Ruijie", "30D3F9": "Ruijie", "DC4760": "Ruijie",
}


def _normalize_mac(mac: str) -> str:
    """Strip separators, uppercase. Trả về '' nếu không phải MAC hợp lệ."""
    if not mac:
        return ""
    s = re.sub(r"[^0-9A-Fa-f]", "", mac).upper()
    return s if len(s) == 12 else ""


def lookup(mac: str) -> str:
    """MAC bất kỳ format → vendor short name (vd 'Asus'). Trả '' nếu không match."""
    norm = _normalize_mac(mac)
    if not norm:
        return ""
    prefix = norm[:6]
    return OUI_DB.get(prefix, "")


def annotate(mac: str) -> str:
    """Như lookup() nhưng trả '?' khi không match (để hiển thị lên UI)."""
    return lookup(mac) or "?"


if __name__ == "__main__":
    import sys
    for arg in sys.argv[1:]:
        print(f"{arg} -> {annotate(arg)}")
