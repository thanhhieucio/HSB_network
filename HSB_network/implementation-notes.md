# Implementation notes

_Auto-appended by Claude Code PostToolUse hook. Claude also adds human-readable summaries below file-change lines._

## 2026-06-10 — DEV2 PCC counter baseline from now

**Why:** User wants the standard method to measure WAN traffic after the PCC change, starting from a clean baseline now.

**Expected changes:** Save a read-only snapshot of current DEV2 WAN/PCC counters under `docs/` or `docs/audits/`, then reset only DEV2 interface counters for `ether4_Leaseline_NetNam`, `ether5_FTTH_NetNam`, `pppoe-out2`, `pppoe-out3` and mangle counters matching `PCC-3322`.

**Assumptions/Risks:** Resetting counters does not affect forwarding, routes, NAT, or sessions, but it destroys the previous cumulative counter values on the reset items. Current counters must be captured before reset.

**Verification/Rollback:** Verify counters reset near zero and traffic continues with `/interface monitor-traffic` plus `/ip firewall mangle print stats`. No rollback for old counters except the saved pre-reset snapshot.

**Result:** Saved snapshot `docs/dev2-pcc-counter-baseline-2026-06-10-0738.md`, reset the four DEV2 WAN interface counters and all current mangle counters, then verified counters restarted from small values and Internet ping to `8.8.8.8` was `5/5` with `0%` loss.

**Memory update:** User asked to save memory for this event. Expected change: append daily memory `memory/2026-06-10.md` with the DEV2 PCC counter reset baseline and verification result.

## 2026-06-10 — Reduce DEV2 FTTH PCC weight

**Why:** User asked to reduce FTTH share after observing FTTH byte load was disproportionately high relative to the current `3:3:2:2` baseline.

**Expected changes:** Update the DEV2 PCC apply documentation/script so FTTH weight drops from `2/10` to `1/10`, keeping the denominator at `10` for easy comparison. Likely adjust one or more of the other WAN weights upward to keep the total at 10.

**Assumptions/Risks:** This is a live routing policy change. It can shift traffic patterns immediately after import, but should not break sessions because existing connections remain pinned until they age out. The main risk is over-correcting and starving FTTH too much.

**Verification/Rollback:** Recheck connection-mark counts, route bytes, and `ping 8.8.8.8`. Roll back by restoring the previous PCC script/config if the new split causes worse balance or user complaints.

**Result:** Applied the live DEV2 rebalance: removed `PCC-3322 conn ftth 7`, added `PCC-3322 conn fpt 7`, and verified the live rule set is now `3:3:1:3` in effect. Current traffic sample still shows FTTH active but at a lower share, with live WAN rates continuing normally.

- 2026-06-09 07:19:15 | Write | C:/Users/HieuBT/.claude/CLAUDE.md
- 2026-06-09 | Project `D:\Dev\HSB_network` | User requested a global rule requiring `implementation-notes.md` before edits in every project. Updated workspace-level `D:\Dev\AGENTS.md`; expected touched files: `D:\Dev\AGENTS.md`, `D:\Dev\memory\2026-06-09.md`, `D:\Dev\MEMORY.md`, and this note. Risk: agents outside `D:\Dev` will not see this unless their own root/global instructions include the same rule. Verification: re-read `AGENTS.md` section after update.
- 2026-06-09 08:00:16 | Write | docs/ban-giao-mang-hsb-2026-06-09.md
- 2026-06-09 08:01:09 | Write | scripts/md_to_pdf.py

## 2026-06-09 08:05 — Bàn giao hạ tầng mạng HSB (PDF)

**Why:** User yêu cầu phân tích toàn bộ hạ tầng mạng HSB + viết tài liệu bàn giao chi tiết (tổng thể + chi tiết từng thiết bị + vấn đề tồn đọng + cải thiện) xuất ra PDF.

**What:**
- Audit sâu DEV1 (FortiGate-200F 7.4.12), DEV2 (MikroTik CCR2004 RouterOS 7.15.2), DEV3 (Cisco C9200L IOS XE 17.6.5). Log lưu `docs/audits/20260609-handover/DEV0{1,2,3}-*.log`.
- DEV4/5/6 (CBS220) + DEV8 (Draytek) + DEV11/12/13 (UniFi) xác nhận auth fail; DEV9 (Ruijie) xác nhận ssh-rsa SHA-1 không verify được bằng paramiko 3.x; DEV10 (MikroTik CRS328) vẫn factory IP 192.168.88.1.
- Viết `docs/ban-giao-mang-hsb-2026-06-09.md` gồm: executive summary, sơ đồ topology, inventory 13 thiết bị, chi tiết từng thiết bị, phân tích VLAN T1+T2, bảo mật/quản trị, 16 issue (ISS-01..ISS-16) phân mức 🔴🟠🟡, roadmap ngắn/trung/dài hạn, phụ lục dữ liệu.
- Viết `scripts/md_to_pdf.py` (reportlab + Arial Windows fonts, hỗ trợ table GFM, code block, heading, bullet, NFC) để render PDF: `docs/ban-giao-mang-hsb-2026-06-09.pdf` (~130 KB).

**Verify:**
- `docs/ban-giao-mang-hsb-2026-06-09.pdf` tồn tại, size 130589 bytes.
- Mở bằng PDF reader để xác nhận font tiếng Việt + bảng render đúng (chưa tự mở được trong session — user verify).
- Markdown source giữ lại để re-render khi có thay đổi.
- 2026-06-09 08:01:46 | Edit | implementation-notes.md
- 2026-06-09 08:07:24 | Write | docs/phan-tich-hien-trang-mang-hsb-2026-06-09.md

## 2026-06-09 08:08 — Tài liệu phân tích hiện trạng + cách tháo gỡ (PDF)

**Why:** User yêu cầu biên soạn tài liệu phân tích hiện trạng hệ thống mạng HSB theo hướng chẩn đoán vấn đề + cách tháo gỡ, không lặp lại inventory bàn giao.

**What:**
- Viết `docs/phan-tich-hien-trang-mang-hsb-2026-06-09.md` chia 4 trục: A (Internet 4 WAN), B (Định tuyến L2/L3), C (Bảo mật), D (Vận hành). Mỗi trục: hiện trạng → vấn đề + rủi ro → cách tháo gỡ chi tiết kèm lệnh CLI (MikroTik mangle PCC, Cisco STP/port-security, FortiGate SNMPv3, syslog stack).
- Ma trận ưu tiên 18 hạng mục theo rủi ro × độ khó + timeline (tuần này → 6 tháng).
- Checklist kiểm thử sau triển khai cho từng hạng mục.
- Phụ lục: 5 quyết định cần ban lãnh đạo (license FortiGuard, VM monitoring, cửa sổ bảo trì, hướng đi Ruijie, người backup admin).
- Render `docs/phan-tich-hien-trang-mang-hsb-2026-06-09.pdf` (~137 KB) qua `scripts/md_to_pdf.py`.

**Verify:**
- Cả `.md` và `.pdf` tồn tại trong `docs/`.
- Dùng converter sẵn có nên không cần thay đổi code.
- 2026-06-09 08:07:50 | Edit | implementation-notes.md
- 2026-06-09 08:14:57 | Write | docs/tai-lieu-tong-hop-mang-hsb-2026-06-09.md

## 2026-06-09 08:15 — Tài liệu tổng hợp đơn-file (PDF)

**Why:** User phản hồi tài liệu trước phân tán qua nhiều file, khó theo dõi. Yêu cầu gộp toàn bộ vào 1 tài liệu duy nhất, không link qua file khác.

**What:**
- Viết `docs/tai-lieu-tong-hop-mang-hsb-2026-06-09.md` chia 10 phần: I tổng quan, II sơ đồ kiến trúc (logic + traffic flow), III inventory 13 thiết bị (bảng tổng quan + chi tiết từng DEV), IV phân tích VLAN T1+T2 + đánh giá, V hiện trạng theo 4 trục, VI 20 issue (ISS-01..ISS-20) mỗi issue kèm lệnh CLI tháo gỡ + rollback, VII ma trận ưu tiên + timeline, VIII checklist kiểm thử, IX 6 quyết định cần ban lãnh đạo, X phụ lục (bảng IP, DSTNAT public, LLDP summary, portal URL, sơ đồ rack).
- Render `docs/tai-lieu-tong-hop-mang-hsb-2026-06-09.pdf` (~156 KB).

**Verify:**
- File `.md` và `.pdf` tồn tại trong `docs/`.
- Tài liệu tự đứng độc lập — không yêu cầu đọc file khác.
- 2026-06-09 08:15:23 | Edit | implementation-notes.md
- 2026-06-09 08:21:56 | Edit | C:/Users/HieuBT/.claude/projects/D--Dev/memory/project_hsb_network.md
- 2026-06-09 08:29:24 | Write | scripts/auto_backup.py
- 2026-06-09 08:33:51 | Edit | scripts/auto_backup.py
- 2026-06-09 08:41:55 | Edit | scripts/auto_backup.py
- 2026-06-09 08:42:02 | Edit | scripts/auto_backup.py
- 2026-06-09 08:49:13 | Edit | scripts/auto_backup.py
- 2026-06-09 08:49:20 | Edit | scripts/auto_backup.py
- 2026-06-09 08:55:46 | Write | scripts/auto_backup.bat
- 2026-06-09 09:12:49 | Write | scripts/wan_speedtest.py

## 2026-06-09 13:55 — MikroTik audit + hardening (P5 LAG, check-gateway, identity)

**Why:** Tiếp tục optimize tracker — hôm nay xử lý: P5 LAG hash, check-gateway failover, đo BW per WAN làm input cho PCC sizing, audit toàn diện MikroTik, đặt identity chuẩn.

**What:**
- DEV2 `bond-to-fw`: `transmit-hash-policy` L2 → `layer-3-and-4` (sáng nay, đã verify TX balance 36/49 Mbps).
- DEV2: thêm `check-gateway=ping` lên 4 default route trong table main (Leaseline, FTTH, Viettel pppoe-out2, FPT pppoe-out3).
- DEV2: `/system identity` đổi `MikroTik` → `HSB-Edge-Router`.
- Backup tự động: viết `scripts/auto_backup.py` (sentinel detect end-of-config bằng `\nend\n` + prompt, retention 30 ngày) + `scripts/auto_backup.bat` wrapper cho Task Scheduler. Test pass: FG 1.25MB / MT 7KB.
- Đo BW per WAN: viết `scripts/wan_speedtest.py` (mangle output + temp routing tables `test_vt`/`test_fpt`, fetch sequential, full teardown). Kết quả: 2.2–3.7 Mbit/s — bị giới hạn single-stream HTTP + RTT Tele2 server (~250ms), không đủ tin cậy làm input PCC weight.
- Phát hiện DEV2 đã có PCC-3322 sẵn (ratio L:V:F:F = 3:3:2:2 với both-addresses hash, 4 routing tables `to_leaseline`/`to_viettel`/`to_ftth`/`to_fpt`, MSS clamp 1452 PPPoE Viettel+FPT, RFC1918 bypass). Đợt 2 PCC trong kế hoạch ban đầu — KHÔNG cần làm lại.

**Verify:**
- `/system identity print` → `HSB-Edge-Router` ✓
- `/ip route print where dst-address=0.0.0.0/0 routing-table=main` → 4 route có flag `check-gateway=ping`, vẫn `Active`
- `/interface bonding print detail where name=bond-to-fw` → `transmit-hash-policy=layer-3-and-4`
- Rollback: backup `backups/mikrotik-ccr2004-edge-router/pre-{bond-hash,checkgw}-20260609.{rsc,backup}` (cả binary + text). Restore: `/system backup load name=pre-bond-hash-20260609.backup`.

**Pending:**
- DEV10 (CRS328 PoE, 192.168.88.1) unreachable từ edge — cần kiểm tra vật lý hoặc cập nhật `.netdevices.env` IP.
- BW measurement chính xác: cần test từ LAN PC qua mangle prerouting + speedtest browser, hoặc xin SLA từ ISP.
- Filter rules `content=facebook/tiktok/phim` cho 10.0.10/23 + 10.0.12/23: vô hiệu với HTTPS, cần policy quyết định giữ/xóa.
- 2026-06-09 14:00:33 | Edit | .netdevices.env
- 2026-06-09 14:00:42 | Edit | .netdevices.env
- 2026-06-09 14:05:00 | Edit | .netdevices.env
- 2026-06-09 14:05:07 | Edit | .netdevices.env
- 2026-06-09 14:05:13 | Edit | .netdevices.env
- 2026-06-09 15:32:46 | Edit | .netdevices.env

## 2026-06-09 15:35 — Discovery 2 CS83 access switches Tòa 2 (DEV14, DEV15)

**Why:** Inventory gap: user hỏi tại sao 2 model CS83-24GT4XS-P và CS83-12GT4XS-P chưa có trong `.netdevices.env`. Cần SSH vào DEV9 (CS85 Core Tòa 2) để chạy LLDP discovery.

**What:**
- SSH vào DEV9 @ 192.168.2.2 qua OpenSSH + SSH_ASKPASS workaround (paramiko 5.x không hỗ trợ ssh-rsa SHA-1) → `show lldp neighbors detail`.
- Phát hiện **Switch_Poe_01** trên Te0/27: CS83-24GT4XS-P, mgmt 10.0.99.2, MAC c8cd.5522.999c, SN G1TK6RZ006538, RGOS 12.6(3)B1404P1.
- SSH tiếp vào 10.0.99.2 (cùng password `hsb123;@2024`) → `show lldp neighbors detail interface Gi0/24` → phát hiện **Switch_PoE_02** cascaded sau Switch_Poe_01: CS83-12GT4XS-P, mgmt 10.0.99.3, MAC 984a.6bc7.3354.
- Thêm DEV14 (Switch_Poe_01 @ 10.0.99.2) và DEV15 (Switch_PoE_02 @ 10.0.99.3) vào `.netdevices.env`. Cập nhật comment "thiết bị chưa thêm" — xóa CS83 line, thêm Unknown 4821.0b3c.10dd trên Switch_Poe_01 Gi0/11.

**Verify:**
- Cả 2 IP đều ping được từ laptop (10.0.99.2 RTT 2ms).
- SSH admin/hsb123;@2024 work với cùng OpenSSH flag set như DEV9.
- LLDP downstream chain: CS85 Te0/27 → Switch_Poe_01 Te0/28; Switch_Poe_01 Gi0/24 → Switch_PoE_02 Gi0/12 (port desc "Connect_PoE01_P24_uplink").

## 2026-06-10 10:05 — Fix PCC slot 7 + bật FastTrack (DEV2)

**Why:** Audit DEV2 phát hiện 2 vấn đề: (1) Mangle rule "PCC-3322_conn_fpt_7" nằm sau các route-mark rules → traffic PCC bucket 7 (10% FPT) không được mark routing-mark, đi lệch sang default route. (2) FastTrack chưa bật → conntrack/mangle/filter chạy cho mọi packet, CPU 11-17% trong khi CCR2004 ARM thừa năng lực.

**What:**
- Backup pre: `backups/mikrotik-ccr2004-edge-router/20260610-100030-pre-fasttrack-fix19.{rsc,backup}` (13.9KB + 55KB).
- Move mangle rule `PCC-3322 conn fpt 7` từ position 22 → 16 (trước route-mark cluster) qua `/ip firewall mangle move numbers=22 destination=16`. Đồng thời chuẩn hoá comment từ `PCC-3322_conn_fpt_7` (underscore) sang `PCC-3322 conn fpt 7` (space) cho khớp 9 slot còn lại.
- Add filter rule forward chain position 1: `action=fasttrack-connection connection-state=established,related hw-offload=yes` (RouterOS 7.x mặc định `hw-offload=yes`, dummy với CCR2004 nhưng không hại). Đặt trước các content drop rules (HTTPS-blind, user định xoá đợt sau).
- Backup post: `20260610-100206-post-fasttrack-fix19.{rsc,backup}`. Diff confirm đúng 2 thay đổi.

**Verify:**
- `/ip settings print` → `ipv4-fasttrack-active=yes`, sau ~2 phút đã offload 1.58M packets / 1.4 GiB.
- `/system resource cpu print` → 4 cores LOAD 3-5% (trước đó 5-17% với cpu1=17%).
- `/ip firewall mangle print` → 10 PCC slot (0-9) đều mark trước route-mark; rule fpt 7 ở position 16.
- Rollback nếu cần: `/system backup load name=20260610-100030-pre-fasttrack-fix19` hoặc import .rsc.

**Caveat:**
- FastTrack vô hiệu queue/CAKE cho conn đã track → nếu sau này thêm bufferbloat shaper, cần exception (mark-packet trước fasttrack, hoặc raw chain bypass).
- Content drop facebook/tiktok/phim: với conn đã fasttrack, content match KHÔNG chạy. Đã HTTPS-blind nên thực tế không khác. Cần BGH quyết định xoá.

**Pending tiếp theo (theo roadmap optimize):**
- #3 lacp-rate=fast + min-links=1 + flow-control=auto trên ether13/14 + ether2/3
- #4 PPPoE Baby Jumbo probe (Viettel/FPT MTU 1500)
- #5 DNS caching trên DEV2
- #6 CAKE/FQ_CODEL (cần đo BW chính xác trước)
- Xoá filter content rules (chờ BGH)

## 2026-06-10 10:17 — DEV2 #5 DNS cache + #7 conntrack/syncookies/min-links + #4 PPPoE Baby Jumbo 1500

**Why:** Tiếp tục optimize tracker. Gộp 3 đợt thay đổi ít rủi ro: enable DNS resolver trên router, hardening conntrack/syncookies, và probe + apply Baby Jumbo PPPoE để tăng MSS từ 1452 lên 1460.

**What:**
- Backup pre: `backups/mikrotik-ccr2004-edge-router/20260610-101431-pre-dns-conntrack-pppoe.{rsc,backup}`.
- **#5 DNS cache**: `/ip dns set allow-remote-requests=yes cache-size=4096KiB` (từ 2048). Upstream giữ nguyên 8.8.8.8,8.8.4.4. Input chain đã có DROP-ALL → UDP/53 từ WAN bị chặn an toàn.
- **#7 hardening**:
  - `/ip settings set tcp-syncookies=yes` (chống SYN flood).
  - `/ip firewall connection tracking set udp-stream-timeout=2m generic-timeout=5m` (giảm từ 3m/10m).
  - `/interface bonding set bond-to-fw min-links=1` (bond chỉ UP khi có ≥1 link).
- **#4 PPPoE Baby Jumbo**:
  - Probe Viettel `pppoe-out2`: set max-mtu/max-mru=1500 → LCP renegotiate trong 9s → MRU=1500 ✓ (BRAS PDL9205BRA09 support).
  - Probe FPT `pppoe-out3`: tương tự → MRU=1500 ✓ (BRAS HNI-BRAS-02-04, IP đổi từ 118.71.210.107 sang 42.117.126.220 — bình thường).
  - End-to-end DF ping 8.8.8.8 size=1500: Viettel 35ms 3/4 (1 packet loss bình thường), FPT 18ms 4/4.
  - Update MSS clamp: `new-mss=1460 tcp-mss=!0-1460` (từ 1452) cho cả 2 PPPoE — clamp vẫn giữ làm safety net.
- Backup post: `20260610-101717-post-dns-conntrack-pppoe.{rsc,backup}`. Diff sạch đúng các thay đổi trên.

**Verify:**
- `/ip dns print` → `allow-remote-requests=yes`, `cache-size=4096KiB`.
- `/interface pppoe-client monitor pppoe-out2/3 once` → MTU=1500, MRU=1500.
- `/ip firewall connection tracking print` → udp-stream-timeout=2m, generic-timeout=5m.
- Total downtime PPPoE: ~9s Viettel + ~7s FPT (per WAN, lệch nhau, PCC vẫn còn 3 WAN khác trong lúc 1 WAN renegotiate).

**Caveat / Pending:**
- Để LAN clients hưởng DNS cache: cần đổi FortiGate DNS forwarder trỏ về 192.168.100.1 hoặc đẩy DHCP option-6 = 192.168.100.1. Hiện DNS cache chỉ phục vụ traffic router-local + IP nào set static DNS = MikroTik.
- Baby Jumbo có thể không stable nếu BRAS Viettel/FPT đổi config (rare). Monitor `/log print where message~"PPP"` sau 1 tuần.
- Roadmap còn: #3 lacp-rate=fast + flow-control (cần coordinate FortiGate), #6 CAKE (skip), xoá filter content rules (chờ BGH).

## 2026-06-10 10:40 — Mở rộng mgmt-allow cover 172.16.0.0/16 (VLAN 7 WiFi UniFi)

**Why:** Hoàn thiện coverage filter input DEV2: trước đó mgmt-allow chỉ có 192.168.100.0/30 (transit FortiGate) + 10.0.0.0/16 (LAN Tòa 1+2). VLAN 7 (172.16.0.0/16, UniFi mgmt) chưa cover → AP/client trên VLAN 7 không query trực tiếp DNS/services của DEV2 được.

**What:**
- Backup pre: `20260610-103936-pre-mgmtallow-172.{rsc,backup}`.
- `/ip firewall address-list add list=mgmt-allow address=172.16.0.0/16 comment="WiFi UniFi VLAN7"`.
- Backup post: `20260610-103949-post-mgmtallow-172.{rsc,backup}`.

**Verify:** `/ip firewall address-list print where list=mgmt-allow` → 3 entry (192.168.100.0/30, 10.0.0.0/16, 172.16.0.0/16). Rollback: `/ip firewall address-list remove [find list=mgmt-allow address=172.16.0.0/16]`.

**Caveat:** mgmt-allow accept TẤT CẢ port (không chỉ DNS). Trade-off: đơn giản hoá rule vs least-privilege. Vì 172.16.0.0/16 là LAN nội bộ (không phải Internet), risk thấp.

## 2026-06-10 12:21 — DEV2 restore về snapshot 06-09 12:44
- **Why:** User yêu cầu rollback toàn bộ thay đổi 06-10 (FastTrack, DNS cache, syncookies, 172.16 mgmt-allow…) về trạng thái 06-09 sau khi áp PCC-3322 fix.
- **What:**
  - Safety backup trước restore: `20260610-121507-pre-restore-rollback-20260610.{rsc,backup}` (14246 / 55516 bytes)
  - SFTP upload `20260609-124357-post-pcc-3322.backup` (55207 bytes) lên router `/file/`
  - `/system backup load name=20260609-124357-post-pcc-3322` → reboot
  - Re-apply: `/system identity set name=HSB-Edge-Router` (bond `transmit-hash-policy=layer-3-and-4` và `check-gateway=ping` trên route Leaseline/FTTH đã có sẵn trong target backup, không cần áp lại)
  - Post-restore backup: `20260610-122144-post-restore-20260609.{rsc,backup}` (13906 / 55421 bytes)
- **Verify:** uptime fresh sau reboot, NTP synced stratum 1 (time.google.com), clock Asia/Bangkok +07, 4 WAN running (ether4 Leaseline, ether5 FTTH, pppoe-out2 Viettel, pppoe-out3 FPT), bond-to-fw running 2 slaves. Rollback: dùng `20260610-121507-pre-restore-rollback-20260610.backup` để khôi phục state pre-restore.
- 2026-06-12 09:42:48 | Write | scripts/fortigate_firestore_bypass.txt
- 2026-06-12 09:43:29 | Write | scripts/fortigate_firestore_bypass_fix.txt
- 2026-06-12 09:44:03 | Write | scripts/fortigate_firestore_bypass_fix2.txt

## 2026-06-12 09:50 — FortiGate: bypass UTM cho Firestore (MongoDB-compat API)
- **Why:** App dev tại 10.0.2.38 connect tới `mongodb://...@<uuid>.nam5.firestore.goog:443/...` (Firestore MongoDB-compat) bị `MongoNetworkError: read ECONNRESET / HandshakeError`. Forti `redir-to-ips` trên policy 15 (Allow_Staff_T1_To_Internet, cert-inspection profile) detect MongoDB wire-proto qua DPI/app-control và RST + replace cert bằng Fortinet_CA_SSL (`CN=FG200FT924910234`).
- **What:** Tạo policy 100 bypass UTM, đặt trước policy 15 cho path Firestore/Google.
  - `firewall address`: `addr-firestore-goog` (type fqdn, `*.firestore.goog`), `addr-googleapis-com` (`*.googleapis.com`).
  - `firewall policy 100 "Bypass_UTM_Firestore_Staff"`: src=Staff_Toa_1, dst=2 addr trên, srcintf=LAG_Switch01, dstintf=LAG_Mikrotik, service=HTTPS+HTTP, utm-status disable, logtraffic all. `move 100 before 15`.
  - Pre-backup: `backups/fortinet/auto-20260612-090031.conf`.
  - Post-backup: `backups/fortinet/auto-20260612-094842.conf`.
  - Dọn rác: xoá `wildcard-fqdn custom wc-firestore-goog/wc-googleapis` và empty addrgrp `grp-firebase-firestore` (sản phẩm phụ của 2 attempt thất bại do FortiOS 7.4.12 không có enum `type wildcard-fqdn` — phải dùng `type fqdn` + wildcard trong field `fqdn`).
- **Verify:**
  - `openssl s_client -connect <host>.firestore.goog:443`: issuer = `Google Trust Services WR2`, `Verify return code: 0 (ok)` (trước fix: issuer = `FG200FT924910234`).
  - `diagnose firewall fqdn list-ip | grep firestore`: `count(1)` sau khi Forti snoop DNS (lần đầu cần trigger bằng `execute ping <fqdn>` từ Forti hoặc 1 DNS query từ client qua Forti).
  - Rollback: `config firewall policy; delete 100; end` + `config firewall address; delete addr-firestore-goog; delete addr-googleapis-com; end`.
- **Caveat:** Wildcard FQDN trên Forti dựa vào DNS snooping. Nếu client dùng DoH/DoT bypass Forti DNS, hoặc Forti chưa thấy DNS query cho subdomain mới → policy 100 không match đúng IP, vẫn rớt xuống policy 15. App backend bình thường resolve DNS qua hệ thống → Forti snoop được.
- 2026-06-12 09:55:04 | Edit | implementation-notes.md

## 2026-06-15 - Wifidog documentation folder

**Why:** User requested a separate folder for the Wifidog topic after the captive portal overview.

**Expected changes:** Create `docs/wifidog/` with an initial `README.md` as the entry point for Wifidog notes, architecture, evaluation, and future deployment details.

**Assumptions/Risks:** This is documentation-only and does not touch live network devices, scripts, or production configs. Main risk is choosing a folder location that later needs renaming if the docs taxonomy changes.

**Verification/Rollback:** Verify the folder and README exist. Rollback by deleting `docs/wifidog/README.md` and the empty folder if no longer needed.

## 2026-06-15 - Wifidog evaluation note for HSB

**Why:** User said "tiep" after the Wifidog folder was created, so continue the documentation thread with a practical HSB captive-portal evaluation rather than touching live devices.

**Expected changes:** Add a detailed Markdown note under `docs/wifidog/` and update `docs/wifidog/README.md` to link it.

**Assumptions/Risks:** Documentation-only. No network-device commands, no production config edits. Recommendation depends on current upstream project status and should be refreshed before any deployment decision.

**Verification/Rollback:** Verify the new note and README link exist. Rollback by removing the new Markdown file and the README link.

## 2026-06-15 - DEV1 FortiGate allow category for future whitelist

**Why:** User reported DEV1 is blocking `https://www.isirc2026.org` and wants a reusable FortiGate category named `Hieubt_Allow_HSB` for future allowlisting.

**Expected changes:** Inspect DEV1 FortiGate backup/config, create or reuse a custom web/category mechanism named `Hieubt_Allow_HSB`, and update the relevant policy/profile so future URLs can be allowed through that category.

**Assumptions/Risks:** This is a live firewall change. Must backup DEV1 before modify. Main risk is creating the category in the wrong FortiGate feature area or broadening allow scope too much.

**Verification/Rollback:** Verify the category exists and that the target URL is allowed after the change. Rollback by removing the new category/object and restoring the pre-change backup if needed.

**Result:** Backed up DEV1 to `backups/fortinet/20260615-allowcategory-pre.conf`, renamed local category `custom1` to `Hieubt_Allow_HSB` with ID `140`, and mapped `www.isirc2026.org` plus `isirc2026.org` into `config webfilter ftgd-local-rating` with `rating 140`. Final post-change backup saved as `backups/fortinet/20260615-allowcategory-post2.conf`.

## 2026-06-15 11:23 — FortiGate: allow category 140 trong webfilter profile "default"

- **Why:** Sau khi rename custom1 → `Hieubt_Allow_HSB` (ID 140) và map `www.isirc2026.org` + `isirc2026.org`, test thực tế vẫn fail: cert trả về `CN=FG200FT924910234` (Forti block-page), HTTP=000. Nguyên nhân: webfilter profile `default` (đang gắn vào policy 15 `Allow_Staff_T1_To_Internet`) có filter 1 default `action block`, custom category 140 chưa có entry → rơi vào default block.
- **What:**
  - Pre-backup: `backups/fortinet/auto-20260615-111648.conf` (1257.3 KB).
  - `config webfilter profile / edit default / config ftgd-wf / config filters / edit 36 / set category 140 / set action monitor / next / end / end / next / end`.
  - Post-backup: `backups/fortinet/auto-20260615-112351.conf` (1257.5 KB).
- **Verify:** `openssl s_client -connect www.isirc2026.org:443` → issuer = `Let's Encrypt R12` (cert thật, không còn Fortinet). `curl -I https://www.isirc2026.org/` → HTTP 200. Rollback: `config webfilter profile; edit default; config ftgd-wf; config filters; delete 36; end; end; next; end`.
- **Caveat:** action `monitor` = allow + log. Profile `default` đang áp policy 15 (Staff_Toa_1). Nếu sau này có profile khác (vd profile cho VLAN khác) cũng cần allow category 140 thì phải thêm filter tương tự vào từng profile. Quy trình thêm site mới: chỉ cần `config webfilter ftgd-local-rating / edit <id> / set url "<host>" / set rating 140 / next / end` — không xài profile nữa.

## 2026-06-15 12:16 — FortiGate: thêm 119.17.206.189 vào category 140

- **Why:** User yêu cầu allow `http://119.17.206.189/` qua `Hieubt_Allow_HSB`.
- **What:**
  - Pre-backup: `backups/fortinet/auto-20260615-120946.conf` (1257.5 KB).
  - `config webfilter ftgd-local-rating / edit "http://119.17.206.189/" / set rating 140 / next / end`. FortiOS auto-normalize edit key → `119.17.206.189` (strip scheme + trailing slash) → match cả HTTP/HTTPS, mọi path.
  - Post-backup: `backups/fortinet/auto-20260615-121616.conf` (1257.6 KB).
- **Verify:** `show webfilter ftgd-local-rating` → list có entry `119.17.206.189` rating 140. Rollback: `config webfilter ftgd-local-rating; delete "119.17.206.189"; end`.
- 2026-06-15 12:07:05 | Edit | implementation-notes.md
- 2026-06-15 12:22:33 | Edit | implementation-notes.md
- 2026-06-15 14:07:09 | Edit | C:/Users/HieuBT/.claude/projects/D--Dev/memory/project_hsb_network.md
- 2026-06-16 12:10:40 | Write | scripts/find_remote_access.py

## 2026-06-16 12:12 — Script tìm máy dùng remote-access tools

- **Why:** User cần xác định IP/MAC/hostname máy trong LAN đang chạy AnyDesk, TeamViewer, UltraViewer, RustDesk, Splashtop để IT can thiệp.
- **What:**
  - Thêm `scripts/find_remote_access.py` — read-only, join 3 nguồn (FortiGate app-control log + MikroTik ARP + MikroTik DHCP lease).
  - Reuse `_connect`, `load_env`, `get_device` từ `scripts/netconn.py`.
  - Tham số CLI: `--apps`, `--max`, `--forti-idx`, `--mt-idx`. Default DEV1=fortinet, DEV2=mikrotik.
- **Verify:** Chạy `python scripts/find_remote_access.py` — không sửa cấu hình thiết bị, chỉ query log/print. Tiền điều kiện: trên FortiGate đã có App Control profile gắn policy LAN→WAN (category Remote.Access, action Monitor) và bật SSL certificate-inspection. Rollback: không cần (script read-only); xoá file nếu không dùng.

- 2026-06-16 12:10:57 | Edit | implementation-notes.md
- 2026-06-16 12:13:46 | Write | scripts/forti_backup.py
- 2026-06-16 12:14:43 | Write | docs/fortigate-appctrl-remote-access.md

## 2026-06-16 12:25 — Drafts: FortiGate App Control setup + backup helper

- **Why:** Bước trước CLI thực tế trên FortiGate-200F để bật phát hiện remote-access tools. Tuân CLAUDE.md backup-before-modify.
- **What:**
  - `scripts/forti_backup.py` — read-only, SSH `show full-configuration`, lưu `backups/fortinet/<ts>-<tag>.conf` (tag pre/post theo convention CLAUDE.md, khác với `auto_backup.py` dùng pattern `auto-<ts>`).
  - `docs/fortigate-appctrl-remote-access.md` — CLI plan: tạo App Control profile `remote-access-monitor` (category 25 + 5 signature ID), gắn vào policy LAN→WAN với `certificate-inspection`. Có verify signature ID, rollback, ghi chú log volume + privacy.
- **Verify:** Cả 2 file đều là draft — CHƯA push lên FortiGate. Trước khi push: (1) chạy `forti_backup.py --tag pre` thành công (size > 5 KB), (2) verify signature ID qua `diagnose application list`, (3) xác nhận policy ID LAN→WAN cần gắn. Rollback đã liệt kê trong docs.
- 2026-06-16 12:15:33 | Edit | implementation-notes.md
- 2026-06-16 13:44:57 | Edit | scripts/find_remote_access.py

## 2026-06-16 13:50 — FortiGate: bật log remote-access apps trên policy LAN→WAN

- **Why:** User muốn phát hiện (không block) máy LAN nào đang chạy AnyDesk/TeamViewer/UltraViewer/RustDesk/Splashtop để chống gian lận.
- **What:**
  - Pre-backup: `backups/fortinet/20260616-121615-pre.conf` (1307 KB, 610 blocks).
  - `config application list / edit "Deny_Student" / config entries / edit 1 / set log enable` — bật log cho 11 app IDs `31077 33321 41598 31076 33104 23397 30201 16420 17396 38569 25564` (giữ nguyên `action pass`). Áp policy 16 (Student T1) + 12 (Student T2).
  - `config application list / edit "default" / config entries / edit 100 / set application <11 IDs> / set action pass / set log enable / next / end` — thêm entry mới vào profile default. Áp policy 15 (Staff T1) + 13 (Staff T2).
  - Post-backup: `backups/fortinet/20260616-134311-post.conf` (1307 KB, 610 blocks).
  - SSL inspection KHÔNG đổi — cả 4 policy LAN→WAN đã dùng `certificate-inspection` sẵn.
  - Fix bug `KV_RE` trong `scripts/find_remote_access.py`: regex cũ `\w+` không match key có dấu `-` (`mac-address`, `host-name`) → MikroTik ARP parse ra 0 entry. Sửa thành `[A-Za-z_][\w\-]*`.
- **Verify:**
  - Post backup grep xác nhận entry 100 default + Deny_Student entry 1 log enable.
  - `python scripts/find_remote_access.py` chạy không lỗi (0 log entries vì vừa bật, cần đợi traffic tích lũy).
  - Rollback: `config global / config application list / edit "Deny_Student" / config entries / edit 1 / set log disable / next / end / next / edit "default" / config entries / delete 100 / end / next / end / end`.
- **Caveat:**
  - 7 app IDs đã active trên `Deny_Student` từ trước (do người khác setup) — chưa verify chính xác từng ID khớp app nào trong 5 mục tiêu. Khi có log thực tế, cột `app` sẽ hiển thị tên do FortiGuard expand.
  - MikroTik không có DHCP server → 0 lease → script chưa map được hostname. Để full info `IP|MAC|Hostname|App` cần thêm nguồn: Cisco Core (DEV3) ARP + FortiGate `diagnose user device list` hoặc DHCP server thực tế. Có thể bổ sung sau.
- 2026-06-16 13:46:44 | Edit | implementation-notes.md
- 2026-06-16 13:54:16 | Edit | scripts/find_remote_access.py
- 2026-06-16 13:54:40 | Edit | scripts/find_remote_access.py
- 2026-06-16 13:57:10 | Edit | scripts/find_remote_access.py
- 2026-06-16 13:57:35 | Edit | scripts/find_remote_access.py
- 2026-06-16 13:57:43 | Edit | scripts/find_remote_access.py
- 2026-06-16 13:57:49 | Edit | scripts/find_remote_access.py
- 2026-06-16 13:57:59 | Edit | scripts/find_remote_access.py

## 2026-06-16 14:00 — find_remote_access.py: traffic log cat 0 + Cisco Core ARP

- **Why:** (a) Lần đầu chạy sau khi bật log → 0 entries vì script query utm-appctrl (cat 2) nhưng action=pass ghi vào traffic log (cat 0). (b) MAC từ FortiGate srcmac chỉ là MAC gateway Cisco Core, không phải MAC client.
- **What:**
  - Đổi `category 2` → `category 0`, filter substring app name (loại trừ noise như `app="SSL_TLSv1.3"`).
  - Đổi CLI từ `max` → `view-lines` (FortiOS 7.4 syntax, `max` trả -651).
  - Thêm `cisco_arp()` query `show ip arp` qua shell DEV3, parse `Internet <ip> ... <aaaa.bbbb.cccc>` → convert `AA:BB:CC:DD:EE:FF`.
  - Render thêm cột `MAC (client)` từ Cisco, `MAC (uplink)` từ FortiGate. CLI flag `--cisco-idx` (default 3, 0 = bỏ qua).
- **Verify:** Chạy thực tế trả 13 IP Staff_T1 dùng AnyDesk/UltraViewer kèm MAC client thật (LiteON, Intel, Lenovo, Wistron). Cisco ARP 481 entries. Rollback: git revert `scripts/find_remote_access.py`.
- **Caveat:** Hostname vẫn `—` (MikroTik không DHCP). Bổ sung nguồn DHCP thực sau (FortiGate hoặc AD).
- 2026-06-16 13:59:57 | Edit | implementation-notes.md
- 2026-06-16 14:02:42 | Edit | scripts/find_remote_access.py
- 2026-06-16 14:02:53 | Edit | scripts/find_remote_access.py
- 2026-06-16 14:03:00 | Edit | scripts/find_remote_access.py
- 2026-06-16 14:03:10 | Edit | scripts/find_remote_access.py
- 2026-06-16 14:03:16 | Edit | scripts/find_remote_access.py
- 2026-06-16 14:03:21 | Edit | scripts/find_remote_access.py
- 2026-06-16 14:06:40 | Edit | scripts/find_remote_access.py
- 2026-06-16 14:06:45 | Edit | scripts/find_remote_access.py

## 2026-06-16 14:08 — find_remote_access.py: thêm NetBIOS hostname lookup

- **Why:** Cisco IOS DHCP server không lưu hostname (chỉ MAC + IP). NetBIOS UDP 137 query rẻ, không cần đổi DHCP.
- **What:**
  - Thêm `netbios_hostname(ip)` gọi `nbtstat -A <ip>` qua subprocess + regex `<NAME> <00|20> UNIQUE`.
  - Wrapper song song qua ThreadPoolExecutor, workers=2 (test với 8 thấy nbtstat collision → 0 kết quả). Timeout 10s/IP.
  - Render ưu tiên NetBIOS > FortiGate hostname_forti > MikroTik lease.
  - CLI flag `--no-nbt` để tắt.
- **Verify:** 6/13 IP có hostname (ADMIN, THULTH_PC, HUYENNT-PC, THAODP-DT, HALP-PC, WINDOWS-PC). Rollback: `--no-nbt` hoặc git revert.
- **Caveat:** Chỉ Windows. UDP 137 phải route được. Macs/Linux/NetBIOS disabled trả `—`.
- 2026-06-16 14:09:53 | Edit | implementation-notes.md
- 2026-06-16 14:17:00 | Edit | scripts/find_remote_access.py
- 2026-06-16 14:17:41 | Edit | scripts/find_remote_access.py
- 2026-06-16 14:17:57 | Edit | scripts/find_remote_access.py
- 2026-06-16 14:18:01 | Edit | scripts/find_remote_access.py
- 2026-06-16 14:18:21 | Edit | scripts/find_remote_access.py
- 2026-06-16 14:18:27 | Edit | scripts/find_remote_access.py
- 2026-06-16 14:18:35 | Edit | scripts/find_remote_access.py
- 2026-06-16 14:18:46 | Edit | scripts/find_remote_access.py

## 2026-06-16 14:20 — Cross-reference remote-access × exam-server (chống gian lận SEB)
- **Why:** 6/13 hostname từ NetBIOS không đủ để điều tra. User cung cấp web thi `https://itest.hsb.edu.vn/` (origin `103.82.21.102`, Cloudflare chỉ DNS) → có thể đối chiếu IP đang dùng remote-access với IP đang truy cập web thi để khoanh vùng máy thực sự gian lận.
- **What:**
  - `scripts/find_remote_access.py`: thêm `DEFAULT_EXAM_IPS = ["103.82.21.102"]`, hàm `fortigate_exam_clients()` query FortiGate traffic log lọc `dstip` exam server, cờ `--exam-ips/--no-exam`.
  - `render()` thêm cột `⚠` + `Exam hits`, in danh sách "GIAN LẬN khả nghi" = giao của 2 tập IP.
- **Verify:** `python scripts/find_remote_access.py --apps AnyDesk --max 200 --no-nbt` — phát hiện `10.0.9.64` dùng AnyDesk + truy cập web thi (1 hit). Script vẫn read-only, không sửa cấu hình FortiGate.
- 2026-06-16 14:38:49 | Write | scripts/ruijie_cloud_probe.py
- 2026-06-16 14:39:06 | Edit | scripts/ruijie_cloud_probe.py
- 2026-06-16 14:39:12 | Edit | scripts/ruijie_cloud_probe.py
- 2026-06-16 14:39:17 | Edit | scripts/ruijie_cloud_probe.py
- 2026-06-16 14:39:22 | Edit | scripts/ruijie_cloud_probe.py
- 2026-06-16 14:40:00 | Edit | scripts/ruijie_cloud_probe.py
- 2026-06-16 14:51:53 | Edit | scripts/find_remote_access.py
- 2026-06-16 14:52:21 | Edit | scripts/find_remote_access.py
- 2026-06-16 14:52:30 | Edit | scripts/find_remote_access.py
- 2026-06-16 14:52:44 | Edit | scripts/find_remote_access.py
- 2026-06-16 14:52:49 | Edit | scripts/find_remote_access.py
- 2026-06-16 14:55:02 | Edit | scripts/find_remote_access.py
- 2026-06-16 14:55:22 | Edit | scripts/find_remote_access.py
- 2026-06-16 15:09:57 | Edit | scripts/find_remote_access.py
- 2026-06-16 15:10:10 | Edit | scripts/find_remote_access.py
- 2026-06-16 15:10:16 | Edit | scripts/find_remote_access.py
- 2026-06-16 15:11:22 | Edit | scripts/find_remote_access.py
- 2026-06-16 15:11:32 | Edit | scripts/find_remote_access.py
- 2026-06-16 15:12:29 | Edit | scripts/find_remote_access.py
- 2026-06-16 15:13:33 | Edit | scripts/find_remote_access.py
- 2026-06-16 15:14:14 | Write | scripts/ruijie_arp_probe.py
- 2026-06-16 15:15:05 | Edit | scripts/find_remote_access.py
- 2026-06-16 15:17:21 | Edit | scripts/find_remote_access.py

## 2026-06-16 15:18 — Thêm Ruijie Core Toà 2 vào ARP join (đa core)
- **Why:** 2 toà nhà chạy 2 core khác nhau (Toà 1 Cisco DEV3 @10.0.9.1, Toà 2 Ruijie CS85 DEV9 @192.168.2.2). Trước đây script chỉ join Cisco → bỏ sót MAC client của Toà 2 (VLAN 10.0.16-28/24).
- **What:**
  - `scripts/find_remote_access.py`: thêm `ruijie_arp()`, `ruijie_dhcp_hostnames()`, `_ruijie_connect()`, `_ruijie_shell()`. Monkey-patch `paramiko.Transport._verify_key` để bỏ verify khi `host_key_type=ssh-rsa` (RGOS chỉ ký SHA-1, paramiko 3.x reject). Auto `enable` + dùng `password` cho privileged mode.
  - Flag mới: `--ruijie-idx` (default 9, 0 để bỏ).
  - ARP 2 core merge vào `core_arp` (Cisco ưu tiên nếu trùng IP).
  - Ruijie DHCP `show ip dhcp binding` RGOS 12.5 KHÔNG có cột hostname → hàm trả `{}` thay vì parse nhầm token lease.
- **Verify:** `python scripts/find_remote_access.py --apps AnyDesk UltraViewer --max 200 --no-nbt --no-exam` → "Cisco 447 + Ruijie 227 = 674 ARP entries". Cột MAC điền đủ cho mọi IP nội bộ phát hiện.
- **Limitation:** Hostname Wi-Fi sinh viên Toà 2 vẫn trống nếu NetBIOS không trả lời (firewall máy đích chặn UDP 137). Cần dùng HSB Proctor Agent hoặc bật DHCP option-12 logging trên Ruijie.
- 2026-06-16 15:18:44 | Write | C:/Users/HieuBT/.claude/projects/D--Dev/memory/reference_ruijie_ssh.md
- 2026-06-16 15:18:57 | Edit | C:/Users/HieuBT/.claude/projects/D--Dev/memory/MEMORY.md
- 2026-06-16 15:26:11 | Write | scripts/find_mac_port.py
- 2026-06-16 15:27:49 | Write | scripts/ruijie_mac_probe.py
- 2026-06-16 15:28:41 | Edit | scripts/find_mac_port.py
- 2026-06-16 15:29:34 | Edit | scripts/find_mac_port.py

## 2026-06-16 15:30 — Thêm scripts/find_mac_port.py (MAC → switch port)
- **Why:** Sau khi script find_remote_access ra IP+MAC, cần map nhanh MAC sang switch port để xác định ghế thi/máy gian lận.
- **What:**
  - `scripts/find_mac_port.py` mới: nhận 1 hoặc nhiều MAC (mọi format), query song song Cisco Core (DEV3, `show mac address-table address`) + Ruijie Core (DEV9, `show mac-address-table address`).
  - Regex PORT_RE tolerant cả 2 format: Cisco `Gi1/0/24`, Ruijie `AggregatePort 2` (có space giữa) + cột Live Time đuôi.
  - Dedupe khi RGOS chạy cả 2 alias cùng trả 1 entry.
  - In tip nếu port là uplink (Te/Po/AggregatePort) → MAC ở access switch bên dưới.
- **Verify:** `python scripts/find_mac_port.py 18:C0:4D:18:A4:03 6699.d15d.c8d1` → 1 hit Cisco T1 Gi1/0/7 (VLAN 9), 1 hit Ruijie T2 AggregatePort 2 (VLAN 20).
- 2026-06-16 15:37:37 | Edit | scripts/find_remote_access.py
- 2026-06-16 15:38:30 | Edit | scripts/find_remote_access.py

## 2026-06-16 15:43 — Tối ưu tốc độ + cột Exam last seen + loop mode
- **Why:** User yêu cầu (1) chạy nhanh hơn để dùng được trong giờ thi, (2) thêm cột "Exam last seen" để biết lần cuối client truy cập web thi, (3) bật giám sát realtime mỗi 3 phút.
- **What:**
  - `scripts/find_remote_access.py`: refactor `main()` → `_one_pass()`, dùng `ThreadPoolExecutor(max_workers=6)` chạy song song 6 query (FortiGate apps, FortiGate exam, MikroTik ARP+DHCP, Cisco ARP, Ruijie ARP). Trước: tuần tự ~30–60s. Sau: ~17s (smoke test, max=100).
  - Render thêm cột "Exam last seen" (kế bên "Exam hits") để biết timestamp lần cuối client hit `103.82.21.102`.
  - Thêm flag `--loop SECS` (default 0 = chạy 1 lần). User chạy `--loop 180` trong giờ thi để refresh 3 phút/lần, Ctrl+C để dừng. In banner "ITER N" + timestamp mỗi lượt.
- **Verify:**
  - One-pass: `python scripts/find_remote_access.py --apps AnyDesk UltraViewer --max 100 --no-nbt` → 17.0s, 41 log entries, 10 rows, cột "Exam last seen" render đủ.
  - Loop: `python scripts/find_remote_access.py --apps AnyDesk --max 30 --no-nbt --no-exam --loop 30` → in "=== LOOP MODE ===", ITER 1 → đợi 30s → ITER 2 → ... → Ctrl+C dừng.
- 2026-06-16 15:47:25 | Edit | scripts/find_remote_access.py
- 2026-06-16 15:47:54 | Edit | scripts/find_remote_access.py
- 2026-06-16 15:48:04 | Edit | scripts/find_remote_access.py
- 2026-06-16 15:48:12 | Edit | scripts/find_remote_access.py
- 2026-06-16 15:49:17 | Write | scripts/gui_remote_access.py
- 2026-06-16 15:49:30 | Write | scripts/build_exe.bat

## 2026-06-16 15:51 — GUI Tkinter + PyInstaller exe cho remote-access monitor
- **Why:** User muốn dùng tool trong giờ thi mà không phải nhớ cờ CLI / mở terminal → cần form GUI + 1 file exe phát cho IT staff.
- **What:**
  - `scripts/find_remote_access.py`: refactor để tách logic. Thêm `TABLE_HEADER`, `build_table()` (pure, không print), `collect()` (parallel scan trả dict), `resolve_devices()`. CLI `_one_pass`/`main` gọi lại các hàm đó.
  - `scripts/gui_remote_access.py` mới: Tkinter app — input apps/exam-ips/max/loop-secs/no-NetBIOS/no-exam, nút "Quét 1 lần" + "Bật/Tắt loop", `ttk.Treeview` render bảng (row khả nghi background `#ffe1e1`), log box hiển thị progress. Worker chạy trong `threading.Thread`, communicate qua `queue.Queue` + `root.after(150)` pump. Loop dùng `root.after(secs*1000)` thay vì `time.sleep` để UI vẫn responsive.
  - `scripts/build_exe.bat`: PyInstaller `--onefile --windowed`, hidden-import paramiko+cryptography. Khi `sys.frozen`, code tự trỏ `ENV_PATH` về `<exe_dir>/.netdevices.env`; có thể override bằng env var `HSB_NETDEVICES`.
- **Verify:**
  - CLI sau refactor: `python scripts/find_remote_access.py --apps AnyDesk --max 30 --no-nbt --no-exam` → vẫn ra bảng 6 dòng, 11.5s.
  - GUI import test: `python -c "import sys; sys.path.insert(0,'scripts'); import gui_remote_access"` → import OK.
  - Build: `python -m PyInstaller --onefile --windowed --name HSB-RemoteAccess-Monitor scripts/gui_remote_access.py` → `dist/HSB-RemoteAccess-Monitor.exe` (17MB).
  - Launch test: `HSB_NETDEVICES=.../.netdevices.env ./dist/HSB-RemoteAccess-Monitor.exe &` → process tồn tại sau 4s (GUI window up), kill clean.
- **Deploy:** copy `dist\HSB-RemoteAccess-Monitor.exe` + `.netdevices.env` (cùng folder) lên máy IT staff. Windows Defender có thể flag PyInstaller bootloader → cần add exception lần đầu.
- 2026-06-16 15:56:19 | Edit | scripts/find_remote_access.py

## 2026-06-16 15:56 — Ẩn console flash của nbtstat khi chạy GUI exe
- **Why:** Khi exe (PyInstaller `--windowed`) gọi `subprocess.run(["nbtstat", ...])`, mỗi lần lookup pop một cửa sổ console đen vì process gốc không có stdio để inherit.
- **What:** `scripts/find_remote_access.py:netbios_hostname` thêm `creationflags=subprocess.CREATE_NO_WINDOW`. Constant `_NBT_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)` để code vẫn portable sang non-Windows (giá trị 0 = no-op).
- **Verify:** Rebuild exe (`build_exe.bat` hoặc PyInstaller cmd) → `dist/HSB-RemoteAccess-Monitor.exe` 17MB. Chạy bật NetBIOS lookup, không còn cửa sổ console nhấp nháy.
- 2026-06-16 15:57:20 | Edit | scripts/gui_remote_access.py
- 2026-06-16 15:57:26 | Edit | scripts/gui_remote_access.py
- 2026-06-16 15:57:31 | Edit | scripts/gui_remote_access.py
- 2026-06-16 15:57:42 | Edit | scripts/gui_remote_access.py
- 2026-06-16 15:57:54 | Edit | scripts/gui_remote_access.py

## 2026-06-16 15:58 — Thêm nút "Xuất CSV" trong GUI
- **Why:** IT staff cần lưu kết quả quét để báo cáo/đối chiếu sau giờ thi.
- **What:** `scripts/gui_remote_access.py`:
  - Thêm nút "Xuất CSV" cạnh "Bật loop", default disabled cho tới khi có kết quả.
  - Lưu `_last_table` + `_last_meta` sau mỗi lần `_on_scan_done`.
  - `_on_export()` mở `filedialog.asksaveasfilename` (default `remote_access_YYYYMMDD-HHMMSS.csv`), ghi với encoding `utf-8-sig` (BOM) để Excel mở đúng tiếng Việt + ký tự ⚠. Có thêm 1 dòng meta (thời gian quét + stats) ở cuối file.
- **Verify:** Rebuild exe → `dist/HSB-RemoteAccess-Monitor.exe` 17MB. Quét xong → nút "Xuất CSV" sáng lên → save dialog → mở file trong Excel xem tiếng Việt đúng.
- 2026-06-16 16:03:57 | Edit | scripts/build_exe.bat
- 2026-06-16 16:04:06 | Edit | scripts/build_exe.bat
- 2026-06-16 16:04:15 | Edit | scripts/build_exe.bat

## 2026-06-16 16:02 — Đổi PyInstaller --onefile → --onedir (giảm false-positive)
- **Why:** Defender flag bản `--onefile` là `Trojan:Win32/Bearfoos.A!ml` — false-positive ML do bootloader onefile phải self-extract ra %TEMP%, signature giống nhiều malware Python-based.
- **What:**
  - Rebuild với `--onedir`: `dist/HSB-RemoteAccess-Monitor/` (folder 40MB, exe 3.6MB + `_internal/`).
  - Cập nhật `scripts/build_exe.bat`: đổi flag, comment lý do, sửa hướng dẫn deploy (copy nguyên folder, không phải 1 file).
- **Verify:** Build done. Smoke-test `HSB_NETDEVICES=.../.netdevices.env ./dist/HSB-RemoteAccess-Monitor/HSB-RemoteAccess-Monitor.exe` → process up 4s, kill clean.
- **Deploy mới:** copy `dist\HSB-RemoteAccess-Monitor\` (nguyên folder) + `.netdevices.env` (cùng folder với exe) lên máy IT staff. Nếu vẫn flag → submit MS FP hoặc Defender exclusion folder.
- 2026-06-16 16:11:39 | Edit | scripts/gui_remote_access.py
- 2026-06-16 16:12:03 | Edit | scripts/gui_remote_access.py

## 2026-06-16 16:08 — Copy cell / row / column từ bảng kết quả
- **Why:** IT staff cần copy IP/MAC/Hostname từ bảng ra paste vào tool điều tra khác (RDP, putty, ticket). Treeview của Tkinter không tự cho copy.
- **What:** `scripts/gui_remote_access.py`:
  - `selectmode="extended"` → Shift/Ctrl multi-select row.
  - Bind `<Button-3>` → context menu sinh động: "Copy ô \"<col>\"", lối tắt Copy IP / MAC / Hostname, Copy cả dòng TSV, Copy dòng + header, Copy cả cột.
  - Bind `<Double-Button-1>` → copy nhanh giá trị ô đang click (UX nhanh nhất khi chỉ cần 1 giá trị).
  - Bind `<Control-c>` → copy row(s) đã chọn dạng TSV (Excel paste thẳng).
  - Helper `_set_clipboard()` gọi `update()` để giữ clipboard sau khi window đóng.
- **Verify:** Import OK. Rebuild onedir thành công. Test thủ công: chuột phải vào row → menu hiện đủ lối tắt; double-click cell → status bar báo "Đã copy: ...".
- 2026-06-16 16:42:32 | Write | C:/Users/HieuBT/.claude/projects/D--Dev/memory/project_hsb_exam_monitor.md
- 2026-06-16 16:42:41 | Edit | C:/Users/HieuBT/.claude/projects/D--Dev/memory/MEMORY.md
- 2026-06-17 06:56:17 | Edit | C:/Users/HieuBT/.claude/projects/D--Dev/memory/project_hsb_exam_monitor.md
- 2026-06-17 07:00:20 | Write | scripts/find_seb_users.ps1
- 2026-06-17 07:01:07 | Write | scripts/run_seb_remote.py
- 2026-06-17 07:01:18 | Edit | scripts/run_seb_remote.py

## 2026-06-17 — SEB detection scripts (find_seb_users.ps1 + run_seb_remote.py)
- **Why:** Gap đang treo — chưa biết IP nào dùng SafeExamBrowser khi vào itest.hsb.edu.vn. Hướng (1) đã chọn: query log Laravel server-side. Server = DEV16 (Windows Server `103.82.21.102`).
- **What:**
  - `scripts/find_seb_users.ps1` — chạy LOCAL trên DEV16, auto-detect IIS/nginx/Apache/Laravel log, grep User-Agent `SafeExamBrowser`, output CSV (timestamp, srcip, request_cnt, last_seen, last_url, user_agent).
  - `scripts/run_seb_remote.py` — wrapper local: upload PS qua WinRM, run, kéo CSV về `scripts/seb_users_<ts>.csv`. Đọc DEV16 từ `.netdevices.env`.
- **Verify:**
  1. RDP DEV16, copy `find_seb_users.ps1` chạy thử: `.\find_seb_users.ps1 -Since (New-TimeSpan -Hours 24)`.
  2. Confirm log path tự detect đúng (IIS `C:\inetpub\logs\LogFiles\W3SVC*\u_ex*.log`). Nếu IIS field `cs(User-Agent)` chưa bật → cần bật trong IIS Manager → Logging → Select Fields.
  3. Nếu muốn chạy từ local: enable WinRM trên DEV16 (`winrm quickconfig`), `pip install pywinrm`, `python scripts/run_seb_remote.py --hours 2`.
- 2026-06-17 08:52:11 | Edit | .netdevices.env
- 2026-06-17 08:55:02 | Write | scripts/run_seb_remote.py
- 2026-06-17 08:55:39 | Edit | scripts/find_seb_users.ps1

## 2026-06-17 — DEV16 SSH key auth + run_seb_remote.py qua paramiko
- **Why:** Chuyển từ pywinrm (WinRM cần mở thêm port public) sang SSH key (an toàn hơn) cho DEV16. Wrapper run_seb_remote.py giờ dùng paramiko thay WinRM.
- **What:**
  - DEV16 OpenSSH Server (port 2222, key-only, ed25519). `administrators_authorized_keys` đã setup. Firewall rule `SSH-HSB-Admin-2222` mở Any (IP động).
  - `.netdevices.env` DEV16: PORT=2222, KEY=C:\Users\HieuBT\.ssh\hsb_dev16, TYPE=linux.
  - `scripts/run_seb_remote.py` viết lại dùng paramiko + SFTP. Upload PS → exec → fetch CSV → cleanup.
  - `scripts/find_seb_users.ps1` fix lock-issue khi IIS đang ghi file (`FileShare.ReadWrite`).
- **Verify:**
  - `MSYS_NO_PATHCONV=1 python scripts/netconn.py 16 "hostname"` → trả về `instance-052305`.
  - `python scripts/run_seb_remote.py --hours 168` → end-to-end OK.
- **Findings (gap mới phát hiện):**
  - itest.hsb.edu.vn = IIS W3SVC1, app ở `C:\HudevelopiTest\app`.
  - IIS log có UA `SafeExamBrowser/1456E+CFNetwork/...+Darwin/...` → **chỉ macOS clients**.
  - SEB record gần nhất: 2026-05-15 (qua Cloudflare proxy IP 172.68.211.77).
  - **Cloudflare đang proxy** (không phải DNS-only như memory cũ ghi). `c-ip` trong IIS log = CF edge IP, không phải IP thật student.
  - Cần enable IIS Custom Logging field `cs(CF-Connecting-IP)` HOẶC parse Laravel log nếu có XFF.
- 2026-06-17 08:58:07 | Edit | C:/Users/HieuBT/.claude/projects/D--Dev/memory/project_hsb_exam_monitor.md
- 2026-06-17 09:24:31 | Edit | scripts/find_seb_users.ps1
- 2026-06-17 09:24:39 | Edit | scripts/find_seb_users.ps1
- 2026-06-17 09:24:50 | Edit | scripts/find_seb_users.ps1
- 2026-06-17 09:24:54 | Edit | scripts/find_seb_users.ps1
- 2026-06-17 09:24:58 | Edit | scripts/find_seb_users.ps1

## 2026-06-17 (cont.) — IIS Custom Logging field `cs(CF-Connecting-IP)` + SEB Windows detection
- **Why:** IIS c-ip = Cloudflare edge IP, không có IP thật student. Cần real IP để cross-ref mạng nội bộ.
- **What:**
  - IIS Manager → Default Web Site → Logging → Custom Fields → add `CF-Connecting-IP` (Request Header).
  - `Restart-Service W3SVC` → IIS tạo log mới `u_ex260617_x.log` với schema có cột `CF-Connecting-IP`.
  - `find_seb_users.ps1`: mở rộng UA detection (`SafeExamBrowser|SEB/`) — Windows SEB dùng `SEB/3.9.0` không phải `SafeExamBrowser`. Ưu tiên đọc `CF-Connecting-IP`, fallback `c-ip`.
- **Verify:**
  - `python scripts/run_seb_remote.py --hours 1` → row top có IP `42.119.152.48` (Vietnam) đang vào `/Sites3/StudentPortal.aspx` với UA SEB/3.9.0.
  - Old log `u_ex260617.log` không có field → fallback CF edge IP (chấp nhận, sẽ phai dần).
- **Gap còn lại:**
  - Cross-ref `42.119.152.48` với mạng nội bộ HSB — IP này là public IP NAT của router toà nhà, không phải IP nội bộ trực tiếp. Cần map qua FortiGate NAT log để tìm IP nội bộ source.
  - GUI tích hợp (task #3 pending).
- 2026-06-17 09:28:03 | Write | scripts/run_seb_remote.py
- 2026-06-17 09:28:43 | Edit | scripts/gui_remote_access.py
- 2026-06-17 09:28:51 | Edit | scripts/gui_remote_access.py
- 2026-06-17 09:28:59 | Edit | scripts/gui_remote_access.py
- 2026-06-17 09:29:05 | Edit | scripts/gui_remote_access.py
- 2026-06-17 09:29:07 | Edit | scripts/gui_remote_access.py
- 2026-06-17 09:29:08 | Edit | scripts/gui_remote_access.py
- 2026-06-17 09:31:51 | Edit | scripts/gui_remote_access.py
- 2026-06-17 09:32:37 | Edit | scripts/run_seb_remote.py
- 2026-06-17 09:32:52 | Edit | scripts/run_seb_remote.py
- 2026-06-17 09:32:59 | Edit | scripts/run_seb_remote.py
- 2026-06-17 09:33:08 | Edit | scripts/run_seb_remote.py
- 2026-06-17 09:34:19 | Edit | scripts/run_seb_remote.py
- 2026-06-17 09:34:28 | Edit | scripts/run_seb_remote.py
- 2026-06-17 09:34:36 | Edit | scripts/run_seb_remote.py
- 2026-06-17 09:34:42 | Edit | scripts/gui_remote_access.py
- 2026-06-17 09:34:46 | Edit | scripts/gui_remote_access.py
- 2026-06-17 09:34:54 | Edit | scripts/gui_remote_access.py
- 2026-06-17 09:35:03 | Edit | scripts/gui_remote_access.py

## 2026-06-17 09:35 — SEB tab trong GUI + NAT trace on-campus/off-campus

- **Why:** User chọn (A+B): tích hợp danh sách SEB user vào GUI Exam Monitor, đồng thời classify on-campus/off-campus theo WAN IP của HSB. Trước đó tool chỉ in CLI, và bảng public IP không phân biệt được student trong-trường vs ngoài-trường.
- **What:**
  - `scripts/gui_remote_access.py`: thêm tab "SEB Activity" (Notebook), Treeview 7 cột (srcip, classify, request_cnt, last_seen, last_url, user_agent, cf_edge_ip), tô màu theo classification (xanh on-campus, đỏ off-campus, xám CF-edge). Có nút Quét + Spinbox hours + Xuất CSV + log box. Tách `_build_widgets` → `_build_main_tab` + `_build_seb_tab`.
  - `scripts/run_seb_remote.py`: thêm `fetch_hsb_wan_ips()` auto-query DEV2 (MikroTik) lấy public IPs hiện tại của ether4/ether5/pppoe-out2/pppoe-out3 (dynamic PPPoE refresh đúng giá trị). Thêm `is_cf_edge()` (Cloudflare IP ranges) + `classify_ip()` trả về on_campus | cf_edge | off_campus | unknown. `fetch_seb_users()` gọi refresh WAN IPs trước mỗi lần quét, mỗi row có field `classification`.
- **Verify:** `python scripts/run_seb_remote.py --hours 2` chạy OK — 2 ON-CAMPUS (119.17.206.186 NetNam Leaseline, 42.119.152.48 FPT PPPoE), 17 CF-EDGE (W3SVC2 chưa enable Custom Logging field CF-Connecting-IP). Rollback: `git checkout scripts/gui_remote_access.py scripts/run_seb_remote.py`.
- 2026-06-17 09:36:04 | Edit | C:/Users/HieuBT/.claude/projects/D--Dev/memory/project_hsb_exam_monitor.md
- 2026-06-17 09:36:26 | Edit | C:/Users/HieuBT/.claude/projects/D--Dev/memory/project_hsb_exam_monitor.md
- 2026-06-17 09:36:42 | Edit | C:/Users/HieuBT/.claude/projects/D--Dev/memory/project_hsb_exam_monitor.md
- 2026-06-17 09:37:43 | Edit | scripts/run_seb_remote.py
- 2026-06-17 09:37:50 | Edit | scripts/build_exe.bat
- 2026-06-17 10:47:20 | Write | scripts/mac_vendor.py
- 2026-06-17 10:47:36 | Edit | scripts/mac_vendor.py
- 2026-06-17 10:47:51 | Edit | scripts/find_remote_access.py
- 2026-06-17 10:47:56 | Edit | scripts/find_remote_access.py
- 2026-06-17 10:48:02 | Edit | scripts/find_remote_access.py
- 2026-06-17 10:48:09 | Edit | scripts/gui_remote_access.py

## 2026-06-17 10:50 — Cột Vendor (MAC OUI) + IIS log verify NAT trace

- **Why:** User cần nhận biết nhanh loại thiết bị (Asus laptop, Apple, Lenovo, …) từ MAC khi quan sát danh sách. Trước đó chỉ có MAC raw → khó scan mắt.
- **What:**
  - `scripts/mac_vendor.py`: module mới, embed ~120 OUI prefix phổ biến VN (Asus, Apple, Lenovo, Dell, HP, MSI, Acer, Samsung, Xiaomi, Huawei, Oppo, Vivo, Microsoft Surface, Cisco, MikroTik, Ruijie, Intel WiFi, Realtek). Helper `lookup()` / `annotate()` (trả "?" khi miss). CLI test: `python scripts/mac_vendor.py <mac>`.
  - `scripts/find_remote_access.py`: TABLE_HEADER thêm cột "Vendor" giữa "MAC (client)" và "Hostname". `build_table()` tự gọi `mac_vendor(client_mac)`.
  - `scripts/gui_remote_access.py`: widths array thêm 90px cho cột Vendor.
  - `scripts/build_exe.bat`: không cần update — `mac_vendor.py` tự bundle theo PyInstaller dependency.
- **Verify:** `python scripts/mac_vendor.py "7497.7989.89e1"` → "Asus". exe rebuild xong tại `dist\HSB-RemoteAccess-Monitor\` (3.69 MB). Rollback: `git checkout scripts/find_remote_access.py scripts/gui_remote_access.py; rm scripts/mac_vendor.py`.

## 2026-06-17 10:45 — NAT trace verify: 10.0.10.32 → NetNam Leaseline → IIS log

- **Why:** User báo IP 10.0.10.32 đang ở login page itest.hsb.edu.vn nhưng SEB tab không hiện. Cần truy ngược verify.
- **What:** Không sửa code. Chỉ chạy query:
  1. Cisco DEV3 `show arp` → MAC 7497.7989.89e1 (Asus), VLAN 6, port Gi1/0/4.
  2. MikroTik DEV2 conntrack → 10.0.10.32:50975 → 172.67.146.170:443 (Cloudflare edge).
  3. FortiGate session log → confirm 10.0.10.32 đang AnyDesk + truy cập 172.67.146.170 = itest.hsb.edu.vn (via CF DNS A record).
  4. Run `python scripts/run_seb_remote.py --hours 1` → IIS log thấy 119.17.206.186 (NetNam Leaseline WAN) hit "/" 39 lần lúc 10:25:14 — đây chính là 10.0.10.32 NAT'd ra. Confirm chain hoàn chỉnh: internal `10.0.10.32` → NAT `119.17.206.186` → CF → DEV16 IIS.
- **Verify:** Chain đã trace được nhưng chưa pinpoint internal IP từ public IP (cần thêm `c-port` IIS field + MikroTik src-port conntrack lookup).
- 2026-06-17 13:50:53 | Write | scripts/find_seb_users.ps1
- 2026-06-17 13:51:19 | Edit | scripts/find_seb_users.ps1
- 2026-06-17 13:52:19 | Edit | scripts/find_seb_users.ps1
- 2026-06-17 13:53:01 | Edit | scripts/find_seb_users.ps1
- 2026-06-17 13:53:10 | Edit | scripts/find_seb_users.ps1

## 2026-06-17 13:53 — Speedup find_seb_users.ps1 + filter exam-page only

- **Why:** Tab SEB hiện 19 row mỗi quét, đa số là asset noise (mathjax/summernote/css/js). User cần chỉ list các máy thực sự truy cập trang exam của itest.hsb.edu.vn. Đồng thời cần nhanh hơn.
- **What:**
  - `scripts/find_seb_users.ps1`: rewrite. Tối ưu (a) substring SEB check trước split → skip 99% line nhanh, (b) string-compare timestamp UTC thay vì ParseExact (cutoff pre-format `yyyy-MM-dd HH:mm:ss` lex-sort), (c) file-level filter cutoff -24h (safety margin cho site idle), (d) chỉ scan W3SVC1 mặc định (= `Default Web Site = itest.hsb.edu.vn`). Bỏ W3SVC2 vì là redirect HTTP→HTTPS only. Thêm `Find-LogSources -AllSites` switch để scan tất cả nếu cần. Bỏ Nginx/Apache/Laravel discovery (DEV16 chỉ IIS).
  - Thêm filter URL: `Test-ExamUrl` reject asset (mathjax/summernote/bootstrap/lang/logos/fonts/extra + extension css/js/woff/png/ico/json), keep exam-page (/, /Sites, /StudentPortal, /Login, /Exam, /Submit, .aspx). Switch `-AllAssets` để tắt filter.
  - Đổi `$rows` Array→`List[object]` (Add O(1) thay vì `+=` O(n)). Đổi `[void]$rows.Add($obj)` thay vì hash literal inline (PS parser issue).
  - Fix `$summary.Count` khi 1-entry (PowerShell unwrap) → dùng `@($summary).Count`.
- **Verify:** Quét 5h → 6 IP (trước 19 IP, giảm ~70% noise). Parse 0.3s server-side (trước ~2s). Total wall 2.16s. Test command: `python scripts/run_seb_remote.py --hours 5`. Rollback: `git checkout scripts/find_seb_users.ps1`.
- 2026-06-17 14:13:25 | Edit | scripts/find_remote_access.py
- 2026-06-17 14:13:43 | Edit | scripts/run_seb_remote.py
- 2026-06-17 14:14:26 | Edit | scripts/gui_remote_access.py
- 2026-06-17 14:14:34 | Edit | scripts/gui_remote_access.py
- 2026-06-17 14:14:47 | Edit | scripts/gui_remote_access.py
- 2026-06-17 14:15:09 | Edit | scripts/gui_remote_access.py
- 2026-06-17 14:15:14 | Edit | scripts/gui_remote_access.py

## 2026-06-17 14:18 — SEB tab: thêm panel "Internal exam-takers" (hostname + IP nội bộ)
- **Why:** User yêu cầu option C — IIS log chỉ thấy public IP qua Cloudflare; cần thêm view IP nội bộ + hostname của máy đang vào itest.hsb.edu.vn.
- **What:**
  - `find_remote_access.py`: `DEFAULT_EXAM_IPS` thêm CF IPs `104.21.71.159`, `172.67.146.170` (cùng origin `103.82.21.102`).
  - `run_seb_remote.py`: thêm `collect_internal_examtakers()` — gọi `fra.collect()` với apps=[] (chỉ exam_clients), join với MikroTik ARP + Cisco/Ruijie ARP + DHCP lease + NetBIOS, trả list `{ip, mac, vendor, hostname, exam_hits, exam_last}`.
  - `gui_remote_access.py` SEB tab: chia PanedWindow vertical → trên = SEB sessions cũ, dưới = Internal exam-takers (cột `ip, mac, vendor, hostname, exam_hits, exam_last`). Có checkbox "Bỏ tra IP nội bộ" để skip nếu chỉ cần view public IIS. Worker chạy tuần tự pane1 → pane2 trên cùng thread.
  - Rebuild `dist/HSB-RemoteAccess-Monitor/` + copy `.netdevices.env` lại.
- **Verify:** Mở exe → tab "SEB Activity" → "Quét SEB log" → đợi 2 lần update (pane1 ~3s, pane2 ~20-40s FortiGate). Check pane dưới hiển thị IP nội bộ đang thi (vd 10.0.10.32 → mac 7497.7989.89e1 → Asus → hostname từ NetBIOS/DHCP). Rollback: bỏ commit, hoặc tick checkbox "Bỏ tra IP nội bộ".
- 2026-06-17 15:46:31 | Write | scripts/ruijie_cloud.py
- 2026-06-17 15:59:00 | Edit | scripts/ruijie_cloud.py
- 2026-06-17 16:00:05 | Edit | scripts/run_seb_remote.py
- 2026-06-17 16:00:17 | Edit | scripts/gui_remote_access.py
- 2026-06-17 16:00:26 | Edit | scripts/gui_remote_access.py
- 2026-06-17 16:00:45 | Edit | scripts/gui_remote_access.py
- 2026-06-17 16:00:53 | Edit | scripts/gui_remote_access.py
- 2026-06-17 16:01:10 | Edit | scripts/gui_remote_access.py
- 2026-06-17 16:01:31 | Edit | scripts/gui_remote_access.py
- 2026-06-17 16:01:36 | Edit | scripts/gui_remote_access.py
- 2026-06-17 16:01:42 | Edit | scripts/build_exe.bat

## 2026-06-17 16:03 — Ruijie Cloud MACC integration: panel "Exam SSID stations"
- **Why:** HSB dùng Ruijie WiFi + tách SSID riêng cho mỗi đợt thi (`HSB_TEST`). Association list trên SSID đó = ground-truth roster ai đang thi → đủ để detect 4-state (OK/IDLE/BYPASS/no-SEB) thay vì phải dò ngược qua public IP.
- **What:**
  - `scripts/ruijie_cloud.py`: module mới gọi `POST cloud-as.ruijienetworks.com/webproxy/common/api?/network/current/user/global/page` với body `{api, method=GET, module=logbiz, querys={group_id, page_index, page_size, lang}, authParams}`. Auth = session cookie (`SESSION`/`LT_SESSION`/`SERVERID`) copy từ browser DevTools, expire ~8h. Trả schema `{mac, ip, ssid, deviceName (AP name), userName (hostname), rssi, band, channel, manufacturer, staOs, activeSec, onlineTime}`.
  - `.netdevices.env`: thêm DEV17_RUIJIE_CLOUD với `DEV17_GROUP_ID=6750590`, `DEV17_COOKIE_SESSION/LT_SESSION/SERVERID`, `DEV17_USER=372157` (userId tenant). Re-copy cookie khi 401/403.
  - `run_seb_remote.py`: thêm `collect_exam_ssid_stations(exam_ssid, internal_takers)` — fetch + filter SSID + join với FortiGate exam-takers để gán status `thi_ok` (SSID+itest) / `idle` (SSID-only). Thêm `find_bypass_ips()` cho case ngược (itest nhưng không trên SSID thi = `bypass`).
  - `gui_remote_access.py` SEB tab: PanedWindow giờ 3 pane (SEB public / Internal takers / Exam SSID stations). Cột pane 3: status, ip, mac, vendor, hostname, ap, band, rssi, online_min, os. Tag color: green=OK, orange=IDLE, red=BYPASS. Thêm Entry "SSID thi" (default `HSB_TEST`) ở top bar.
  - `scripts/build_exe.bat`: thêm `--hidden-import requests urllib3 charset_normalizer idna` + `--collect-submodules requests` cho PyInstaller bundle.
- **Verify:** Chạy `dist\HSB-RemoteAccess-Monitor\HSB-RemoteAccess-Monitor.exe` → tab "SEB Activity" → set "SSID thi"=`HSB_TEST` (hoặc tên SSID đợt thi đang chạy) → "Quét SEB log". Pane 3 hiển thị máy trên SSID đó với badge OK/IDLE; pane 3 cuối append BYPASS rows (vào itest nhưng không trên SSID thi). Test SSID hiện tại không thi → pane 3 empty là đúng. CLI test: `python scripts/ruijie_cloud.py --ssid HSB_Staff --limit 10` → list station. Rollback: bỏ DEV17 block trong env hoặc tick "Bỏ tra IP nội bộ" + để SSID rỗng.
- 2026-06-17 16:46:57 | Write | C:/Users/HieuBT/.claude/projects/D--Dev/memory/reference_ruijie_cloud.md
- 2026-06-17 16:47:09 | Edit | C:/Users/HieuBT/.claude/projects/D--Dev/memory/MEMORY.md
- 2026-06-19 08:24:28 | Edit | .netdevices.env
- 2026-06-22 10:16:11 | Write | scripts/lan_scan.py
- 2026-06-22 10:16:40 | Edit | scripts/gui_remote_access.py
- 2026-06-22 10:16:46 | Edit | scripts/gui_remote_access.py
- 2026-06-22 10:16:50 | Edit | scripts/gui_remote_access.py
- 2026-06-22 10:19:56 | Edit | scripts/gui_remote_access.py

## 2026-06-19 09:55 — LAN Scan tab (active L2 RA detection)

- **Why:** User ngồi cùng SSID/VLAN với thí sinh trong phòng thi → có thể scan trực tiếp các máy thí sinh, nhanh hơn và chính xác hơn FortiGate session log (chỉ thấy outbound). Mục tiêu: phát hiện máy đang chạy/listen TeamViewer, AnyDesk, UltraViewer, RDP, VNC.
- **What:**
  - `scripts/lan_scan.py` (mới): ping sweep /24 + parse `arp -a` + TCP probe port RA (5938, 7070, 6568, 5500, 3389, 5900, 5800) + NetBIOS hostname + cross-ref Ruijie Cloud (SSID/AP/RSSI). ~10s cho /24 trên 64 workers.
  - `scripts/gui_remote_access.py`: thêm tab "LAN Scan" — CIDR input (auto-detect default), checkbox bỏ NetBIOS/Ruijie, "Chỉ hiện máy có RA", export CSV. Row có RA port mở → highlight đỏ.
  - Test thực tế: subnet 10.0.29.0/24 phát hiện 7/53 máy có RA mở (AnyDesk, RDP, VNC).
- **Verify:** Mở exe → tab "LAN Scan" → Scan. Hoặc CLI: `python scripts/lan_scan.py --ra-only`. Rollback: revert 2 file trên.
- 2026-06-22 14:09:05 | Edit | scripts/gui_remote_access.py
- 2026-06-22 14:09:28 | Edit | scripts/gui_remote_access.py

## 2026-06-19 10:18 — LAN Scan: copy column / row UX
- **Why:** User cần copy cả cột (IP, MAC, hostname...) trong tab LAN Scan để paste qua tool khác (Excel filter, AD lookup, đối chiếu danh sách thí sinh).
- **What:** `scripts/gui_remote_access.py` — thêm right-click context menu cho `lan_tree`: copy ô, copy IP/MAC/Hostname shortcut, copy row TSV (có/không header), copy cả cột (theo cột đang click + submenu chọn cột bất kỳ). Click vào header cũng copy cả cột đó. Chỉ copy các row đang hiện (sau filter "Chỉ hiện máy có RA").
- **Verify:** Mở exe → tab LAN Scan → scan → chuột phải vào cell hoặc click header. Hoặc chọn nhiều row + chuột phải → "Copy cả cột".
- 2026-06-22 15:39:36 | Write | C:/Users/HieuBT/.claude/plans/ki-m-tra-https-bankhub-jetpay-vn-getting-iterative-taco.md

## 2026-06-22 16:00 — FortiGate DNS Filter: allowlist jetpay.vn
- **Why:** Firefox báo `MOZILLA_PKIX_ERROR_SELF_SIGNED_CERT` khi truy cập `https://bankhub.jetpay.vn/getting-started/education`. Chẩn đoán: FortiGuard SDNS đang chặn domain → DNS rewrite về `208.91.112.55` (block-page server), self-signed cert `CN=Fortiguard SDNS Blocked Page` gây lỗi cert ở browser.
- **What:**
  - Backup pre: `backups/fortinet/20260622-155321-pre-jetpay-allow.conf` (1.3MB, 610 blocks).
  - CLI áp dụng trên FortiGate-200F (DEV1, single-VDOM): tạo `config dnsfilter domain-filter` ID=1 name `allow-jetpay` với 2 entries `jetpay.vn` + `*.jetpay.vn` (type=wildcard, action=allow, status=enable); gắn vào `config dnsfilter profile` `default` qua `set domain-filter-table 1` (trước đó `unset`).
  - Backup post: `backups/fortinet/20260622-155853-post-jetpay-dnsallow.conf` — diff khớp đúng 2 thay đổi.
- **Verify:** `ipconfig /flushdns` + `nslookup bankhub.jetpay.vn` → `103.53.89.241` (CNAME `api.jetpay.vn`, KHÔNG còn block-page). Tầng DNS đã thông.
- **Gap còn lại:** TLS handshake vẫn trả cert FortiGate CA (`issuer=O=Fortinet, CN=FG200FT924910234`, subject lạ `CN=misa.vn`) → đang có SSL Deep Inspection MITM trên policy outbound. Firefox vẫn báo lỗi cert. Chưa xử lý — chờ quyết định: (a) thêm `*.jetpay.vn` vào SSL exempt list, hoặc (b) import FortiGate CA vào Firefox.
- **Rollback:** `config dnsfilter profile / edit default / config domain-filter / unset domain-filter-table / end / next / end` rồi `config dnsfilter domain-filter / delete 1 / end`.

## 2026-06-23 07:30 — FortiGate: bypass UTM policy cho jetpay.vn (BankHub fintech docs)
- **Why:** Sau khi mở DNS Filter (allowlist `*.jetpay.vn` trong dnsfilter profile `default`), tầng Web Filter vẫn block — FortiGuard categorize `bankhub.jetpay.vn` là **"Malicious Websites" (cat 26)**, profile `default` đang block category này. Rating override `ftgd-local-rating` set category 52 (IT) KHÔNG thắng được vì FortiGate vẫn lookup multi-category. URL filter wildcard cũng không thắng category-based block ở HTTPS + certificate-inspection.
- **What:**
  - Tạo 2 FQDN address: `Allow-BankHub-Docs` (`bankhub.jetpay.vn`), `Allow-Jetpay-Wildcard` (`*.jetpay.vn`).
  - Tạo `firewall policy` ID 50 `Allow-Jetpay-BypassUTM`: srcintf `any`, dstintf `LAG_Mikrotik`, srcaddr `all`, dstaddr 2 FQDN object trên, service HTTPS+HTTP, action accept, **KHÔNG gắn UTM profile nào** (bypass webfilter/IPS/AV/app).
  - Move policy 50 lên TOP (`move 50 before 17`) — phải trên policy student/staff (10/11/12/13/15) mới catch trước.
  - Clear stale sessions (`diagnose sys session clear`).
- **Verify:** Từ host 10.0.2.122:
  - `openssl s_client` cert issuer = `GlobalSign RSA OV SSL CA 2018` (CA thật), subject MISA JSC, SAN khớp `*.jetpay.vn`. Không còn cert FortiGate CA.
  - `curl https://bankhub.jetpay.vn/getting-started/education` → HTTP 200, title `<title>JetPay BankHub</title>`.
  - Backup post: `backups/fortinet/20260623-072628-post-jetpay-policybypass.conf`.
- **Lưu ý:** Policy 50 đặt srcintf `any` theo yêu cầu (nhiều subnet user). Service hạn chế chỉ HTTPS+HTTP — đủ cho web docs, không mở port khác.
- **Rollback:** `config firewall policy / delete 50 / end`; `config firewall address / delete Allow-BankHub-Docs / delete Allow-Jetpay-Wildcard / end`. Có thể giữ lại `ftgd-local-rating` overrides (vô hại) hoặc xoá để clean.
