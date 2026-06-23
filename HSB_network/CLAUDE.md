# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 🔴 MANDATORY: Backup-before-modify

**Trước MỌI thay đổi cấu hình trên thiết bị mạng (MikroTik, FortiGate, …), agent BẮT BUỘC:**

1. **Export config trên thiết bị** → file timestamp.
2. **Download file đó về `backups/<device>/`** trong repo này.
3. **Verify file tồn tại + size > 0** trước khi gửi bất kỳ lệnh `add` / `set` / `remove` nào.
4. Chỉ khi 3 bước trên xong mới được sửa.
5. **Sau** khi sửa: export lần 2 (`post-<timestamp>.rsc`) để có diff đối chiếu.

Nếu bước nào fail → **STOP, không sửa**, báo user.

### Quy ước file backup

```
backups/<device-name>/<YYYYMMDD-HHMMSS>-pre.rsc
backups/<device-name>/<YYYYMMDD-HHMMSS>-post.rsc
backups/<device-name>/<YYYYMMDD-HHMMSS>-pre.backup   # binary, nếu có
```

- `device-name` = `DEV*_NAME` đã slug hoá (vd `router-mikrotic`, `fortinet`).
- Timestamp lấy theo **giờ local của máy chạy script**, không phải giờ thiết bị.
- File `.rsc` = plaintext export (dễ diff). `.backup` = binary (gồm users/keys, để rollback toàn bộ).
- Backups là dữ liệu vận hành, **không commit lên git** (đã/sẽ có trong `.gitignore`).

### Procedure cho MikroTik (qua `scripts/netconn.py`)

```bash
# 1. Trigger export trên router
MSYS_NO_PATHCONV=1 python scripts/netconn.py 2 "/export file=pre-20260604-1130"

# 2. Trigger backup binary (optional, khuyến nghị)
MSYS_NO_PATHCONV=1 python scripts/netconn.py 2 "/system backup save name=pre-20260604-1130"

# 3. Đợi 2–3 giây cho RouterOS ghi file xong, rồi SFTP về local
#    (paramiko SFTP client — cùng credentials DEV2_*)
python - <<'PY'
import paramiko
from pathlib import Path
from scripts.netconn import ENV_PATH, get_device, load_env
dev = get_device(load_env(ENV_PATH), 2)
dest = Path("backups/router-mikrotic"); dest.mkdir(parents=True, exist_ok=True)
t = paramiko.Transport((dev["host"], dev["port"]))
t.connect(username=dev["user"], password=dev["password"])
sftp = paramiko.SFTPClient.from_transport(t)
for remote in ["pre-20260604-1130.rsc", "pre-20260604-1130.backup"]:
    local = dest / remote
    sftp.get(remote, str(local))
    print(local, local.stat().st_size, "bytes")
sftp.close(); t.close()
PY

# 4. Verify
ls -la backups/router-mikrotic/
```

### Procedure cho FortiGate

- `execute backup config tftp <name> <tftp-server>` hoặc qua SCP nếu enable.
- Lưu vào `backups/fortinet/<timestamp>-pre.conf`.
- Chưa có script tự động — implement trước khi thực hiện đổi cấu hình production.

### Khi backup KHÔNG khả thi

Một số trường hợp:
- Thiết bị disk full → giải phóng trước (`/file print`, xoá file cũ).
- Service SFTP đóng → enable tạm hoặc dùng kênh khác (TFTP, USB).
- Permission user không đủ → escalate, không bypass.

Tuyệt đối **không** bỏ qua bước backup để "làm nhanh".

---

## Repo overview

Tooling để quản lý/audit các thiết bị mạng nội bộ HSB (router, firewall) qua SSH.

**Cấu trúc:**
- `scripts/netconn.py` — entrypoint duy nhất hiện tại. Đọc credentials từ `.netdevices.env` ở repo root, kết nối SSH (paramiko), chạy command.
- `.netdevices.env` — credentials thật, **không commit**. Template: `.netdevices.env.example`.
- `backups/` — backup config (gitignored).

**Format `.netdevices.env`:** mỗi thiết bị 1 block `DEV<N>_*` với các key `NAME, HOST, PORT, USER, PASS, KEY, TYPE, NOTE`. `TYPE` quyết định dispatch trong `netconn.py`.

**Dispatch theo type:**
- `mikrotik`, `linux`, `openwrt`, `ubiquiti` → `run_exec()` (SSH exec mode, mỗi command 1 channel, stdout sạch).
- `fortinet`, mặc định / type rỗng → `run_shell()` (interactive shell với pagination handling, terminal banner, `--More--` auto-space).
- Default health-check commands trong `DEFAULTS` dict ở `netconn.py` — chạy khi không truyền command nào ngoài CLI.

## Common commands

```bash
# Health-check default theo type của thiết bị
MSYS_NO_PATHCONV=1 python scripts/netconn.py <N>

# Chạy lệnh custom
MSYS_NO_PATHCONV=1 python scripts/netconn.py 2 "/ip route print" "/interface print"

# FortiGate (không cần MSYS_NO_PATHCONV vì command không bắt đầu bằng /)
python scripts/netconn.py 1 "get system status"
```

**Quan trọng — Git Bash trên Windows:**
- Lệnh MikroTik bắt đầu bằng `/` (vd `/system identity print`) sẽ bị **MSYS path conversion** biến thành `C:/Program Files/Git/system identity print`.
- **Luôn prefix `MSYS_NO_PATHCONV=1`** khi chạy command MikroTik từ Git Bash. Từ PowerShell/cmd thì không cần.

## Conventions

- Mọi script Python đọc env: dùng đường dẫn tuyệt đối resolve từ `__file__`, KHÔNG dựa vào CWD.
- Password trong `.netdevices.env` có thể chứa ký tự đặc biệt (`;`, `@`, `;;;`) — parser `load_env()` chỉ split lần đầu trên `=`, không dùng shell expansion. Giữ nguyên như thế.
- Không log password ra stdout, không in vào file backup metadata.
- Mã hoá tiếng Việt: UTF-8 NFC (xem memory `encoding.md`).
