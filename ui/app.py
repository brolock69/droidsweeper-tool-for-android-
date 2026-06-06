"""
DroidSweeper - Main Application UI
A modern, polished ADB manager with a dark industrial aesthetic.
"""

import threading
import datetime
import os
import sys
import json
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, scrolledtext

try:
    import customtkinter as ctk
    CTK = True
except ImportError:
    ctk = None
    CTK = False

from core.adb_engine import ADBEngine
from core.scanner import HeuristicScanner, ReportGenerator
from core.config import Config


# ---- Colour Palette -------------------------------------------------------
PALETTE = {
    "bg_deep":     "#0d0f14",
    "bg_panel":    "#13151c",
    "bg_card":     "#1a1d26",
    "bg_hover":    "#21253a",
    "border":      "#2a2d3e",
    "accent":      "#00e5ff",
    "accent_dim":  "#007a99",
    "accent_warn": "#ff9800",
    "accent_danger":"#f44336",
    "accent_ok":   "#4caf50",
    "text_primary":"#e8eaf0",
    "text_secondary":"#8890a8",
    "text_dim":    "#4a4f6a",
    "risk_critical":"#f44336",
    "risk_high":   "#ff5722",
    "risk_medium": "#ff9800",
    "risk_low":    "#ffc107",
    "risk_safe":   "#4caf50",
}

RISK_COLORS = {
    "Critical": PALETTE["risk_critical"],
    "High":     PALETTE["risk_high"],
    "Medium":   PALETTE["risk_medium"],
    "Low":      PALETTE["risk_low"],
    "Safe":     PALETTE["risk_safe"],
}

FONT_MONO  = ("Consolas", 10)
FONT_BODY  = ("Segoe UI", 10)
FONT_BOLD  = ("Segoe UI Semibold", 10)
FONT_TITLE = ("Segoe UI Light", 13)
FONT_HEAD  = ("Segoe UI Semibold", 11)


# ---- Utility Widgets -------------------------------------------------------

class StyledButton(tk.Button):
    def __init__(self, parent, text, command=None, style="normal", **kw):
        color_map = {
            "normal":  (PALETTE["accent"],        PALETTE["bg_deep"]),
            "warn":    (PALETTE["accent_warn"],   PALETTE["bg_deep"]),
            "danger":  (PALETTE["accent_danger"], PALETTE["bg_deep"]),
            "success": (PALETTE["accent_ok"],     PALETTE["bg_deep"]),
            "ghost":   (PALETTE["border"],        PALETTE["text_primary"]),
        }
        bg, fg = color_map.get(style, color_map["normal"])
        super().__init__(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=PALETTE["bg_hover"],
            activeforeground=PALETTE["text_primary"],
            relief="flat",
            bd=0,
            padx=14,
            pady=7,
            font=FONT_BOLD,
            cursor="hand2",
            **kw,
        )
        self.bind("<Enter>", lambda e: self.config(bg=PALETTE["bg_hover"]))
        self.bind("<Leave>", lambda e: self.config(bg=bg))


class SectionHeader(tk.Frame):
    def __init__(self, parent, title, **kw):
        super().__init__(parent, bg=PALETTE["bg_panel"], **kw)
        tk.Label(
            self, text=title.upper(), font=("Segoe UI Semibold", 8),
            bg=PALETTE["bg_panel"], fg=PALETTE["text_dim"], anchor="w",
        ).pack(side="left", padx=4, pady=(4, 2))
        tk.Frame(self, bg=PALETTE["border"], height=1).pack(
            side="left", fill="x", expand=True, pady=(4, 2)
        )


class LogPanel(tk.Frame):
    def __init__(self, parent, **kw):
        super().__init__(parent, bg=PALETTE["bg_deep"], **kw)
        self.text = scrolledtext.ScrolledText(
            self,
            bg=PALETTE["bg_deep"],
            fg=PALETTE["text_secondary"],
            font=FONT_MONO,
            relief="flat",
            bd=0,
            insertbackground=PALETTE["accent"],
            state="disabled",
            wrap="word",
        )
        self.text.pack(fill="both", expand=True, padx=6, pady=4)
        self.text.tag_configure("info",    foreground=PALETTE["text_secondary"])
        self.text.tag_configure("ok",      foreground=PALETTE["accent_ok"])
        self.text.tag_configure("warn",    foreground=PALETTE["accent_warn"])
        self.text.tag_configure("error",   foreground=PALETTE["accent_danger"])
        self.text.tag_configure("accent",  foreground=PALETTE["accent"])
        self.text.tag_configure("dim",     foreground=PALETTE["text_dim"])

    def append(self, message: str, tag: str = "info"):
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        self.text.config(state="normal")
        self.text.insert("end", f"[{ts}] ", "dim")
        self.text.insert("end", message + "\n", tag)
        self.text.see("end")
        self.text.config(state="disabled")

    def clear(self):
        self.text.config(state="normal")
        self.text.delete("1.0", "end")
        self.text.config(state="disabled")


class StatusBar(tk.Frame):
    def __init__(self, parent, **kw):
        super().__init__(parent, bg=PALETTE["bg_deep"], height=28, **kw)
        self.label = tk.Label(
            self, text="Disconnected", bg=PALETTE["bg_deep"],
            fg=PALETTE["text_dim"], font=FONT_MONO, anchor="w",
        )
        self.label.pack(side="left", padx=12)
        self.right = tk.Label(
            self, text="DroidSweeper", bg=PALETTE["bg_deep"],
            fg=PALETTE["text_dim"], font=FONT_MONO, anchor="e",
        )
        self.right.pack(side="right", padx=12)

    def set(self, text: str, level: str = "info"):
        color = {
            "info":    PALETTE["text_secondary"],
            "ok":      PALETTE["accent_ok"],
            "warn":    PALETTE["accent_warn"],
            "error":   PALETTE["accent_danger"],
            "accent":  PALETTE["accent"],
        }.get(level, PALETTE["text_secondary"])
        self.label.config(text=text, fg=color)


# ---- Device Info Card -------------------------------------------------------

class DeviceCard(tk.Frame):
    def __init__(self, parent, **kw):
        super().__init__(parent, bg=PALETTE["bg_card"], **kw)
        self.config(relief="flat", bd=0)
        self._fields = {}
        pairs = [
            ("brand", "Brand"), ("model", "Model"),
            ("android_version", "Android"), ("sdk", "SDK"),
            ("security_patch", "Security Patch"), ("cpu_abi", "Architecture"),
        ]
        for col, (key, label) in enumerate(pairs):
            cell = tk.Frame(self, bg=PALETTE["bg_card"])
            cell.grid(row=0, column=col, padx=16, pady=10, sticky="w")
            tk.Label(cell, text=label, bg=PALETTE["bg_card"],
                     fg=PALETTE["text_dim"], font=("Segoe UI", 8)).pack(anchor="w")
            lbl = tk.Label(cell, text="—", bg=PALETTE["bg_card"],
                           fg=PALETTE["text_primary"], font=FONT_BOLD)
            lbl.pack(anchor="w")
            self._fields[key] = lbl

    def update(self, info: dict):
        for key, lbl in self._fields.items():
            lbl.config(text=info.get(key, "—"))


# ---- Main Application Window ------------------------------------------------

class DroidSweeperApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("DroidSweeper")
        self.geometry("1280x800")
        self.minsize(960, 600)
        self.configure(bg=PALETTE["bg_deep"])
        self.option_add("*tearOff", False)

        self.cfg     = Config()
        self.engine  = ADBEngine(adb_path=self.cfg.get("adb_path"))
        self.scanner = HeuristicScanner(self.engine)
        self.reporter = ReportGenerator(self.engine, self.scanner)

        self._packages: list       = []
        self._scan_results: dict   = {}
        self._device_info: dict    = {}
        self._selected_pkg: str    = ""
        self._filter_text: str     = ""

        self._configure_ttk_style()
        self._build_title_bar()
        self._build_main()
        self._build_status_bar()
        self._build_menu()

        self.after(300, self._auto_connect)

    # ---- TTK Style ---------------------------------------------------------
    def _configure_ttk_style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview",
            background=PALETTE["bg_card"],
            foreground=PALETTE["text_primary"],
            fieldbackground=PALETTE["bg_card"],
            borderwidth=0,
            rowheight=24,
            font=FONT_MONO,
        )
        style.configure("Treeview.Heading",
            background=PALETTE["bg_panel"],
            foreground=PALETTE["text_dim"],
            relief="flat",
            font=("Segoe UI Semibold", 9),
        )
        style.map("Treeview",
            background=[("selected", PALETTE["bg_hover"])],
            foreground=[("selected", PALETTE["accent"])],
        )
        style.configure("Vertical.TScrollbar",
            background=PALETTE["bg_panel"],
            troughcolor=PALETTE["bg_deep"],
            borderwidth=0,
            arrowsize=12,
        )
        style.configure("Horizontal.TScrollbar",
            background=PALETTE["bg_panel"],
            troughcolor=PALETTE["bg_deep"],
            borderwidth=0,
        )
        style.configure("TNotebook",
            background=PALETTE["bg_deep"],
            borderwidth=0,
        )
        style.configure("TNotebook.Tab",
            background=PALETTE["bg_panel"],
            foreground=PALETTE["text_dim"],
            padding=[14, 6],
            font=FONT_BOLD,
            borderwidth=0,
        )
        style.map("TNotebook.Tab",
            background=[("selected", PALETTE["bg_card"])],
            foreground=[("selected", PALETTE["accent"])],
        )

    # ---- Title Bar ---------------------------------------------------------
    def _build_title_bar(self):
        bar = tk.Frame(self, bg=PALETTE["bg_panel"], height=52)
        bar.pack(side="top", fill="x")
        bar.pack_propagate(False)

        tk.Label(
            bar, text="DROIDSWEEPER", font=("Consolas", 15, "bold"),
            bg=PALETTE["bg_panel"], fg=PALETTE["accent"],
        ).pack(side="left", padx=18, pady=12)

        tk.Label(
            bar, text="ADB Bloatware Manager",
            font=("Segoe UI Light", 10),
            bg=PALETTE["bg_panel"], fg=PALETTE["text_dim"],
        ).pack(side="left", padx=0, pady=12)

        self.conn_dot = tk.Label(
            bar, text="  OFFLINE  ", font=("Consolas", 8),
            bg=PALETTE["accent_danger"], fg=PALETTE["bg_deep"],
            padx=6, pady=2,
        )
        self.conn_dot.pack(side="right", padx=18, pady=14)

        self.conn_label = tk.Label(
            bar, text="No device", font=FONT_MONO,
            bg=PALETTE["bg_panel"], fg=PALETTE["text_dim"],
        )
        self.conn_label.pack(side="right", padx=4, pady=14)

    # ---- Status Bar --------------------------------------------------------
    def _build_status_bar(self):
        sep = tk.Frame(self, bg=PALETTE["border"], height=1)
        sep.pack(side="bottom", fill="x")
        self.statusbar = StatusBar(self)
        self.statusbar.pack(side="bottom", fill="x")

    # ---- Menu --------------------------------------------------------------
    def _build_menu(self):
        menubar = tk.Menu(self, bg=PALETTE["bg_panel"], fg=PALETTE["text_primary"],
                          activebackground=PALETTE["bg_hover"],
                          activeforeground=PALETTE["accent"],
                          relief="flat", bd=0)
        self.config(menu=menubar)

        file_menu = tk.Menu(menubar, tearoff=False,
                            bg=PALETTE["bg_panel"], fg=PALETTE["text_primary"],
                            activebackground=PALETTE["bg_hover"],
                            activeforeground=PALETTE["accent"])
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Save Report (JSON)", command=self._save_json_report)
        file_menu.add_command(label="Save Report (Text)", command=self._save_text_report)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.destroy)

        device_menu = tk.Menu(menubar, tearoff=False,
                              bg=PALETTE["bg_panel"], fg=PALETTE["text_primary"],
                              activebackground=PALETTE["bg_hover"],
                              activeforeground=PALETTE["accent"])
        menubar.add_cascade(label="Device", menu=device_menu)
        device_menu.add_command(label="Refresh Connection", command=lambda: self._thread(self._worker_connect))
        device_menu.add_command(label="Take Screenshot", command=lambda: self._thread(self._worker_screenshot))
        device_menu.add_separator()
        device_menu.add_command(label="Reboot Normal",     command=lambda: self._reboot("normal"))
        device_menu.add_command(label="Reboot Recovery",   command=lambda: self._reboot("recovery"))
        device_menu.add_command(label="Reboot Bootloader", command=lambda: self._reboot("bootloader"))

        help_menu = tk.Menu(menubar, tearoff=False,
                            bg=PALETTE["bg_panel"], fg=PALETTE["text_primary"],
                            activebackground=PALETTE["bg_hover"],
                            activeforeground=PALETTE["accent"])
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="About", command=self._show_about)

    # ---- Main Layout -------------------------------------------------------
    def _build_main(self):
        self.device_card = DeviceCard(self)
        self.device_card.pack(side="top", fill="x", padx=12, pady=(6, 0))

        sep = tk.Frame(self, bg=PALETTE["border"], height=1)
        sep.pack(side="top", fill="x", padx=12, pady=4)

        paned = tk.PanedWindow(
            self, orient="horizontal", sashwidth=4,
            bg=PALETTE["border"], relief="flat", bd=0,
        )
        paned.pack(fill="both", expand=True, padx=12, pady=(0, 4))

        self._build_left_panel(paned)
        self._build_right_panel(paned)

    # ---- Left Sidebar ------------------------------------------------------
    def _build_left_panel(self, paned):
        left = tk.Frame(paned, bg=PALETTE["bg_panel"], width=230)
        paned.add(left, minsize=200)

        SectionHeader(left, "Connection").pack(fill="x", padx=8, pady=(10, 4))

        StyledButton(left, "Connect / Refresh",
                     command=lambda: self._thread(self._worker_connect),
                     style="normal").pack(fill="x", padx=8, pady=3)

        SectionHeader(left, "Scanning").pack(fill="x", padx=8, pady=(14, 4))

        StyledButton(left, "Fetch All Packages",
                     command=lambda: self._thread(self._worker_fetch_packages),
                     style="normal").pack(fill="x", padx=8, pady=3)

        StyledButton(left, "Analyze Bloatware / Adware",
                     command=lambda: self._thread(self._worker_analyze),
                     style="normal").pack(fill="x", padx=8, pady=3)

        StyledButton(left, "Detect Duplicate Apps",
                     command=lambda: self._thread(self._worker_find_duplicates),
                     style="ghost").pack(fill="x", padx=8, pady=3)

        SectionHeader(left, "Actions").pack(fill="x", padx=8, pady=(14, 4))

        StyledButton(left, "Disable Selected  (Safe)",
                     command=lambda: self._thread(self._worker_batch, "disable"),
                     style="warn").pack(fill="x", padx=8, pady=3)

        StyledButton(left, "Uninstall Selected",
                     command=lambda: self._thread(self._worker_batch, "uninstall"),
                     style="danger").pack(fill="x", padx=8, pady=3)

        StyledButton(left, "Re-enable Selected",
                     command=lambda: self._thread(self._worker_batch, "enable"),
                     style="success").pack(fill="x", padx=8, pady=3)

        StyledButton(left, "Restore Uninstalled",
                     command=lambda: self._thread(self._worker_batch, "restore"),
                     style="success").pack(fill="x", padx=8, pady=3)

        SectionHeader(left, "Selected Package").pack(fill="x", padx=8, pady=(14, 4))

        StyledButton(left, "Deep Scan Selected",
                     command=lambda: self._thread(self._worker_deep_scan),
                     style="normal").pack(fill="x", padx=8, pady=3)

        StyledButton(left, "Force Stop",
                     command=lambda: self._thread(self._worker_single, "force_stop"),
                     style="warn").pack(fill="x", padx=8, pady=3)

        StyledButton(left, "Clear App Data",
                     command=lambda: self._thread(self._worker_single, "clear_data"),
                     style="danger").pack(fill="x", padx=8, pady=3)

        StyledButton(left, "Pull APK to Disk",
                     command=lambda: self._thread(self._worker_pull_apk),
                     style="ghost").pack(fill="x", padx=8, pady=3)

        SectionHeader(left, "Reports").pack(fill="x", padx=8, pady=(14, 4))

        StyledButton(left, "Export JSON Report",
                     command=self._save_json_report,
                     style="ghost").pack(fill="x", padx=8, pady=3)

        StyledButton(left, "Export Text Report",
                     command=self._save_text_report,
                     style="ghost").pack(fill="x", padx=8, pady=3)

    # ---- Right Panel -------------------------------------------------------
    def _build_right_panel(self, paned):
        right = tk.Frame(paned, bg=PALETTE["bg_deep"])
        paned.add(right, minsize=500)

        notebook = ttk.Notebook(right)
        notebook.pack(fill="both", expand=True)

        self._build_packages_tab(notebook)
        self._build_permissions_tab(notebook)
        self._build_shell_tab(notebook)
        self._build_log_tab(notebook)
        self._build_battery_tab(notebook)

    # ---- Tab: Packages -----------------------------------------------------
    def _build_packages_tab(self, notebook):
        frame = tk.Frame(notebook, bg=PALETTE["bg_deep"])
        notebook.add(frame, text="  Packages  ")

        toolbar = tk.Frame(frame, bg=PALETTE["bg_panel"])
        toolbar.pack(side="top", fill="x")

        tk.Label(toolbar, text="Filter:", bg=PALETTE["bg_panel"],
                 fg=PALETTE["text_dim"], font=FONT_BODY).pack(side="left", padx=(10, 4), pady=6)

        self.filter_var = tk.StringVar()
        self.filter_var.trace_add("write", self._on_filter_changed)
        filter_entry = tk.Entry(
            toolbar, textvariable=self.filter_var,
            bg=PALETTE["bg_card"], fg=PALETTE["text_primary"],
            insertbackground=PALETTE["accent"],
            relief="flat", bd=0, font=FONT_MONO,
            width=32,
        )
        filter_entry.pack(side="left", padx=4, pady=6, ipady=4)

        self.pkg_count_label = tk.Label(
            toolbar, text="0 packages", bg=PALETTE["bg_panel"],
            fg=PALETTE["text_dim"], font=FONT_MONO,
        )
        self.pkg_count_label.pack(side="right", padx=12)

        self.risk_filter = tk.StringVar(value="All")
        risk_options = ["All", "Critical", "High", "Medium", "Low", "Safe", "Flagged"]
        risk_menu = tk.OptionMenu(toolbar, self.risk_filter, *risk_options,
                                  command=self._on_filter_changed)
        risk_menu.config(
            bg=PALETTE["bg_card"], fg=PALETTE["text_primary"],
            activebackground=PALETTE["bg_hover"], activeforeground=PALETTE["accent"],
            relief="flat", bd=0, font=FONT_BODY, highlightthickness=0,
        )
        risk_menu["menu"].config(
            bg=PALETTE["bg_card"], fg=PALETTE["text_primary"],
            activebackground=PALETTE["bg_hover"], activeforeground=PALETTE["accent"],
        )
        risk_menu.pack(side="right", padx=4, pady=6)
        tk.Label(toolbar, text="Risk:", bg=PALETTE["bg_panel"],
                 fg=PALETTE["text_dim"], font=FONT_BODY).pack(side="right", padx=(8, 0), pady=6)

        cols = ("package", "risk", "category", "state")
        self.tree = ttk.Treeview(frame, columns=cols, show="headings", selectmode="extended")

        col_cfg = [
            ("package",  "Package Name",       420, "w"),
            ("risk",     "Risk",                70, "center"),
            ("category", "Category",           200, "w"),
            ("state",    "State",               90, "center"),
        ]
        for cid, label, width, anchor in col_cfg:
            self.tree.heading(cid, text=label,
                              command=lambda c=cid: self._sort_tree(c))
            self.tree.column(cid, width=width, anchor=anchor, stretch=cid == "package")

        vsb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)

        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        self.tree.bind("<Double-1>",         self._on_tree_double_click)

        for label, color in RISK_COLORS.items():
            self.tree.tag_configure(label.lower(), foreground=color)
        self.tree.tag_configure("disabled_state", foreground=PALETTE["text_dim"])

    # ---- Tab: Permissions --------------------------------------------------
    def _build_permissions_tab(self, notebook):
        frame = tk.Frame(notebook, bg=PALETTE["bg_deep"])
        notebook.add(frame, text="  Permissions  ")

        header = tk.Frame(frame, bg=PALETTE["bg_panel"])
        header.pack(fill="x")
        self.perm_pkg_label = tk.Label(
            header, text="Select a package and click Deep Scan.",
            bg=PALETTE["bg_panel"], fg=PALETTE["text_secondary"], font=FONT_BOLD,
            pady=8, padx=12,
        )
        self.perm_pkg_label.pack(side="left")

        cols = ("permission", "status", "suspicious")
        self.perm_tree = ttk.Treeview(frame, columns=cols, show="headings")
        self.perm_tree.heading("permission",  text="Permission")
        self.perm_tree.heading("status",      text="Status")
        self.perm_tree.heading("suspicious",  text="Suspicious")
        self.perm_tree.column("permission",   width=450, stretch=True)
        self.perm_tree.column("status",       width=100, anchor="center")
        self.perm_tree.column("suspicious",   width=100, anchor="center")
        self.perm_tree.tag_configure("suspicious", foreground=PALETTE["accent_warn"])
        self.perm_tree.tag_configure("granted",    foreground=PALETTE["accent_ok"])
        self.perm_tree.tag_configure("denied",     foreground=PALETTE["text_dim"])

        vsb2 = ttk.Scrollbar(frame, orient="vertical", command=self.perm_tree.yview)
        self.perm_tree.configure(yscrollcommand=vsb2.set)
        self.perm_tree.pack(side="left", fill="both", expand=True)
        vsb2.pack(side="right", fill="y")

        action_bar = tk.Frame(frame, bg=PALETTE["bg_panel"])
        action_bar.pack(side="bottom", fill="x")
        StyledButton(action_bar, "Revoke Selected Permission",
                     command=lambda: self._thread(self._worker_revoke_permission),
                     style="danger").pack(side="left", padx=8, pady=6)
        StyledButton(action_bar, "Grant Selected Permission",
                     command=lambda: self._thread(self._worker_grant_permission),
                     style="success").pack(side="left", padx=4, pady=6)

    # ---- Tab: ADB Shell ----------------------------------------------------
    def _build_shell_tab(self, notebook):
        frame = tk.Frame(notebook, bg=PALETTE["bg_deep"])
        notebook.add(frame, text="  ADB Shell  ")

        self.shell_output = scrolledtext.ScrolledText(
            frame, bg=PALETTE["bg_deep"], fg=PALETTE["text_secondary"],
            font=FONT_MONO, relief="flat", bd=0,
            insertbackground=PALETTE["accent"], state="disabled",
        )
        self.shell_output.pack(fill="both", expand=True, padx=6, pady=6)

        cmd_bar = tk.Frame(frame, bg=PALETTE["bg_panel"])
        cmd_bar.pack(fill="x", side="bottom")

        tk.Label(cmd_bar, text="adb shell>", bg=PALETTE["bg_panel"],
                 fg=PALETTE["accent"], font=FONT_MONO).pack(side="left", padx=8, pady=8)

        self.shell_var = tk.StringVar()
        shell_entry = tk.Entry(
            cmd_bar, textvariable=self.shell_var,
            bg=PALETTE["bg_card"], fg=PALETTE["text_primary"],
            insertbackground=PALETTE["accent"],
            relief="flat", bd=0, font=FONT_MONO,
        )
        shell_entry.pack(side="left", fill="x", expand=True, ipady=5, padx=4)
        shell_entry.bind("<Return>", lambda e: self._thread(self._worker_shell_cmd))

        StyledButton(cmd_bar, "Run",
                     command=lambda: self._thread(self._worker_shell_cmd),
                     style="normal").pack(side="right", padx=8, pady=6)

        StyledButton(cmd_bar, "Clear",
                     command=self._clear_shell_output,
                     style="ghost").pack(side="right", padx=0, pady=6)

    # ---- Tab: Log ----------------------------------------------------------
    def _build_log_tab(self, notebook):
        frame = tk.Frame(notebook, bg=PALETTE["bg_deep"])
        notebook.add(frame, text="  Activity Log  ")
        self.log = LogPanel(frame)
        self.log.pack(fill="both", expand=True)

        bar = tk.Frame(frame, bg=PALETTE["bg_panel"])
        bar.pack(fill="x", side="bottom")
        StyledButton(bar, "Clear Log", command=self.log.clear, style="ghost").pack(
            side="right", padx=8, pady=6
        )

    # ---- Tab: Battery / Device Info ----------------------------------------
    def _build_battery_tab(self, notebook):
        frame = tk.Frame(notebook, bg=PALETTE["bg_deep"])
        notebook.add(frame, text="  Device Stats  ")

        StyledButton(frame, "Refresh Stats",
                     command=lambda: self._thread(self._worker_device_stats),
                     style="normal").pack(anchor="ne", padx=12, pady=10)

        self.stats_text = scrolledtext.ScrolledText(
            frame, bg=PALETTE["bg_deep"], fg=PALETTE["text_secondary"],
            font=FONT_MONO, relief="flat", bd=0, state="disabled",
        )
        self.stats_text.pack(fill="both", expand=True, padx=8, pady=4)

    # ---- Threading Helper --------------------------------------------------
    def _thread(self, fn, *args):
        threading.Thread(target=fn, args=args, daemon=True).start()

    # ---- Workers -----------------------------------------------------------
    def _auto_connect(self):
        self._thread(self._worker_connect)

    def _worker_connect(self):
        self._status("Connecting to ADB...", "accent")
        ok, msg = self.engine.check_connection()
        if ok:
            self._conn_state(True, msg)
            info = self.engine.get_device_info()
            self._device_info = info
            self.after(0, lambda: self.device_card.update(info))
            self._log(f"Connected: {info.get('brand', '')} {info.get('model', '')} (Android {info.get('android_version', '?')})", "ok")
        else:
            self._conn_state(False, "Disconnected")
            self._log(f"Connection failed: {msg}", "error")
        self._status(msg if ok else f"Error: {msg}", "ok" if ok else "error")

    def _worker_fetch_packages(self):
        self._status("Fetching packages...", "accent")
        self._log("Pulling installed package list...", "accent")
        pkgs = self.engine.get_installed_packages()
        if not pkgs:
            self._log("No packages returned. Is a device connected?", "error")
            self._status("No packages found.", "error")
            return
        self._packages = pkgs
        self._scan_results = {}
        self.after(0, self._repopulate_tree)
        self._log(f"Fetched {len(pkgs)} packages.", "ok")
        self._status(f"{len(pkgs)} packages loaded.", "ok")

    def _worker_analyze(self):
        if not self._packages:
            self._log("No packages loaded. Fetch packages first.", "warn")
            return
        self._status("Analyzing bloatware...", "accent")
        self._log("Cross-referencing against bloatware database...", "accent")
        results = self.scanner.scan_package_list(self._packages)
        self._scan_results = results
        self.after(0, self._repopulate_tree)
        critical = sum(1 for r in results.values() if r.risk_label == "Critical")
        high     = sum(1 for r in results.values() if r.risk_label == "High")
        self._log(
            f"Analysis complete: {len(results)} flagged  "
            f"({critical} critical, {high} high)", "ok"
        )
        self._status(f"Found {len(results)} potentially unwanted packages.", "warn")

    def _worker_find_duplicates(self):
        if not self._packages:
            self._log("No packages loaded.", "warn")
            return
        self._log("Scanning for duplicate-function apps...", "accent")
        dupes = self.scanner.find_duplicates(self._packages)
        if not dupes:
            self._log("No duplicate-function apps found.", "ok")
            return
        for cat, pkgs in dupes.items():
            self._log(f"[Duplicate] {cat}: {', '.join(pkgs)}", "warn")
        self._status(f"Found duplicates in {len(dupes)} categories.", "warn")

    def _worker_batch(self, action: str):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Nothing selected", "Select at least one package.")
            return

        packages = [self.tree.item(i, "values")[0] for i in selected]

        if action == "uninstall":
            if not messagebox.askyesno(
                "Confirm Uninstall",
                f"Uninstall {len(packages)} package(s) for user 0?\n\n"
                "This is REVERSIBLE via 'Restore Uninstalled' but may cause instability "
                "if system components are removed.",
            ):
                return

        if action == "clear_data":
            if not messagebox.askyesno("Confirm", f"Wipe data for {len(packages)} app(s)?"):
                return

        self._log(f"Batch action [{action}] on {len(packages)} package(s)...", "accent")
        ok_count = 0
        for pkg in packages:
            if action == "disable":
                ok, _ = self.engine.disable_package(pkg)
                new_state = "disabled"
            elif action == "enable":
                ok, _ = self.engine.enable_package(pkg)
                new_state = "enabled"
            elif action == "uninstall":
                ok, _ = self.engine.uninstall_package(pkg)
                new_state = "uninstalled"
            elif action == "restore":
                ok, _ = self.engine.reinstall_package(pkg)
                new_state = "enabled"
            else:
                ok, new_state = False, "unknown"

            tag = "ok" if ok else "error"
            self._log(f"  {'OK' if ok else 'FAIL'} [{action}] {pkg}", tag)
            if ok:
                ok_count += 1
                self.after(0, lambda p=pkg, s=new_state: self._update_pkg_state(p, s))

        self._log(f"Done: {ok_count}/{len(packages)} succeeded.", "ok")
        self._status(f"{ok_count}/{len(packages)} {action} operations succeeded.", "ok")

    def _worker_single(self, action: str):
        pkg = self._selected_pkg
        if not pkg:
            messagebox.showwarning("Nothing selected", "Select a package first.")
            return
        if action == "force_stop":
            ok, out = self.engine.force_stop(pkg)
            self._log(f"Force stop [{pkg}]: {'OK' if ok else out}", "ok" if ok else "error")
        elif action == "clear_data":
            if not messagebox.askyesno("Confirm", f"Wipe all data for {pkg}?"):
                return
            ok, out = self.engine.clear_app_data(pkg)
            self._log(f"Clear data [{pkg}]: {'OK' if ok else out}", "ok" if ok else "error")

    def _worker_deep_scan(self):
        pkg = self._selected_pkg
        if not pkg:
            messagebox.showwarning("Nothing selected", "Select a package first.")
            return
        self._log(f"Deep scanning: {pkg}...", "accent")
        result = self.scanner.deep_scan_package(pkg)
        perm_data = self.engine.get_package_permissions(pkg)

        self.after(0, lambda: self._show_permissions(pkg, perm_data, result))
        self._log(
            f"  Risk: {result.risk_label}  Score: {result.risk_score}  "
            f"Category: {result.category or 'Unknown'}", "warn" if result.risk_score > 20 else "ok"
        )
        for note in result.notes:
            self._log(f"    {note}", "warn")

    def _worker_pull_apk(self):
        pkg = self._selected_pkg
        if not pkg:
            messagebox.showwarning("Nothing selected", "Select a package first.")
            return
        dest = filedialog.askdirectory(title="Choose destination folder")
        if not dest:
            return
        self._log(f"Pulling APK for {pkg}...", "accent")
        ok, path = self.engine.pull_apk(pkg, dest)
        if ok:
            self._log(f"Saved: {path}", "ok")
        else:
            self._log(f"Pull failed: {path}", "error")

    def _worker_shell_cmd(self):
        cmd = self.shell_var.get().strip()
        if not cmd:
            return
        self.shell_var.set("")
        self._shell_write(f"$ adb shell {cmd}\n", PALETTE["accent"])
        ok, output = self.engine.run_shell(cmd)
        color = PALETTE["text_secondary"] if ok else PALETTE["accent_danger"]
        self._shell_write(output + "\n\n", color)

    def _worker_screenshot(self):
        dest = os.path.join(os.path.expanduser("~"), "droidsweeper_screenshot.png")
        self._log("Taking screenshot...", "accent")
        ok, out = self.engine.take_screenshot(dest)
        if ok:
            self._log(f"Screenshot saved: {dest}", "ok")
        else:
            self._log(f"Screenshot failed: {out}", "error")

    def _worker_device_stats(self):
        self._log("Fetching device stats...", "accent")
        battery = self.engine.get_battery_info()
        info    = self._device_info or self.engine.get_device_info()

        lines = ["--- Device Information ---"]
        for k, v in info.items():
            lines.append(f"  {k:<22}: {v}")
        lines.append("")
        lines.append("--- Battery ---")
        for k, v in battery.items():
            lines.append(f"  {k:<22}: {v}")

        text = "\n".join(lines)
        self.after(0, lambda: self._set_stats_text(text))
        self._log("Device stats refreshed.", "ok")

    def _worker_revoke_permission(self):
        sel = self.perm_tree.selection()
        if not sel or not self._selected_pkg:
            return
        perm = self.perm_tree.item(sel[0], "values")[0]
        ok, out = self.engine.revoke_permission(self._selected_pkg, perm)
        self._log(f"Revoke {perm}: {'OK' if ok else out}", "ok" if ok else "error")

    def _worker_grant_permission(self):
        sel = self.perm_tree.selection()
        if not sel or not self._selected_pkg:
            return
        perm = self.perm_tree.item(sel[0], "values")[0]
        ok, out = self.engine.grant_permission(self._selected_pkg, perm)
        self._log(f"Grant {perm}: {'OK' if ok else out}", "ok" if ok else "error")

    # ---- UI Helpers --------------------------------------------------------
    def _repopulate_tree(self, *_):
        self.tree.delete(*self.tree.get_children())
        filter_text = self.filter_var.get().lower()
        risk_filter = self.risk_filter.get()

        shown = 0
        for pkg in self._packages:
            if filter_text and filter_text not in pkg.lower():
                continue

            result = self._scan_results.get(pkg)
            risk_label = result.risk_label if result else "Safe"
            category   = result.category   if result else ""

            if risk_filter == "Flagged" and not result:
                continue
            if risk_filter not in ("All", "Flagged") and risk_label != risk_filter:
                continue

            state = "enabled"
            tag   = risk_label.lower()
            self.tree.insert(
                "", "end", iid=pkg,
                values=(pkg, risk_label, category, state),
                tags=(tag,),
            )
            shown += 1

        self.pkg_count_label.config(text=f"{shown} / {len(self._packages)} packages")

    def _on_filter_changed(self, *_):
        self._repopulate_tree()

    def _on_tree_select(self, event):
        sel = self.tree.selection()
        if sel:
            self._selected_pkg = sel[-1]

    def _on_tree_double_click(self, event):
        if self._selected_pkg:
            self._thread(self._worker_deep_scan)

    def _sort_tree(self, col):
        items = [(self.tree.set(k, col), k) for k in self.tree.get_children("")]
        items.sort()
        for index, (_, k) in enumerate(items):
            self.tree.move(k, "", index)

    def _update_pkg_state(self, pkg: str, state: str):
        try:
            vals = list(self.tree.item(pkg, "values"))
            vals[3] = state
            self.tree.item(pkg, values=vals)
        except Exception:
            pass

    def _show_permissions(self, pkg: str, perm_data: dict, scan_result=None):
        from data.bloatware_db import SUSPICIOUS_PERMISSIONS
        self.perm_tree.delete(*self.perm_tree.get_children())
        self.perm_pkg_label.config(text=pkg)

        sus_set = {p.split(".")[-1] for p in SUSPICIOUS_PERMISSIONS}
        granted = set(perm_data.get("granted", []))
        denied  = set(perm_data.get("denied", []))

        for perm in sorted(perm_data.get("requested", [])):
            short = perm.split(".")[-1]
            if perm in granted:
                status = "Granted"
                tag    = "granted"
            elif perm in denied:
                status = "Denied"
                tag    = "denied"
            else:
                status = "Requested"
                tag    = ""

            is_sus = short in sus_set
            if is_sus:
                tag = "suspicious"

            self.perm_tree.insert(
                "", "end",
                values=(perm, status, "Yes" if is_sus else ""),
                tags=(tag,),
            )

    def _shell_write(self, text: str, color: str = PALETTE["text_secondary"]):
        self.shell_output.config(state="normal")
        tag = f"col_{hash(color)}"
        self.shell_output.tag_configure(tag, foreground=color)
        self.shell_output.insert("end", text, tag)
        self.shell_output.see("end")
        self.shell_output.config(state="disabled")

    def _clear_shell_output(self):
        self.shell_output.config(state="normal")
        self.shell_output.delete("1.0", "end")
        self.shell_output.config(state="disabled")

    def _set_stats_text(self, text: str):
        self.stats_text.config(state="normal")
        self.stats_text.delete("1.0", "end")
        self.stats_text.insert("end", text)
        self.stats_text.config(state="disabled")

    def _conn_state(self, connected: bool, msg: str):
        def _update():
            if connected:
                self.conn_dot.config(text="  ONLINE  ", bg=PALETTE["accent_ok"])
                self.conn_label.config(text=msg, fg=PALETTE["accent_ok"])
            else:
                self.conn_dot.config(text="  OFFLINE  ", bg=PALETTE["accent_danger"])
                self.conn_label.config(text="No device", fg=PALETTE["text_dim"])
        self.after(0, _update)

    def _status(self, msg: str, level: str = "info"):
        self.after(0, lambda: self.statusbar.set(msg, level))

    def _log(self, msg: str, tag: str = "info"):
        self.after(0, lambda: self.log.append(msg, tag))

    # ---- Reporting ---------------------------------------------------------
    def _save_json_report(self):
        if not self._packages:
            messagebox.showwarning("No data", "Scan packages before generating a report.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON", "*.json")],
            initialfile=f"droidsweeper_{datetime.datetime.now():%Y%m%d_%H%M%S}.json",
        )
        if not path:
            return
        report = self.reporter.generate_json_report(
            self._packages, self._scan_results, self._device_info
        )
        if self.reporter.save_report(report, path):
            self._log(f"JSON report saved: {path}", "ok")
            messagebox.showinfo("Saved", f"Report saved to:\n{path}")
        else:
            messagebox.showerror("Error", "Could not save the report.")

    def _save_text_report(self):
        if not self._packages:
            messagebox.showwarning("No data", "Scan packages before generating a report.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text", "*.txt")],
            initialfile=f"droidsweeper_{datetime.datetime.now():%Y%m%d_%H%M%S}.txt",
        )
        if not path:
            return
        report = self.reporter.generate_json_report(
            self._packages, self._scan_results, self._device_info
        )
        text = self.reporter.format_text_report(report)
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            self._log(f"Text report saved: {path}", "ok")
            messagebox.showinfo("Saved", f"Report saved to:\n{path}")
        except OSError as e:
            messagebox.showerror("Error", str(e))

    # ---- Device Actions ----------------------------------------------------
    def _reboot(self, mode: str):
        if not messagebox.askyesno("Confirm Reboot", f"Reboot device into {mode} mode?"):
            return
        ok, out = self.engine.reboot_device(mode)
        self._log(f"Reboot ({mode}): {'OK' if ok else out}", "ok" if ok else "error")

    def _show_about(self):
        messagebox.showinfo(
            "About DroidSweeper",
            "DroidSweeper v1.0\n\n"
            "Advanced ADB-based Android bloatware manager.\n"
            "Supports disable, uninstall, restore, permission management,\n"
            "APK extraction, heuristic scanning, and reporting.\n\n"
            "Use responsibly. Always back up your device before making\n"
            "changes to system packages.",
        )
