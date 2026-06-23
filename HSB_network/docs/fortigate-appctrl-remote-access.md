# FortiGate-200F — Bật Application Control để phát hiện remote-access tools

**Mục tiêu:** Phát hiện máy trong LAN đang chạy AnyDesk / TeamViewer / UltraViewer / RustDesk / Splashtop.
**Action:** Monitor (log, không chặn). Đổi sang `block` sau khi xác nhận policy với ban giám hiệu.
**Thiết bị:** DEV1 = FortiGate-200F (`192.168.1.1`).

---

## 0. Backup trước (BẮT BUỘC theo CLAUDE.md)

```bash
# pre-backup
python scripts/forti_backup.py --dev 1 --tag pre
# → backups/fortinet/<YYYYMMDD-HHMMSS>-pre.conf
ls -la backups/fortinet/ | tail -3
```

**KHÔNG được chạy bước 1–4 nếu pre-backup fail hoặc size < 5 KB.**

---

## 1. Tạo Application Control profile

Category `Remote.Access` (id `25` trên FortiGuard) → action **pass + log** (Monitor).
Đồng thời pin thêm signature cụ thể theo tên để chắc chắn bắt được kể cả khi category drift.

```cfg
config global
config application list
    edit "remote-access-monitor"
        set comment "Monitor AnyDesk/TeamViewer/UltraViewer/RustDesk/Splashtop"
        config entries
            edit 1
                set category 25
                set action pass
                set log enable
            next
            edit 10
                set application 16009 31077 40568 47353 50330
                # 16009 TeamViewer, 31077 AnyDesk, 40568 UltraViewer,
                # 47353 RustDesk,   50330 Splashtop
                # (ID có thể khác theo FortiGuard DB — verify bằng:
                #  diagnose application list | grep -iE "anydesk|teamviewer|ultra|rustdesk|splashtop")
                set action pass
                set log enable
            next
        end
        set other-application-action pass
        set unknown-application-action pass
    next
end
end
```

> ⚠️ Trước khi paste block `edit 10`, chạy lệnh verify ở bước 1a để lấy đúng signature ID:

### 1a. Verify signature ID (read-only)

```cfg
diagnose application list | grep -iE "anydesk|teamviewer|ultraviewer|rustdesk|splashtop"
```

Lấy số ở cột `App-id:` → thay vào block `edit 10`.

---

## 2. Bật SSL inspection certificate-inspection trên policy

Profile `certificate-inspection` có sẵn trên FortiOS — chỉ đọc SNI, **không decrypt**,
không cần CA, không ảnh hưởng cert pinning. Đủ để App Control nhận diện app TLS.

(Không cần lệnh tạo profile — đã có sẵn.)

---

## 3. Xác định policy LAN→WAN cần gắn profile

```cfg
config global
show firewall policy | grep -B1 -A8 "srcintf"
end
```

Tìm các policy có `srcintf` là interface LAN (hoặc zone `lan`) và `dstintf` là WAN.
Ghi lại danh sách **policy ID** sẽ áp dụng.

---

## 4. Gắn profile vào policy

**Thay `<ID>` bằng từng ID tìm được ở bước 3.** Mỗi policy 1 block:

```cfg
config firewall policy
    edit <ID>
        set utm-status enable
        set application-list "remote-access-monitor"
        set ssl-ssh-profile "certificate-inspection"
        set logtraffic all
    next
end
```

> Tip: Nếu policy đã có `application-list` khác (vd block facebook), không paste đè —
> cần merge thủ công hoặc tạo profile mới gộp cả 2 mục đích.

---

## 5. Post-backup + verify

```bash
# post-backup
python scripts/forti_backup.py --dev 1 --tag post

# Diff pre vs post
diff backups/fortinet/<ts>-pre.conf backups/fortinet/<ts>-post.conf | head -100
```

Verify trên FortiGate:

```cfg
diagnose test application appctrl 1     # show app-ctrl stats
execute log filter category 2
execute log filter field app AnyDesk
execute log display
```

Hoặc chạy script join:

```bash
python scripts/find_remote_access.py
```

---

## Rollback

Nếu cần gỡ:

```cfg
config firewall policy
    edit <ID>
        unset application-list
        unset ssl-ssh-profile
    next
end

config application list
    delete "remote-access-monitor"
end
```

Hoặc restore từ `<ts>-pre.conf`:

```cfg
execute restore config <method> <filename>
```

(Method: `tftp`, `scp`, `usb`… tùy phương tiện sẵn có.)

---

## Ghi chú vận hành

- **Log volume:** với `logtraffic all`, FortiGate-200F sẽ log tất cả session — đĩa nội bộ có thể đầy nhanh nếu LAN đông. Nếu chỉ cần log app-ctrl, đổi `set logtraffic utm`.
- **Hiệu năng:** certificate-inspection nhẹ (~3–5% CPU). Deep-SSL-inspection nặng hơn (~15–20%) và có thể vỡ cert pinning của một số app — **không khuyến nghị** cho lần đầu.
- **Privacy:** Việc log danh sách app đang chạy của giáo viên/nhân viên cần thông báo + có policy nội bộ phê duyệt trước khi đổi action sang `block`.
