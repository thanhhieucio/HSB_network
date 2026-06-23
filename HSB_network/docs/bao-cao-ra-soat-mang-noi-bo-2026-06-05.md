# Bao cao ra soat he thong mang noi bo - 2026-06-05

## 1. Pham vi va nguyen tac

Bao cao nay la moc "pre-audit" truoc khi cau hinh lai he thong mang noi bo theo muc tieu an toan va on dinh. Cac lenh da chay chi doc thong tin qua SSH, khong thuc hien `set`, `add`, `remove`, `delete`, `write memory` hay commit cau hinh.

Nguon du lieu:

- `.netdevices.env` de xac dinh danh sach thiet bi.
- `scripts/netconn.py` de chay health-check qua SSH.
- `docs/optimization-router-mikrotic.md` va `docs/plan-multi-wan-pcc.md` de doi chieu cac viec da lam va cac ke hoach dang pending.

Thong tin credential khong duoc ghi vao bao cao. Cac dia chi IP noi bo/cong khai chi ghi khi can thiet de phan tich topology va rui ro.

## 2. Hien trang danh sach thiet bi trong `.netdevices.env`

Script hien chi doc dung duoc 3 chi muc:

| Chi muc | Ten thiet bi doc duoc | Loai hien tai | Ket qua ket noi |
|---|---|---|---|
| DEV1 | FortiGate-200F | `fortinet` | OK |
| DEV2 | MikroTik CCR2004-16G-2S+ | `mikrotik` | OK |
| DEV3 | HSB-CORE-SWITCH / Cisco C9200L | dang bi doc sai type | OK sau khi chay lenh Cisco |

Loi can sua ngay trong `.netdevices.env`:

- Cac block `Device 4` den `Device 7` dang dung lai tien to `DEV3_` thay vi `DEV4_`, `DEV5_`, `DEV6_`, `DEV7_`.
- Do do cac thiet bi 4-7 bi ghi de vao `DEV3`, khong the audit tu dong dung cach.
- File co cac dong khong phai assignment o cuoi file, hien bi parser bo qua. Can chuan hoa lai thanh `KEY=VALUE` hoac xoa neu la ghi chu/du lieu thua.
- `DEV3_TYPE` can doi sang `cisco` hoac bo sung type phu hop trong script. Neu de mac dinh/fortinet, script se gui sai lenh.

Khuyen nghi: chua cau hinh lai production cho den khi danh sach thiet bi duoc chuan hoa va audit du tat ca thiet bi.

## 3. Topology logic hien tai

Tong quan tu du lieu thu duoc:

- MikroTik CCR2004 la edge router thuan: NAT, multi-WAN, default route ra 4 ISP.
- FortiGate-200F nam sau MikroTik qua LAG `LAG_Mikrotik` / `bond-to-fw`, default route cua FortiGate tro ve MikroTik.
- Cisco C9200L core switch co SVI cho cac VLAN noi bo va uplink routed/port-channel ve FortiGate/MikroTik.
- Cac VLAN chinh tren core switch:
  - VLAN2 Staff_T2: `10.0.2.0/24`
  - VLAN3 Giang_vien: `10.0.3.0/24`
  - VLAN4 May_in: `10.0.4.0/24`
  - VLAN5 Camera: `10.0.5.0/24`
  - VLAN6 Wifi_Staff: `10.0.10.0/24` theo SVI, nhung tai lieu MikroTik co nhac subnet rong hon `/23`
  - VLAN7 Wifi_Student: `172.16.0.0/16`
  - VLAN8 Wifi_Guest: `10.0.12.0/24` theo SVI
  - VLAN9 Quan tri: `10.0.9.0/24`

Can xac minh them: dia chi gateway thuc su cua tung VLAN, DHCP nam tren Cisco hay FortiGate, va policy lien VLAN tren FortiGate.

## 4. Ket qua health-check tung thiet bi

### DEV1 - FortiGate-200F

Trang thai:

- FortiOS: `7.4.8 build2795`.
- Mode: NAT, standalone, VDOM disable.
- CPU tai thoi diem audit: thap, phan lon idle.
- RAM: khoang 58% used.
- Uptime: khoang 20 ngay 15 gio.
- Last reboot reason: power cycle.
- Default route: ve MikroTik qua `192.168.100.1`.
- Static routes noi bo: ve cac mang `10.0.0.0/16`, `10.0.16.0/20`, `10.0.99.0/24`, `10.10.0.0/16`, `172.16.0.0/16` qua cac LAG switch.
- `LAG_Mikrotik` chi allow `ping`, day la diem tot.
- `LAG_Switch01` allow `ping https ssh snmp http`, day la attack surface can xem lai.

Rui ro/diem can xu ly:

- `IPS-DB`, `Proxy-IPS-DB`, mot so OT/URL DB hien thoi gian rat cu trong output. Can kiem tra license FortiGuard, profile dang dung va ly do DB khong cap nhat.
- Last reboot la power cycle, trung voi dau hieu mat dien tren cac thiet bi khac. Can dua rack mang vao UPS/giam sat nguon.
- HTTP management dang bat tren `LAG_Switch01`. Nen tat HTTP va gioi han SSH/HTTPS/SNMP bang trusthost/admin profile, chi tu VLAN quan tri.
- Log hard disk khong co. Can xac dinh FortiAnalyzer/syslog de giu log dai han.

### DEV2 - MikroTik CCR2004

Trang thai:

- RouterOS: `7.15.2 stable`, board CCR2004-16G-2S+.
- CPU thap, RAM con nhieu.
- Uptime: khoang 2 tuan 6 ngay.
- 4 WAN dang active: Leaseline, FTTH, Viettel PPPoE, FPT PPPoE.
- Firewall input chain da co rule allow established/related, drop invalid, limit ICMP, allow mgmt, drop all.
- SSH/WinBox da gioi han source ve `192.168.100.0/30` va `10.0.0.0/16`.
- Telnet/FTP/HTTP/API/API-SSL da tat.
- NAT outbound cho 4 WAN dang co.
- DSTNAT IPSec 500/4500 ve FortiGate va RTSP 554 ve camera dang ton tai.

Rui ro/diem can xu ly:

- 4 default route trong main table cung distance=1, tao ECMP. Khong co mangle/PCC. Day la rui ro lon ve on dinh session, dac biet web, SSO, VPN, banking, Office365.
- Cac routing table `DiNetNam`, `FTTH_NETNAM`, `to_pppoe2` ton tai nhung chua co mangle su dung day du, dang la dead/partial config.
- `mangle` hien rong, chua co PCC va chua co bypass established/related cho ke hoach load-balance.
- Content filter `content=facebook/tiktok/phim` chi match HTTP/plaintext va chi ap vao mot phan subnet, hieu qua thuc te thap.
- Logging chi vao memory/echo, reboot la mat log. Can remote syslog.
- RouterOS 7.15.2 can duoc kiem tra changelog/maintenance window truoc khi update. Khong nen update trong gio hoc.

### DEV3 - Cisco Catalyst C9200L core switch

Trang thai:

- Model: Cisco C9200L-48T-4G.
- IOS XE: `17.06.05`.
- Uptime: khoang 2 tuan 6 ngay.
- Last reload reason: Power Failure or Unknown.
- Cac uplink/trunk dang connected:
  - Gi1/0/1 den access switch 01
  - Gi1/0/2 den access switch 02
  - Gi1/0/3 den access switch 03
  - Gi1/0/4 den DrayTek switch
  - Gi1/0/5 den UniFi tang 5
- Gi1/0/47 routed up, Gi1/0/48 routed up den MikroTik, Port-channel10 routed up.
- Rapid-PVST dang bat, switch la root bridge cho VLAN2-VLAN8.

Rui ro/diem can xu ly:

- Last reload do power failure/unknown, cung mau voi FortiGate/MikroTik. Can xu ly nguon/UPS truoc cac thay doi lon.
- PortFast default disabled, BPDU Guard default disabled, LoopGuard default disabled. Nen cau hinh theo chuan campus: PortFast + BPDU Guard tren access ports, Root Guard/Loop Guard tuy vi tri tren uplink.
- Nhieu port unused dang nam VLAN1 va chua thay trang thai administratively shutdown trong output. Nen dua port khong dung vao parking VLAN va shutdown.
- Can kiem tra trunk allowed VLAN/native VLAN tren cac uplink. Output hien trunk nhung chua co bang allowed VLAN.
- IOS XE 17.06.05 can kiem tra advisory/changelog Cisco truoc khi de xuat update. Khong ket luan "moi nhat" neu chua doi chieu vendor.

## 5. Cac phat hien uu tien

### Critical

1. `.netdevices.env` bi sai cau truc cho Device 4-7, lam audit thieu thiet bi va co nguy co thao tac nham DEV3.
2. MikroTik dang ECMP 4 WAN cung distance=1, khong co PCC/mangle, la rui ro on dinh session toan truong.
3. Chua co bang backup/audit day du cho FortiGate va Cisco truoc khi thay doi. Bat buoc backup truoc moi lenh modify.

### High

1. FortiGate co management HTTP/SSH/HTTPS/SNMP tren `LAG_Switch01`; can gioi han ve VLAN quan tri va tat HTTP.
2. Cisco core switch can hardening access ports: shutdown unused, parking VLAN, PortFast/BPDU Guard.
3. Dau hieu mat dien/power cycle tren nhieu thiet bi. Can UPS/giam sat nguon truoc khi lam maintenance lon.

### Medium

1. MikroTik chua co remote syslog.
2. MikroTik content filter hien tai hieu qua thap voi HTTPS va chua bao phu day du subnet.
3. FortiGate co mot so security DB hien ngay rat cu trong output; can kiem tra license/update/profile.
4. Can bo sung user audit/read-only rieng, khong dung chung `admin` cho script.

## 6. Ke hoach audit tiep theo truoc khi cau hinh lai

### Buoc 1 - Chuan hoa inventory

- Sua `.netdevices.env`: `DEV4_`, `DEV5_`, `DEV6_`, `DEV7_` dung tien to.
- Gan dung `TYPE`: `fortinet`, `mikrotik`, `cisco`, `draytek`, `ubiquiti`, `openwrt`, `linux` tuy thiet bi.
- Xoa/chuan hoa cac dong khong phai `KEY=VALUE`.
- Cap nhat `scripts/netconn.py` de co default command cho `cisco`.

### Buoc 2 - Backup bat buoc

- MikroTik: export `.rsc` va `.backup` ve `backups/router-mikrotik/`.
- FortiGate: backup full config ve `backups/fortigate/`.
- Cisco: `show running-config` luu ve `backups/cisco-core/`, can redact secret neu dua vao repo/log.
- Moi backup phai verify size > 0.

### Buoc 3 - Lay bang chung cau hinh day du

FortiGate:

- Interface, zone, route, firewall policy, NAT, VPN/IPSec, admin/trusthost, SNMP, syslog/FortiAnalyzer, license/FortiGuard.

MikroTik:

- Interface, IP, route, routing-table, firewall filter/NAT/mangle, service, users/group, logging, NTP, DNS, connection tracking, bandwidth/traffic WAN.

Cisco core:

- VLAN, trunk allowed/native, etherchannel, STP detail, interface counters/errors, CDP/LLDP neighbors, ACL, local users/AAA, SNMP, NTP, syslog, unused ports.

Access/AP/PoE switches:

- Port map, trunk/access VLAN, PoE draw, loop/STP events, firmware, management ACL.

### Buoc 4 - Thiet ke muc tieu

Uu tien kien truc:

- FortiGate lam policy/security boundary cho VLAN noi bo.
- MikroTik lam edge WAN/NAT/routing ISP, khong gan dich vu LAN khong can thiet.
- Cisco core lam L3 gateway neu dang la thiet ke hien tai, nhung can dong bo routing/policy voi FortiGate.
- VLAN quan tri tach rieng, chi admin host/jumpbox duoc SSH/HTTPS/SNMP vao thiet bi.
- Syslog/NTP/SNMP monitoring tap trung.

### Buoc 5 - Trien khai theo dot

Dot 1, no/low impact:

- Sua inventory va script audit.
- Backup tat ca thiet bi.
- Bat remote syslog/NTP/monitoring neu chua co.
- Hardening management plane FortiGate/Cisco.

Dot 2, can maintenance window:

- Multi-WAN PCC tren MikroTik theo `docs/plan-multi-wan-pcc.md`.
- Kiem tra/upgrade firmware neu can.
- Hardening trunk/access port tren Cisco/access switch.

Dot 3, can stakeholder confirm:

- Chinh sach filter sinh vien/guest.
- Segment camera/printer/guest/staff ro hon neu hien policy dang rong.
- VPN/IPSec/remote access policy.

## 7. Ket luan ngan

He thong hien co nen tang kha ro: MikroTik edge, FortiGate security, Cisco core. Diem can xu ly truoc khi cau hinh lai khong phai la thieu thiet bi, ma la thieu inventory chuan, backup chuan, logging tap trung va hardening management plane. Rui ro lon nhat hien tai la ECMP multi-WAN tren MikroTik va inventory `.netdevices.env` dang sai lam bo sot Device 4-7.

Khuyen nghi hanh dong tiep theo: sua inventory, lay backup day du, sau do moi vao dot cau hinh PCC/hardening production.
