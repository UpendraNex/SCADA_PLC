"""
Screen Selection - Model dropdown + navigation buttons
Access per role comes from auth.get_role_access() (admin-editable).
"""
import tkinter as tk
from tkinter import messagebox

from screens.theme import *

# button definition: key, label, icon
BUTTONS = [
    ("testing", "Testing Screen"),
    ("general", "General Settings"),
    ("change", "Change Settings"),
    ("users", "User Configuration"),
    ("report", "Production Report"),
    ("print", "Print BarCodeLabel"),
    ("exit", "Exit"),
    ("manual", "Manual Screen"),
    ("plcmap", "PLC Address Mapping"),
    ("io", "Input & Output"),
    ("comments", "Comments"),
]

ICON = {
    "testing": "🖥",
    "general": "⚙",
    "change": "⇄",
    "users": "👥",
    "report": "📊",
    "print": "🖨",
    "exit": "⏻",
    "manual": "🎛",
    "plcmap": "🔌",
    "io": "⚡",
    "comments": "📝",
}


class MenuScreen:
    def __init__(self, parent, auth, data_manager, model_codes, on_navigate, on_logout):
        self.parent = parent
        self.auth = auth
        self.dm = data_manager
        self.model_codes = model_codes
        self.on_navigate = on_navigate
        self.on_logout = on_logout
        self.frame = tk.Frame(parent, bg=BG)
        self._access = self._load_access()
        self._build_ui()

    def _load_access(self):
        try:
            role = (self.auth.current_user or {}).get("role", "viewer")
            return self.auth.get_role_access(role)
        except Exception:
            return {k: True for k, _ in BUTTONS}

    def _allowed(self, key):
        if key in ("exit", "testing"):
            return True
        return bool(self._access.get(key, False))

    def _build_ui(self):
        # Title bar
        title = tk.Frame(self.frame, bg=HEADER, height=56)
        title.pack(fill="x")
        title.pack_propagate(False)
        tk.Frame(title, bg=ACCENT, width=6).pack(side="left", fill="y")
        tk.Label(title, text="SCADA — SCREEN SELECTION", bg=HEADER, fg=FG,
                 font=("Segoe UI", 15, "bold")).pack(side="left", padx=18, pady=8)
        user = self.auth.current_user or {}
        tk.Label(title,
                 text=f"👤 {user.get('full_name', user.get('username',''))}   "
                      f"[{user.get('role','').upper()}]",
                 bg=HEADER, fg=ACCENT, font=("Segoe UI", 10, "bold")).pack(
            side="right", padx=18)

        # Center panel
        wrap = tk.Frame(self.frame, bg=BG)
        wrap.pack(expand=True)

        panel = tk.Frame(wrap, bg=PANEL, relief="flat", bd=0, padx=22, pady=22,
                         highlightbackground=ACCENT, highlightthickness=1)
        panel.pack(expand=True)

        # Top row: model dropdown + Testing Screen button
        top = tk.Frame(panel, bg=PANEL)
        top.pack(fill="x", pady=(0, 14))

        left_top = tk.Frame(top, bg=CARD, padx=12, pady=10)
        left_top.pack(side="left", fill="x", expand=True, padx=(0, 12))
        tk.Label(left_top, text="MODEL NAME", bg=CARD, fg=GRAY,
                 font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x")
        self.model_var = tk.StringVar()
        self.model_cb = tk.OptionMenu(left_top, self.model_var, *self.model_codes)
        self.model_cb.config(bg=FIELD_BG, fg=FG, font=("Segoe UI", 13, "bold"),
                              relief="flat", bd=0, width=22, highlightthickness=0,
                              activebackground=ACCENT, activeforeground=BG,
                              direction="below")
        self.model_cb.pack(fill="x", pady=(4, 0), ipady=4)
        if self.model_codes:
            cur = self.dm.current_model_code
            self.model_var.set(cur if cur in self.model_codes else self.model_codes[0])

        self._make_btn(top, "testing", side="left")

        # Button grid (3 columns)
        grid = tk.Frame(panel, bg=PANEL)
        grid.pack(fill="x")
        rows = [
            [("general", "General Settings"), ("change", "Change Settings"),
             ("users", "User Configuration")],
            [("report", "Production Report"), ("print", "Print BarCodeLabel"),
             ("io", "Input & Output")],
            [("comments", "Comments"), ("exit", "Exit")],
        ]
        for r, row in enumerate(rows):
            for c, (key, label) in enumerate(row):
                self._make_btn(grid, key, label).grid(
                    row=r, column=c, padx=7, pady=7, sticky="nsew")
        for c in range(3):
            grid.grid_columnconfigure(c, weight=1)

        # Bottom row: manual + plc mapping
        bottom = tk.Frame(panel, bg=PANEL)
        bottom.pack(fill="x", pady=(4, 0))
        for i, key in enumerate(("plcmap", "manual")):
            self._make_btn(bottom, key, orange=(key == "manual")).pack(
                side="left", fill="x", expand=True, padx=(0, 7), pady=7, ipady=12)

    def _make_btn(self, parent, key, label=None, side=None, orange=False):
        label = label or dict(BUTTONS).get(key, key)
        allowed = self._allowed(key)
        is_manual = key == "manual"
        bg = ACCENT2 if (orange or is_manual) else CARD
        if key == "exit":
            bg = RED
        fg = FG if allowed else GRAY
        if not allowed:
            bg = "#22303F"
        btn = tk.Button(parent,
                        text=f"{ICON.get(key,'')}  {label}",
                        bg=bg, fg=fg,
                        font=("Segoe UI", 11, "bold"), relief="flat",
                        cursor="hand2" if allowed else "arrow",
                        activebackground=ACCENT if allowed else bg,
                        activeforeground=BG if allowed else fg,
                        command=(lambda k=key: self._on_click(k)) if allowed else None)
        if side:
            btn.pack(side=side, fill="x", expand=True, ipady=10, padx=(0, 6))
        return btn

    def _on_click(self, key):
        if key == "exit":
            if messagebox.askyesno("Exit", "Logout and close?"):
                self.auth.logout()
                self.on_logout()
            return
        model = self.model_var.get().strip()
        if not model:
            messagebox.showwarning("Model", "Select a model first")
            return
        if key in ("testing", "manual"):
            if not self.dm.set_model(model):
                messagebox.showerror("Error", f"Cannot load model {model}")
                return
        self.on_navigate(key, model)

    def get_selected_model(self):
        return self.model_var.get().strip()

    def pack(self, **kwargs):
        self.frame.pack(**kwargs)

    def pack_forget(self):
        self.frame.pack_forget()
