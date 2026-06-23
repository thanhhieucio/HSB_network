"""GUI cho find_remote_access — phát hiện remote-access + IP web thi trong giờ thi.

Stack: Tkinter (built-in, không cần thêm dep).
Build exe: dùng `build_exe.bat` (PyInstaller --onefile).

Khi đóng gói exe, `.netdevices.env` PHẢI nằm cùng folder exe (không bundle để giữ
credentials tách biệt). Có thể override path bằng env var HSB_NETDEVICES.
"""
import csv
import os
import queue
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk


def _resource_base() -> Path:
    """Folder gốc khi chạy dev (scripts/..) hoặc khi chạy exe (_MEIPASS)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


# Cho phép import scripts/* khi chạy dev hoặc exe (bundled).
_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

import netconn  # noqa: E402
import find_remote_access as fra  # noqa: E402
import run_seb_remote as seb  # noqa: E402
import lan_scan  # noqa: E402

# Override env path nếu user set HSB_NETDEVICES hoặc khi chạy exe.
_env_override = os.environ.get("HSB_NETDEVICES")
if _env_override:
    netconn.ENV_PATH = Path(_env_override)
    fra.ENV_PATH = Path(_env_override)
elif getattr(sys, "frozen", False):
    candidate = _resource_base() / ".netdevices.env"
    netconn.ENV_PATH = candidate
    fra.ENV_PATH = candidate


DEFAULT_LOOP_SECS = 180


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("HSB — Remote Access / Exam Monitor")
        self.geometry("1280x720")
        self.minsize(960, 540)

        self._msg_q = queue.Queue()       # progress + result messages từ worker
        self._scanning = False             # 1 lần quét đang chạy
        self._loop_on = False              # loop mode bật
        self._loop_after_id = None         # id from root.after để cancel
        self._stop_event = threading.Event()
        self._last_table = []              # giữ kết quả lần quét gần nhất cho export CSV
        self._last_meta = {}

        # SEB tab state
        self._seb_q = queue.Queue()
        self._seb_fetching = False
        self._last_seb_rows: list[dict] = []
        self._last_intra_rows: list[dict] = []
        self._last_ssid_rows: list[dict] = []

        # LAN scan tab state
        self._lan_q = queue.Queue()
        self._lan_scanning = False
        self._last_lan_rows: list[dict] = []

        self._build_widgets()
        self._tick_queue()
        self._tick_seb_queue()
        self._tick_lan_queue()

    # ---- UI ---------------------------------------------------------------
    def _build_widgets(self):
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True)

        tab_main = ttk.Frame(self.nb); self.nb.add(tab_main, text="Remote Access")
        self._build_main_tab(tab_main)

        tab_seb = ttk.Frame(self.nb); self.nb.add(tab_seb, text="SEB Activity")
        self._build_seb_tab(tab_seb)

        tab_lan = ttk.Frame(self.nb); self.nb.add(tab_lan, text="LAN Scan")
        self._build_lan_tab(tab_lan)

    def _build_main_tab(self, root):
        pad = {"padx": 6, "pady": 4}

        top = ttk.Frame(root); top.pack(side="top", fill="x", **pad)

        ttk.Label(top, text="Apps (space-sep):").grid(row=0, column=0, sticky="w")
        self.var_apps = tk.StringVar(value=" ".join(fra.DEFAULT_APPS))
        ttk.Entry(top, textvariable=self.var_apps, width=60).grid(row=0, column=1, sticky="we", padx=4)

        ttk.Label(top, text="Max log/app:").grid(row=0, column=2, sticky="e")
        self.var_max = tk.IntVar(value=200)
        ttk.Spinbox(top, from_=20, to=5000, increment=20, textvariable=self.var_max,
                    width=8).grid(row=0, column=3, sticky="w")

        ttk.Label(top, text="Exam IPs:").grid(row=1, column=0, sticky="w")
        self.var_exam = tk.StringVar(value=" ".join(fra.DEFAULT_EXAM_IPS))
        ttk.Entry(top, textvariable=self.var_exam, width=60).grid(row=1, column=1, sticky="we", padx=4)

        ttk.Label(top, text="Loop (s):").grid(row=1, column=2, sticky="e")
        self.var_loop = tk.IntVar(value=DEFAULT_LOOP_SECS)
        ttk.Spinbox(top, from_=30, to=3600, increment=30, textvariable=self.var_loop,
                    width=8).grid(row=1, column=3, sticky="w")

        self.var_no_nbt = tk.BooleanVar(value=False)
        ttk.Checkbutton(top, text="Bỏ NetBIOS (nhanh hơn)",
                        variable=self.var_no_nbt).grid(row=2, column=0, columnspan=2, sticky="w")
        self.var_no_exam = tk.BooleanVar(value=False)
        ttk.Checkbutton(top, text="Bỏ check exam-server",
                        variable=self.var_no_exam).grid(row=2, column=1, sticky="w")

        top.columnconfigure(1, weight=1)

        btn_row = ttk.Frame(root); btn_row.pack(side="top", fill="x", **pad)
        self.btn_scan = ttk.Button(btn_row, text="Quét 1 lần", command=self._on_scan)
        self.btn_scan.pack(side="left", padx=4)
        self.btn_loop = ttk.Button(btn_row, text="Bật loop", command=self._on_loop_toggle)
        self.btn_loop.pack(side="left", padx=4)
        self.btn_export = ttk.Button(btn_row, text="Xuất CSV", command=self._on_export,
                                      state="disabled")
        self.btn_export.pack(side="left", padx=4)

        self.var_status = tk.StringVar(value="Sẵn sàng.")
        ttk.Label(btn_row, textvariable=self.var_status, anchor="w").pack(side="left", fill="x", expand=True, padx=8)

        # Treeview kết quả
        cols = fra.TABLE_HEADER
        tree_frame = ttk.Frame(root); tree_frame.pack(fill="both", expand=True, **pad)
        self.tree = ttk.Treeview(tree_frame, columns=cols, show="headings", height=20)
        widths = [40, 130, 150, 90, 220, 140, 60, 160, 90, 160, 220]
        for c, w in zip(cols, widths):
            self.tree.heading(c, text=c)
            self.tree.column(c, width=w, anchor="w")
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.tree.tag_configure("cheat", background="#ffe1e1")
        self.tree.configure(selectmode="extended")  # cho Shift/Ctrl multi-select

        # Context menu copy — sinh động tuỳ cell user click vào.
        self._menu = tk.Menu(self.tree, tearoff=0)
        self._menu_target = {"row": None, "col_index": None}
        self.tree.bind("<Button-3>", self._on_tree_rclick)         # chuột phải
        self.tree.bind("<Control-c>", self._on_tree_copy_rows)     # Ctrl+C copy row(s) dạng TSV
        self.tree.bind("<Double-Button-1>", self._on_tree_dclick)  # double-click cell → copy nhanh

        # Log box bên dưới
        log_frame = ttk.LabelFrame(root, text="Log")
        log_frame.pack(side="bottom", fill="x", **pad)
        self.log = tk.Text(log_frame, height=8, wrap="word")
        self.log.pack(side="left", fill="both", expand=True)
        log_sb = ttk.Scrollbar(log_frame, orient="vertical", command=self.log.yview)
        self.log.configure(yscrollcommand=log_sb.set)
        log_sb.pack(side="right", fill="y")

    # ---- Worker thread ----------------------------------------------------
    def _post_progress(self, msg: str):
        self._msg_q.put(("log", msg))

    def _worker(self):
        try:
            env = netconn.load_env(netconn.ENV_PATH)
            devs = fra.resolve_devices(env, log=self._post_progress)
            apps = self.var_apps.get().split()
            exam_ips = self.var_exam.get().split()
            data = fra.collect(
                devs["forti"], devs["mt"], devs["cisco"], devs["ruijie"],
                apps=apps, max_logs=int(self.var_max.get()),
                exam_ips=exam_ips, do_exam=not self.var_no_exam.get(),
                do_nbt=not self.var_no_nbt.get(),
                on_progress=self._post_progress,
            )
            table, cheaters = fra.build_table(
                data["rows"], data["arp"], data["leases"], data["core_arp"],
                data["nbt"], data["exam_clients"],
            )
            self._msg_q.put(("done", {
                "table": table, "cheaters": cheaters,
                "n_rows": len(data["rows"]),
                "n_exam": len(data["exam_clients"]),
                "elapsed": data["elapsed"],
                "errors": data["errors"],
            }))
        except Exception as e:
            self._msg_q.put(("error", str(e)))

    # ---- Event loop pump --------------------------------------------------
    def _tick_queue(self):
        try:
            while True:
                kind, payload = self._msg_q.get_nowait()
                if kind == "log":
                    self._append_log(payload)
                    self.var_status.set(payload)
                elif kind == "done":
                    self._on_scan_done(payload)
                elif kind == "error":
                    self._on_scan_error(payload)
        except queue.Empty:
            pass
        self.after(150, self._tick_queue)

    def _append_log(self, msg: str):
        ts = time.strftime("%H:%M:%S")
        self.log.insert("end", f"[{ts}] {msg}\n")
        self.log.see("end")

    # ---- Actions ----------------------------------------------------------
    def _on_scan(self):
        if self._scanning:
            return
        self._scanning = True
        self.btn_scan.configure(state="disabled")
        self.var_status.set("Đang quét ...")
        self._append_log("=== Quét bắt đầu ===")
        threading.Thread(target=self._worker, daemon=True).start()

    def _on_scan_done(self, payload):
        self._scanning = False
        self.btn_scan.configure(state="normal")
        self._last_table = payload["table"]
        self._last_meta = {
            "n_rows": payload["n_rows"], "n_exam": payload["n_exam"],
            "elapsed": payload["elapsed"], "n_cheaters": len(payload["cheaters"]),
        }
        self.btn_export.configure(state="normal" if payload["table"] else "disabled")
        for row_id in self.tree.get_children():
            self.tree.delete(row_id)
        for row in payload["table"]:
            tags = ("cheat",) if row[0] == "!!" else ()
            self.tree.insert("", "end", values=row, tags=tags)
        errs = payload["errors"]
        if errs:
            for k, v in errs.items():
                self._append_log(f"[!] {k}: {v}")
        msg = (f"Xong {payload['elapsed']:.1f}s — {len(payload['table'])} dòng, "
               f"{payload['n_rows']} log, {payload['n_exam']} exam IPs, "
               f"{len(payload['cheaters'])} khả nghi.")
        self.var_status.set(msg)
        self._append_log(msg)

        # Loop mode: schedule next tick
        if self._loop_on and not self._stop_event.is_set():
            secs = max(30, int(self.var_loop.get()))
            self._append_log(f"Loop: đợi {secs}s rồi quét tiếp.")
            self._loop_after_id = self.after(secs * 1000, self._loop_fire)

    def _on_scan_error(self, msg):
        self._scanning = False
        self.btn_scan.configure(state="normal")
        self._append_log(f"[ERROR] {msg}")
        self.var_status.set("Lỗi — xem log.")
        if self._loop_on:
            secs = max(30, int(self.var_loop.get()))
            self._loop_after_id = self.after(secs * 1000, self._loop_fire)

    def _on_loop_toggle(self):
        if self._loop_on:
            self._loop_on = False
            self._stop_event.set()
            if self._loop_after_id:
                self.after_cancel(self._loop_after_id)
                self._loop_after_id = None
            self.btn_loop.configure(text="Bật loop")
            self._append_log("Loop OFF.")
            self.var_status.set("Loop OFF.")
        else:
            self._loop_on = True
            self._stop_event.clear()
            self.btn_loop.configure(text="Tắt loop")
            self._append_log(f"Loop ON — {int(self.var_loop.get())}s/lần.")
            self._loop_fire()

    def _loop_fire(self):
        if not self._loop_on:
            return
        self._on_scan()

    # ---- Tree copy helpers -----------------------------------------------
    def _set_clipboard(self, text: str):
        self.clipboard_clear()
        self.clipboard_append(text)
        self.update()        # giữ clipboard sau khi window có thể đóng

    def _row_values(self, row_id) -> list:
        return [str(v) for v in self.tree.item(row_id, "values")]

    def _on_tree_rclick(self, event):
        # Identify cell tại điểm click trước khi đổi selection
        row_id = self.tree.identify_row(event.y)
        col_id = self.tree.identify_column(event.x)  # "#1", "#2", ...
        if not row_id:
            return
        # Nếu click rơi vào row chưa được chọn → chọn riêng row đó.
        if row_id not in self.tree.selection():
            self.tree.selection_set(row_id)
        col_index = int(col_id.replace("#", "")) - 1 if col_id.startswith("#") else None
        self._menu_target = {"row": row_id, "col_index": col_index}

        values = self._row_values(row_id)
        cell_val = values[col_index] if col_index is not None and 0 <= col_index < len(values) else ""
        col_name = fra.TABLE_HEADER[col_index] if col_index is not None and 0 <= col_index < len(fra.TABLE_HEADER) else ""

        self._menu.delete(0, "end")
        if cell_val:
            self._menu.add_command(label=f'Copy ô "{col_name}": {cell_val[:50]}',
                                    command=lambda v=cell_val: self._set_clipboard(v))
        # Lối tắt thường dùng
        try:
            ip = values[fra.TABLE_HEADER.index("IP")]
            mac = values[fra.TABLE_HEADER.index("MAC (client)")]
            host = values[fra.TABLE_HEADER.index("Hostname")]
        except (ValueError, IndexError):
            ip = mac = host = ""
        if ip and ip != "—":
            self._menu.add_command(label=f"Copy IP  {ip}",
                                    command=lambda v=ip: self._set_clipboard(v))
        if mac and mac != "—":
            self._menu.add_command(label=f"Copy MAC  {mac}",
                                    command=lambda v=mac: self._set_clipboard(v))
        if host and host != "—":
            self._menu.add_command(label=f"Copy Hostname  {host}",
                                    command=lambda v=host: self._set_clipboard(v))
        self._menu.add_separator()
        self._menu.add_command(label="Copy cả dòng (TSV)",
                                command=lambda: self._on_tree_copy_rows(None))
        self._menu.add_command(label="Copy dòng (kèm header)",
                                command=lambda: self._on_tree_copy_rows(None, with_header=True))
        if col_index is not None:
            self._menu.add_command(label=f'Copy cả cột "{col_name}"',
                                    command=lambda i=col_index: self._copy_column(i))
        self._menu.tk_popup(event.x_root, event.y_root)

    def _on_tree_dclick(self, event):
        # Double-click 1 ô → copy luôn giá trị ô đó (UX nhanh nhất).
        row_id = self.tree.identify_row(event.y)
        col_id = self.tree.identify_column(event.x)
        if not row_id or not col_id.startswith("#"):
            return
        idx = int(col_id.replace("#", "")) - 1
        values = self._row_values(row_id)
        if 0 <= idx < len(values):
            v = values[idx]
            if v and v != "—":
                self._set_clipboard(v)
                self.var_status.set(f"Đã copy: {v}")

    def _on_tree_copy_rows(self, _event, with_header: bool = False):
        sel = self.tree.selection()
        if not sel:
            return "break"
        lines = []
        if with_header:
            lines.append("\t".join(fra.TABLE_HEADER))
        for row_id in sel:
            lines.append("\t".join(self._row_values(row_id)))
        self._set_clipboard("\n".join(lines))
        self.var_status.set(f"Đã copy {len(sel)} dòng (TSV).")
        return "break"

    def _copy_column(self, col_index: int):
        sel = self.tree.selection() or self.tree.get_children()
        vals = []
        for row_id in sel:
            row = self._row_values(row_id)
            if 0 <= col_index < len(row):
                vals.append(row[col_index])
        self._set_clipboard("\n".join(vals))
        self.var_status.set(f"Đã copy {len(vals)} ô.")

    def _on_export(self):
        if not self._last_table:
            messagebox.showinfo("Xuất CSV", "Chưa có kết quả để xuất.")
            return
        default_name = time.strftime("remote_access_%Y%m%d-%H%M%S.csv")
        path = filedialog.asksaveasfilename(
            title="Xuất CSV",
            defaultextension=".csv",
            initialfile=default_name,
            filetypes=[("CSV (UTF-8 with BOM)", "*.csv"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            # utf-8-sig để Excel mở ra hiển thị đúng tiếng Việt + ký tự ⚠.
            with open(path, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f)
                w.writerow(fra.TABLE_HEADER)
                for row in self._last_table:
                    w.writerow(row)
                w.writerow([])
                m = self._last_meta
                w.writerow([f"Quét lúc {time.strftime('%Y-%m-%d %H:%M:%S')}",
                            f"{m.get('elapsed', 0):.1f}s",
                            f"{m.get('n_rows', 0)} log entries",
                            f"{m.get('n_exam', 0)} exam IPs",
                            f"{m.get('n_cheaters', 0)} khả nghi"])
            self._append_log(f"Đã xuất {len(self._last_table)} dòng → {path}")
            self.var_status.set(f"Đã xuất CSV: {path}")
        except OSError as e:
            messagebox.showerror("Xuất CSV", f"Lỗi ghi file:\n{e}")

    # ---- SEB tab ----------------------------------------------------------
    SEB_COLS = ("srcip", "classify", "request_cnt", "last_seen",
                "last_url", "user_agent", "cf_edge_ip")
    SEB_WIDTHS = (130, 110, 70, 140, 280, 280, 130)

    INTRA_COLS = ("ip", "mac", "vendor", "hostname", "exam_hits", "exam_last")
    INTRA_WIDTHS = (130, 160, 90, 200, 80, 150)

    SSID_COLS = ("status", "ip", "mac", "vendor", "hostname", "ap", "band",
                 "rssi", "online_min", "os")
    SSID_WIDTHS = (60, 130, 150, 90, 180, 130, 50, 50, 70, 80)

    def _build_seb_tab(self, root):
        pad = {"padx": 6, "pady": 4}

        top = ttk.Frame(root); top.pack(side="top", fill="x", **pad)
        ttk.Label(top, text="Hours lùi:").pack(side="left")
        self.var_seb_hours = tk.IntVar(value=1)
        ttk.Spinbox(top, from_=1, to=72, increment=1, textvariable=self.var_seb_hours,
                    width=6).pack(side="left", padx=4)

        self.btn_seb_refresh = ttk.Button(top, text="Quét SEB log", command=self._on_seb_refresh)
        self.btn_seb_refresh.pack(side="left", padx=8)

        self.btn_seb_export = ttk.Button(top, text="Xuất CSV", command=self._on_seb_export,
                                          state="disabled")
        self.btn_seb_export.pack(side="left", padx=4)

        self.var_seb_skip_internal = tk.BooleanVar(value=False)
        ttk.Checkbutton(top, text="Bỏ tra IP nội bộ", variable=self.var_seb_skip_internal).pack(
            side="left", padx=8)

        ttk.Label(top, text="SSID thi:").pack(side="left", padx=(8, 0))
        self.var_exam_ssid = tk.StringVar(value="HSB_TEST")
        ttk.Entry(top, textvariable=self.var_exam_ssid, width=14).pack(side="left", padx=2)

        self.var_seb_status = tk.StringVar(value="Sẵn sàng (chưa quét).")
        ttk.Label(top, textvariable=self.var_seb_status, anchor="w").pack(
            side="left", fill="x", expand=True, padx=8)

        # Log box pin xuống bottom TRƯỚC khi pack PanedWindow để fill expand
        log_frame = ttk.LabelFrame(root, text="SEB log")
        log_frame.pack(side="bottom", fill="x", **pad)
        self.seb_log = tk.Text(log_frame, height=7, wrap="word")
        self.seb_log.pack(side="left", fill="both", expand=True)
        log_sb = ttk.Scrollbar(log_frame, orient="vertical", command=self.seb_log.yview)
        self.seb_log.configure(yscrollcommand=log_sb.set)
        log_sb.pack(side="right", fill="y")

        # PanedWindow chia đôi: trên = public SEB sessions, dưới = internal IP join
        pw = ttk.PanedWindow(root, orient="vertical")
        pw.pack(fill="both", expand=True, **pad)

        # --- Pane 1: SEB sessions (public-IP view, từ IIS log) ---
        seb_pane = ttk.LabelFrame(pw, text="SEB sessions — public IP (IIS log itest.hsb.edu.vn)")
        pw.add(seb_pane, weight=1)
        self.seb_tree = ttk.Treeview(seb_pane, columns=self.SEB_COLS, show="headings",
                                      height=10, selectmode="extended")
        for c, w in zip(self.SEB_COLS, self.SEB_WIDTHS):
            self.seb_tree.heading(c, text=c)
            self.seb_tree.column(c, width=w, anchor="w")
        vsb = ttk.Scrollbar(seb_pane, orient="vertical", command=self.seb_tree.yview)
        self.seb_tree.configure(yscrollcommand=vsb.set)
        self.seb_tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.seb_tree.tag_configure("on_campus", background="#e1ffe1")
        self.seb_tree.tag_configure("off_campus", background="#ffe1e1")
        self.seb_tree.tag_configure("cf_edge", background="#f0f0f0")
        self.seb_tree.bind("<Double-Button-1>", self._on_seb_tree_dclick)
        self.seb_tree.bind("<Control-c>", self._on_seb_tree_copy)

        # --- Pane 2: Internal exam-takers (IP nội bộ + hostname) ---
        intra_pane = ttk.LabelFrame(
            pw,
            text="Internal exam-takers — IP nội bộ truy cập itest "
                 "(FortiGate session log + ARP + DHCP + NetBIOS)",
        )
        pw.add(intra_pane, weight=1)
        self.intra_tree = ttk.Treeview(intra_pane, columns=self.INTRA_COLS, show="headings",
                                        height=8, selectmode="extended")
        for c, w in zip(self.INTRA_COLS, self.INTRA_WIDTHS):
            self.intra_tree.heading(c, text=c)
            self.intra_tree.column(c, width=w, anchor="w")
        ivsb = ttk.Scrollbar(intra_pane, orient="vertical", command=self.intra_tree.yview)
        self.intra_tree.configure(yscrollcommand=ivsb.set)
        self.intra_tree.pack(side="left", fill="both", expand=True)
        ivsb.pack(side="right", fill="y")
        self.intra_tree.tag_configure("named", background="#e8f4ff")
        self.intra_tree.bind("<Double-Button-1>", self._on_intra_tree_dclick)
        self.intra_tree.bind("<Control-c>", self._on_intra_tree_copy)

        # --- Pane 3: Exam SSID stations (Ruijie Cloud) ---
        ssid_pane = ttk.LabelFrame(
            pw,
            text="Exam SSID stations — máy đang trên SSID thi "
                 "(Ruijie Cloud MACC, ground-truth roster)",
        )
        pw.add(ssid_pane, weight=1)
        self.ssid_tree = ttk.Treeview(ssid_pane, columns=self.SSID_COLS, show="headings",
                                       height=10, selectmode="extended")
        for c, w in zip(self.SSID_COLS, self.SSID_WIDTHS):
            self.ssid_tree.heading(c, text=c)
            self.ssid_tree.column(c, width=w, anchor="w")
        svsb = ttk.Scrollbar(ssid_pane, orient="vertical", command=self.ssid_tree.yview)
        self.ssid_tree.configure(yscrollcommand=svsb.set)
        self.ssid_tree.pack(side="left", fill="both", expand=True)
        svsb.pack(side="right", fill="y")
        self.ssid_tree.tag_configure("thi_ok", background="#e1ffe1")  # SSID + itest
        self.ssid_tree.tag_configure("idle", background="#fff3e0")    # SSID, no itest
        self.ssid_tree.tag_configure("bypass", background="#ffe1e1")  # itest, no SSID
        self.ssid_tree.bind("<Double-Button-1>", self._on_ssid_tree_dclick)
        self.ssid_tree.bind("<Control-c>", self._on_ssid_tree_copy)

    def _tick_seb_queue(self):
        try:
            while True:
                kind, payload = self._seb_q.get_nowait()
                if kind == "log":
                    self._append_seb_log(payload)
                    self.var_seb_status.set(payload)
                elif kind == "done":
                    self._on_seb_done(payload)
                elif kind == "intra":
                    self._on_intra_done(payload)
                elif kind == "ssid":
                    self._on_ssid_done(payload)
                elif kind == "error":
                    self._on_seb_error(payload)
        except queue.Empty:
            pass
        self.after(150, self._tick_seb_queue)

    def _append_seb_log(self, msg: str):
        ts = time.strftime("%H:%M:%S")
        self.seb_log.insert("end", f"[{ts}] {msg}\n")
        self.seb_log.see("end")

    def _post_seb_progress(self, msg: str):
        self._seb_q.put(("log", msg))

    def _on_seb_refresh(self):
        if self._seb_fetching:
            return
        self._seb_fetching = True
        self.btn_seb_refresh.configure(state="disabled")
        self.var_seb_status.set("Đang chạy SSH + quét log trên DEV16...")
        self._append_seb_log("=== Bắt đầu quét SEB ===")
        threading.Thread(target=self._seb_worker, daemon=True).start()

    def _seb_worker(self):
        # Pane 1: SEB sessions từ IIS log (public IP)
        try:
            rows = seb.fetch_seb_users(
                hours=int(self.var_seb_hours.get()),
                on_progress=self._post_seb_progress,
            )
            self._seb_q.put(("done", rows))
        except Exception as e:
            self._seb_q.put(("error", f"SEB IIS log: {e}"))
            return

        # Pane 2: Internal exam-takers từ FortiGate session log + ARP/DHCP/NetBIOS
        intra = []
        if self.var_seb_skip_internal.get():
            self._seb_q.put(("intra", intra))
        else:
            try:
                self._post_seb_progress("=== Bắt đầu quét internal exam-takers ===")
                intra = seb.collect_internal_examtakers(on_progress=self._post_seb_progress)
                self._seb_q.put(("intra", intra))
            except Exception as e:
                self._seb_q.put(("error", f"Internal exam-takers: {e}"))
                intra = []

        # Pane 3: Ruijie Cloud — stations đang ở SSID thi
        try:
            self._post_seb_progress("=== Query Ruijie Cloud SSID thi ===")
            exam_ssid = self.var_exam_ssid.get().strip() or "HSB_TEST"
            ssid_rows = seb.collect_exam_ssid_stations(
                exam_ssid=exam_ssid,
                on_progress=self._post_seb_progress,
                internal_takers=intra,
            )
            bypass_rows = seb.find_bypass_ips(intra, ssid_rows)
            # Inject bypass rows (in itest but not on exam SSID) ở cuối, status='bypass'
            for b in bypass_rows:
                ssid_rows.append({
                    "ip": b.get("ip", ""), "mac": b.get("mac", "") or "",
                    "vendor": b.get("vendor", "") or "", "hostname": b.get("hostname", "") or "",
                    "ap": "—", "ssid": "—", "band": "", "rssi": "",
                    "online_min": "", "os": "", "status": "bypass",
                })
            self._seb_q.put(("ssid", ssid_rows))
        except Exception as e:
            self._seb_q.put(("error", f"Ruijie Cloud: {e}"))
            self._seb_q.put(("ssid", []))

    def _on_seb_done(self, rows: list):
        # Pane 1 done. Button vẫn disabled vì pane 2 đang chạy.
        self._last_seb_rows = rows
        self.btn_seb_export.configure(state="normal" if rows else "disabled")
        for row_id in self.seb_tree.get_children():
            self.seb_tree.delete(row_id)
        labels = {"on_campus": "ON-CAMPUS", "off_campus": "OFF-CAMPUS",
                  "cf_edge": "CF-edge (?)", "unknown": "?"}
        for r in rows:
            cls = r.get("classification", "unknown")
            values = (
                r.get("srcip", ""),
                labels.get(cls, "?"),
                r.get("request_cnt", ""),
                r.get("last_seen", ""),
                r.get("last_url", ""),
                r.get("user_agent", ""),
                r.get("cf_edge_ip", ""),
            )
            tag = (cls,) if cls in ("on_campus", "off_campus", "cf_edge") else ()
            self.seb_tree.insert("", "end", values=values, tags=tag)
        msg = f"SEB sessions: {len(rows)} IP. Đang dò internal exam-takers..."
        self.var_seb_status.set(msg)
        self._append_seb_log(msg)

    def _on_intra_done(self, rows: list):
        # Pane 2 done. Button vẫn disabled vì pane 3 (Ruijie) đang chạy.
        self._last_intra_rows = rows
        for row_id in self.intra_tree.get_children():
            self.intra_tree.delete(row_id)
        for r in rows:
            values = (
                r.get("ip", ""), r.get("mac", "") or "—",
                r.get("vendor", "") or "—", r.get("hostname", "") or "—",
                r.get("exam_hits", ""), r.get("exam_last", ""),
            )
            tag = ("named",) if r.get("hostname") else ()
            self.intra_tree.insert("", "end", values=values, tags=tag)
        msg = (f"SEB={len(self._last_seb_rows)}  Internal={len(rows)}. "
               f"Đang query Ruijie Cloud...")
        self.var_seb_status.set(msg)
        self._append_seb_log(msg)

    STATUS_LABEL = {
        "thi_ok": "OK", "idle": "IDLE", "bypass": "BYPASS",
    }

    def _on_ssid_done(self, rows: list):
        self._seb_fetching = False
        self.btn_seb_refresh.configure(state="normal")
        self._last_ssid_rows = rows
        for row_id in self.ssid_tree.get_children():
            self.ssid_tree.delete(row_id)
        for r in rows:
            st = r.get("status", "idle")
            values = (
                self.STATUS_LABEL.get(st, "?"),
                r.get("ip", ""), r.get("mac", "") or "—",
                r.get("vendor", "") or "—", r.get("hostname", "") or "—",
                r.get("ap", "") or "—", r.get("band", ""), r.get("rssi", ""),
                r.get("online_min", ""), r.get("os", ""),
            )
            tag = (st,) if st in ("thi_ok", "idle", "bypass") else ()
            self.ssid_tree.insert("", "end", values=values, tags=tag)
        n_ok = sum(1 for r in rows if r.get("status") == "thi_ok")
        n_idle = sum(1 for r in rows if r.get("status") == "idle")
        n_bypass = sum(1 for r in rows if r.get("status") == "bypass")
        msg = (f"Xong — SEB={len(self._last_seb_rows)}  "
               f"Internal={len(self._last_intra_rows)}  "
               f"SSID thi: OK={n_ok} IDLE={n_idle} BYPASS={n_bypass}")
        self.var_seb_status.set(msg)
        self._append_seb_log(msg)

    def _on_ssid_tree_dclick(self, event):
        row_id = self.ssid_tree.identify_row(event.y)
        col_id = self.ssid_tree.identify_column(event.x)
        if not row_id or not col_id.startswith("#"):
            return
        idx = int(col_id.replace("#", "")) - 1
        vals = [str(v) for v in self.ssid_tree.item(row_id, "values")]
        if 0 <= idx < len(vals) and vals[idx]:
            self._set_clipboard(vals[idx])
            self.var_seb_status.set(f"Đã copy: {vals[idx]}")

    def _on_ssid_tree_copy(self, _event):
        sel = self.ssid_tree.selection()
        if not sel:
            return "break"
        lines = []
        for row_id in sel:
            vals = [str(v) for v in self.ssid_tree.item(row_id, "values")]
            lines.append("\t".join(vals))
        self._set_clipboard("\n".join(lines))
        self.var_seb_status.set(f"Đã copy {len(sel)} dòng (TSV).")
        return "break"

    def _on_seb_error(self, msg: str):
        self._seb_fetching = False
        self.btn_seb_refresh.configure(state="normal")
        self._append_seb_log(f"[ERROR] {msg}")
        self.var_seb_status.set("Lỗi — xem log.")

    def _on_intra_tree_dclick(self, event):
        row_id = self.intra_tree.identify_row(event.y)
        col_id = self.intra_tree.identify_column(event.x)
        if not row_id or not col_id.startswith("#"):
            return
        idx = int(col_id.replace("#", "")) - 1
        vals = [str(v) for v in self.intra_tree.item(row_id, "values")]
        if 0 <= idx < len(vals) and vals[idx]:
            self._set_clipboard(vals[idx])
            self.var_seb_status.set(f"Đã copy: {vals[idx]}")

    def _on_intra_tree_copy(self, _event):
        sel = self.intra_tree.selection()
        if not sel:
            return "break"
        lines = []
        for row_id in sel:
            vals = [str(v) for v in self.intra_tree.item(row_id, "values")]
            lines.append("\t".join(vals))
        self._set_clipboard("\n".join(lines))
        self.var_seb_status.set(f"Đã copy {len(sel)} dòng (TSV).")
        return "break"

    def _on_seb_tree_dclick(self, event):
        row_id = self.seb_tree.identify_row(event.y)
        col_id = self.seb_tree.identify_column(event.x)
        if not row_id or not col_id.startswith("#"):
            return
        idx = int(col_id.replace("#", "")) - 1
        vals = [str(v) for v in self.seb_tree.item(row_id, "values")]
        if 0 <= idx < len(vals) and vals[idx]:
            self._set_clipboard(vals[idx])
            self.var_seb_status.set(f"Đã copy: {vals[idx]}")

    def _on_seb_tree_copy(self, _event):
        sel = self.seb_tree.selection()
        if not sel:
            return "break"
        lines = []
        for row_id in sel:
            vals = [str(v) for v in self.seb_tree.item(row_id, "values")]
            lines.append("\t".join(vals))
        self._set_clipboard("\n".join(lines))
        self.var_seb_status.set(f"Đã copy {len(sel)} dòng (TSV).")
        return "break"

    def _on_seb_export(self):
        if not self._last_seb_rows:
            messagebox.showinfo("Xuất CSV", "Chưa có kết quả để xuất.")
            return
        default_name = time.strftime("seb_users_%Y%m%d-%H%M%S.csv")
        path = filedialog.asksaveasfilename(
            title="Xuất CSV SEB",
            defaultextension=".csv",
            initialfile=default_name,
            filetypes=[("CSV (UTF-8 with BOM)", "*.csv"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f)
                w.writerow(self.SEB_COLS + ("log_source",))
                for r in self._last_seb_rows:
                    w.writerow([
                        r.get("srcip", ""), r.get("classification", ""),
                        r.get("request_cnt", ""), r.get("last_seen", ""),
                        r.get("last_url", ""), r.get("user_agent", ""),
                        r.get("cf_edge_ip", ""), r.get("log_source", ""),
                    ])
            self._append_seb_log(f"Đã xuất {len(self._last_seb_rows)} dòng → {path}")
            self.var_seb_status.set(f"Đã xuất CSV: {path}")
        except OSError as e:
            messagebox.showerror("Xuất CSV", f"Lỗi ghi file:\n{e}")

    # ---- LAN Scan tab -----------------------------------------------------
    LAN_COLS = ("ip", "mac", "hostname", "apps", "ports_open", "ssid", "ap",
                "band", "rssi")
    LAN_WIDTHS = (120, 150, 180, 150, 150, 120, 140, 50, 50)

    def _build_lan_tab(self, root):
        pad = {"padx": 6, "pady": 4}
        top = ttk.Frame(root); top.pack(side="top", fill="x", **pad)

        ttk.Label(top, text="CIDR:").pack(side="left")
        self.var_lan_cidr = tk.StringVar(value=lan_scan.detect_local_cidr())
        ttk.Entry(top, textvariable=self.var_lan_cidr, width=20).pack(side="left", padx=4)

        ttk.Button(top, text="Auto", width=6,
                   command=lambda: self.var_lan_cidr.set(lan_scan.detect_local_cidr())
                   ).pack(side="left", padx=2)

        self.var_lan_no_nbt = tk.BooleanVar(value=False)
        ttk.Checkbutton(top, text="Bỏ NetBIOS", variable=self.var_lan_no_nbt).pack(side="left", padx=8)

        self.var_lan_no_rj = tk.BooleanVar(value=False)
        ttk.Checkbutton(top, text="Bỏ Ruijie", variable=self.var_lan_no_rj).pack(side="left", padx=4)

        self.var_lan_ra_only = tk.BooleanVar(value=True)
        ttk.Checkbutton(top, text="Chỉ hiện máy có RA",
                        variable=self.var_lan_ra_only,
                        command=self._refresh_lan_tree).pack(side="left", padx=8)

        self.btn_lan_scan = ttk.Button(top, text="Scan", command=self._on_lan_scan)
        self.btn_lan_scan.pack(side="left", padx=8)

        self.btn_lan_export = ttk.Button(top, text="Xuất CSV", command=self._on_lan_export,
                                         state="disabled")
        self.btn_lan_export.pack(side="left", padx=4)

        self.var_lan_status = tk.StringVar(value="Sẵn sàng.")
        ttk.Label(top, textvariable=self.var_lan_status, anchor="w").pack(
            side="left", fill="x", expand=True, padx=8)

        # Log box pin bottom
        log_frame = ttk.LabelFrame(root, text="LAN scan log")
        log_frame.pack(side="bottom", fill="x", **pad)
        self.lan_log = tk.Text(log_frame, height=7, wrap="word")
        self.lan_log.pack(side="left", fill="both", expand=True)
        lsb = ttk.Scrollbar(log_frame, orient="vertical", command=self.lan_log.yview)
        self.lan_log.configure(yscrollcommand=lsb.set)
        lsb.pack(side="right", fill="y")

        # Treeview
        tree_frame = ttk.Frame(root); tree_frame.pack(fill="both", expand=True, **pad)
        self.lan_tree = ttk.Treeview(tree_frame, columns=self.LAN_COLS, show="headings",
                                      height=20, selectmode="extended")
        for c, w in zip(self.LAN_COLS, self.LAN_WIDTHS):
            self.lan_tree.heading(c, text=c)
            self.lan_tree.column(c, width=w, anchor="w")
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.lan_tree.yview)
        self.lan_tree.configure(yscrollcommand=vsb.set)
        self.lan_tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.lan_tree.tag_configure("ra", background="#ffe1e1")  # có RA port mở
        self.lan_tree.bind("<Double-Button-1>", self._on_lan_tree_dclick)
        self.lan_tree.bind("<Control-c>", self._on_lan_tree_copy)
        # Right-click → context menu copy ô / dòng / cả cột (để dò search ngoài).
        self._lan_menu = tk.Menu(self.lan_tree, tearoff=0)
        self.lan_tree.bind("<Button-3>", self._on_lan_tree_rclick)
        # Click chuột phải vào HEADER → copy cả cột luôn (shortcut).
        for c in self.LAN_COLS:
            self.lan_tree.heading(c, text=c,
                                   command=lambda cc=c: self._copy_lan_column(cc))

    def _tick_lan_queue(self):
        try:
            while True:
                kind, payload = self._lan_q.get_nowait()
                if kind == "log":
                    self._append_lan_log(payload)
                    self.var_lan_status.set(payload)
                elif kind == "done":
                    self._on_lan_done(payload)
                elif kind == "error":
                    self._on_lan_error(payload)
        except queue.Empty:
            pass
        self.after(150, self._tick_lan_queue)

    def _append_lan_log(self, msg: str):
        ts = time.strftime("%H:%M:%S")
        self.lan_log.insert("end", f"[{ts}] {msg}\n")
        self.lan_log.see("end")

    def _post_lan_progress(self, msg: str):
        self._lan_q.put(("log", msg))

    def _on_lan_scan(self):
        if self._lan_scanning:
            return
        self._lan_scanning = True
        self.btn_lan_scan.configure(state="disabled")
        self.var_lan_status.set("Đang scan ...")
        self._append_lan_log("=== LAN scan bắt đầu ===")
        threading.Thread(target=self._lan_worker, daemon=True).start()

    def _lan_worker(self):
        try:
            rows = lan_scan.scan(
                cidr=self.var_lan_cidr.get().strip(),
                on_progress=self._post_lan_progress,
                do_netbios=not self.var_lan_no_nbt.get(),
                do_ruijie=not self.var_lan_no_rj.get(),
            )
            self._lan_q.put(("done", rows))
        except Exception as e:
            self._lan_q.put(("error", str(e)))

    def _on_lan_done(self, rows: list):
        self._lan_scanning = False
        self.btn_lan_scan.configure(state="normal")
        self._last_lan_rows = rows
        self.btn_lan_export.configure(state="normal" if rows else "disabled")
        self._refresh_lan_tree()
        ra_count = sum(1 for r in rows if r.get("apps"))
        msg = f"Xong: {len(rows)} host alive, {ra_count} có RA port mở."
        self.var_lan_status.set(msg)
        self._append_lan_log(msg)

    def _refresh_lan_tree(self):
        for rid in self.lan_tree.get_children():
            self.lan_tree.delete(rid)
        ra_only = self.var_lan_ra_only.get()
        for r in self._last_lan_rows:
            if ra_only and not r.get("apps"):
                continue
            values = tuple(r.get(c, "") for c in self.LAN_COLS)
            tags = ("ra",) if r.get("apps") else ()
            self.lan_tree.insert("", "end", values=values, tags=tags)

    def _on_lan_error(self, msg: str):
        self._lan_scanning = False
        self.btn_lan_scan.configure(state="normal")
        self._append_lan_log(f"[ERROR] {msg}")
        self.var_lan_status.set("Lỗi — xem log.")

    def _on_lan_tree_dclick(self, event):
        col = self.lan_tree.identify_column(event.x)
        row_id = self.lan_tree.identify_row(event.y)
        if not row_id or not col:
            return
        idx = int(col[1:]) - 1
        vals = self.lan_tree.item(row_id, "values")
        if 0 <= idx < len(vals):
            self._set_clipboard(str(vals[idx]))
            self._append_lan_log(f"Copied: {vals[idx]}")

    def _on_lan_tree_copy(self, _event):
        sel = self.lan_tree.selection()
        if not sel:
            return
        lines = ["\t".join(str(v) for v in self.lan_tree.item(r, "values")) for r in sel]
        self._set_clipboard("\n".join(lines))
        self._append_lan_log(f"Copied {len(sel)} row(s).")

    def _on_lan_tree_rclick(self, event):
        row_id = self.lan_tree.identify_row(event.y)
        col_id = self.lan_tree.identify_column(event.x)  # "#1", "#2", ...
        if row_id and row_id not in self.lan_tree.selection():
            self.lan_tree.selection_set(row_id)
        col_index = int(col_id.replace("#", "")) - 1 if col_id.startswith("#") else None
        col_name = self.LAN_COLS[col_index] if col_index is not None and 0 <= col_index < len(self.LAN_COLS) else ""

        self._lan_menu.delete(0, "end")
        if row_id and col_index is not None:
            vals = self.lan_tree.item(row_id, "values")
            if 0 <= col_index < len(vals) and vals[col_index]:
                v = str(vals[col_index])
                self._lan_menu.add_command(
                    label=f'Copy ô "{col_name}": {v[:60]}',
                    command=lambda val=v: self._set_clipboard(val))
        # Shortcut copy IP/MAC/Hostname từ row được click
        if row_id:
            vals = self.lan_tree.item(row_id, "values")
            for key in ("ip", "mac", "hostname"):
                try:
                    idx = self.LAN_COLS.index(key)
                except ValueError:
                    continue
                if idx < len(vals) and vals[idx]:
                    val = str(vals[idx])
                    self._lan_menu.add_command(
                        label=f"Copy {key.upper()}  {val}",
                        command=lambda v=val: self._set_clipboard(v))
        self._lan_menu.add_separator()
        self._lan_menu.add_command(label="Copy dòng (TSV)",
                                    command=lambda: self._on_lan_tree_copy(None))
        self._lan_menu.add_command(label="Copy dòng (kèm header)",
                                    command=self._copy_lan_rows_with_header)
        self._lan_menu.add_separator()
        if col_name:
            self._lan_menu.add_command(
                label=f'Copy cả cột "{col_name}" (mọi dòng đang hiện)',
                command=lambda c=col_name: self._copy_lan_column(c))
        # Submenu copy cột theo tên cho dò search nhanh
        sub = tk.Menu(self._lan_menu, tearoff=0)
        for c in self.LAN_COLS:
            sub.add_command(label=c, command=lambda cc=c: self._copy_lan_column(cc))
        self._lan_menu.add_cascade(label="Copy cả cột...", menu=sub)
        self._lan_menu.tk_popup(event.x_root, event.y_root)

    def _copy_lan_column(self, col_name: str):
        """Copy giá trị cột col_name của các row đang select (hoặc tất cả nếu không select).

        Mục đích: dò tìm trong danh sách bên ngoài (vd paste IP/MAC vào filter Excel,
        AD lookup tên máy, hoặc đối chiếu danh sách thí sinh).
        """
        try:
            idx = self.LAN_COLS.index(col_name)
        except ValueError:
            return
        sel = self.lan_tree.selection() or self.lan_tree.get_children()
        vals = []
        for row_id in sel:
            row = self.lan_tree.item(row_id, "values")
            if idx < len(row) and row[idx]:
                vals.append(str(row[idx]))
        self._set_clipboard("\n".join(vals))
        self._append_lan_log(f"Copied cột '{col_name}': {len(vals)} ô.")
        self.var_lan_status.set(f"Đã copy cột '{col_name}' ({len(vals)} ô).")

    def _copy_lan_rows_with_header(self):
        sel = self.lan_tree.selection()
        if not sel:
            return
        lines = ["\t".join(self.LAN_COLS)]
        for r in sel:
            lines.append("\t".join(str(v) for v in self.lan_tree.item(r, "values")))
        self._set_clipboard("\n".join(lines))
        self._append_lan_log(f"Copied {len(sel)} row(s) + header.")

    def _on_lan_export(self):
        if not self._last_lan_rows:
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV", "*.csv")],
            initialfile=f"lan_scan_{time.strftime('%Y%m%d_%H%M%S')}.csv",
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(self.LAN_COLS)
                for r in self._last_lan_rows:
                    w.writerow([r.get(c, "") for c in self.LAN_COLS])
            self._append_lan_log(f"Đã xuất {len(self._last_lan_rows)} dòng → {path}")
        except OSError as e:
            messagebox.showerror("Xuất CSV", f"Lỗi ghi file:\n{e}")


def main():
    if not fra.ENV_PATH.exists():
        root = tk.Tk(); root.withdraw()
        messagebox.showerror(
            "Thiếu credentials",
            f"Không tìm thấy file:\n{fra.ENV_PATH}\n\n"
            "Đặt .netdevices.env cạnh exe hoặc set env var HSB_NETDEVICES.",
        )
        return
    App().mainloop()


if __name__ == "__main__":
    main()
