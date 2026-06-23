# Ket luan VLAN va core - 2026-06-09

## Ket luan ngan

Chua nen gop 2 core ngay.

He thong hien tai khong phai mo hinh 2 core HA sach, ma la 2 nhanh routing rieng:

- Cisco core `10.0.9.1` dang lam L3 gateway va DHCP cho VLAN 2-9.
- FortiGate route `10.0.0.0/16`, `10.10.0.0/16`, `172.16.0.0/16` qua Cisco `192.168.1.2` tren `LAG_Switch01`.
- FortiGate route `10.0.99.0/24`, `10.0.16.0/20` qua Ruijie/core toa 2 `192.168.2.2` tren `LAG_Switch02`.
- Ruijie `10.0.99.1` chua audit duoc qua script do loi SSH legacy/host-key, nen chua du du lieu de migration an toan.

Neu gop ngay, rui ro lon nhat la mat mang toa 2 hoac mat quan tri VLAN `10.0.99.0/24`.

## VLAN hien tai tren Cisco core

| VLAN | Ten | Gateway | Prefix | Ghi chu |
|---:|---|---|---|---|
| 2 | Staff_T2 | `10.0.2.1` | `10.0.2.0/24` | Dang dung |
| 3 | Giang_vien | `10.0.3.1` | `10.0.3.0/24` | It/khong co lease luc audit |
| 4 | May_in | `10.0.4.1` | `10.0.4.0/24` | Dang co lease |
| 5 | Camera | `10.0.5.1` | `10.0.5.0/24` | Can ra soat lai vi RTSP NAT toi `172.16.9.178` |
| 6 | Wifi_Staff | `10.0.10.1` | `10.0.10.0/23` | Co ACL 101 |
| 7 | Wifi_Student | `172.16.0.1` | `172.16.0.0/16` | Qua rong, lease nhieu nhat |
| 8 | Wifi_Guest | `10.0.12.1` | `10.0.12.0/23` | Co ACL 101 |
| 9 | quantri | `10.0.9.1` | `10.0.9.0/24` | VLAN quan tri |

## Viec nen lam truoc khi nghi den gop core

1. Audit day du Ruijie/core toa 2.
2. Backup live Cisco, FortiGate, MikroTik, Ruijie.
3. Lap port-map va VLAN-map day du cho tat ca access switch.
4. Prune trunk Cisco, hien Gi1/0/1-5 dang allow `1-4094`.
5. Shutdown hoac dua port unused vao parking VLAN.
6. Chuan hoa native VLAN, vi hien co trunk native VLAN9 va VLAN7.
7. Bat PortFast/BPDU Guard cho access port; Root Guard/Loop Guard cho uplink phu hop.
8. Tat HTTP management tren FortiGate `LAG_Switch01`.
9. Xu ly MikroTik ECMP 4 WAN distance 1 bang PCC/failover trong maintenance window rieng.

## Phuong an khuyen nghi

### Giai doan 1 - Giu 2 core/2 nhanh, toi uu an toan

Day la phuong an nen lam truoc. Tac dong thap, khong doi gateway, khong doi route lon.

Lam cac viec: audit Ruijie, prune trunk, hardening port, tat HTTP FortiGate, chuan hoa STP/native VLAN, va xu ly MikroTik PCC.

### Giai doan 2 - Neu can don gian hoa, gop routing ve Cisco core

Chon Cisco C9200L lam L3 core chinh.

- Dua `10.0.16.0/20` va `10.0.99.0/24` ve Cisco SVI hoac route qua Cisco.
- Ruijie/core toa 2 chi lam L2 distribution/access.
- FortiGate chi route LAN ve Cisco `192.168.1.2`.

Can maintenance window, backup va rollback.

### Giai doan 3 - Neu uu tien security/policy, chuyen gateway VLAN len FortiGate

FortiGate lam gateway tung VLAN, Cisco/Ruijie chi L2 trunk/access.

Uu diem: policy lien VLAN va logging ro rang hon.

Nhuoc diem: thay doi lon, can thiet ke trunk, policy, DHCP va test throughput.

## Khuyen nghi cuoi

Khong gop 2 core ngay.

Nen di theo thu tu:

1. Audit Ruijie.
2. Toi uu VLAN/trunk/port/STP tren Cisco.
3. Fix MikroTik multi-WAN.
4. Sau khi co so do day du, moi chon gop routing ve Cisco hoac chuyen gateway VLAN len FortiGate.
