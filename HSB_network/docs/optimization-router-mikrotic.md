# Optimization Tracker — Router MikroTik CCR2004

**Device:** `DEV2` — MikroTik CCR2004-16G-2S+ — RouterOS 7.15.2
**IP:** 192.168.100.1 (bond-to-fw, point-to-point với Fortigate 192.168.100.2)
**Role:** Edge router thuần — NAT + multi-WAN routing. KHÔNG host service end-user (no DHCP/DNS/VLAN/VPN/Hotspot).
**Audit lần đầu:** 2026-06-04
**Backup pre-audit:** `backups/router-mikrotic/pre-20260604-135705.{rsc,backup}`

## Legend

| Ký hiệu | Trạng thái |
|---|---|
| ✅ | Đã làm xong |
| 🟡 | Đang làm / đợi confirm |
| ⚪ | Chưa làm |
| ⛔ | Quyết định không làm (kèm lý do) |

## Severity

- 🔴 **Critical** — security/availability nghiêm trọng
- 🟠 **High** — nên fix sớm
- 🟡 **Medium** — tối ưu, không cấp bách
- 🟢 **Low** — nice-to-have

---

## ✅ #1 — Firewall input chain (DONE 2026-06-04 14:01)

**Severity:** 🔴 Critical
**Status:** ✅ Applied
**Backup:** pre `pre-20260604-135705.*` / post `post-20260604-140112.*`

**Problem:** Router không có rule input chain → SSH/WinBox/mọi service phơi ra cho bất kỳ ai chạm được tới IP router.

**Applied:**
```routeros
/ip firewall address-list
add list=mgmt-allow address=192.168.100.0/30 comment="from FW"
add list=mgmt-allow address=10.0.0.0/16     comment="LAN trust"

/ip firewall filter
add chain=input action=accept connection-state=established,related comment=est+rel
add chain=input action=drop   connection-state=invalid               comment=invalid
add chain=input action=accept protocol=icmp limit=10,5:packet        comment="icmp limited"
add chain=input action=accept src-address-list=mgmt-allow            comment=mgmt-allow
add chain=input action=drop                                          comment=DROP-ALL
```

**Verified:** SSH từ 10.0.2.198 OK, WinBox 10.0.9.64 session unaffected, DROP-ALL block 214 pkt/phút noise.

---

## ✅ #2 — Restrict SSH/WinBox theo source IP (service layer) (DONE 2026-06-04 14:26)

**Severity:** 🟠 High
**Status:** ✅ Applied
**Backup:** pre `pre-20260604-142611.*` / post `post-20260604-142616.*`

**Problem:** Hiện `/ip service ssh` và `winbox` đều `address=""` (mọi IP). Firewall input đã chặn nhưng defense-in-depth nên siết tiếp ở service layer.

**Plan:**
```routeros
/ip service set ssh    address=192.168.100.0/30,10.0.0.0/16
/ip service set winbox address=192.168.100.0/30,10.0.0.0/16
```

**Pre-check:** giống Phase 1 — backup + verify source IP của tất cả admin có trong range.

---

## ✅ #3 — Tắt `bandwidth-server` (DONE 2026-06-04 14:26)

**Severity:** 🟡 Medium
**Status:** ✅ Applied
**Backup:** pre `pre-20260604-142611.*` / post `post-20260604-142616.*`

**Problem:** `/tool bandwidth-server enabled=yes` — service không dùng, mở attack surface.

**Plan:**
```routeros
/tool bandwidth-server set enabled=no
```

---

## ✅ #4 — Bật NTP client (DONE 2026-06-04 14:26)

**Severity:** 🟡 Medium
**Status:** ✅ Applied — synced với `vn.pool.ntp.org` stratum 2, offset 0.55ms
**Backup:** pre `pre-20260604-142611.*` / post `post-20260604-142616.*`

**Problem:** `/system ntp client enabled=no` — clock chỉ đúng nhờ time-zone-autodetect, không có nguồn sync → log/cert/schedule sẽ drift theo thời gian.

**Plan:**
```routeros
/system ntp client set enabled=yes servers=time.google.com,vn.pool.ntp.org
```

---

## ⚪ #5 — Multi-WAN routing rà soát

**Severity:** 🔴 Critical (ảnh hưởng end-user)
**Status:** ⚪ Pending — **CẦN PLANNING KỸ + CỬA SỔ BẢO TRÌ**
**Risk to end-user:** **CAO** — sai có thể đứt Internet toàn trường

**Problem hiện tại:**
- 4 default route distance=1 ECMP+:
  - `pppoe-out2` (Viettel 27.72.89.8)
  - `pppoe-out3` (FPT 42.119.154.42)
  - `119.17.206.185` via Leaseline NetNam
  - `101.96.122.129` via FTTH NetNam
- Mangle rỗng → không có PCC/source-mark → kernel ECMP per-flow hash random
- 4 routing tables defined (`DiNetNam`, `FTTH_NETNAM`, `to_pppoe2`) nhưng KHÔNG có mangle rule nào dùng → dead config
- Hậu quả: 1 session HTTPS có thể đi qua 4 NAT khác nhau → reset connection, lag, VoIP/VPN/streaming bất ổn

**Hai hướng giải:**

### Option A — Failover (1 ISP chính + dự phòng)
- Chọn 1 ISP làm primary (vd Leaseline NetNam vì ổn định + có IP tĩnh)
- 3 ISP còn lại distance lớn hơn + `check-gateway=ping`
- Đơn giản, ổn định, không cần mangle
- Bandwidth = 1 ISP

### Option B — Load-balance PCC theo src-address
- Phân bổ user/subnet theo ISP qua mangle `per-connection-classifier`
- Mỗi user "dính" 1 ISP cho cả session → không reset
- Có thể tận dụng tổng bandwidth
- Phức tạp hơn, cần test kỹ, mỗi lần thay đổi cần connection flush

**Pre-work:**
- Lấy thông tin từng ISP: SLA, bandwidth, ưu tiên
- Quyết định Option A hay B
- Chuẩn bị plan rollback (backup .backup file đủ rollback)
- Chốt cửa sổ bảo trì (ngoài giờ học)

---

## ⚪ #6 — Tối ưu content filter (Sinhvien)

**Severity:** 🟢 Low (filter hiện đang không hiệu quả nhưng cũng không gây hại)
**Status:** ⚪ Pending

**Problem:**
1. 6 rule hardcode subnet `10.0.10.0/23` + `10.0.12.0/23` nhưng router đã có address-list `Sinhvien` chứa 4 subnet (`10.0.10.0/23`, `10.0.12.0/23`, `10.0.22.0/23`, `10.0.24.0/23`, `10.0.26.0/23`) → 3 subnet sinh viên còn lại KHÔNG bị filter (lỗ hổng chính sách).
2. `content=facebook/tiktok/phim` match plaintext HTTP only — Facebook/TikTok dùng HTTPS 100% → **rule không bao giờ trigger**, vô tác dụng.

**Plan đề xuất:**
- Refactor: 6 rule → 3 rule `src-address-list=Sinhvien`.
- Thay `content=` bằng:
  - `tls-host=*.facebook.com`, `tls-host=*.tiktok.com` (Layer-7 SNI match — vẫn match được HTTPS pre-encryption)
  - Hoặc DNS-based: tạo address-list từ DNS lookup của fbcdn.net, ttcdn.com → drop dst-address-list.
- Cảnh báo: TLS SNI có thể bypass bằng ECH (Encrypted Client Hello) khi browser bật → giải pháp dài hạn là DNS filter (Pi-hole/AdGuard/NextDNS ở FW).

**Pre-check:** confirm với BGH chính sách filter có phải áp cho TẤT CẢ subnet `Sinhvien` không, hay chỉ 2 subnet hiện tại có chủ ý.

---

## ⚪ #7 — Remote syslog

**Severity:** 🟡 Medium
**Status:** ⚪ Pending

**Problem:** `/system logging` chỉ có action `memory` + `echo`. Sau reboot mất hết log. Log đã thấy `router rebooted without proper shutdown` (15/05) — không có forensic.

**Plan:**
```routeros
/system logging action add name=remote target=remote remote=<syslog-server-ip>
/system logging add topics=info,!debug    action=remote
/system logging add topics=error,warning,critical action=remote
```

**Pre-work:** quyết định syslog server (Graylog/Wazuh/rsyslog trên 1 VM nội bộ?). Nếu chưa có, để pending.

---

## ⚪ #8 — Thêm read-only user

**Severity:** 🟡 Medium
**Status:** ⚪ Pending

**Problem:** Chỉ có 1 user `admin` group=full. Mọi audit/script đều dùng credential admin → log không phân biệt được tác vụ.

**Plan:**
```routeros
/user group add name=readonly policy=read,test,winbox,api,ssh
/user add name=audit group=readonly password=<random> address=192.168.100.0/30,10.0.0.0/16 comment="audit/script account"
```

**Pre-work:** chốt password storage (vault hay sửa `.netdevices.env` thêm DEV2_AUDIT_*).

---

## ⚪ #9 — Cập nhật RouterOS

**Severity:** 🟡 Medium
**Status:** ⚪ Pending

**Problem:** Đang chạy `7.15.2` (build 2024-06-26). Đã có patch security/bugfix mới hơn trong nhánh 7.15.x.

**Plan:**
1. `/system package update check-for-updates channel=stable`
2. Đọc changelog từ MikroTik.com — tránh upgrade nếu có regression.
3. **Lên cửa sổ bảo trì** (reboot ~5 phút mất Internet toàn trường).
4. Backup .backup trước khi upgrade.
5. `/system package update install`.
6. Verify sau reboot.

**Pre-work:** cửa sổ bảo trì + xem có RouterBoot firmware cũng cần update không (`/system routerboard print`).

---

## 🟡 #10 — Dọn dead config (PARTIAL 2026-06-04 14:26)

**Severity:** 🟢 Low
**Status:** 🟡 Partial — đã xoá NAT disabled, còn routing tables + IP pools

**Done:**
- ✅ NAT rule disabled (`pppoe-out2 srcnat`) đã xóa

**Còn:**
- Routing tables `DiNetNam`, `FTTH_NETNAM`, `to_pppoe2` — giữ để dùng khi làm #5 multi-WAN
- IP pool `dhcp_pool0`, `dhcp_pool1` — kiểm tra với FW trước khi xóa

---

## ⚪ #11 — DNS tăng cường

**Severity:** 🟢 Low
**Status:** ⚪ Pending

**Problem:** DNS dùng `8.8.8.8, 8.8.4.4` plaintext.

**Plan:**
```routeros
/ip dns set use-doh-server=https://dns.google/dns-query verify-doh-cert=yes
```

**Cảnh báo:** chỉ ảnh hưởng DNS query do ROUTER tự phát. End-user DNS đi qua Fortigate. Tác động thấp.

---

## ✅ #12 — `mac-server` siết theo interface (DONE 2026-06-04 14:26)

**Severity:** 🟢 Low
**Status:** ✅ Applied — `mac-server` + `mac-winbox` chỉ chạy trên `interface list=mgmt` (hiện chứa `bond-to-fw`)
**Note:** Nếu sau này cần emergency direct-cable WinBox vào ether port khác, thêm interface vào list `mgmt`
**Backup:** pre `pre-20260604-142611.*` / post `post-20260604-142616.*`

**Problem:** `/tool mac-server allowed-interface-list=all` + `mac-winbox=all` → MAC-Telnet/MAC-WinBox bật trên tất cả interface (kể cả ether-WAN).

**Plan:**
```routeros
/interface list add name=mgmt
/interface list member add list=mgmt interface=bond-to-fw
/tool mac-server set allowed-interface-list=mgmt
/tool mac-server mac-winbox set allowed-interface-list=mgmt
```

---

## ⚪ #13 — UPS (informational)

**Severity:** 🟡 Medium
**Status:** ⛔ Hardware/non-config — out of scope script

Log `2026-05-15 system,error,critical router rebooted without proper shutdown, probably power outage` → router đã reboot do mất điện. Nên có UPS cho rack mạng.

---

## Roadmap đề xuất

**Đợt 1 — Quick wins, no end-user impact:** ✅ HOÀN TẤT 2026-06-04
- ✅ #1 firewall input
- ✅ #2 restrict ssh/winbox service
- ✅ #3 tắt bandwidth-server
- ✅ #4 bật NTP client
- 🟡 #10 dọn NAT rule disabled (NAT done, dead routing tables still pending — chờ #5)
- ✅ #12 mac-server siết interface

**Đợt 2 — Cần planning + cửa sổ bảo trì:**
- ⚪ #5 multi-WAN routing
- ⚪ #9 RouterOS update

**Đợt 3 — Cần stakeholder confirm:**
- ⚪ #6 content filter (chốt với BGH)
- ⚪ #7 syslog (chốt server)
- ⚪ #8 audit user (chốt password storage)

**Đợt 4 — Nice-to-have:**
- ⚪ #11 DoH
- ⚪ #13 UPS (hardware)

---

## Workflow áp dụng mỗi item

Theo `CLAUDE.md`:
1. **Backup pre-{timestamp}** → SFTP về `backups/router-mikrotic/`
2. Verify size > 0
3. Áp dụng change (kèm kill-switch nếu có risk lock-out)
4. Verify từ session mới
5. **Backup post-{timestamp}**
6. Diff `pre.rsc` vs `post.rsc` để xác nhận chỉ thay đổi đúng phạm vi
7. Update file này: chuyển status ⚪ → ✅, thêm timestamp + backup ref

---

## File này được cập nhật khi nào

- Sau mỗi item ✅: update status + backup ref
- Khi phát hiện vấn đề mới: thêm item ở severity tương ứng
- Khi quyết định không làm: chuyển ⛔ + ghi rõ lý do
- Trước mỗi đợt: review lại priority theo trạng thái mạng thật
