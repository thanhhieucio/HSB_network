# Toi_Uu_1

Ngay luu: 2026-06-09

## Muc tieu

Quet lai toan bo thiet bi management, bo sung inventory neu thieu, sau do chi tu toi uu cac muc it rui ro truoc.

## Ket qua inventory

- `.netdevices.env` da co lien tuc `DEV1` den `DEV13`.
- Da bo sung `DEV7`:
  - `DEV7_NAME=UniFi AP Unknown 172.16.0.46`
  - `DEV7_HOST=172.16.0.46`
  - MAC `28:70:4E:3F:BF:6D`
  - Loai tam: `linux`
  - Ghi chu: likely UniFi AP, can confirm hostname/model trong UniFi Controller.
- Da sua tham chieu `VLAN_T1_6` theo live Cisco:
  - `Wifi_Staff|10.0.10.0/23|10.0.10.1|...`

## Ket qua audit

Audit hop le:

- `DEV1` FortiGate `192.168.1.1`
- `DEV2` MikroTik CCR2004 `192.168.100.1`
- `DEV3` Cisco core `10.0.9.1`

Chua audit duoc do credential/SSH/trusted-host:

- `DEV4` Cisco CBS access 1 `10.0.9.3`
- `DEV5` Cisco CBS access 2 `10.0.9.4`
- `DEV6` Cisco CBS access 3 `10.0.9.5`
- `DEV7` UniFi AP unknown `172.16.0.46`
- `DEV8` DrayTek PoE switch `10.0.9.6`
- `DEV9` Ruijie core toa 2 `10.0.99.1` do legacy `ssh-rsa`
- `DEV10` MikroTik CRS328 `192.168.88.1` timeout truc tiep
- `DEV11` UniFi PoE switch `172.16.0.11`
- `DEV12` UniFi AP `172.16.0.49`
- `DEV13` UniFi AP `172.16.0.45`

Audit summary:

- `docs/audits/20260609-071348/summary.md`

## Toi uu low-risk da ap

Da tat HTTP management tren FortiGate `LAG_Switch01`.

Truoc:

```text
set allowaccess ping https ssh snmp http
```

Sau:

```text
set allowaccess ping https ssh snmp
```

Backup:

- Pre-change: `backups/fortinet/pre-disable-http-lag-switch01-20260609-0715.conf`
- Post-change: `backups/fortinet/post-disable-http-lag-switch01-20260609-0715.conf`

Bao cao chi tiet:

- `docs/quet-management-toi-uu-low-risk-2026-06-09.md`

## Chua tu ap vi can them du lieu

- Prune trunk Cisco Gi1/0/1-5.
- Shutdown/parking VLAN cho unused ports.
- PortFast/BPDU Guard cho access ports.
- Bat lai STP VLAN9 neu VLAN9 tiep tuc di tren trunk.
- Audit Ruijie core toa 2 bang OpenSSH/console/Ruijie Cloud.
- Lay danh sach AP day du tu UniFi Controller.

## Cap nhat DEV2 PCC production

Ngay `2026-06-09`, da ap PCC weighted `3:3:2:2` tren DEV2 MikroTik CCR2004 theo toc do WAN user cung cap:

- Leaseline NetNam: 3/10
- Viettel PPPoE: 3/10
- FTTH NetNam: 2/10
- FPT PPPoE: 2/10

Tai lieu chinh: `docs/dev2-pcc-3322-2026-06-09.md`

Backup:

- Pre-change: `backups/mikrotik-ccr2004-edge-router/20260609-123901-pre-pcc-3322.rsc` va `.backup`
- Post-change: `backups/mikrotik-ccr2004-edge-router/20260609-124357-post-pcc-3322.rsc` va `.backup`

Hau kiem sau apply: 4 route table PCC primary active, mangle counters/connection marks co traffic tren tat ca WAN, ping Internet 10/10 khong mat goi. Tiep tuc theo doi 24-72h truoc khi don route cu/main table.
