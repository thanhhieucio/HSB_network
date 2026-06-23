# Network Audit 20260609-071021

Read-only commands via `scripts/netconn.py`. Credentials are not printed.

| DEV | Name | Host | Type | Result | Log |
|---:|---|---|---|---|---|
| DEV1 | fortinet | 192.168.1.1 | fortinet | FAIL rc=1 | `docs/audits/20260609-071021/DEV01-fortinet.log` |
| DEV2 | Router Mikrotic | 192.168.100.1 | mikrotik | FAIL rc=1 | `docs/audits/20260609-071021/DEV02-router-mikrotic.log` |
| DEV3 | Switch Core | 10.0.9.1 | cisco_ios | FAIL rc=1 | `docs/audits/20260609-071021/DEV03-switch-core.log` |
| DEV4 | Switch Access CBS 1 | 10.0.9.3 | cisco_ios | FAIL rc=1 | `docs/audits/20260609-071021/DEV04-switch-access-cbs-1.log` |
| DEV5 | Switch Access CBS 2 | 10.0.9.4 | cisco_ios | FAIL rc=1 | `docs/audits/20260609-071021/DEV05-switch-access-cbs-2.log` |
| DEV6 | Switch Access CBS 3 | 10.0.9.5 | cisco_ios | FAIL rc=1 | `docs/audits/20260609-071021/DEV06-switch-access-cbs-3.log` |
| DEV7 | UniFi AP Unknown 172.16.0.46 | 172.16.0.46 | linux | FAIL rc=1 | `docs/audits/20260609-071021/DEV07-unifi-ap-unknown-172.16.0.46.log` |
| DEV8 | Switch Poe Draytek | 10.0.9.6 | draytek | FAIL rc=1 | `docs/audits/20260609-071021/DEV08-switch-poe-draytek.log` |
| DEV9 | Switch Core Tòa 2 (Ruijie) | 10.0.99.1 | ruijie | FAIL rc=1 | `docs/audits/20260609-071021/DEV09-switch-core-t-a-2-ruijie.log` |
| DEV10 | MikroTik CRS328 PoE | 192.168.88.1 | mikrotik | FAIL rc=1 | `docs/audits/20260609-071021/DEV10-mikrotik-crs328-poe.log` |
| DEV11 | SW-POE-UNIFI | 172.16.0.11 | linux | FAIL rc=1 | `docs/audits/20260609-071021/DEV11-sw-poe-unifi.log` |
| DEV12 | UniFi AP B1T3APU01 | 172.16.0.49 | linux | FAIL rc=1 | `docs/audits/20260609-071021/DEV12-unifi-ap-b1t3apu01.log` |
| DEV13 | UniFi AP T2PChiVan | 172.16.0.45 | linux | FAIL rc=1 | `docs/audits/20260609-071021/DEV13-unifi-ap-t2pchivan.log` |
