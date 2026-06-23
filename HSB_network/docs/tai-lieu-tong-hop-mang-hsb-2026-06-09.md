# Tài liệu tổng hợp hệ thống mạng HSB

**Ngày:** 2026-06-09  
**Soạn:** IT Manager HSB (HieuBT)  
**Đối tượng:** Ban lãnh đạo, đối tác triển khai, kỹ sư vận hành kế nhiệm.  
**Mục đích:** Một tài liệu duy nhất chứa **toàn bộ** thông tin hạ tầng mạng HSB — không cần đọc tài liệu phụ.

---

## MỤC LỤC

- Phần I — Tổng quan hệ thống
- Phần II — Sơ đồ kiến trúc
- Phần III — Inventory chi tiết 13 thiết bị
- Phần IV — Phân tích VLAN + định tuyến
- Phần V — Phân tích hiện trạng theo 4 trục (Internet / L2L3 / Bảo mật / Vận hành)
- Phần VI — Vấn đề tồn đọng + cách tháo gỡ chi tiết
- Phần VII — Ma trận ưu tiên xử lý
- Phần VIII — Checklist kiểm thử sau triển khai
- Phần IX — Quyết định cần ban lãnh đạo
- Phần X — Phụ lục: VLAN, dải IP, dữ liệu audit, sơ đồ rack

---

# PHẦN I — TỔNG QUAN HỆ THỐNG

## 1. Bối cảnh

HSB vận hành hệ thống mạng nội bộ phục vụ:

- **Nhân viên** (giảng viên, staff vận hành) — 2 tòa nhà (Tòa 1 + Tòa 2).
- **Học viên** (Wifi student/staff/guest).
- **Camera giám sát** (IP camera + NVR + RTSP public qua Leaseline).
- **Máy in mạng** (VLAN riêng).
- **Quản trị thiết bị** (mgmt VLAN).

## 2. Kiến trúc tổng quát

Hệ thống gồm **2 core L3 độc lập** (1 cho mỗi tòa) + 1 edge router gom 4 ISP + 1 firewall NGFW làm gateway L4/L7. Wifi hỗn hợp **UniFi controller-managed**.

| Lớp | Thiết bị | Chức năng |
|---|---|---|
| Internet edge | MikroTik CCR2004-1G-12S+2XS | Gom 4 WAN (NetNam Leaseline / NetNam FTTH / Viettel FTTH / FPT FTTH), ECMP, NAT, DSTNAT camera. |
| Firewall NGFW | FortiGate-200F | Policy, IPS, web-filter, VPN IPSec, DNS proxy. |
| Core L3 Tòa 1 | Cisco Catalyst C9200L-48T-4G | VLAN 2-9, SVI gateway, DHCP pool, trunk xuống access. |
| Core L3 Tòa 2 | Ruijie RG-NBS | VLAN 20-99 cho Wifi Tòa 2. |
| Access | 3× Cisco CBS220-48T-4G + Draytek PoE + MikroTik CRS328 + UniFi US-16-150W | L2 access, PoE. |
| AP | UniFi U7-Pro + UAP-AC-LR | Wifi 6E/AC. |

## 3. Trạng thái tổng thể tại thời điểm bàn giao

**Hệ thống đang chạy ổn định**, không có sự cố tồn tại. Tuy nhiên **9 vấn đề cấu hình + vận hành** cần xử lý (chi tiết Phần VI):

| Mức | Số lượng | Ví dụ |
|---|---|---|
| 🔴 Cao | 1 | IPS-DB FortiGate stuck từ 2015. |
| 🟠 Trung | 9 | PCC MikroTik, STP hardening, VLAN9 chứa workstation, CRS328 factory IP. |
| 🟡 Thấp | 5 | DNS pool 8.8.8.8, mgmt UniFi chung VLAN client, syslog. |
| ✅ Done | 1 | HTTP mgmt LAG_Switch01 đã tắt 2026-06-09. |

---

# PHẦN II — SƠ ĐỒ KIẾN TRÚC

## 1. Sơ đồ logic

```
                          INTERNET (4 WAN)
       ┌──────────┬──────────────┬──────────────┬──────────────┐
       │ NetNam   │ NetNam FTTH  │ Viettel FTTH │   FPT FTTH   │
       │ Leaseline│              │              │              │
       └────┬─────┴──────┬───────┴──────┬───────┴──────┬───────┘
            │            │              │              │
            ▼            ▼              ▼              ▼
       ┌─────────────────────────────────────────────────────┐
       │   MikroTik CCR2004-1G-12S+2XS                       │
       │   RouterOS 7.15.2 — 192.168.100.1                   │
       │   ECMP (no PCC), NAT, DSTNAT camera                 │
       └────────────────────────┬────────────────────────────┘
                                │ LAG/Trunk
                                ▼
       ┌─────────────────────────────────────────────────────┐
       │   FortiGate-200F — FortiOS 7.4.12                   │
       │   192.168.1.1 — NAT mode, standalone                │
       │   IPS-DB STUCK 2015-12-01 (FortiGuard hết hạn)      │
       │   VPN IPSec 1 site-to-site                          │
       └──────────────┬────────────────────┬─────────────────┘
                      │                    │
                      ▼                    ▼
       ┌────────────────────────┐  ┌──────────────────────┐
       │  Cisco Core T1 (DEV3)  │  │  Ruijie Core T2      │
       │  C9200L-48T-4G         │  │  RG-NBS (DEV9)       │
       │  IOS XE 17.6.5         │  │  10.0.99.1           │
       │  10.0.9.1              │  │  legacy ssh-rsa SHA-1│
       │  VLAN 2/3/4/5/6/7/8/9  │  │  VLAN 20/22/24/26/28 │
       │  + SVI + DHCP pool     │  │  + mgmt 99           │
       └──┬───┬───┬───┬───┬─────┘  └──────────────────────┘
          │   │   │   │   │
   Gi1/0/1│   │   │   │   │Gi1/0/5
          ▼   ▼   ▼   ▼   ▼
       CBS  CBS  CBS  MK   UniFi
       220  220  220  CRS  US-16
       #1   #2   #3   328  150W
                      │    │
                      ▼    ▼
                   UniFi APs (U7-Pro, UAP-AC-LR)
```

## 2. Sơ đồ luồng (traffic)

- **User → Internet:** PC/Wifi → SVI core → trunk → FortiGate (policy + NAT) → MikroTik (ECMP) → ISP.
- **Camera (public access):** Internet → 119.17.206.186:554 → MikroTik DSTNAT → 172.16.9.178:554 (RTSP nội bộ).
- **VPN IPSec site-to-site:** đầu xa → MikroTik (passthrough) → FortiGate (terminate).
- **Inter-VLAN Tòa 1:** SVI Cisco core route trực tiếp.
- **Tòa 1 ↔ Tòa 2:** qua FortiGate (làm trung gian, có policy giữa 2 segment).

---

# PHẦN III — INVENTORY CHI TIẾT 13 THIẾT BỊ

## Bảng tổng quan

| # | Tên | Vai trò | Model | OS | IP mgmt | Audit |
|---|---|---|---|---|---|---|
| DEV1 | fortinet | Firewall NGFW | FortiGate-200F | FortiOS 7.4.12 | 192.168.1.1 | ✅ Đầy đủ |
| DEV2 | Router Mikrotic | Edge router | CCR2004-1G-12S+2XS | RouterOS 7.15.2 | 192.168.100.1 | ✅ Đầy đủ |
| DEV3 | Switch Core | L3 Core T1 | C9200L-48T-4G | IOS XE 17.6.5 | 10.0.9.1 | ✅ Đầy đủ |
| DEV4 | CBS Access 1 | L2 Access | CBS220-48T-4G | v2.0.1.5 | 10.0.9.3 | ❌ Auth fail |
| DEV5 | CBS Access 2 | L2 Access | CBS220-48T-4G | v2.0.1.5 | 10.0.9.4 | ❌ Auth fail |
| DEV6 | CBS Access 3 | L2 Access | CBS220-48T-4G | v2.0.1.5 | 10.0.9.5 | ❌ Auth fail (có thể down) |
| DEV7 | UniFi AP unknown | AP | (chưa rõ model) | — | 172.16.0.46 | ❌ Chưa có cred |
| DEV8 | Draytek PoE | L2 PoE | Draytek | — | 10.0.9.6 | ❌ Auth fail |
| DEV9 | Ruijie Core T2 | L3 Core T2 | RG-NBS | legacy | 10.0.99.1 | ❌ ssh-rsa SHA-1 |
| DEV10 | MikroTik CRS328 | L2 PoE UniFi | CRS328-24P-4S+ | RouterOS 7.18.2 | 192.168.88.1 (factory) | ❌ Không reach |
| DEV11 | SW-POE-UNIFI | L2 PoE | UniFi US-16-150W | v7.4.1 | 172.16.0.11 | ❌ Cred Controller |
| DEV12 | UAP B1T3APU01 | AP | UniFi U7-Pro WiFi 7 | FW 8.4.6 | 172.16.0.49 | ❌ Cred Controller |
| DEV13 | UAP T2PChiVan | AP | UniFi UAP-AC-LR | FW 6.8.2 | 172.16.0.45 | ❌ Cred Controller |

## Chi tiết từng thiết bị

### DEV1 — FortiGate-200F (Firewall NGFW)

- **OS:** FortiOS v7.4.12 build2691.
- **Vai trò:** firewall trung tâm, IPS, web-filter, IPSec VPN. NAT mode, standalone (chưa HA).
- **Tài nguyên:** memory ~42%, CPU thấp.
- **Interfaces chính:**
  - `wan1`: trunk lên MikroTik CCR2004.
  - `LAG_Switch01` (LACP): xuống Cisco core. Đã tắt HTTP mgmt 2026-06-09, còn HTTPS/SSH/SNMP.
  - Sub-interfaces VLAN 2–9.
- **Policy:** rules cho từng VLAN ra Internet + DSTNAT camera (camera 172.16.9.178:554 ↔ 119.17.206.186:554/RTSP).
- **VPN:** 1 IPSec site-to-site đang hoạt động.
- **Vấn đề:**
  - 🔴 **IPS-DB pending_registration=255 từ 2015-12-01.** FortiGuard license cần gia hạn.
  - 🟠 SNMP community còn `public`.
  - 🟠 Admin chỉ có 1 super-admin, không trusted-host.
- **Backup:** `backups/fortinet/*.conf`.

### DEV2 — MikroTik CCR2004-1G-12S+2XS (Edge router)

- **OS:** RouterOS 7.15.2 stable.
- **WAN:**
  - `ether1-leaseline-netnam` — NetNam Leaseline (subnet public, dùng DSTNAT).
  - `ether2-ftth-netnam` — NetNam FTTH.
  - `ether3-ftth-viettel` — Viettel FTTH.
  - `ether4-ftth-fpt` — FPT FTTH.
- **LAN:** trunk xuống FortiGate qua `bridge-lan`.
- **Routing:** ECMP 4 gateway, **không có mangle PCC** → 1 flow lớn chỉ chiếm 1 WAN.
- **Mangle table:** rỗng.
- **DNS:** allow-remote-requests=no (an toàn).
- **Firewall:** filter input theo connection-state + allow ICMP + drop invalid.
- **Vấn đề:**
  - 🟠 **PCC chưa apply** → ECMP lệch tải.
  - 🟠 **Recursive failover** chưa cấu hình.
  - 🟡 SNMP/SSH chưa giới hạn source IP.
  - 🟡 Backup scheduler chưa xác nhận.

### DEV3 — Cisco Catalyst C9200L-48T-4G (Core L3 Tòa 1)

- **OS:** IOS XE 17.06.05.
- **IP mgmt:** 10.0.9.1 (SVI VLAN9).
- **VLAN configured:** 2 (Staff_T2 10.0.2.0/24), 3 (Giang_vien 10.0.3.0/24), 4 (May_in 10.0.4.0/24), 5 (Camera 10.0.5.0/24), 6 (Wifi_Staff 10.0.10.0/23), 7 (Wifi 172.16.0.0/16), 8 (Wifi_Guest 10.0.12.0/23), 9 (quantri 10.0.9.0/24).
- **SVI + DHCP pool:** mỗi VLAN có SVI 10.0.X.1/24 + DHCP pool. Tất cả pool đặt `dns-server 8.8.8.8`.
- **DHCP lease snapshot:**
  - Staff_T2 (VLAN2): 17 leases.
  - Wifi (VLAN7): 132 leases.
  - Wifi_Student/Wifi_Staff (VLAN6): 46 leases.
- **STP:** `rapid-pvst`, root chưa pin priority cứng; không root guard / BPDU guard / loop guard.
- **EtherChannel:** LACP lên FortiGate ổn.
- **LLDP discovery:**
  - Gi1/0/1-3: CBS220-48T-4G v2.0.1.5 (DEV4/5/6).
  - Gi1/0/4: MikroTik CRS328 RouterOS 7.18.2 + endpoint `DESKTOP-9GGPE3G`.
  - Gi1/0/5: UniFi US-16-150W.
- **VTY:** SSH only + `login local`, không telnet.
- **Vấn đề:**
  - 🟠 **Trunk Gi1/0/1-5 allow 1-4094** (chưa prune).
  - 🟠 **STP hardening thiếu.**
  - 🟠 **Mgmt VLAN9 chứa admin desktop 10.0.9.64.**
  - 🟡 DHCP pool đẩy `8.8.8.8`.
  - 🟡 ACL 101 còn placeholder.

### DEV4 / DEV5 / DEV6 — Cisco CBS220-48T-4G

- **OS:** CBS v2.0.1.5 (theo LLDP).
- **Vai trò:** access cho user/VOIP/printer Tòa 1.
- **Tình trạng:** SSH **authentication failed** với cred chuẩn.
- **Khả năng:** password bị đổi mà không update env, hoặc trusted-host chặn IP, hoặc DEV6 đã down (FortiGate không ping được từ 2026-06-05).
- **Vấn đề:**
  - 🔴 Mất khả năng quản lý qua tool.
  - 🟠 DEV6 có thể chết phần cứng.

### DEV7 — UniFi AP unknown 172.16.0.46

- MAC: 28:70:4E:3F:BF:6D (OUI Ubiquiti).
- Phát hiện qua ARP/DHCP Cisco core, cùng OUI family với DEV12.
- 🟡 Cần mở UniFi Controller xác định model + hostname.

### DEV8 — Draytek PoE 10.0.9.6

- Model + OS chưa biết.
- Auth fail. Cần lấy cred từ Web UI hoặc reset.

### DEV9 — Ruijie RG-NBS Core Tòa 2 (10.0.99.1)

- **OS:** Ruijie RGOS legacy → SSH chỉ offer `ssh-rsa` SHA-1.
- Paramiko 3.x trên Python 3.12 từ chối verify → không audit được qua script.
- **Workaround:** OpenSSH với `-oHostKeyAlgorithms=+ssh-rsa` hoặc Ruijie Cloud `cloud-as.ruijienetworks.com`.
- **Vai trò:** core L3 Tòa 2, cấp VLAN Wifi T1/T2/T3/T4/Staff + mgmt 10.0.99.0/24.

### DEV10 — MikroTik CRS328-24P-4S+ (PoE switch cấp UniFi)

- **IP:** 192.168.88.1 (factory!).
- **OS:** RouterOS 7.18.2.
- **MAC:** 04:F4:1C:37:BB:0C.
- **Phát hiện:** LLDP trên Cisco Core Gi1/0/4.
- **Vấn đề:**
  - 🟠 Đang ở IP factory, không reach từ FortiGate/MikroTik edge.
  - 🟠 Password chưa biết.

### DEV11 — UniFi US-16-150W (PoE switch)

- IP: 172.16.0.11 (VLAN7 Wifi).
- FW: v7.4.1. MAC: 68:D7:9A:36:E2:32.
- Phát hiện: LLDP Cisco Core Gi1/0/5.
- Mgmt cùng VLAN client. Cred SSH lấy từ UniFi Controller.

### DEV12 / DEV13 — UniFi APs

- DEV12: U7-Pro WiFi 7, FW 8.4.6.18068, MAC 28:70:4E:3F:B2:41, IP 172.16.0.49.
- DEV13: UAP-AC-LR, FW 6.8.2.15592, MAC 18:E8:29:FD:47:6D, IP 172.16.0.45.
- Adopt-state OK. Cred từ Controller.

---

# PHẦN IV — PHÂN TÍCH VLAN + ĐỊNH TUYẾN

## Tòa 1 (Cisco core 10.0.9.1)

| VLAN | Tên | Subnet | Gateway | Mục đích | Lease |
|---|---|---|---|---|---|
| 2 | Staff_T2 | 10.0.2.0/24 | 10.0.2.1 | Nhân viên Tòa 2 (naming kế thừa) | 17 |
| 3 | Giang_vien | 10.0.3.0/24 | 10.0.3.1 | Giảng viên | thấp |
| 4 | May_in | 10.0.4.0/24 | 10.0.4.1 | Máy in | thấp |
| 5 | Camera | 10.0.5.0/24 | 10.0.5.1 | Camera IP | thấp |
| 6 | Wifi_Staff | 10.0.10.0/23 | 10.0.10.1 | Wifi staff/student, ACL 101 placeholder | 46 |
| 7 | Wifi | 172.16.0.0/16 | 172.16.0.1 | Wifi nhân viên + mgmt UniFi (chưa tách) | 132 |
| 8 | Wifi_Guest | 10.0.12.0/23 | 10.0.12.1 | Wifi khách (cần content-filter) | thấp |
| 9 | quantri | 10.0.9.0/24 | 10.0.9.1 | Mgmt: DEV3/4/5/6/8/10 + admin desktop 10.0.9.64 | thấp |

## Tòa 2 (Ruijie core 10.0.99.1)

| VLAN | Tên | Subnet | Gateway | Mục đích |
|---|---|---|---|---|
| 20 | Wifi-T1 | 10.0.20.0/23 | 10.0.20.1 | Wifi tầng 1 |
| 22 | Wifi-T2 | 10.0.22.0/23 | 10.0.22.1 | Wifi tầng 2 |
| 24 | Wifi-T3 | 10.0.24.0/23 | 10.0.24.1 | Wifi tầng 3 |
| 26 | Wifi-T4 | 10.0.26.0/23 | 10.0.26.1 | Wifi tầng 4 |
| 28 | Wifi-Staff | 10.0.28.0/23 | 10.0.28.1 | Wifi nhân viên Tòa 2 |
| 99 | mgmt | 10.0.99.0/24 | 10.0.99.1 | Mgmt Tòa 2 |

## Đánh giá VLAN

- Naming chưa chuẩn: VLAN2 "Staff_T2" nằm trên core Tòa 1 (kế thừa lịch sử, gây nhầm lẫn).
- Hai tòa dùng 2 schema địa chỉ + 2 core khác nhau — đã quyết định **không gộp** vì rủi ro thay đổi quá lớn so với lợi ích.
- VLAN7 chia chung mgmt UniFi + client → nên tách mgmt sang VLAN17 (Tòa 1) tương tự VLAN99 (Tòa 2).

---

# PHẦN V — PHÂN TÍCH HIỆN TRẠNG THEO 4 TRỤC

## Trục A — Kết nối Internet (4 WAN)

### Hiện trạng

MikroTik CCR2004 có 4 đường WAN, đang ECMP qua bảng routing chính (hash theo `src+dst`).

### Vấn đề

| ID | Vấn đề | Bản chất | Rủi ro |
|---|---|---|---|
| A1 | **Single flow lệch tải** | ECMP hash theo dest → 1 flow Zoom/Teams chiếm 1 WAN; 3 WAN còn lại trống. | User cảm thấy "1 ISP yếu" mặc dù tổng bandwidth 4× thừa. |
| A2 | **Không recursive failover** | ISP down ở layer 3 (gateway còn pingable, upstream chết) → vẫn forward → mất gói. | Outage kéo dài đến khi user báo. |
| A3 | **Không health-probe DNS/HTTP** | Chỉ dựa link-up + gateway ping → không phát hiện ISP "đắng" (PMTUD vỡ, DNS hỏng, throttle). | Khó chứng minh SLA. |
| A4 | **DSTNAT camera chỉ trên Leaseline** | Leaseline xuống → mất camera RTSP cho người ngoài. | Đơn điểm hỏng. |

## Trục B — Định tuyến nội bộ + Switching (L2/L3)

### Hiện trạng

- Cisco Core T1 IOS XE 17.6.5, VLAN 2-9 + SVI + DHCP pool.
- Trunk Gi1/0/1-5 allow 1-4094.
- STP rapid-pvst mặc định, không hardening.
- VLAN9 chứa cả admin desktop + thiết bị mạng.
- DHCP pool đẩy `dns-server 8.8.8.8`.
- Ruijie Core T2 chưa audit được.

### Vấn đề

| ID | Vấn đề | Rủi ro |
|---|---|---|
| B1 | Trunk allow 1-4094 | VLAN-hopping khi access port cấu hình sai. |
| B2 | STP không hardened | BPDU injection, tranh root, STP storm. |
| B3 | Admin desktop VLAN9 mgmt | Workstation nhiễm malware = L3 trực tiếp đến mọi thiết bị mạng. |
| B4 | DNS pool = 8.8.8.8 | Không block domain độc hại tập trung, không log query. |
| B5 | Mgmt UniFi chung VLAN7 | Client Wifi cùng broadcast với mgmt. |
| B6 | Ruijie blackbox | Không visibility → không phát hiện drift. |
| B7 | Không port-security | Hub trộm cắm vào → MAC flood / spoofing. |

## Trục C — Bảo mật

### Hiện trạng

| Thành phần | Hiện trạng |
|---|---|
| FortiGate IPS-DB | Stuck từ 2015-12-01 (license hết hạn). |
| Web-filter/AV | Profile có nhưng DB không update. |
| SNMP | community `public` trên FortiGate + MikroTik. |
| Admin | FortiGate 1 super-admin, không trusted-host; Cisco 1 admin login local. |
| 2FA | Không có. |
| Telnet | Tắt (tốt). |
| HTTP mgmt | Đã tắt 2026-06-09 trên LAG_Switch01. |
| Backup config | FortiGate có tay; MikroTik/Cisco chưa rõ scheduler. |
| Syslog | Không tập trung. |

### Vấn đề

| ID | Vấn đề | Bản chất | Rủi ro |
|---|---|---|---|
| C1 | IPS-DB 10 năm cũ | Không pull signature → hiệu lực ≈ 0. | **Nghiêm trọng nhất.** Mọi CVE/exploit sau 2016 đi xuyên FortiGate. |
| C2 | SNMP `public` | Recon miễn phí từ VLAN9. | Information disclosure. |
| C3 | 1 admin user, không 2FA | Mất password = mất hệ thống. | Operational + audit. |
| C4 | Mgmt ACL trống | SSH/HTTPS mở từ mọi VLAN nội bộ. | Compromise endpoint = compromise infra. |
| C5 | Không syslog tập trung | Không timeline điều tra. | Forensic mù. |
| C6 | Backup MikroTik/Cisco chưa xác nhận | Không biết file ở đâu, có scheduler chưa. | Mất config = brick = downtime dài. |

## Trục D — Khả năng vận hành

### Hiện trạng

- Tool `scripts/netconn.py` audit được 3/13 thiết bị.
- 10/13 không vào được (auth fail, ssh-rsa SHA-1, factory IP, chưa biết model).
- Không dashboard tổng — FortiGate GUI + UniFi Controller + Cisco CLI riêng.
- Tài liệu rải rác.
- Một mình IT Manager nắm hệ thống.

### Vấn đề

| ID | Vấn đề | Rủi ro |
|---|---|---|
| D1 | Mất audit 77% thiết bị | Drift cấu hình không phát hiện. |
| D2 | Không monitoring chủ động | Sự cố do user báo. |
| D3 | Tài liệu phân tán | Người mới khó onboard. |
| D4 | Bus-factor = 1 | Người nghỉ = hệ thống mù. |

---

# PHẦN VI — VẤN ĐỀ TỒN ĐỌNG + CÁCH THÁO GỠ CHI TIẾT

## ISS-01 (🔴) IPS-DB FortiGate stuck từ 2015-12-01

**Tháo gỡ:**

1. FortiGate → System → FortiGuard → kiểm tra License status. Nếu "Expired" → liên hệ partner Fortinet mua/gia hạn FortiGuard Bundle (đầy đủ) hoặc IPS-only (rẻ hơn).
2. Sau khi có license:
   ```text
   execute update-now
   diagnose autoupdate versions
   diagnose autoupdate status
   ```
3. `FDS connection: available`, IPS-DB `Last Updated` = hôm nay.
4. Bật IPS sensor cho policy WAN→LAN + LAN→WAN.

## ISS-02 (🟠) MikroTik ECMP không có PCC → lệch tải

**Tháo gỡ (cửa sổ bảo trì 22:00–23:00, có rollback comment):**

```text
# 1. Mangle mark-connection theo PCC
/ip firewall mangle
add chain=prerouting action=mark-connection new-connection-mark=ISP_LL \
    passthrough=yes per-connection-classifier=both-addresses:4/0 \
    in-interface=bridge-lan dst-address-type=!local \
    comment="PCC-PLAN-20260609"
add chain=prerouting action=mark-connection new-connection-mark=ISP_NN \
    passthrough=yes per-connection-classifier=both-addresses:4/1 \
    in-interface=bridge-lan dst-address-type=!local \
    comment="PCC-PLAN-20260609"
add chain=prerouting action=mark-connection new-connection-mark=ISP_VT \
    passthrough=yes per-connection-classifier=both-addresses:4/2 \
    in-interface=bridge-lan dst-address-type=!local \
    comment="PCC-PLAN-20260609"
add chain=prerouting action=mark-connection new-connection-mark=ISP_FPT \
    passthrough=yes per-connection-classifier=both-addresses:4/3 \
    in-interface=bridge-lan dst-address-type=!local \
    comment="PCC-PLAN-20260609"

# 2. Mark-routing từ connection-mark
add chain=prerouting action=mark-routing new-routing-mark=to_LL \
    connection-mark=ISP_LL in-interface=bridge-lan comment="PCC-PLAN-20260609"
add chain=prerouting action=mark-routing new-routing-mark=to_NN \
    connection-mark=ISP_NN in-interface=bridge-lan comment="PCC-PLAN-20260609"
add chain=prerouting action=mark-routing new-routing-mark=to_VT \
    connection-mark=ISP_VT in-interface=bridge-lan comment="PCC-PLAN-20260609"
add chain=prerouting action=mark-routing new-routing-mark=to_FPT \
    connection-mark=ISP_FPT in-interface=bridge-lan comment="PCC-PLAN-20260609"

# 3. Routes theo routing-mark + check-gateway
/ip route
add dst-address=0.0.0.0/0 gateway=<LL_GW>  routing-mark=to_LL  check-gateway=ping
add dst-address=0.0.0.0/0 gateway=<NN_GW>  routing-mark=to_NN  check-gateway=ping
add dst-address=0.0.0.0/0 gateway=<VT_GW>  routing-mark=to_VT  check-gateway=ping
add dst-address=0.0.0.0/0 gateway=<FPT_GW> routing-mark=to_FPT check-gateway=ping

# 4. ECMP fallback nếu mark không match
add dst-address=0.0.0.0/0 gateway=<LL_GW>,<NN_GW>,<VT_GW>,<FPT_GW> distance=10
```

**Rollback:** `/ip firewall mangle remove [find comment="PCC-PLAN-20260609"]` + xóa route theo routing-mark.

## ISS-03 (🟠) Recursive failover MikroTik

**Tháo gỡ:**

```text
/tool netwatch
add host=8.8.8.8        interval=10s type=icmp comment="probe LL"
add host=1.1.1.1        interval=10s type=icmp comment="probe NN"
add host=208.67.222.222 interval=10s type=icmp comment="probe VT"
add host=9.9.9.9        interval=10s type=icmp comment="probe FPT"
# Script down: disable route tương ứng. Script up: enable lại.
```

## ISS-04 (🟠) STP hardening Cisco core

**Tháo gỡ:**

```text
spanning-tree mode rapid-pvst
spanning-tree extend system-id
spanning-tree vlan 2,3,4,5,6,7,8,9 priority 4096   ! Core làm root

! Uplink xuống access switch:
interface range Gi1/0/1 - 3
 spanning-tree guard root

! Access port host:
interface range Gi1/0/10 - 48
 spanning-tree portfast
 spanning-tree bpduguard enable
 switchport port-security
 switchport port-security maximum 3
 switchport port-security violation restrict
 switchport port-security aging time 5

! Global:
spanning-tree loopguard default
```

## ISS-05 (🟠) Prune VLAN trunk Gi1/0/1-5

**Tháo gỡ:**

```text
interface range Gi1/0/1 - 5
 switchport trunk allowed vlan 2,3,4,5,6,7,8,9
! Chính xác hơn — cho từng uplink chỉ VLAN switch đó cần.
```

## ISS-06 (🟠) Admin desktop nằm VLAN9 mgmt

**Tháo gỡ:**

1. Tạo VLAN 10 "office" 10.0.13.0/24 (hoặc tận dụng VLAN staff sẵn có).
2. Chuyển 10.0.9.64 sang VLAN office.
3. Thắt ACL trên SVI VLAN9:
   ```text
   ip access-list extended MGMT_IN
     permit ip any host 10.0.9.1
     permit ip 10.0.13.0 0.0.0.255 any
     deny   ip any 10.0.9.0 0.0.0.255 log
     permit ip any any
   interface Vlan9
     ip access-group MGMT_IN in
   ```

## ISS-07 (🟠) CBS220 DEV4/5/6 không SSH được

**Tháo gỡ:**

1. Reset password qua console RJ45→USB (giữ cable sẵn).
2. Password mới đưa vào `.netdevices.env` theo template DEV*_PASS.
3. Kiểm tra trusted-host (mgmt ACL) trên CBS — có thể chặn IP máy chạy script.
4. DEV6: kiểm tra vật lý trước (FortiGate báo không ping được từ 2026-06-05) — khả năng chết phần cứng.

## ISS-08 (🟠) Ruijie không audit được qua tool

**Tháo gỡ:**

Ngắn hạn — workaround OpenSSH:
```bash
ssh -oHostKeyAlgorithms=+ssh-rsa \
    -oPubkeyAcceptedAlgorithms=+ssh-rsa \
    -oStrictHostKeyChecking=no \
    admin@10.0.99.1
```

Wrapper trong `scripts/netconn.py`:
```python
if dev_type == "ruijie":
    cmd = ["ssh", "-oHostKeyAlgorithms=+ssh-rsa",
           "-oPubkeyAcceptedAlgorithms=+ssh-rsa",
           "-oStrictHostKeyChecking=no",
           f"{user}@{host}"]
    # password qua sshpass hoặc key-based
```

Trung hạn: upgrade RGOS hoặc dùng Ruijie Cloud `cloud-as.ruijienetworks.com`.

Dài hạn: cân nhắc thay bằng Cisco / Aruba / FortiSwitch nếu license Ruijie Cloud không khả thi.

## ISS-09 (🟠) DEV10 MikroTik CRS328 ở IP factory

**Tháo gỡ:**

1. Cắm laptop vào port của CRS328, đặt IP `192.168.88.10/24`.
2. Vào Winbox MAC-mode (không cần biết IP).
3. Đổi IP sang VLAN9 mgmt: 10.0.9.X/24, gateway 10.0.9.1.
4. Set cred chuẩn theo `.netdevices.env`.
5. Verify từ Cisco core: `ping 10.0.9.X`.

## ISS-10 (🟠) DNS pool DHCP đẩy 8.8.8.8

**Tháo gỡ:**

```text
ip dhcp pool Wifi
  dns-server 10.0.9.254 8.8.8.8
! Giả định FortiGate có IP nội bộ 10.0.9.254 — kiểm tra thực tế trước.
```

Bật DNS filter trên FortiGate cho VLAN6/7/8.

## ISS-11 (🟠) SNMP community public

**Tháo gỡ — FortiGate:**

```text
config system snmp community
  delete public
end
config system snmp user
  edit "hsb_mon"
    set queries enable
    set security-level auth-priv
    set auth-proto sha256
    set auth-pwd <strong>
    set priv-proto aes256
    set priv-pwd <strong>
    set notify-hosts 10.0.9.10
  next
end
```

**MikroTik:**
```text
/snmp community
remove [find name=public]
add name=hsb_mon security=authPriv \
    authentication-protocol=SHA1 authentication-password=<strong> \
    encryption-protocol=AES encryption-password=<strong> \
    addresses=10.0.9.10/32
/snmp set enabled=yes trap-version=3 trap-community=hsb_mon
```

## ISS-12 (🟡) Mgmt UniFi cùng VLAN client

**Tháo gỡ:**

1. Tạo VLAN 17 `mgmt-wifi-T1` 172.17.0.0/24.
2. UniFi Controller → Network → System → Override Network → Management VLAN = 17.
3. Adopt lại AP + UniFi switch trên VLAN 17.
4. Cisco core: thêm SVI VLAN17 + DHCP pool nhỏ + ACL cho phép Controller/admin.

## ISS-13 (🟡) Không syslog tập trung

**Tháo gỡ — dựng VM Ubuntu trong VLAN9 chạy Loki+Promtail+Grafana hoặc Graylog:**

FortiGate:
```text
config log syslogd setting
  set status enable
  set server 10.0.9.10
  set port 514
  set facility local7
  set format default
end
```

MikroTik:
```text
/system logging action add name=hsb-syslog target=remote remote=10.0.9.10
/system logging add topics=info,!debug action=hsb-syslog
/system logging add topics=warning,error,critical action=hsb-syslog
```

Cisco:
```text
logging host 10.0.9.10 transport udp port 514
logging trap informational
service timestamps log datetime msec localtime show-timezone
```

## ISS-14 (🟡) DEV7 chưa rõ model

Mở UniFi Controller → Devices → tìm MAC `28:70:4E:3F:BF:6D` → ghi nhận model + hostname → cập nhật `.netdevices.env`.

## ISS-15 (🟡) DEV8 Draytek chưa rõ cred

Vào Web UI bằng cred riêng (có thể trong sổ tay cũ) → enable SSH → set cred khớp `.netdevices.env`.

## ISS-16 (🟡) Backup MikroTik/Cisco chưa xác nhận

**MikroTik scheduler:**
```text
/system scheduler add name=daily-export interval=1d start-time=02:00 \
  on-event="/export file=auto-(\$(/system clock get date))"
/system scheduler add name=daily-backup interval=1d start-time=02:05 \
  on-event="/system backup save name=auto-(\$(/system clock get date))"
```

**Cisco IOS XE Kron:**
```text
kron policy-list BACKUP-DAILY
  cli show running-config | redirect tftp://10.0.9.10/cisco-core-$(date).cfg
kron occurrence DAILY at 02:00 recurring
  policy-list BACKUP-DAILY
```

**FortiGate:** `execute backup config tftp <file> 10.0.9.10` qua auto-script hoặc API `monitor/system/config/backup`.

## ISS-17 (🟠) Mgmt ACL / trusted-host trên admin

**Tháo gỡ — FortiGate:**
```text
config system admin
  edit "admin_hieubt"
    set trusthost1 10.0.13.0 255.255.255.0
    set trusthost2 10.0.9.0 255.255.255.0
  next
end
```

**MikroTik:**
```text
/user set admin address=10.0.13.0/24,10.0.9.0/24
/ip service set ssh address=10.0.13.0/24,10.0.9.0/24
/ip service set winbox address=10.0.13.0/24,10.0.9.0/24
/ip service disable api,api-ssl,ftp,telnet
```

**Cisco:**
```text
ip access-list standard MGMT_SRC
  permit 10.0.13.0 0.0.0.255
  permit 10.0.9.0 0.0.0.255
line vty 0 15
  access-class MGMT_SRC in
  transport input ssh
```

## ISS-18 (🟡) Monitoring chủ động

**Tháo gỡ — Stack tối giản miễn phí trên VM Ubuntu VLAN9:**

- **Uptime Kuma** (Docker, 5 phút setup) — monitor 13 IP + 4 ISP gateway + portal.
- **Prometheus + SNMP exporter + Grafana** — sau khi C2 (SNMPv3) done.
- **Loki + Promtail** — gom syslog.
- **Alertmanager** → Telegram bot / email.

Mức báo động:
- WAN gateway down > 30s → ⚠ Telegram.
- FortiGate CPU > 80% / mem > 80% > 5 phút → ⚠.
- Interface discard > 0.1% packet → 🟡.
- Backup config không xuất hiện trong 25h → 🟠.

## ISS-19 (🟠) Per-user admin + 2FA

- Tạo user theo người (admin_hieubt, admin_xx) thay vì shared `admin`.
- FortiGate 2FA qua FortiToken Mobile (free 2 token) hoặc TOTP.
- Cisco: AAA RADIUS → FreeRADIUS / Windows NPS có MFA upstream.

## ISS-20 (✅) HTTP mgmt LAG_Switch01

Đã tắt 2026-06-09. Giữ HTTPS/SSH/SNMP.

---

# PHẦN VII — MA TRẬN ƯU TIÊN XỬ LÝ

| ID | Hạng mục | Rủi ro | Khó | Khi nào | Trục |
|---|---|---|---|---|---|
| ISS-01 | Gia hạn FortiGuard / unlock IPS-DB | 🔴 Cao | 🟢 Thấp (mua license) | **Tuần này** | C |
| ISS-02 | Áp PCC MikroTik | 🟠 Trung | 🟡 Trung | Tuần sau, maint 22:00 | A |
| ISS-07 | Khôi phục SSH CBS220 | 🟠 Trung | 🟡 Trung (console) | Tuần sau | D |
| ISS-04 | STP hardening + port-security | 🟠 Trung | 🟢 Thấp | 2 tuần | B |
| ISS-05 | Prune VLAN trunk | 🟠 Trung | 🟢 Thấp | 2 tuần | B |
| ISS-11 | SNMPv3 + ACL | 🟠 Trung | 🟢 Thấp | 2 tuần | C |
| ISS-09 | DEV10 CRS328 vào VLAN mgmt | 🟠 Trung | 🟡 Trung (cần laptop tại chỗ) | 2 tuần | B |
| ISS-17 | Trusted-host mgmt ACL | 🟠 Trung | 🟢 Thấp | 2 tuần | C |
| ISS-03 | Recursive failover MikroTik | 🟠 Trung | 🟡 Trung | 3 tuần | A |
| ISS-18 | Monitoring + Uptime Kuma | 🟡 Thấp | 🟡 Trung (cần VM) | 1 tháng | D |
| ISS-13 | Syslog tập trung | 🟡 Thấp | 🟡 Trung | 1 tháng | C |
| ISS-16 | Backup tự động | 🟡 Thấp | 🟢 Thấp | 1 tháng | C |
| ISS-06 | Tách admin desktop khỏi VLAN9 | 🟡 Thấp | 🟡 Trung (re-IP) | 1–2 tháng | B |
| ISS-10 | DNS pool nội bộ | 🟡 Thấp | 🟢 Thấp | 1–2 tháng | B |
| ISS-12 | Tách mgmt UniFi | 🟡 Thấp | 🟠 Cao (re-adopt) | 2–3 tháng | B |
| ISS-14 | Xác định DEV7 | 🟡 Thấp | 🟢 Thấp | 1 tuần | D |
| ISS-15 | DEV8 Draytek cred | 🟡 Thấp | 🟡 Trung | 2 tuần | D |
| ISS-08 | Ruijie modernize / replace | 🟡 Thấp | 🔴 Cao (CAPEX) | 6 tháng | B |
| ISS-19 | 2FA + per-user admin | 🟡 Thấp | 🟠 Cao (RADIUS) | 6 tháng | C |
| ISS-20 | HTTP mgmt LAG_Switch01 | ✅ Done | — | 2026-06-09 | C |

---

# PHẦN VIII — CHECKLIST KIỂM THỬ SAU TRIỂN KHAI

**Sau ISS-01 (IPS-DB):**
- [ ] `diagnose autoupdate versions | grep IPS` → ngày update = hôm nay.
- [ ] Truy cập trang test EICAR / AMTSO → bị block.

**Sau ISS-02 (PCC):**
- [ ] Từ 1 client mở 4 connection cùng dest đa dạng → MikroTik connection table chia đều 4 ISP.
- [ ] Speedtest đa server → tổng bandwidth ≈ tổng 4 WAN.
- [ ] Rút cáp 1 ISP → traffic chuyển sang ISP còn lại trong < 5s (`check-gateway=ping`).

**Sau ISS-04 (STP):**
- [ ] Cắm switch phụ vào access port → port chuyển `err-disabled` (BPDU guard).
- [ ] `show spanning-tree root` → root = Cisco core ở mọi VLAN.

**Sau ISS-05 (Prune):**
- [ ] `show interfaces trunk` → "Vlans allowed and active" chỉ liệt kê VLAN cần thiết.

**Sau ISS-11 (SNMPv3):**
- [ ] `snmpwalk -v2c -c public 10.0.9.1` từ máy bất kỳ → timeout.
- [ ] `snmpwalk -v3 -u hsb_mon -l authPriv ...` từ 10.0.9.10 → trả về.

**Sau ISS-13 (Syslog):**
- [ ] Tạo failed login → log xuất hiện trên server tập trung trong < 5s.

**Sau ISS-16 (Backup):**
- [ ] `ls -lh backups/router-mikrotic/auto-*` xuất hiện file mới hôm nay.
- [ ] Restore thử trên GNS3 / hardware lab → chạy được.

**Sau ISS-17 (Mgmt ACL):**
- [ ] Từ VLAN không nằm trong ACL (vd VLAN8 Guest) → SSH 10.0.9.1 timeout.
- [ ] Từ VLAN office → SSH thành công.

---

# PHẦN IX — QUYẾT ĐỊNH CẦN BAN LÃNH ĐẠO

1. **Ngân sách FortiGuard license** — Bundle vs IPS-only (khác nhau ~3–5×). Đây là chốt chặn ISS-01.
2. **VM nội bộ cho monitoring** (4 vCPU / 8 GB RAM / 100 GB SSD) — đặt Tòa 1 hay Tòa 2.
3. **Cửa sổ bảo trì hằng tuần chính thức** — đề xuất Thứ Ba 22:00–23:00.
4. **Quyết định Ruijie core T2** — gia hạn Ruijie Cloud (rẻ) hay đổi sang FortiSwitch / Cisco (CAPEX cao, đồng bộ stack).
5. **Người backup admin** — chia sẻ cred + onboarding ai.
6. **Chia sẻ tài liệu này** — cho ít nhất 1 đồng nghiệp + ban lãnh đạo (giảm bus-factor).

---

# PHẦN X — PHỤ LỤC

## 10.1 Bảng tổng hợp dải IP

| Tòa | VLAN | Subnet | Gateway | DHCP |
|---|---|---|---|---|
| T1 | 2 Staff_T2 | 10.0.2.0/24 | 10.0.2.1 | 17 leases |
| T1 | 3 Giang_vien | 10.0.3.0/24 | 10.0.3.1 | — |
| T1 | 4 May_in | 10.0.4.0/24 | 10.0.4.1 | — |
| T1 | 5 Camera | 10.0.5.0/24 | 10.0.5.1 | — |
| T1 | 6 Wifi_Staff | 10.0.10.0/23 | 10.0.10.1 | 46 leases |
| T1 | 7 Wifi | 172.16.0.0/16 | 172.16.0.1 | 132 leases |
| T1 | 8 Wifi_Guest | 10.0.12.0/23 | 10.0.12.1 | — |
| T1 | 9 quantri | 10.0.9.0/24 | 10.0.9.1 | mgmt |
| T2 | 20 Wifi-T1 | 10.0.20.0/23 | 10.0.20.1 | — |
| T2 | 22 Wifi-T2 | 10.0.22.0/23 | 10.0.22.1 | — |
| T2 | 24 Wifi-T3 | 10.0.24.0/23 | 10.0.24.1 | — |
| T2 | 26 Wifi-T4 | 10.0.26.0/23 | 10.0.26.1 | — |
| T2 | 28 Wifi-Staff | 10.0.28.0/23 | 10.0.28.1 | — |
| T2 | 99 mgmt | 10.0.99.0/24 | 10.0.99.1 | mgmt |
| Edge | — | 192.168.1.0/24 | FortiGate 192.168.1.1 | inter-router |
| Edge | — | 192.168.100.0/24 | MikroTik 192.168.100.1 | mgmt MikroTik |
| Factory | — | 192.168.88.0/24 | CRS328 192.168.88.1 | factory CRS328 |

## 10.2 Cổng đặc biệt + DSTNAT public

| Service | Public | Internal | ISP |
|---|---|---|---|
| Camera RTSP | 119.17.206.186:554 | 172.16.9.178:554 | NetNam Leaseline |
| VPN IPSec | (PSK đầu xa) | FortiGate 192.168.1.1 | qua MikroTik passthrough |

## 10.3 LLDP discovery summary từ Cisco core

| Port | Neighbor | Model | IP | OS |
|---|---|---|---|---|
| Gi1/0/1 | CBS Access 1 | CBS220-48T-4G | 10.0.9.3 | v2.0.1.5 |
| Gi1/0/2 | CBS Access 2 | CBS220-48T-4G | 10.0.9.4 | v2.0.1.5 |
| Gi1/0/3 | CBS Access 3 | CBS220-48T-4G | 10.0.9.5 | v2.0.1.5 |
| Gi1/0/4 | MikroTik CRS328 | CRS328-24P-4S+ | 192.168.88.1 | RouterOS 7.18.2 |
| Gi1/0/4 | (endpoint Windows) | — | (DHCP VLAN9) | `DESKTOP-9GGPE3G` |
| Gi1/0/5 | UniFi SW-POE | US-16-150W | 172.16.0.11 | v7.4.1 |

## 10.4 Dữ liệu audit thô

Các log chi tiết (1700+ dòng FortiGate, 367 dòng MikroTik, 1165 dòng Cisco) lưu tại:
- `docs/audits/20260609-handover/DEV01-fortinet-part{1,2,3}.log`
- `docs/audits/20260609-handover/DEV02-mikrotik-ccr2004.log`
- `docs/audits/20260609-handover/DEV03-cisco-core.log`

Backup config FortiGate: `backups/fortinet/*.conf`.

## 10.5 Cổng quản trị (portal)

| Hệ thống | URL |
|---|---|
| FortiGate Web UI | https://192.168.1.1 |
| MikroTik Winbox | mac/ip 192.168.100.1 |
| Cisco core SSH | ssh admin@10.0.9.1 |
| UniFi Controller | (private — xác định trong network) |
| Ruijie Cloud | https://cloud-as.ruijienetworks.com |

## 10.6 Sơ đồ rack (gợi ý ghi nhận)

Vẽ + cập nhật bằng tay sau khi khảo sát thực địa. Mỗi rack ghi:
- Vị trí U
- Tên thiết bị
- Cổng up/down
- Cáp màu (mã hóa theo VLAN nếu có)
- Nguồn điện (UPS / PDU)

---

**Hết tài liệu — 2026-06-09. Tài liệu này tự đứng độc lập, không cần tham chiếu file khác.**
