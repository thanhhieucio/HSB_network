# Phân tích hiện trạng hệ thống mạng HSB — Vấn đề và cách tháo gỡ

**Ngày:** 2026-06-09  
**Soạn:** IT Manager HSB (HieuBT) + Claude Code  
**Đối tượng đọc:** Ban lãnh đạo, đối tác triển khai, kỹ sư vận hành kế nhiệm.  
**Phạm vi:** Mạng nội bộ HSB toàn hệ thống (Tòa 1 + Tòa 2 + Internet đa WAN + Wifi UniFi).

---

## 1. Mục đích tài liệu

Tài liệu này **không lặp lại inventory** (đã có trong `ban-giao-mang-hsb-2026-06-09.md`). Mục tiêu ở đây là:

1. **Chẩn đoán** hệ thống hiện tại theo bốn trục: **Kết nối Internet — Định tuyến nội bộ — Bảo mật — Khả năng vận hành**.
2. Với mỗi vấn đề: nêu **bản chất**, **rủi ro thực tế**, **cách tháo gỡ chi tiết** (lệnh, thứ tự, rollback).
3. Đề xuất **lộ trình triển khai theo độ ưu tiên** + checklist kiểm thử.

---

## 2. Tổng quan kiến trúc hiện tại

```
INTERNET (4 ISP)
   │
   ▼
MikroTik CCR2004  ── ECMP, NO PCC, NO recursive failover
   │
   ▼
FortiGate-200F   ── NGFW, NAT mode, IPS-DB FROZEN từ 2015
   │
   ├─► Cisco Catalyst C9200L (Core T1, 10.0.9.1)
   │      ├─ CBS220 access x3  (auth fail trong tool)
   │      ├─ Draytek PoE      (auth fail trong tool)
   │      ├─ MikroTik CRS328  (FACTORY IP, isolated)
   │      └─ UniFi US-16-150W + UAP x N
   │
   └─► Ruijie RG-NBS (Core T2, 10.0.99.1) ── legacy SSH ssh-rsa SHA-1
          └─ Wifi VLAN20/22/24/26/28 + mgmt 99
```

**Đặc điểm:**

- Hai core L3 **độc lập**, không gộp (quyết định đã chốt trong `ket-luan-vlan-core-2026-06-09.md`).
- Toàn bộ traffic internet đi qua **MikroTik làm WAN aggregator** → **FortiGate làm L4/L7 inspection** → core nội bộ.
- Wifi cấp qua **UniFi controller-managed**, hạ tầng vật lý qua MikroTik CRS328 + UniFi switch.

---

## 3. Phân tích theo 4 trục

### Trục A — Kết nối Internet (4 WAN)

#### A.1 Hiện trạng

MikroTik CCR2004 có 4 đường WAN: NetNam Leaseline, NetNam FTTH, Viettel FTTH, FPT FTTH. Hiện cấu hình **ECMP qua bảng routing chính** — tức RouterOS chia traffic theo hash `src+dst` sẵn có.

#### A.2 Vấn đề

| ID | Vấn đề | Bản chất | Rủi ro |
|---|---|---|---|
| A1 | **Single flow lệch tải** | ECMP hash theo dest → 1 flow Zoom/Teams duy nhất chỉ chiếm 1 WAN; 3 WAN còn lại trống. | User cảm thấy "1 ISP yếu" mặc dù tổng băng thông 4× thừa thãi. |
| A2 | **Không recursive failover** | Khi ISP X down ở layer 3 (gateway còn pingable nhưng upstream chết), RouterOS vẫn forward → mất gói. | Outage cục bộ kéo dài đến khi user báo. |
| A3 | **Không health-probe DNS/HTTP** | Chỉ dựa vào link-up + gateway ping → không phát hiện ISP "đắng" (PMTUD vỡ, DNS hỏng, throttle). | Khó chứng minh chất lượng ISP để khiếu nại SLA. |
| A4 | **NAT 1:1 / DSTNAT camera** chỉ trên Leaseline | Camera 172.16.9.178:554 RTSP DSTNAT từ 119.17.206.186 — phụ thuộc 1 ISP. | Leaseline xuống → mất camera RTSP cho người ngoài. |

#### A.3 Cách tháo gỡ

**Bước 1 — PCC (Per-Connection Classifier)** giải quyết A1:

Đã có plan chi tiết trong `docs/plan-multi-wan-pcc.md` (Option B). Tóm tắt mangle:

```text
# Đánh dấu connection theo PCC
/ip firewall mangle
add chain=prerouting action=mark-connection \
    new-connection-mark=ISP_LL passthrough=yes \
    per-connection-classifier=both-addresses:4/0 \
    in-interface=bridge-lan dst-address-type=!local
add chain=prerouting action=mark-connection \
    new-connection-mark=ISP_NN passthrough=yes \
    per-connection-classifier=both-addresses:4/1 \
    in-interface=bridge-lan dst-address-type=!local
add chain=prerouting action=mark-connection \
    new-connection-mark=ISP_VT passthrough=yes \
    per-connection-classifier=both-addresses:4/2 \
    in-interface=bridge-lan dst-address-type=!local
add chain=prerouting action=mark-connection \
    new-connection-mark=ISP_FPT passthrough=yes \
    per-connection-classifier=both-addresses:4/3 \
    in-interface=bridge-lan dst-address-type=!local

# Mark route từ connection-mark
add chain=prerouting action=mark-routing new-routing-mark=to_LL \
    connection-mark=ISP_LL in-interface=bridge-lan
add chain=prerouting action=mark-routing new-routing-mark=to_NN \
    connection-mark=ISP_NN in-interface=bridge-lan
add chain=prerouting action=mark-routing new-routing-mark=to_VT \
    connection-mark=ISP_VT in-interface=bridge-lan
add chain=prerouting action=mark-routing new-routing-mark=to_FPT \
    connection-mark=ISP_FPT in-interface=bridge-lan
```

**Bước 2 — Route table riêng cho từng ISP** + **recursive next-hop** (giải A2):

```text
/ip route
add dst-address=0.0.0.0/0 gateway=<LL_GW>  routing-mark=to_LL  check-gateway=ping
add dst-address=0.0.0.0/0 gateway=<NN_GW>  routing-mark=to_NN  check-gateway=ping
add dst-address=0.0.0.0/0 gateway=<VT_GW>  routing-mark=to_VT  check-gateway=ping
add dst-address=0.0.0.0/0 gateway=<FPT_GW> routing-mark=to_FPT check-gateway=ping

# Default ECMP fallback nếu route-mark không match
add dst-address=0.0.0.0/0 gateway=<LL_GW>,<NN_GW>,<VT_GW>,<FPT_GW> distance=10
```

**Bước 3 — Netwatch DNS probe** (giải A3):

```text
/tool netwatch
add host=8.8.8.8     interval=10s type=icmp src-address=<LL_WAN_IP>
add host=1.1.1.1     interval=10s type=icmp src-address=<NN_WAN_IP>
add host=208.67.222.222 interval=10s type=icmp src-address=<VT_WAN_IP>
add host=9.9.9.9     interval=10s type=icmp src-address=<FPT_WAN_IP>
# Khi down chạy script disable route-mark tương ứng
```

**Bước 4 — Backup DSTNAT camera trên ISP thứ 2** (giải A4): đăng ký thêm IP public của Viettel FTTH (rẻ hơn Leaseline), duplicate rule DSTNAT, công bố cho khách 2 URL camera.

**Rollback:** mọi rule mới đều có `comment="PCC-PLAN-20260609"` → khi sự cố `/ip firewall mangle remove [find comment="PCC-PLAN-20260609"]`.

**Cửa sổ bảo trì khuyến nghị:** 22:00–23:00 ngày làm việc trong tuần (ít user, kịp rollback trước hôm sau).

---

### Trục B — Định tuyến nội bộ + Switching (L2/L3)

#### B.1 Hiện trạng

- Cisco Core T1 (C9200L IOS XE 17.6.5) chạy VLAN 2–9 + SVI + DHCP pool nội bộ.
- Trunk Gi1/0/1-5 hiện đang `allowed vlan 1-4094`.
- STP: `rapid-pvst` mặc định, **không** root guard / BPDU guard / loop guard.
- VLAN9 (mgmt 10.0.9.0/24) chứa cả admin desktop (10.0.9.64) + switches access + Draytek + sẽ chứa CRS328 sau khi migrate.
- DHCP pool đẩy `dns-server 8.8.8.8` ở tất cả VLAN.
- Ruijie Core T2: chưa audit được, chỉ thấy qua gateway nhưng không trace cấu hình.

#### B.2 Vấn đề

| ID | Vấn đề | Rủi ro |
|---|---|---|
| B1 | **Trunk allow 1-4094** | Khi access port cấu hình sai (vd nhận trunk) → có thể bridge sang VLAN khác (VLAN-hopping). |
| B2 | **STP không hardened** | Switch ảo / AP / endpoint phát BPDU có thể tranh root → STP recalculation lan toàn mạng. |
| B3 | **Admin desktop nằm VLAN9 mgmt** | Workstation bị nhiễm malware = malware có L3 trực tiếp đến tất cả thiết bị mạng. |
| B4 | **DNS pool = 8.8.8.8** | Không block được domain độc hại tập trung; không log query nội bộ; user mất quyền filter. |
| B5 | **Mgmt UniFi nằm chung VLAN7** | Client Wifi cùng broadcast với mgmt AP/Switch. Khả năng abuse / scan. |
| B6 | **Ruijie core T2 blackbox** | Không có visibility cấu hình → không thể phát hiện sai lệch. |
| B7 | **Không có port-security ở access** | Kẻ gian cắm hub vào → có thể tạo nhiều MAC, làm chậm switch hoặc spoofing. |

#### B.3 Cách tháo gỡ

**B1 — Prune VLAN trên trunk:**

```text
interface range Gi1/0/1 - 5
  switchport trunk allowed vlan 2,3,4,5,6,7,8,9
  ! Hoặc chính xác hơn cho từng uplink — chỉ VLAN switch đó cần.
```

**B2 — STP hardening:**

```text
spanning-tree mode rapid-pvst
spanning-tree extend system-id
spanning-tree vlan 2,3,4,5,6,7,8,9 priority 4096    ! Core làm root

! Trên uplink lên các access switch:
interface range Gi1/0/1 - 3
 spanning-tree guard root

! Trên TẤT CẢ access port (host):
interface range Gi1/0/10 - 48
 spanning-tree portfast
 spanning-tree bpduguard enable
 switchport port-security
 switchport port-security maximum 3
 switchport port-security violation restrict
 switchport port-security aging time 5

! Toàn cục:
spanning-tree loopguard default
```

**B3 — Tách admin desktop khỏi VLAN9:**

1. Tạo VLAN 10 = "office" (10.0.13.0/24 hoặc tận dụng VLAN sẵn có cho staff T1).
2. Chuyển 10.0.9.64 sang VLAN office.
3. Thắt `ip access-list extended MGMT_IN` trên SVI VLAN9:
   ```text
   ip access-list extended MGMT_IN
     permit ip any host 10.0.9.1
     permit ip 10.0.13.0 0.0.0.255 any   ! cho phép office subnet truy cập mgmt
     deny   ip any 10.0.9.0 0.0.0.255 log
     permit ip any any
   interface Vlan9
     ip access-group MGMT_IN in
   ```

**B4 — DNS nội bộ:**

- Đặt FortiGate làm primary DNS (đã có DNS proxy). Đẩy về DHCP pool:
  ```text
  ip dhcp pool Wifi
    dns-server 10.0.9.254 8.8.8.8
  ```
  (giả định FortiGate được giao IP nội bộ tương ứng — kiểm tra thực tế).
- Bật DNS filter trên FortiGate cho VLAN6/7/8.

**B5 — Tách mgmt UniFi sang VLAN riêng:**

1. Tạo VLAN 17 = `mgmt-wifi-T1` (172.17.0.0/24).
2. UniFi Controller → Network → System → Override Network → Management VLAN = 17.
3. Adopt lại tất cả AP + UniFi switch trên VLAN 17.
4. Cisco Core: thêm SVI VLAN17 + DHCP pool nhỏ + ACL cho phép Controller / admin.

**B6 — Ruijie core T2:**

- Trước mắt: workaround OpenSSH:
  ```bash
  ssh -oHostKeyAlgorithms=+ssh-rsa \
      -oPubkeyAcceptedAlgorithms=+ssh-rsa \
      admin@10.0.99.1
  ```
- Trung hạn: upgrade RGOS lên version hỗ trợ Ed25519, hoặc dùng Ruijie Cloud có sẵn `cloud-as.ruijienetworks.com` để theo dõi config + alert.
- Dài hạn: cân nhắc thay bằng Cisco / Aruba / FortiSwitch nếu license Ruijie Cloud không khả thi.

**B7 — Port-security:** xem B2 ở trên (đã gộp vào hardening template).

---

### Trục C — Bảo mật (Identity / IPS / Hardening)

#### C.1 Hiện trạng

| Thành phần | Hiện trạng |
|---|---|
| FortiGate IPS-DB | **Stuck `pending_registration=255` từ 2015-12-01** → IPS sensor chạy trên signature 10 năm cũ. |
| FortiGuard license | Hết hoặc chưa active. |
| Web-filter / AV | Có profile nhưng không update database → mất hiệu lực. |
| SNMP | Community `public` mặc định trên FortiGate + MikroTik. |
| Admin account | FortiGate 1 super-admin, không trusted-host; Cisco 1 admin login local. |
| 2FA mgmt | Không có. |
| Telnet | Tắt (tốt). |
| HTTP mgmt | Đã tắt trên LAG_Switch01 (2026-06-09). HTTPS vẫn mở rộng. |
| Backup config | FortiGate có backup tay; MikroTik chưa rõ scheduler; Cisco không có backup tự động. |
| Syslog tập trung | Không có. |

#### C.2 Vấn đề

| ID | Vấn đề | Bản chất | Rủi ro |
|---|---|---|---|
| C1 | **IPS-DB 10 năm cũ** | FortiGuard license không active → engine không pull signature → hiệu lực = 0. | Mọi CVE/exploit sau 2016 đi xuyên qua FortiGate không bị chặn. **Đây là issue nghiêm trọng nhất hiện tại.** |
| C2 | **SNMP `public`** | Community read-only → kẻ trong VLAN9 có thể `snmpwalk` dump interface stats, ARP table, routing. | Cung cấp recon miễn phí. |
| C3 | **Admin không 2FA + 1 user duy nhất** | Mất password = mất hệ thống. | Operational risk + audit risk. |
| C4 | **Mgmt ACL trống** | SSH / HTTPS mở từ mọi VLAN nội bộ. | Compromise endpoint = compromise infra. |
| C5 | **Không syslog tập trung** | Mỗi thiết bị log local; không correlation. | Khi sự cố không có timeline trung tâm để điều tra. |
| C6 | **Backup MikroTik / Cisco không xác nhận** | Không biết có scheduler, không biết file đi đâu. | Mất config = thiết bị brick = downtime dài. |

#### C.3 Cách tháo gỡ

**C1 — IPS-DB FortiGate** (ưu tiên cao nhất):

1. Vào FortiGate → System → FortiGuard → Kiểm tra License status. Nếu "Expired" → liên hệ partner Fortinet (yêu cầu mua/gia hạn FortiGuard Bundle hoặc tối thiểu IPS-only).
2. Sau khi có license key → `execute update-now` → kiểm tra `diagnose autoupdate versions` → IPS-DB phải có `Last Updated` = trong ngày.
3. Verify: `diagnose autoupdate status` → `FDS connection: available`.
4. Bật IPS sensor cho policy WAN→LAN + LAN→WAN.

**C2 — SNMPv3 + ACL:**

FortiGate:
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

MikroTik:
```text
/snmp community
remove [find name=public]
add name=hsb_mon security=authPriv authentication-protocol=SHA1 \
    authentication-password=<strong> encryption-protocol=AES \
    encryption-password=<strong> addresses=10.0.9.10/32
/snmp set enabled=yes trap-version=3 trap-community=hsb_mon
```

**C3 — Tách quyền + 2FA:**

- Tạo user theo người (admin_hieubt, admin_xx) thay vì shared `admin`.
- Bật FortiGate 2FA qua FortiToken Mobile (free 2 token) hoặc TOTP.
- Cisco: cấu hình AAA RADIUS đến FreeRADIUS / Windows NPS có MFA upstream.

**C4 — Trusted-host / Mgmt ACL:**

FortiGate:
```text
config system admin
  edit "admin_hieubt"
    set trusthost1 10.0.13.0 255.255.255.0   ! office subnet sau khi tách
    set trusthost2 10.0.9.0 255.255.255.0    ! mgmt
  next
end
```

MikroTik:
```text
/user set admin address=10.0.13.0/24,10.0.9.0/24
/ip service set ssh address=10.0.13.0/24,10.0.9.0/24
/ip service set winbox address=10.0.13.0/24,10.0.9.0/24
/ip service disable api,api-ssl,ftp,telnet
```

Cisco:
```text
ip access-list standard MGMT_SRC
  permit 10.0.13.0 0.0.0.255
  permit 10.0.9.0 0.0.0.255
line vty 0 15
  access-class MGMT_SRC in
  transport input ssh
```

**C5 — Syslog tập trung:**

- Dựng VM Ubuntu trong VLAN9 chạy `rsyslog` + `Promtail+Loki+Grafana` (nhẹ, miễn phí) hoặc `Graylog`.
- FortiGate:
  ```text
  config log syslogd setting
    set status enable
    set server 10.0.9.10
    set port 514
    set facility local7
    set format default
  end
  ```
- MikroTik:
  ```text
  /system logging action add name=hsb-syslog target=remote remote=10.0.9.10
  /system logging add topics=info,!debug action=hsb-syslog
  /system logging add topics=warning,error,critical action=hsb-syslog
  ```
- Cisco:
  ```text
  logging host 10.0.9.10 transport udp port 514
  logging trap informational
  service timestamps log datetime msec localtime show-timezone
  ```

**C6 — Backup tự động:**

MikroTik scheduler (xác nhận có chưa, nếu không có thì tạo):
```text
/system scheduler add name=daily-export interval=1d start-time=02:00 \
  on-event="/export file=auto-(\$(/system clock get date))"
/system scheduler add name=daily-backup interval=1d start-time=02:05 \
  on-event="/system backup save name=auto-(\$(/system clock get date))"
```
Sau đó cron task trên máy syslog server `sftp` về `/backups/router-mikrotic/` lúc 02:30.

Cisco IOS XE Smart Save (Kron):
```text
kron policy-list BACKUP-DAILY
  cli show running-config | redirect tftp://10.0.9.10/cisco-core-$(hostname)-$(date).cfg
kron occurrence DAILY at 02:00 recurring
  policy-list BACKUP-DAILY
```

FortiGate: dùng `execute backup config tftp <file> 10.0.9.10` qua FortiGate auto-script hoặc API `monitor/system/config/backup`.

---

### Trục D — Khả năng vận hành (Operability)

#### D.1 Hiện trạng

- Tool: `scripts/netconn.py` (paramiko) audit được 3/13 thiết bị (DEV1, 2, 3).
- 10/13 thiết bị không vào được qua tool vì:
  - 6 thiết bị (DEV4/5/6/8/11/12/13) auth fail — password không khớp.
  - 1 thiết bị (DEV9 Ruijie) chỉ offer ssh-rsa SHA-1.
  - 1 thiết bị (DEV10 CRS328) ở factory IP, không reach.
  - 1 thiết bị (DEV7 UniFi unknown) chưa biết model.
- Không có dashboard tổng (chỉ FortiGate GUI riêng + UniFi Controller riêng + Cisco CLI riêng).
- Tài liệu: rải rác trong `docs/`, không có chỉ mục duy nhất.
- Không có inventory đồng bộ giữa file `.netdevices.env` và thực tế thiết bị (DEV7 mới thêm 2026-06-09).

#### D.2 Vấn đề

| ID | Vấn đề | Rủi ro |
|---|---|---|
| D1 | **Mất khả năng audit 77% thiết bị** | Trôi cấu hình + drift không phát hiện. |
| D2 | **Không monitoring chủ động** | Sự cố do user báo, không do system báo. |
| D3 | **Tài liệu phân tán** | Người mới khó onboard. |
| D4 | **Một mình IT Manager nắm hệ thống** | Bus-factor = 1 → người nghỉ = hệ thống mù. |

#### D.3 Cách tháo gỡ

**D1 — Khôi phục audit access:**

1. Reset password CBS220 qua console (giữ cable RJ45→USB sẵn). Password mới đưa vào `.netdevices.env` theo template.
2. Draytek: vào Web UI bằng cred riêng (có thể chỉ có trong sổ tay cũ), enable SSH + set cred khớp `.netdevices.env`.
3. CRS328: cắm laptop vào port của switch, đặt IP `192.168.88.10/24`, vào Winbox MAC-mode, đổi sang VLAN9 + cred chuẩn.
4. UniFi devices: trong UniFi Controller → Settings → System → Device Authentication → set SSH username/password chung.
5. Ruijie: viết wrapper OpenSSH cho `netconn.py`:
   ```python
   if dev_type == "ruijie":
       cmd = ["ssh", "-oHostKeyAlgorithms=+ssh-rsa",
              "-oPubkeyAcceptedAlgorithms=+ssh-rsa",
              "-oStrictHostKeyChecking=no",
              f"{user}@{host}"]
       # pipe password qua sshpass hoặc dùng key-based
   ```

**D2 — Monitoring chủ động:**

Stack tối giản, miễn phí, đặt trên VM Ubuntu trong VLAN9:

- **Uptime Kuma** (Docker, 5 phút setup) — monitor 13 IP + gateway 4 ISP + portal nội bộ.
- **Prometheus + SNMP exporter + Grafana** — thu interface counter qua SNMPv3 (sau khi C2 done).
- **Loki + Promtail** — gom syslog.
- **Alertmanager** → Telegram bot hoặc email.

Mức báo động:
- WAN gateway down > 30s → ⚠ Telegram.
- FortiGate CPU > 80% / mem > 80% > 5 phút → ⚠.
- Interface counter discard > 0.1% packet → 🟡.
- Backup config không xuất hiện trong 25h → 🟠.

**D3 — Tài liệu tập trung:**

Tạo `docs/INDEX.md` liệt kê tất cả file + ngắn gọn 1 dòng mô tả. Mỗi tài liệu mới phải có entry. Reference cho các file đã có:

```markdown
# Index — docs/
- bao-cao-ra-soat-mang-noi-bo-2026-06-05.md — Báo cáo audit gốc.
- phan-tich-vlan-core-2026-06-09.md — So sánh 2 core L3.
- ket-luan-vlan-core-2026-06-09.md — Quyết định KHÔNG gộp.
- optimization-router-mikrotic.md — Tracker tối ưu MikroTik.
- plan-multi-wan-pcc.md — Kế hoạch PCC.
- quet-management-toi-uu-low-risk-2026-06-09.md — Log thay đổi low-risk.
- ban-giao-mang-hsb-2026-06-09.md — Tài liệu bàn giao.
- phan-tich-hien-trang-mang-hsb-2026-06-09.md — (file này).
```

**D4 — Giảm bus-factor:**

- Chia sẻ tài liệu (markdown + PDF) cho ít nhất 1 đồng nghiệp + ban lãnh đạo.
- Đóng gói cred vào KeePass / Bitwarden chia sẻ team (không lưu plaintext trong git).
- Lập SOP cho 5 incident phổ biến: WAN down, switch reboot, AP mất adopt, FortiGate full session, camera RTSP fail.

---

## 4. Ma trận ưu tiên xử lý

Xếp theo trục **mức độ rủi ro × độ khó triển khai**:

| Hạng mục | Rủi ro | Khó | Khi nào | Trục |
|---|---|---|---|---|
| C1 — Gia hạn FortiGuard / unlock IPS-DB | 🔴 Cao | 🟢 Thấp (mua license) | Tuần này | C |
| A1 — Áp PCC cho MikroTik | 🟠 Trung | 🟡 Trung | Tuần sau, maint 22:00 | A |
| D1 — Khôi phục SSH các access switch | 🟠 Trung | 🟡 Trung (cần console) | Tuần sau | D |
| B2 — STP hardening + port-security | 🟠 Trung | 🟢 Thấp | 2 tuần | B |
| B1 — Prune VLAN trên trunk | 🟠 Trung | 🟢 Thấp | 2 tuần | B |
| C2 — SNMPv3 + ACL | 🟠 Trung | 🟢 Thấp | 2 tuần | C |
| B9 — DEV10 CRS328 vào VLAN mgmt | 🟠 Trung | 🟡 Trung (cần laptop tại chỗ) | 2 tuần | B |
| C4 — Trusted-host mgmt ACL | 🟠 Trung | 🟢 Thấp | 2 tuần | C |
| A2 — Recursive failover | 🟠 Trung | 🟡 Trung | 3 tuần | A |
| D2 — Monitoring + Uptime Kuma | 🟡 Thấp | 🟡 Trung (cần VM) | 1 tháng | D |
| C5 — Syslog tập trung | 🟡 Thấp | 🟡 Trung | 1 tháng | C |
| C6 — Backup tự động | 🟡 Thấp | 🟢 Thấp | 1 tháng | C |
| B3 — Tách admin desktop khỏi VLAN9 | 🟡 Thấp | 🟡 Trung (cần re-IP user) | 1–2 tháng | B |
| B4 — DNS pool nội bộ | 🟡 Thấp | 🟢 Thấp | 1–2 tháng | B |
| B5 — Tách mgmt UniFi | 🟡 Thấp | 🟠 Cao (re-adopt) | 2–3 tháng | B |
| B6 — Ruijie modernize / replace | 🟡 Thấp | 🔴 Cao (CAPEX) | 6 tháng | B |
| C3 — 2FA + per-user admin | 🟡 Thấp | 🟠 Cao (cần RADIUS) | 6 tháng | C |
| D4 — SOP + KeePass team | 🟡 Thấp | 🟢 Thấp | 1 tháng | D |

---

## 5. Checklist kiểm thử sau khi triển khai

**Sau C1 (IPS-DB):**
- [ ] `diagnose autoupdate versions | grep IPS` → ngày update = hôm nay.
- [ ] Truy cập trang test EICAR / AMTSO → bị block.

**Sau A1 (PCC):**
- [ ] Từ 1 client mở 4 connection cùng dest đa dạng → MikroTik connection table chia đều 4 ISP.
- [ ] Speedtest đa server (Speedtest.net các thành phố khác nhau) → tổng bandwidth ≈ tổng 4 WAN.
- [ ] Rút cáp 1 ISP → traffic chuyển sang ISP còn lại trong < 5s (do `check-gateway=ping`).

**Sau B2 (STP):**
- [ ] Cắm switch phụ vào access port → port chuyển sang `err-disabled` (BPDU guard).
- [ ] `show spanning-tree root` → root = Cisco core ở mọi VLAN.

**Sau B1 (Prune):**
- [ ] `show interfaces trunk` → "Vlans allowed and active" chỉ liệt kê VLAN cần thiết.

**Sau C2 (SNMPv3):**
- [ ] `snmpwalk -v2c -c public 10.0.9.1` từ máy bất kỳ → timeout / no response.
- [ ] `snmpwalk -v3 -u hsb_mon -l authPriv …` từ 10.0.9.10 → trả về.

**Sau C5 (Syslog):**
- [ ] Tạo failed login → thấy log trên server tập trung trong < 5s.

**Sau C6 (Backup):**
- [ ] `ls -lh backups/router-mikrotic/auto-*` xuất hiện file mới hôm nay.
- [ ] Restore thử trên GNS3 / hardware lab → chạy được.

---

## 6. Phụ lục — Cần thông tin/quyết định từ ban lãnh đạo

1. **Ngân sách FortiGuard license** (mức Bundle vs IPS-only — khác nhau ~3-5×). Đây là chốt chặn của C1.
2. **VM nội bộ cho monitoring** (4 vCPU / 8 GB RAM / 100 GB SSD) — đặt ở Tòa 1 hay Tòa 2.
3. **Cửa sổ bảo trì hằng tuần chính thức** — đề xuất Thứ Ba 22:00–23:00.
4. **Quyết định Ruijie core T2**: gia hạn license Ruijie Cloud (~rẻ) hay đổi sang FortiSwitch / Cisco (CAPEX cao nhưng đồng bộ stack).
5. **Người backup admin** — chia sẻ cred + onboarding ai.

---

**Hết tài liệu — 2026-06-09.**
