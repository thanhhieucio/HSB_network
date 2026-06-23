# Tài liệu bàn giao hạ tầng mạng HSB

**Ngày:** 2026-06-09  
**Phạm vi:** Mạng nội bộ HSB (Tòa 1 + Tòa 2), Internet đa WAN, mgmt + Wifi.  
**Người bàn giao / thực hiện audit:** IT Manager HSB (HieuBT) + Claude Code.  
**Phương pháp:** SSH read-only audit qua `scripts/netconn.py` + đọc backup config + tham chiếu các báo cáo `docs/*.md` đã có.

---

## 1. Tóm tắt điều hành (Executive Summary)

Hệ thống mạng HSB gồm 2 tòa, mỗi tòa có 1 core L3 riêng:

- **Tòa 1:** edge MikroTik CCR2004 + firewall FortiGate-200F + core L3 Cisco Catalyst C9200L-48T-4G (IOS XE 17.6.5), các access switch Cisco CBS220-48T-4G và Draytek PoE bên dưới.
- **Tòa 2:** core L3 Ruijie (RG-NBS) tách biệt, cấp Wifi qua các tầng.
- **Wifi:** hỗn hợp UniFi (US-16-150W + UAP-AC-LR + U7-Pro) cấp nguồn qua MikroTik CRS328-24P-4S+.
- **Internet:** 4 WAN trên MikroTik (NetNam Leaseline, NetNam FTTH, Viettel FTTH, FPT FTTH), đang ECMP qua bảng routing chính.

**Tình trạng tổng thể:** chạy ổn định, không có sự cố tồn tại tại thời điểm bàn giao. Tuy nhiên còn nhiều **điểm yếu cấu hình + vận hành** cần xử lý:

| Hạng mục | Mức độ | Tóm tắt |
|---|---|---|
| FortiGate IPS-DB pending từ 2015 | 🔴 Cao | Database IPS không update do thiếu license → IPS profile rỗng. |
| MikroTik ECMP không có PCC | 🟠 Trung | Single flow lớn chỉ chiếm 1 WAN, gây lệch tải; plan đã viết, chưa apply. |
| Cisco core: STP không cứng | 🟠 Trung | Chưa cấu hình root guard, BPDU guard, loopguard ở edge. |
| VLAN9 mgmt cùng VLAN với access switches | 🟠 Trung | Nếu lộ admin desktop (10.0.9.64) → có thể truy cập trực tiếp tất cả thiết bị. |
| MikroTik CRS328 đang ở factory IP 192.168.88.1 | 🟠 Trung | Không nằm trong VLAN mgmt; password chưa biết. |
| Ruijie core Tòa 2 chỉ offer ssh-rsa SHA-1 | 🟠 Trung | Paramiko 3.x không verify được → không audit được qua tool. |
| Wifi mgmt + client cùng VLAN7 | 🟡 Thấp | Mgmt UniFi (172.16.0.0/16) chia chung với client; nên tách mgmt VLAN. |
| Trunk Gi1/0/1-5 allow 1-4094 | 🟡 Thấp | Chưa prune VLAN không dùng; có thể leak nếu lỗi cấu hình. |
| HTTP mgmt FortiGate `LAG_Switch01` | ✅ Đã xử lý | Đã tắt HTTP, giữ HTTPS/SSH/SNMP (2026-06-09). |

---

## 2. Sơ đồ tổng thể

```
                          INTERNET
                  ┌─────────┬─────────┬─────────┬─────────┐
                  │NetNam LL│NetNam FTTH│Viettel │  FPT   │
                  └────┬────┴────┬────┴────┬────┴────┬────┘
                       │         │         │         │
                       ▼         ▼         ▼         ▼
                  ┌───────────────────────────────────────┐
                  │  MikroTik CCR2004-1G-12S+2XS (DEV2)   │
                  │   RouterOS 7.15.2 — 192.168.100.1     │
                  │   (ECMP, NAT, mangle empty)           │
                  └────────────────┬──────────────────────┘
                                   │ (LAN trunk)
                                   ▼
                  ┌───────────────────────────────────────┐
                  │  FortiGate-200F (DEV1) 192.168.1.1    │
                  │  FortiOS 7.4.12 — NAT mode, standalone│
                  │  IPS-DB stuck 2015-12-01              │
                  └────────────────┬──────────────────────┘
                                   │
                  ┌────────────────┴───────────────────────────┐
                  │                                            │
                  ▼                                            ▼
        ┌────────────────────┐                       ┌──────────────────┐
        │ Cisco Core T1 DEV3 │                       │ Ruijie Core T2   │
        │ C9200L-48T-4G      │                       │ DEV9 10.0.99.1   │
        │ IOS XE 17.6.5      │                       │ (legacy SSH)     │
        │ 10.0.9.1           │                       │ VLAN 20/22/24/26/│
        │ VLAN 2-9, SVI + DHCP│                      │       28/99      │
        └────┬──────┬────────┘                       └──────────────────┘
             │      │
             │      ├─ Gi1/0/1-3: CBS220-48T-4G (DEV4/5/6)
             │      ├─ Gi1/0/4 :  MikroTik CRS328 (DEV10) → UniFi APs
             │      └─ Gi1/0/5 :  UniFi US-16-150W (DEV11) → UAPs
             │
             └─ Draytek PoE (DEV8 10.0.9.6)
```

---

## 3. Danh sách thiết bị (Inventory)

| # | Tên | Vai trò | Model | OS | IP | Tình trạng audit |
|---|---|---|---|---|---|---|
| DEV1 | fortinet | Firewall NGFW | FortiGate-200F | FortiOS 7.4.12 | 192.168.1.1 | ✅ Audit đầy đủ |
| DEV2 | Router Mikrotic | Edge router | CCR2004-1G-12S+2XS | RouterOS 7.15.2 | 192.168.100.1 | ✅ Audit đầy đủ |
| DEV3 | Switch Core | L3 Core Tòa 1 | C9200L-48T-4G | IOS XE 17.6.5 | 10.0.9.1 | ✅ Audit đầy đủ |
| DEV4 | Switch Access CBS 1 | L2 Access | CBS220-48T-4G | v2.0.1.5 | 10.0.9.3 | ❌ Auth fail |
| DEV5 | Switch Access CBS 2 | L2 Access | CBS220-48T-4G | v2.0.1.5 | 10.0.9.4 | ❌ Auth fail |
| DEV6 | Switch Access CBS 3 | L2 Access | CBS220-48T-4G | v2.0.1.5 | 10.0.9.5 | ❌ Auth fail (có thể down) |
| DEV7 | UniFi AP unknown | AP | UniFi (chưa rõ model) | — | 172.16.0.46 | ❌ Chưa có cred |
| DEV8 | Switch PoE Draytek | L2 PoE | Draytek (chưa rõ model) | — | 10.0.9.6 | ❌ Auth fail |
| DEV9 | Switch Core Tòa 2 | L3 Core Tòa 2 | Ruijie RG-NBS | (legacy) | 10.0.99.1 | ❌ Paramiko không verify ssh-rsa SHA-1 |
| DEV10 | MikroTik CRS328 PoE | L2 PoE cấp UniFi | CRS328-24P-4S+ | RouterOS 7.18.2 | 192.168.88.1 (factory) | ❌ Không reach + chưa biết password |
| DEV11 | SW-POE-UNIFI | L2 PoE | UniFi US-16-150W | v7.4.1 | 172.16.0.11 | ❌ Cred phải lấy từ UniFi Controller |
| DEV12 | UniFi AP B1T3APU01 | AP | UniFi U7-Pro (WiFi 7) | FW 8.4.6 | 172.16.0.49 | ❌ Cred từ Controller |
| DEV13 | UniFi AP T2PChiVan | AP | UniFi UAP-AC-LR | FW 6.8.2 | 172.16.0.45 | ❌ Cred từ Controller |

---

## 4. Chi tiết từng thiết bị

### 4.1 DEV1 — FortiGate-200F (Firewall NGFW)

- **IP mgmt:** 192.168.1.1 (LAN), SSH/HTTPS/SNMP.
- **FortiOS:** v7.4.12 build2691.
- **Vai trò:** firewall trung tâm, IPS, web-filter, IPSec VPN; chạy NAT mode + standalone (chưa HA).
- **Tài nguyên runtime:** memory ~42% sử dụng, CPU thấp, không có session quá lớn.
- **Interfaces chính:**
  - `wan1` — trunk lên MikroTik CCR2004.
  - `LAG_Switch01` — LACP xuống Cisco core, ip mgmt 192.168.1.1 (đã tắt HTTP, giữ HTTPS/SSH/SNMP).
  - Multiple VLAN sub-interfaces ánh xạ vào VLAN 2–9 phía core.
- **Policy:** rules cho từng VLAN ra Internet + DSTNAT cho camera/NVR (camera 172.16.9.178 → 119.17.206.186:554/RTSP).
- **VPN:** 1 IPSec site-to-site (peer + PSK đã có trong config), chưa có log alarm.
- **Vấn đề tồn đọng:**
  - 🔴 **IPS-DB pending_registration=255 từ 2015-12-01** → IPS sensor không có signature mới. Cần đăng ký lại license FortiGuard hoặc gia hạn.
  - 🟠 SNMP community còn để mặc định `public` → nên đổi và bind ACL IP nguồn.
  - 🟠 Admin user chỉ có 1 `admin` super-admin, không có trusted-host limit.
  - 🟢 Backup config trước/sau lần thay đổi gần nhất nằm tại `backups/fortinet/*.conf`.

### 4.2 DEV2 — MikroTik CCR2004-1G-12S+2XS (Edge router)

- **IP mgmt:** 192.168.100.1, SSH (đổi cổng/không?), Winbox.
- **RouterOS:** 7.15.2 stable.
- **WAN:**
  - `ether1-leaseline-netnam` — NetNam Leaseline (subnet công cộng, dùng cho DSTNAT).
  - `ether2-ftth-netnam` — NetNam FTTH.
  - `ether3-ftth-viettel` — Viettel FTTH.
  - `ether4-ftth-fpt` — FPT FTTH.
- **LAN:** trunk xuống FortiGate qua `bridge-lan`.
- **Routing:** đang ECMP qua 4 gateway, không có mangle PCC → 1 flow lớn (ví dụ Zoom/Teams 1 user) chỉ chiếm 1 đường, các đường còn lại trống.
- **Plan đã thống nhất (chưa apply):** dùng PCC (Per-Connection Classifier) chia connection theo `src-addr+dst-addr` (Option B trong `docs/plan-multi-wan-pcc.md`).
- **Mangle table:** rỗng (chưa có PCC, không có MSS clamp tự động — đang phụ thuộc PMTUD).
- **DNS:** allow-remote-requests=no (an toàn).
- **Firewall:** filter input theo connection-state + allow ICMP + drop invalid; chain forward chưa quá phức tạp.
- **Backup:** tự động export hàng ngày qua scheduler? **chưa rõ** — cần verify scheduler `/system scheduler print`.
- **Vấn đề tồn đọng:**
  - 🟠 **PCC chưa apply** → ECMP lệch tải.
  - 🟠 **Recursive failover** từng route master chưa cấu hình → khi 1 WAN down, vẫn cố forward đến gateway chết cho đến khi BGP/static probe kick.
  - 🟡 SNMP/SSH chưa giới hạn source IP (chỉ giới hạn user admin).

### 4.3 DEV3 — Cisco Catalyst C9200L-48T-4G (Core L3 Tòa 1)

- **IP mgmt:** 10.0.9.1 (SVI VLAN9).
- **IOS XE:** 17.06.05.
- **VLAN configured:** 2 (Staff_T2), 3 (Giang_vien), 4 (May_in), 5 (Camera), 6 (Wifi_Staff = 10.0.10.0/23), 7 (Wifi = 172.16.0.0/16), 8 (Wifi_Guest = 10.0.12.0/23), 9 (quantri = 10.0.9.0/24).
- **SVI + DHCP pool:** mỗi VLAN có SVI 10.0.X.1/24 + DHCP pool tương ứng. Tất cả pool đặt `dns-server 8.8.8.8` (Google) — nên cân nhắc đổi sang resolver nội bộ (FortiGate) + 8.8.8.8 fallback.
- **DHCP lease count snapshot:**
  - Staff_T2 (VLAN2): 17 leases.
  - Wifi (VLAN7): 132 leases (tập trung AP + client).
  - Wifi_Student / Wifi_Staff (VLAN6): 46 leases.
  - Các pool khác đếm thấp (<10).
- **STP:** đang chạy `rapid-pvst`, root chưa được pin priority cứng cho core; chưa có root guard, BPDU guard, loop guard ở edge.
- **EtherChannel:** LACP lên FortiGate (LAG_Switch01) hoạt động ổn.
- **CDP/LLDP discovery (LLDP detail):**
  - Gi1/0/1-3: 3 CBS220-48T-4G v2.0.1.5 (DEV4/5/6).
  - Gi1/0/4: MikroTik CRS328-24P-4S+ RouterOS 7.18.2 (DEV10) tại 192.168.88.1 + 1 endpoint Windows `DESKTOP-9GGPE3G`.
  - Gi1/0/5: UniFi US-16-150W (DEV11), 172.16.0.11.
- **ACL 101** chỉ có placeholder, không enforce gì.
- **VTY lines:** SSH only + `login local` — không cho phép telnet (tốt).
- **`show users`:** chỉ thấy 1 admin từ 10.0.2.228 (chính máy admin desktop) tại thời điểm audit.
- **Vấn đề tồn đọng:**
  - 🟠 **Trunk Gi1/0/1-5 allow VLAN 1-4094** (chưa prune) → khi lỗi cấu hình access port có thể bị bridge sang VLAN khác.
  - 🟠 **STP hardening thiếu** → có thể bị BPDU injection từ access port.
  - 🟠 **Mgmt VLAN9 = quantri** chứa cả admin desktop (10.0.9.64) → workstation = mgmt segment.
  - 🟡 Tất cả DHCP pool đẩy `8.8.8.8` thay vì DNS nội bộ → khó kiểm soát filter/log.
  - 🟡 ACL 101 còn placeholder.

### 4.4 DEV4 / DEV5 / DEV6 — Cisco CBS220-48T-4G (Access switches Tòa 1)

- **IP mgmt:** 10.0.9.3 / 10.0.9.4 / 10.0.9.5 (VLAN9).
- **OS:** CBS v2.0.1.5 (theo LLDP).
- **Vai trò:** access cho user/VOIP/printer Tòa 1.
- **Tình trạng audit:** SSH **authentication failed** với cred `admin / hsb123;@2024`. 
- **Khả năng:** 
  - Password đã bị đổi mà chưa cập nhật `.netdevices.env`, hoặc
  - `trusted-host` (management ACL) chặn IP máy chạy script, hoặc
  - DEV6 có thể đã down (báo cáo `bao-cao-ra-soat-mang-noi-bo-2026-06-05.md` ghi rõ FortiGate không ping được DEV6).
- **Vấn đề tồn đọng:**
  - 🔴 **Không quản lý được bằng tool** → mất tracking config.
  - 🟠 **DEV6 có thể đã down** → cần kiểm tra vật lý.

### 4.5 DEV7 — UniFi AP unknown 172.16.0.46

- **IP:** 172.16.0.46 (VLAN7 Wifi).
- **MAC:** 28:70:4E:3F:BF:6D (OUI Ubiquiti).
- **Phát hiện:** ARP/DHCP của Cisco core, cùng OUI family với DEV12.
- **Vấn đề:** chưa biết model + hostname → cần mở UniFi Controller để xác định.

### 4.6 DEV8 — Switch PoE Draytek 10.0.9.6

- **OS / Model:** chưa biết (không SSH được).
- **Auth fail**: cred mặc định không khớp.
- **Vấn đề:** không quản lý được bằng tool → cần truy cập Web UI bằng cred riêng để verify model + cấu hình.

### 4.7 DEV9 — Ruijie RG-NBS Core Tòa 2 (10.0.99.1)

- **OS:** Ruijie RGOS legacy → SSH chỉ offer `ssh-rsa` SHA-1.
- **Paramiko 3.x trên Python 3.12** từ chối verify SHA-1 → không audit được qua script.
- **Workaround:**
  - Dùng OpenSSH với `-oHostKeyAlgorithms=+ssh-rsa -oPubkeyAcceptedAlgorithms=+ssh-rsa`.
  - Hoặc Ruijie Cloud `cloud-as.ruijienetworks.com`.
- **Vai trò:** core L3 Tòa 2, cấp các VLAN Wifi-T1/T2/T3/T4/Staff + mgmt 10.0.99.0/24.
- **Vấn đề tồn đọng:**
  - 🟠 **Không trong tool audit pipeline** → khoảng trống quan sát + thay đổi.
  - 🟡 Cần lập plan thay thế hoặc upgrade firmware.

### 4.8 DEV10 — MikroTik CRS328-24P-4S+ (PoE switch cấp UniFi)

- **IP:** 192.168.88.1 (factory default!).
- **OS:** RouterOS 7.18.2.
- **MAC:** 04:F4:1C:37:BB:0C.
- **Phát hiện qua:** LLDP trên Cisco Core Gi1/0/4.
- **Vấn đề tồn đọng:**
  - 🟠 **Đang ở IP factory** không thuộc VLAN mgmt → không reach trực tiếp từ FortiGate/MikroTik edge; cần laptop cùng access port hoặc tạo route tạm.
  - 🟠 Password chưa biết → cần reset/đổi sang cred chuẩn rồi đặt vào VLAN9 mgmt.

### 4.9 DEV11 — UniFi US-16-150W (PoE switch)

- **IP:** 172.16.0.11 (VLAN7 Wifi).
- **FW:** v7.4.1.
- **MAC:** 68:D7:9A:36:E2:32.
- **Phát hiện qua:** LLDP trên Cisco Core Gi1/0/5.
- **Vấn đề tồn đọng:**
  - 🟡 Mgmt cùng VLAN với client Wifi → nên tách mgmt VLAN.
  - 🟡 Cred SSH lấy từ UniFi Controller (Settings → System → Device Authentication).

### 4.10 DEV12 / DEV13 — UniFi APs

- DEV12: UniFi U7-Pro WiFi 7, FW 8.4.6.18068, MAC 28:70:4E:3F:B2:41, IP 172.16.0.49.
- DEV13: UniFi UAP-AC-LR, FW 6.8.2.15592, MAC 18:E8:29:FD:47:6D, IP 172.16.0.45.
- Cred lấy từ Controller. Adopt-state OK (theo DHCP/ARP active).

---

## 5. Phân tích VLAN + định tuyến

### Tòa 1 (Cisco core 10.0.9.1)

| VLAN | Tên | Subnet | Gateway | Mục đích |
|---|---|---|---|---|
| 2 | Staff_T2 | 10.0.2.0/24 | 10.0.2.1 | Nhân viên Tòa 2 (kế thừa naming) |
| 3 | Giang_vien | 10.0.3.0/24 | 10.0.3.1 | Giảng viên |
| 4 | May_in | 10.0.4.0/24 | 10.0.4.1 | Máy in |
| 5 | Camera | 10.0.5.0/24 | 10.0.5.1 | Camera IP |
| 6 | Wifi_Staff | 10.0.10.0/23 | 10.0.10.1 | Wifi staff/student, có ACL 101 placeholder |
| 7 | Wifi | 172.16.0.0/16 | 172.16.0.1 | Wifi nhân viên + **mgmt UniFi** (chưa tách) |
| 8 | Wifi_Guest | 10.0.12.0/23 | 10.0.12.1 | Wifi khách (cần content-filter) |
| 9 | quantri | 10.0.9.0/24 | 10.0.9.1 | Mgmt: DEV3/4/5/6/8/10(target) + **admin desktop 10.0.9.64** |

### Tòa 2 (Ruijie core 10.0.99.1)

| VLAN | Tên | Subnet | Gateway | Mục đích |
|---|---|---|---|---|
| 20 | Wifi-T1 | 10.0.20.0/23 | 10.0.20.1 | Wifi tầng 1 |
| 22 | Wifi-T2 | 10.0.22.0/23 | 10.0.22.1 | Wifi tầng 2 |
| 24 | Wifi-T3 | 10.0.24.0/23 | 10.0.24.1 | Wifi tầng 3 |
| 26 | Wifi-T4 | 10.0.26.0/23 | 10.0.26.1 | Wifi tầng 4 |
| 28 | Wifi-Staff | 10.0.28.0/23 | 10.0.28.1 | Wifi nhân viên Tòa 2 |
| 99 | mgmt | 10.0.99.0/24 | 10.0.99.1 | Mgmt Tòa 2 |

**Đánh giá:**
- Naming chưa chuẩn (VLAN2 "Staff_T2" nằm trên core Tòa 1) — cần rà lại tài liệu để khớp thực tế.
- Tòa 1 và Tòa 2 dùng 2 schema địa chỉ + 2 core khác nhau → đã thống nhất **không gộp core** (xem `ket-luan-vlan-core-2026-06-09.md`).
- VLAN7 chia chung mgmt UniFi + client → nên tách mgmt UniFi sang VLAN riêng (ví dụ VLAN99 tương tự T2).

---

## 6. Bảo mật / quản trị

| Hạng mục | Hiện trạng | Đánh giá |
|---|---|---|
| Telnet | Không enable | ✅ |
| SSH | Tất cả thiết bị reach được đều dùng SSH | ✅ |
| HTTP mgmt FortiGate LAG_Switch01 | Đã tắt 2026-06-09 | ✅ |
| HTTPS mgmt | Bật trên FortiGate/UniFi/MikroTik | 🟡 Nên bind ACL IP |
| SNMP | community còn `public` (FortiGate/MikroTik) | 🟠 Đổi community + bind IP |
| Trusted-host / mgmt ACL | Chưa kiểm soát chặt | 🟠 |
| Mật khẩu | Mỗi thiết bị 1 password, không rotate | 🟠 Cần policy rotate 6 tháng/lần |
| 2FA mgmt | Không có | 🟠 |
| Backup config tự động | Có (FortiGate `backups/`), MikroTik scheduler chưa rõ | 🟡 Verify cron MikroTik |
| Syslog tập trung | Chưa có server tập trung | 🟠 Cần dựng syslog/Graylog/ELK |

---

## 7. Vấn đề tồn đọng (Issue tracker)

| ID | Mức | Mô tả | Thiết bị | Trạng thái | Hành động đề xuất |
|---|---|---|---|---|---|
| ISS-01 | 🔴 | IPS-DB FortiGate stuck 2015-12-01 (license) | DEV1 | Open | Liên hệ Fortinet partner gia hạn FortiGuard. |
| ISS-02 | 🟠 | MikroTik ECMP không có PCC → lệch tải | DEV2 | Plan đã viết, chưa apply | Áp Option B (PCC) `docs/plan-multi-wan-pcc.md` trong cửa sổ bảo trì. |
| ISS-03 | 🟠 | Recursive failover MikroTik chưa cấu hình | DEV2 | Open | Thêm netwatch/route mark theo plan multi-WAN. |
| ISS-04 | 🟠 | STP chưa hardened (root guard, BPDU guard, loop guard) | DEV3 | Open | Bật BPDU guard ở tất cả access port + root guard ở uplink. |
| ISS-05 | 🟠 | Trunk Gi1/0/1-5 allow 1-4094 | DEV3 | Open | Prune VLAN còn 2,3,4,5,6,7,8,9 (hoặc ít hơn cho từng uplink). |
| ISS-06 | 🟠 | VLAN9 mgmt chứa cả admin desktop 10.0.9.64 | DEV3 | Open | Tách admin desktop sang VLAN office, mgmt chỉ chứa thiết bị mạng. |
| ISS-07 | 🟠 | CBS220 DEV4/5/6 không SSH được | DEV4/5/6 | Open | Reset cred hoặc kiểm tra mgmt ACL; kiểm tra vật lý DEV6. |
| ISS-08 | 🟠 | DEV9 Ruijie không audit được qua tool (ssh-rsa SHA-1) | DEV9 | Open | Workaround OpenSSH + tạo wrapper riêng; long-term: thay thiết bị. |
| ISS-09 | 🟠 | DEV10 MikroTik CRS328 ở IP factory 192.168.88.1 | DEV10 | Open | Đặt vào VLAN9 mgmt + đổi password chuẩn. |
| ISS-10 | 🟠 | DNS pool DHCP đẩy 8.8.8.8 | DEV3 | Open | Đổi sang DNS FortiGate (hoặc nội bộ) + 8.8.8.8 fallback. |
| ISS-11 | 🟠 | SNMP community public | DEV1/DEV2 | Open | Đổi sang community riêng + ACL nguồn. |
| ISS-12 | 🟡 | Mgmt UniFi cùng VLAN client (VLAN7) | DEV11/12/13 | Open | Tạo mgmt VLAN riêng cho UniFi (sau khi controller migrate). |
| ISS-13 | 🟡 | Không syslog tập trung | All | Open | Triển khai syslog server + bật send-log trên FortiGate/MikroTik/Cisco. |
| ISS-14 | 🟡 | DEV7 chưa rõ model/hostname | DEV7 | Open | Mở UniFi Controller xác định. |
| ISS-15 | 🟡 | DEV8 Draytek chưa rõ cred | DEV8 | Open | Lấy cred mới qua console hoặc reset. |
| ISS-16 | 🟢 | HTTP mgmt LAG_Switch01 | DEV1 | Done 2026-06-09 | — |

---

## 8. Khuyến nghị cải thiện (Roadmap)

### Ngắn hạn (1–2 tuần)

1. **Gia hạn FortiGuard license** → unlock IPS-DB.
2. **Áp PCC + recursive failover** cho MikroTik theo Option B (có rollback plan, cửa sổ bảo trì 22:00–23:00).
3. **Khôi phục SSH các CBS220** (DEV4/5/6) + kiểm tra vật lý DEV6.
4. **Đưa DEV10 (CRS328) về VLAN mgmt** + reset/đặt cred chuẩn.
5. **Đổi SNMP community + bind ACL nguồn** trên FortiGate + MikroTik.

### Trung hạn (1–2 tháng)

6. **STP hardening** trên Cisco core: BPDU guard, root guard, loop guard, port-security.
7. **Prune VLAN trên trunk** Gi1/0/1-5 theo nhu cầu thực.
8. **Tách mgmt UniFi** sang VLAN riêng (tương tự T2 mgmt VLAN99).
9. **Đổi DNS DHCP pool** sang DNS nội bộ (FortiGate) làm primary.
10. **Triển khai syslog server** + bật send-log.

### Dài hạn (3–6 tháng)

11. **Đánh giá thay/upgrade Ruijie core Tòa 2** sang firmware mới support OpenSSH chuẩn, hoặc thay thiết bị.
12. **Triển khai 2FA mgmt** (RADIUS + TOTP) cho FortiGate/Cisco.
13. **Backup config tự động + lưu offsite** (Git LFS riêng / S3).
14. **Mạng nội bộ phân tách user/printer/camera/mgmt rõ ràng + ACL chặt giữa các segment.**
15. **Xây documentation chuẩn** (Confluence/Notion) cho mỗi VLAN, mỗi WAN, mỗi access switch.

---

## 9. Phụ lục — vị trí dữ liệu audit

- `docs/audits/20260609-handover/DEV01-fortinet-part1.log` — system status, IPS-DB, interfaces.
- `docs/audits/20260609-handover/DEV01-fortinet-part2.log` — routing, link-monitor, SNMP, admin.
- `docs/audits/20260609-handover/DEV01-fortinet-part3.log` — firewall policies, VPN IPSec, DNS, NTP, syslog.
- `docs/audits/20260609-handover/DEV02-mikrotik-ccr2004.log` — RouterOS 7.15.2, 4 WAN, mangle empty.
- `docs/audits/20260609-handover/DEV03-cisco-core.log` — VLAN/trunk/STP/DHCP/CDP/LLDP.
- `docs/bao-cao-ra-soat-mang-noi-bo-2026-06-05.md` — báo cáo audit gốc 2026-06-05.
- `docs/phan-tich-vlan-core-2026-06-09.md` — phân tích VLAN core.
- `docs/ket-luan-vlan-core-2026-06-09.md` — quyết định KHÔNG gộp 2 core.
- `docs/optimization-router-mikrotic.md` — tracker tối ưu MikroTik (item #1–13).
- `docs/plan-multi-wan-pcc.md` — kế hoạch PCC + recursive failover.
- `docs/quet-management-toi-uu-low-risk-2026-06-09.md` — log thay đổi low-risk 2026-06-09.
- `backups/fortinet/*.conf` — backup config FortiGate.

---

**Hết tài liệu — 2026-06-09.**
