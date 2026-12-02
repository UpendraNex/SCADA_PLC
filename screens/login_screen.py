"""
Login Screen - modern themed dialog (User Name / Password / Login / Cancel)
"""
import tkinter as tk
from tkinter import messagebox
import logging

from screens.theme import *

logger = logging.getLogger(__name__)


class LoginScreen:
    def __init__(self, root: tk.Tk, auth_manager, on_login_success):
        self.root = root
        self.auth = auth_manager
        self.on_login_success = on_login_success
        self._build_ui()

    def _build_ui(self):
        self.root.title("SCADA System")
        self.root.geometry("460x380")
        self.root.minsize(460, 380)
        self.root.resizable(False, False)
        self.root.configure(bg=BG)
        self._center()

        main = tk.Frame(self.root, bg=BG, padx=24, pady=24)
        main.pack(fill="both", expand=True)

        # Header
        tk.Frame(main, bg=ACCENT, height=4).pack(fill="x")
        tk.Label(main, text="🏭 SCADA SYSTEM", bg=BG, fg=FG,
                 font=("Segoe UI", 20, "bold")).pack(pady=(18, 2))
        tk.Label(main, text="Switch Testing — Login", bg=BG, fg=GRAY,
                 font=("Segoe UI", 10)).pack(pady=(0, 18))

        body = tk.Frame(main, bg=BG)
        body.pack(fill="both", expand=True)

        # Left: user illustration (canvas)
        left = tk.Frame(body, bg=BG)
        left.pack(side="left", padx=(0, 20))
        cv = tk.Canvas(left, width=120, height=160, bg=CARD, highlightthickness=0)
        cv.pack(pady=6)
        cv.create_oval(42, 18, 78, 54, fill="#C68642", outline="#8B5A2B", width=2)
        cv.create_arc(38, 12, 82, 46, start=0, extent=180, fill="#2D3748", outline="#2D3748")
        cv.create_polygon(26, 142, 46, 66, 74, 66, 94, 142, fill=ACCENT, outline=ACCENT)
        cv.create_rectangle(53, 66, 67, 112, fill="#E2E8F0", outline="#A0AEC0")
        cv.create_line(60, 72, 60, 110, fill=RED, width=3)
        cv.create_text(60, 152, text="OPERATOR", fill=GRAY,
                       font=("Segoe UI", 9, "bold"))

        # Right: fields
        right = tk.Frame(body, bg=BG)
        right.pack(side="left", fill="both", expand=True)

        tk.Label(right, text="USER NAME", bg=BG, fg=GRAY,
                 font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x", pady=(6, 4))
        self.username_var = tk.StringVar(value="admin")
        self.username_entry = tk.Entry(right, textvariable=self.username_var,
                                        bg=FIELD_BG, fg=FG, font=("Segoe UI", 13),
                                        relief="flat", bd=0, insertbackground=FG,
                                        highlightthickness=1,
                                        highlightbackground=CARD,
                                        highlightcolor=ACCENT)
        self.username_entry.pack(fill="x", ipady=6)
        self.username_entry.bind("<Return>", lambda e: self.password_entry.focus())

        tk.Label(right, text="PASSWORD", bg=BG, fg=GRAY,
                 font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x", pady=(14, 4))
        self.password_var = tk.StringVar()
        self.password_entry = tk.Entry(right, textvariable=self.password_var,
                                        bg=FIELD_BG, fg=FG, font=("Segoe UI", 13),
                                        relief="flat", bd=0, show="*",
                                        insertbackground=FG,
                                        highlightthickness=1,
                                        highlightbackground=CARD,
                                        highlightcolor=ACCENT)
        self.password_entry.pack(fill="x", ipady=6)
        self.password_entry.bind("<Return>", lambda e: self._login())

        # Buttons
        btns = tk.Frame(right, bg=BG)
        btns.pack(fill="x", pady=(22, 0))

        self.login_btn = tk.Button(btns, text="→ Login", width=10,
                                    font=("Segoe UI", 11, "bold"),
                                    bg=ACCENT, fg=BG, relief="flat",
                                    activebackground="#1CA5D6", activeforeground=BG,
                                    command=self._login, cursor="hand2")
        self.login_btn.pack(side="left", fill="x", expand=True, ipady=6)

        tk.Button(btns, text="✕ Cancel", width=10, font=("Segoe UI", 11),
                   bg=CARD, fg=GRAY, relief="flat",
                   activebackground=RED, activeforeground=FG,
                   command=self._cancel, cursor="hand2").pack(
            side="left", fill="x", expand=True, padx=(10, 0), ipady=6)

        # Status line
        self.status_var = tk.StringVar()
        tk.Label(main, textvariable=self.status_var, bg=BG, fg=RED,
                 font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x", pady=(12, 0))

        self.username_entry.focus_set()
        self.username_entry.selection_range(0, tk.END)

    def _center(self):
        self.root.update_idletasks()
        w, h = 460, 380
        x = (self.root.winfo_screenwidth() // 2) - (w // 2)
        y = (self.root.winfo_screenheight() // 2) - (h // 2)
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def _login(self):
        username = self.username_var.get().strip()
        password = self.password_var.get()
        if not username or not password:
            self.status_var.set("Enter user name and password")
            return
        self.login_btn.config(state="disabled", text="...")
        self.status_var.set("")
        user = self.auth.authenticate(username, password)
        if user:
            logger.info(f"Login OK: {username} ({user['role']})")
            self.on_login_success(user)
        else:
            self.status_var.set("Invalid user name or password")
            self.login_btn.config(state="normal", text="→ Login")
            self.password_var.set("")
            self.password_entry.focus_set()

    def _cancel(self):
        if messagebox.askyesno("Exit", "Close application?"):
            self.root.destroy()
