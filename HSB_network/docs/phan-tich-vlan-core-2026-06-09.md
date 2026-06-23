# Phan tich VLAN va phuong an toi uu core - 2026-06-09

## Du lieu da xac minh live

- Cisco `HSB-CORE-SWITCH` `10.0.9.1` dang lam L3 gateway va DHCP cho VLAN 2-9.
- FortiGate co 3 LAG chinh:
  - `LAG_Mikrotik` `192.168.100.2/30`, default route ra MikroTik `192.168.100.1`.
  - `LAG_Switch01` `192.168.1.1/24`, route ve Cisco `192.168.1.2`.
  - `LAG_Switch02` `192.168.2.1/24`, route ve Ruijie/core toa 2 `192.168.2.2`.
- MikroTik CCR2004 van co 4 default route active cung distance 1, chua co mangle/PCC.
- Ruijie `10.0.99.1` chua SSH duoc qua script do loi legacy host-key, nen can audit truc tiep truoc khi goi la san sang gop.

## VLAN tren Cisco core hien tai

| VLAN | Ten | Gateway | Prefix | DHCP lease live | Ghi chu |
|---:|---|---|---|---:|---|
| 2 | Staff_T2 | 10.0.2.1 | 10.0.2.0/24 | 10 | Dang dung |
| 3 | Giang_vien | 10.0.3.1 | 10.0.3.0/24 | 0 | It/khong dung tai thoi diem audit |
| 4 | May_in | 10.0.4.1 | 10.0.4.0/24 | 3 | Ten la printer nhung MikroTik address-list xep vao `Sinhvien` |
| 5 | Camera | 10.0.5.1 | 10.0.5.0/24 | 0 | Co DSTNAT RTSP den `172.16.9.178`, can ra soat lai vi camera co ve nam trong VLAN7 |
| 6 | Wifi_Staff | 10.0.10.1 | 10.0.10.0/23 | 2 | Co ACL 101 |
| 7 | Wifi_Student | 172.16.0.1 | 172.16.0.0/16 | 58 | Qua rong; co secondary `192.168.88.254/24` de cham CRS/MikroTik |
| 8 | Wifi_Guest | 10.0.12.1 | 10.0.12.0/23 | 0 | Co ACL 101 |
| 9 | quantri | 10.0.9.1 | 10.0.9.0/24 | 1 | Native VLAN cua access trunk 1-3 |

## Diem chua toi uu

- Trunk Cisco Gi1/0/1-5 allow `1-4094`, trong khi domain active chi can VLAN 2-9. Nen prune allowed VLAN theo tung uplink.
- Native VLAN dang dung VLAN9 tren access switch 1-3 va VLAN7 tren Gi1/0/4-5. Nen chuan hoa native VLAN rieng khong co user, hoac it nhat dong bo va document ro.
- Nhieu port notconnect van nam VLAN1/7/9, chua shutdown/parking VLAN.
- `spanning-tree vlan 1,9` dang bi tat tren Cisco. VLAN9 la quan tri nen can can nhac bat STP lai neu VLAN9 di tren trunk.
- DHCP/SVI nam tren Cisco, nhung policy noi bo nam mot phan tren Cisco ACL 101 va mot phan tren MikroTik content filter. Nen gom policy ve FortiGate hoac thiet ke lai ro boundary.
- ACL 101 tren VLAN6/8 chan noi bo `10.0.0.0/16`, `192.168.0.0/16`, `172.16.0.0/16` roi permit any; cach nay co tac dung cho guest/staff wifi nhung can test chieu vao/ra de tranh leak.
- VLAN7 `172.16.0.0/16` qua rong cho WiFi student/AP/device management tron chung, kho quan tri broadcast va policy.
- FortiGate `LAG_Switch01` con allow `http`; nen tat HTTP va gioi han admin ve VLAN quan tri.
- MikroTik van ECMP 4 WAN, chua PCC; day la rui ro on dinh Internet lon hon ban than VLAN.

## Co nen gop 2 core lai 1?

Chua nen gop ngay. Hien FortiGate dang chia route:

- `10.0.0.0/16`, `10.10.0.0/16`, `172.16.0.0/16` qua Cisco `192.168.1.2`.
- `10.0.99.0/24`, `10.0.16.0/20` qua Ruijie/core toa 2 `192.168.2.2`.

Neu gop ve 1 core thi lam duoc, nhung phai chot core dich va audit du Ruijie truoc. Neu khong, co nguy co mat mang toa 2 hoac mat quan tri `10.0.99.0/24`.

## Phuong an de xuat

### Option 1 - Giu 2 core, toi uu an toan truoc

Tac dong thap nhat. Cisco tiep tuc gateway VLAN 2-9, Ruijie tiep tuc gateway/aggregation toa 2. Viec toi uu:

- Backup live Cisco/FortiGate/MikroTik/Ruijie.
- Lay du VLAN/trunk/route tren Ruijie.
- Prune trunk allowed VLAN tren Cisco.
- Shutdown/parking VLAN cho port unused.
- Bat PortFast + BPDU Guard cho access ports, Root Guard/Loop Guard theo uplink.
- Tat HTTP management FortiGate tren `LAG_Switch01`.
- Fix MikroTik PCC/failover.

Khuyen nghi lam truoc.

### Option 2 - Gop routing ve Cisco core, Ruijie lam access/distribution L2

Hop ly neu Cisco C9200L la thiet bi core chinh on dinh hon.

- Tao/dua cac subnet toa 2 `10.0.16.0/20`, `10.0.99.0/24` ve Cisco SVI hoac trunk ve Cisco.
- FortiGate chi route LAN ve `192.168.1.2`.
- Ruijie chi trunk/access, khong lam L3 gateway.
- Can maintenance window va rollback.

Uu diem: don gian route, de quan tri tap trung. Nhuoc diem: Cisco thanh single L3 core neu khong co HA/stack.

### Option 3 - Gop security/routing ve FortiGate, Cisco/Ruijie chi L2

Day la kien truc sach ve security:

- FortiGate tao VLAN interface/gateway tung VLAN.
- Cisco/Ruijie trunk VLAN ve FortiGate.
- Policy lien VLAN nam tren FortiGate.

Uu diem: policy ro, logging/security tot. Nhuoc diem: thay doi lon, co nguy co downtime, can tinh throughput FortiGate va topology trunk.

### Option 4 - Gop 2 core thanh 1 core vat ly duy nhat

Chi nen lam neu muc tieu la giam phuc tap va chap nhan single point of failure.

- Chon Cisco lam core duy nhat.
- Chuyen uplink toa 2/access ve Cisco hoac ve switch distribution L2.
- Xoa route FortiGate qua `LAG_Switch02` sau khi da move subnet.

Khong khuyen nghi lam ngay khi chua co so do port/Ruijie va chua co cua so bao tri.

## Viec toi co the tu lam tot tiep theo

- Audit read-only va lap bang VLAN/port-map day du cho Cisco, FortiGate, MikroTik.
- Sua script ket noi Ruijie legacy SSH de lay du cau hinh core toa 2.
- Soan cau hinh de review cho: trunk pruning, parking VLAN, shutdown unused, PortFast/BPDU Guard, tat HTTP FortiGate.
- Soan migration plan neu chon gop core, gom rollback va checklist verify.
- Sau khi duoc xac nhan maintenance window: ap cac thay doi low-risk theo tung dot.
