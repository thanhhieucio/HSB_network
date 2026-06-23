# Plan — Multi-WAN PCC Load-Balance (item #5)

**Device:** MikroTik CCR2004-16G-2S+ (192.168.100.1, RouterOS 7.15.2)
**Decision date:** 2026-06-04 — chốt **Option B (PCC)** thay vì Failover
**Status:** ⚪ Planned, chưa triển khai. Cần cửa sổ bảo trì ngoài giờ học.
**Author:** HieuBT (IT Manager) + Claude
**Risk:** 🔴 Critical — đụng default route + NAT outbound + mangle, sai có thể đứt Internet toàn trường.

---

## 1. Mục tiêu

- Tận dụng đồng thời băng thông của **cả 4 ISP** (Leaseline + FTTH + Viettel + FPT) thay vì ECMP hash random.
- Mỗi `connection` được pin cố định vào 1 WAN duy nhất (không "flip" giữa các public IP — tránh đứt session web/banking/Office365).
- **Pinning bắt buộc:**
  - IPSec inbound 500/4500 → cố định **Viettel** `27.72.89.8` (vì DSTNAT IPSec đang trỏ về đây)
  - RTSP 554 inbound → cố định **Leaseline** `119.17.206.186` (camera 172.16.9.178)
  - Router-originated traffic (DNS, NTP, package-update, MikroTik telemetry) → main table, primary = Leaseline (stable, static)
- Auto failover: nếu 1 ISP chết → traffic tự dồn sang 3 ISP còn lại (check-gateway ping).

## 2. Tình trạng hiện tại (baseline 2026-06-04)

### 2.1 4 ISP interfaces
| Interface | ISP | Public IP | Gateway | Type |
|---|---|---|---|---|
| `ether4_Leaseline_NetNam` | NetNam Leaseline | 119.17.206.186/29 static | 119.17.206.185 | Ethernet |
| `ether5_FTTH_NetNam` | NetNam FTTH | 101.96.122.185/26 static | 101.96.122.129 | Ethernet |
| `pppoe-out2` | Viettel | 27.72.89.8 dynamic | dynamic | PPPoE (`add-default-route=yes`) |
| `pppoe-out3` | FPT | 42.119.154.42 dynamic | dynamic | PPPoE (`add-default-route=yes`) |

### 2.2 Routing hiện tại (main table)
```
0.0.0.0/0 → 119.17.206.185  distance=1   (Leaseline)
0.0.0.0/0 → 101.96.122.129  distance=1   (FTTH)
0.0.0.0/0 via pppoe-out2     distance=1   (Viettel, auto từ pppoe-client)
0.0.0.0/0 via pppoe-out3     distance=1   (FPT, auto từ pppoe-client)
```
→ ECMP 4-way theo hash `src+dst` per-flow. **Vấn đề:** kernel hash không đều, các flow lớn (Office365, Zoom) chỉ chạy 1 link; user thấy "khi nhanh khi chậm".

### 2.3 NAT srcnat hiện tại
```
masquerade out-interface=ether4_Leaseline_NetNam
masquerade out-interface=ether5_FTTH_NetNam
masquerade out-interface=pppoe-out2
masquerade out-interface=pppoe-out3
```
→ OK, không cần đổi (PCC sẽ pin connection xong, packet ra interface nào thì masq interface đó).

### 2.4 DSTNAT pinning yêu cầu giữ nguyên
- IPSec 500/4500 dst-address=27.72.89.8 → 192.168.100.2 (FortiGate)
- RTSP 554 dst-address=119.17.206.186 → 172.16.9.178 (camera)

### 2.5 Routing tables đã có (sẵn)
- `main` (default)
- `DiNetNam` (đã có default route 119.17.206.185) — sẽ rename/reuse cho Leaseline
- `FTTH_NETNAM` (đã có default route 101.96.122.129) — reuse cho FTTH
- `to_pppoe2` (default disabled) — sẽ enable + reuse cho Viettel
- Cần tạo mới: `to_pppoe3` cho FPT

## 3. Thiết kế PCC

### 3.1 Tỉ lệ chia (cấu hình ban đầu — đều 4 nhóm)
```
per-connection-classifier=both-addresses:4/0  → WAN1 Leaseline
per-connection-classifier=both-addresses:4/1  → WAN2 FTTH
per-connection-classifier=both-addresses:4/2  → WAN3 Viettel
per-connection-classifier=both-addresses:4/3  → WAN4 FPT
```
Sau 1 tuần đo lưu lượng, có thể chỉnh tỉ lệ (ví dụ Leaseline cao hơn vì stable nhất) bằng cách dùng nhiều rule cùng nhóm `denominator`.

### 3.2 Hash key
Dùng `both-addresses` (src+dst IP) — connection từ **cùng 1 client tới cùng 1 server** luôn pin cùng 1 WAN → tránh break session HTTPS/login.
Không dùng `both-addresses-and-ports` vì Office365/Google dùng nhiều port → 1 user vẫn bị chia → broken SSO.

### 3.3 Routing tables
| Table | Default route | Mục đích |
|---|---|---|
| `main` | Leaseline primary, 3 còn lại distance cao hơn | Router-originated (DNS/NTP/update), routes nội bộ |
| `to_leaseline` | gw=119.17.206.185 | PCC nhóm 0 |
| `to_ftth` | gw=101.96.122.129 | PCC nhóm 1 |
| `to_viettel` | gw=pppoe-out2 | PCC nhóm 2 |
| `to_fpt` | gw=pppoe-out3 | PCC nhóm 3 |

### 3.4 Check-gateway failover
Mỗi default route trong main table có `check-gateway=ping` + `distance` khác nhau:
```
distance=1  via Leaseline
distance=2  via FTTH
distance=3  via Viettel (pppoe-out2)
distance=4  via FPT (pppoe-out3)
```
→ Khi 1 WAN chết, mangle rule reroute sang next-best (xem 3.5).

### 3.5 Mangle flow (đầy đủ)

**Bước 1 — Bypass cho traffic local/management/pinned:**
```
chain=prerouting action=accept dst-address-type=local                    # vào router không mark
chain=prerouting action=accept dst-address=192.168.0.0/16                # LAN-to-LAN
chain=prerouting action=accept dst-address=10.0.0.0/8                    # LAN-to-LAN
chain=prerouting action=accept dst-address=172.16.0.0/12                 # LAN-to-LAN
chain=prerouting action=accept in-interface=bond-to-fw protocol=tcp dst-port=554   # RTSP đã DSTNAT về camera, không cần PCC
```

**Bước 2 — Mark connection đã có (skip nếu connection-mark đã set):**
```
chain=prerouting action=mark-connection new-connection-mark=Leaseline_conn \
    in-interface=bond-to-fw connection-state=new \
    per-connection-classifier=both-addresses:4/0 passthrough=yes
chain=prerouting action=mark-connection new-connection-mark=FTTH_conn \
    in-interface=bond-to-fw connection-state=new \
    per-connection-classifier=both-addresses:4/1 passthrough=yes
chain=prerouting action=mark-connection new-connection-mark=Viettel_conn \
    in-interface=bond-to-fw connection-state=new \
    per-connection-classifier=both-addresses:4/2 passthrough=yes
chain=prerouting action=mark-connection new-connection-mark=FPT_conn \
    in-interface=bond-to-fw connection-state=new \
    per-connection-classifier=both-addresses:4/3 passthrough=yes
```

**Bước 3 — Mark routing dựa trên connection-mark:**
```
chain=prerouting action=mark-routing new-routing-mark=to_leaseline \
    connection-mark=Leaseline_conn in-interface=bond-to-fw passthrough=no
chain=prerouting action=mark-routing new-routing-mark=to_ftth \
    connection-mark=FTTH_conn in-interface=bond-to-fw passthrough=no
chain=prerouting action=mark-routing new-routing-mark=to_viettel \
    connection-mark=Viettel_conn in-interface=bond-to-fw passthrough=no
chain=prerouting action=mark-routing new-routing-mark=to_fpt \
    connection-mark=FPT_conn in-interface=bond-to-fw passthrough=no
```

**Bước 4 — Router-originated (chain=output) → ép vào main, KHÔNG mark:**
```
chain=output action=accept                                               # router tự đi main, không bị PCC
```

### 3.6 Inbound pinning — DSTNAT đã có

DSTNAT hiện tại tự xử lý:
- IPSec inbound đến `27.72.89.8` → kernel reply qua interface mà packet vào (pppoe-out2/Viettel) bằng `connection-state=established/related` (ngầm định).
- RTSP 554 đến `119.17.206.186` → reply qua Leaseline.

**Phải đảm bảo:** mangle bước 1 đã `accept` cho `connection-state=established,related` → reply packet không bị mark lại.

Bổ sung rule **đầu chain prerouting**:
```
chain=prerouting action=accept connection-state=established,related
```

### 3.7 MSS clamp cho PPPoE (tránh path-MTU blackhole)
```
chain=forward action=change-mss new-mss=1452 protocol=tcp \
    tcp-flags=syn out-interface=pppoe-out2 tcp-mss=!0-1452
chain=forward action=change-mss new-mss=1452 protocol=tcp \
    tcp-flags=syn out-interface=pppoe-out3 tcp-mss=!0-1452
```
NetNam ethernet (MTU 1500) không cần clamp.

## 4. Risk analysis

| Đối tượng | Ảnh hưởng | Mitigation |
|---|---|---|
| End-user web/HTTPS | 🟡 Có thể đứt session khi áp mangle lần đầu (các connection cũ chưa có mark → fall qua route distance=1 → Leaseline) | Áp ngoài giờ học. Connection mới sẽ pin đúng. |
| Office365/Google Workspace | 🟢 Không (hash `both-addresses` giữ 1 user-1 server cùng WAN) | Verify sau khi áp: login lại không bị "vùng lạ". |
| VPN IPSec (vpnhsb) | 🟢 Không (DSTNAT về FortiGate, connection-state=established skip PCC) | Test dial-up sau khi áp. |
| Camera 172.16.9.178 (RTSP inbound) | 🟢 Không (rule bypass dst-port=554 + established) | Test stream sau khi áp. |
| FortiGate→Internet (FortiGuard update) | 🟡 Source IP có thể flip giữa 4 public IP → một số API geo-IP có thể block | Pin FortiGate IP `192.168.100.2` vào 1 WAN bằng routing rule. |
| Router-originated DNS/NTP/update | 🟢 chain=output bypass → đi main → Leaseline primary | Verify `/system package update check-for-updates` chạy ngon. |
| MikroTik out-of-band mgmt | 🟢 mgmt rule (10.0.0.0/16 + 192.168.100.0/30) đã có | Vẫn ssh được từ LAN admin. |

## 5. Kế hoạch áp dụng (procedure)

### 5.1 Tiền điều kiện
- [ ] Cửa sổ bảo trì: tối thứ 7 hoặc sáng chủ nhật, **ngoài giờ học (sau 21:00 hoặc trước 7:00)**.
- [ ] Có 2 người: HieuBT (apply) + 1 IT đứng physical bên router (rollback bằng console nếu mất SSH).
- [ ] Đã có cáp console + kit để vào router qua serial nếu cần.
- [ ] Báo BGH/giáo viên trực: "Internet có thể chập chờn 5-10 phút lúc XX:XX".

### 5.2 Backup mandatory (theo CLAUDE.md)
```bash
MSYS_NO_PATHCONV=1 python scripts/netconn.py 2 "/export file=pre-pcc-$(date +%Y%m%d-%H%M)"
MSYS_NO_PATHCONV=1 python scripts/netconn.py 2 "/system backup save name=pre-pcc-$(date +%Y%m%d-%H%M)"
# SFTP về backups/router-mikrotic/, verify size > 0
```

### 5.3 Kill-switch scheduler (rollback tự động sau 10 phút)
```
/system scheduler add name=pcc-rollback start-time=startup interval=10m \
    on-event="/import file-name=pre-pcc-XXXX.rsc"
# Khi áp xong + verify OK → xoá scheduler ngay.
```
(Optional — vì hầu hết mistakes vẫn cho phép SSH từ LAN admin, không cần lock-out auto-rollback.)

### 5.4 Thứ tự apply (atomic per step)

**Step 1 — Tạo routing tables**
```
/routing table add fib name=to_leaseline
/routing table add fib name=to_ftth
/routing table add fib name=to_viettel
/routing table add fib name=to_fpt
# (DiNetNam, FTTH_NETNAM, to_pppoe2 cũ — giữ tạm, xoá sau khi verify)
```

**Step 2 — Tạo default route mỗi table (chưa có check-gateway)**
```
/ip route add dst-address=0.0.0.0/0 gateway=119.17.206.185 routing-table=to_leaseline
/ip route add dst-address=0.0.0.0/0 gateway=101.96.122.129 routing-table=to_ftth
/ip route add dst-address=0.0.0.0/0 gateway=pppoe-out2     routing-table=to_viettel
/ip route add dst-address=0.0.0.0/0 gateway=pppoe-out3     routing-table=to_fpt
```

**Step 3 — Adjust main table (failover order, KHÔNG xoá ECMP cũ vội)**
```
/ip route add dst-address=0.0.0.0/0 gateway=119.17.206.185 distance=1 check-gateway=ping comment="primary-leaseline"
/ip route add dst-address=0.0.0.0/0 gateway=101.96.122.129 distance=2 check-gateway=ping comment="failover-ftth"
# Viettel/FPT default routes đã có từ pppoe-client add-default-route=yes → set distance=3, 4
/ip route set [find comment~"pppoe-out2"] distance=3
/ip route set [find comment~"pppoe-out3"] distance=4
# Disable 2 ECMP cũ:
/ip route disable [find dst-address="0.0.0.0/0" gateway=119.17.206.185 !comment]
/ip route disable [find dst-address="0.0.0.0/0" gateway=101.96.122.129 !comment]
```

**Step 4 — Mangle (atomic via single import-by-paste)**
Soạn 1 file `.rsc` chứa toàn bộ mangle (3.5), paste 1 lần. Tránh trạng thái nửa-vời.

**Step 5 — MSS clamp** (3.7)

**Step 6 — Verify (xem section 6)**

### 5.5 Rollback (nếu fail)
- Quick: `/system scheduler enable pcc-rollback` + đợi 10 phút **hoặc**
- Manual: `/import file-name=pre-pcc-XXXX.rsc` từ SSH/Winbox **hoặc**
- Console: vào serial, `/system reset-configuration` + restore `.backup`.

## 6. Verify checklist

### 6.1 Connectivity
- [ ] `/ping 8.8.8.8 count=10` từ router → OK (chạy main table → Leaseline primary)
- [ ] `/ping 8.8.8.8 routing-table=to_leaseline count=5` → reply có TTL hợp lý
- [ ] `/ping 8.8.8.8 routing-table=to_ftth count=5`
- [ ] `/ping 8.8.8.8 routing-table=to_viettel count=5`
- [ ] `/ping 8.8.8.8 routing-table=to_fpt count=5`

### 6.2 Pinning hoạt động
- [ ] Từ 1 client trong LAN (vd 10.0.5.10), curl `ifconfig.me` 4 lần liên tiếp → **4 lần ra cùng 1 public IP** (cùng client+server = cùng nhóm hash)
- [ ] Từ 4 client khác nhau, curl `ifconfig.me` → quan sát ~25% mỗi public IP
- [ ] `/ip firewall connection print where connection-mark~"_conn"` → count đều giữa 4 nhóm

### 6.3 Pinned services
- [ ] FortiGate VPN dial-up: `vpnhsb` từ ngoài → endpoint `27.72.89.8:500` → kết nối được
- [ ] Camera RTSP: stream `rtsp://119.17.206.186:554/...` từ ngoài → mở được
- [ ] FortiGate FortiGuard: `diagnose test update info` → vẫn pull được (source IP có thể flip — chấp nhận)

### 6.4 Failover test
- [ ] **Tạm thời** disable `ether5_FTTH_NetNam` (hoặc unplug cable FTTH):
  - Check `/ip route print where active` → 0.0.0.0/0 còn 3 route active
  - Mangle rule nhóm FTTH (`new-routing-mark=to_ftth`) → traffic đi đâu? (vì table to_ftth không còn gateway → routing fall-back vào main? **CẦN VERIFY**)
- [ ] Re-enable FTTH → traffic phục hồi.

### 6.5 Post-monitor 24h
- [ ] `/queue simple` hoặc `/interface monitor-traffic` → 4 WAN cùng có traffic outbound
- [ ] FortiGate logs: không có spike "connection reset by peer" bất thường
- [ ] Office365/Google login không bị "vùng lạ" challenge bất thường

## 7. Post-apply cleanup (sau 1 tuần stable)

- Xoá routing-table `DiNetNam`, `FTTH_NETNAM`, `to_pppoe2` (legacy)
- Xoá `/routing rule action=lookup src-address=172.16.9.178/32 table=to_pppoe2` (legacy)
- Xoá routes ECMP cũ đã disable
- Update `docs/optimization-router-mikrotic.md` item #5 → ✅ Done
- Backup post-final → `backups/router-mikrotic/post-pcc-stable-YYYYMMDD.rsc`

## 8. Câu hỏi cần chốt trước khi apply

1. **Cửa sổ bảo trì:** đề xuất tối thứ 7 (22:00-23:30). OK?
2. **Có cần dual-person + console standby không?** (Khuyến nghị có, vì lần đầu áp PCC.)
3. **Tỉ lệ 4 nhóm đều** hay ưu tiên Leaseline cao hơn (vd 40% Lease + 30% FTTH + 15% Viettel + 15% FPT)? Mặc định: chia đều, đo 1 tuần rồi tinh chỉnh.
4. **Kill-switch auto-rollback 10 phút** bật hay không? (Khuyến nghị: tắt — vì áp xong sẽ verify ngay tại chỗ, scheduler giật lại sẽ làm rối.)
5. **FortiGate source-IP pinning** vào 1 WAN cụ thể (cho FortiGuard) hay để PCC tự chia? Khuyến nghị: pin vào Leaseline (table `to_leaseline` qua routing-rule `src-address=192.168.100.2/32`).

---
**Status tracking:**
- 2026-06-04: Plan draft v1 — chờ chốt 5 câu hỏi trên + lên lịch maintenance window.
