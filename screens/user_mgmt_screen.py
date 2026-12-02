"""
User Configuration - create/edit users, assign roles and models,
plus Role Access matrix (admin defines which screens each role can open).
"""
import tkinter as tk
from tkinter import ttk, messagebox
import logging

from screens.theme import *

logger = logging.getLogger(__name__)

ROLES = ["admin", "engineer", "operator", "viewer", "developer"]


class UserMgmtScreen:
    def __init__(self, parent, data_manager, alarm_manager, db, auth, on_back):
        self.parent = parent
        self.dm = data_manager
        self.am = alarm_manager
        self.db = db
        self.auth = auth
        self.on_back = on_back
        self.frame = tk.Frame(parent, bg=BG)
        self._build_ui()
        self._load_users()
        self._load_access()

    def _build_ui(self):
        # Header
        tb = tk.Frame(self.frame, bg=HEADER, height=54)
        tb.pack(fill="x")
        tb.pack_propagate(False)
        tk.Frame(tb, bg=ACCENT, width=6).pack(side="left", fill="y")
        tk.Label(tb, text="👥  USER CONFIGURATION", bg=HEADER, fg=FG,
                 font=("Segoe UI", 14, "bold")).pack(side="left", padx=18)

        tk.Button(tb, text="🗑 Delete", bg=RED, fg=FG,
                  font=("Segoe UI", 9, "bold"), relief="flat",
                  command=self._delete_user, cursor="hand2").pack(
            side="right", padx=(6, 12), ipady=4, ipadx=10)
        tk.Button(tb, text="🔑 Reset Password", bg=ACCENT2, fg=FG,
                  font=("Segoe UI", 9, "bold"), relief="flat",
                  command=self._reset_password, cursor="hand2").pack(
            side="right", padx=6, ipady=4, ipadx=10)
        tk.Button(tb, text="✏ Edit", bg=GREEN, fg=BG,
                  font=("Segoe UI", 9, "bold"), relief="flat",
                  command=self._edit_user, cursor="hand2").pack(
            side="right", padx=6, ipady=4, ipadx=10)
        tk.Button(tb, text="➕ Add User", bg=ACCENT, fg=BG,
                  font=("Segoe UI", 9, "bold"), relief="flat",
                  command=self._add_user, cursor="hand2").pack(
            side="right", padx=6, ipady=4, ipadx=10)
        tk.Button(tb, text="⌂ HOME", bg=CARD, fg=FG,
                  font=("Segoe UI", 9, "bold"), relief="flat",
                  command=self.on_back, cursor="hand2").pack(
            side="right", padx=(12, 6), ipady=4, ipadx=10)

        # Tabs: Users | Role Access
        self.nb = ttk.Notebook(self.frame)
        self.nb.pack(fill="both", expand=True, padx=8, pady=8)

        users_tab = tk.Frame(self.nb, bg=BG)
        access_tab = tk.Frame(self.nb, bg=BG)
        self.nb.add(users_tab, text="  👤 Users  ")
        self.nb.add(access_tab, text="  🔐 Role Access  ")

        # ---- Users tab ----
        content = tk.Frame(users_tab, bg=BG)
        content.pack(fill="both", expand=True, padx=6, pady=6)

        cols = ("id", "username", "role", "full_name", "email", "active", "last_login")
        self.tree = ttk.Treeview(content, columns=cols, show="headings")
        for col, text, w in [("id", "ID", 40), ("username", "Username", 130),
                             ("role", "Role", 110), ("full_name", "Full Name", 180),
                             ("email", "Email", 190), ("active", "Active", 70),
                             ("last_login", "Last Login", 160)]:
            self.tree.heading(col, text=text)
            self.tree.column(col, width=w, anchor="center")
        vsb = ttk.Scrollbar(content, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        info = tk.Label(users_tab,
                        text="Roles: Admin = all  |  Engineer = all except users  |  "
                             "Operator = testing/manual/report/print  |  "
                             "Viewer = read-only  |  "
                             "Developer = PLC Address Mapping only. Screen access "
                             "per role is editable in the 'Role Access' tab. "
                             "Select a user and press Edit to change their role "
                             "(dropdown).",
                        bg=BG, fg=GRAY, font=FONT_SMALL, wraplength=1200,
                        justify="left")
        info.pack(fill="x", padx=10, pady=(0, 6))

        # ---- Role Access tab ----
        acc_head = tk.Frame(access_tab, bg=BG)
        acc_head.pack(fill="x", padx=10, pady=(10, 6))
        tk.Label(acc_head,
                 text="Tick the screens each role is allowed to open "
                      "(admin only — applies at next login)",
                 bg=BG, fg=GRAY, font=FONT_LABEL).pack(side="left")

        matrix = tk.Frame(access_tab, bg=CARD, padx=14, pady=14)
        matrix.pack(fill="both", expand=True, padx=10, pady=(0, 6))

        self.access_vars = {}
        # header row
        tk.Label(matrix, text="SCREEN", bg=CARD, fg=GRAY,
                 font=("Segoe UI", 9, "bold"), anchor="w", width=34).grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        for ci, role in enumerate(ROLES):
            tk.Label(matrix, text=role.upper(), bg=CARD, fg=ACCENT,
                     font=("Segoe UI", 9, "bold")).grid(
                row=0, column=ci + 1, padx=14, pady=(0, 8))

        try:
            self.access_all = self.auth.get_all_role_access()
        except Exception:
            self.access_all = {r: {} for r in ROLES}

        screen_keys = list(self.auth.SCREEN_KEYS)
        for ri, screen in enumerate(screen_keys, start=1):
            label = self.auth.SCREEN_LABELS.get(screen, screen)
            tk.Label(matrix, text=label, bg=CARD, fg=FG, font=FONT_LABEL,
                     anchor="w", width=34).grid(row=ri, column=0, sticky="w", pady=3)
            for ci, role in enumerate(ROLES):
                var = tk.BooleanVar(value=bool(
                    self.access_all.get(role, {}).get(screen, False)))
                tk.Checkbutton(matrix, variable=var, bg=CARD,
                               selectcolor=FIELD_BG, activebackground=CARD,
                               fg=FG, highlightthickness=0).grid(
                    row=ri, column=ci + 1, padx=14, pady=3)
                self.access_vars[(role, screen)] = var

        btn_row = tk.Frame(access_tab, bg=BG)
        btn_row.pack(fill="x", padx=10, pady=(0, 10))
        tk.Button(btn_row, text="💾 Save Access", bg=ACCENT, fg=BG,
                  font=("Segoe UI", 10, "bold"), relief="flat", cursor="hand2",
                  command=self._save_access).pack(side="left", ipady=5, ipadx=14)
        tk.Button(btn_row, text="↺ Reset to Defaults", bg=CARD, fg=FG,
                  font=("Segoe UI", 10), relief="flat", cursor="hand2",
                  command=self._reset_access).pack(side="left", padx=10,
                                                    ipady=5, ipadx=14)
        role = (self.auth.current_user or {}).get("role", "")
        if role != "admin":
            for var in self.access_vars.values():
                pass  # keep visible but saving will be blocked
            tk.Label(btn_row, text="⚠ Read-only: admin can edit access",
                     bg=BG, fg=YELLOW, font=FONT_LABEL).pack(side="left", padx=8)

    # ---------------- users ----------------
    def _load_users(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for u in self.auth.get_all_users():
            self.tree.insert("", "end", values=(
                u["id"], u["username"], u["role"], u["full_name"] or "",
                u["email"] or "", "Yes" if u["is_active"] else "No",
                (u["last_login"] or "")[:19]))

    def _load_access(self):
        pass

    def _save_access(self):
        role = (self.auth.current_user or {}).get("role", "")
        if role != "admin":
            messagebox.showerror("Denied", "Only admin can change role access")
            return
        mapping = {}
        for (r, screen), var in self.access_vars.items():
            mapping.setdefault(r, {})[screen] = bool(var.get())
        # admin must keep own access to users screen
        mapping.setdefault("admin", {})["users"] = True
        if self.auth.set_role_access_bulk(mapping):
            messagebox.showinfo("Saved", "Role access updated")
        else:
            messagebox.showerror("Error", "Failed to save role access")

    def _reset_access(self):
        role = (self.auth.current_user or {}).get("role", "")
        if role != "admin":
            messagebox.showerror("Denied", "Only admin can change role access")
            return
        if not messagebox.askyesno("Reset", "Restore default role access?"):
            return
        self.auth.reset_role_access()
        self.access_all = self.auth.get_all_role_access()
        for (r, screen), var in self.access_vars.items():
            var.set(bool(self.access_all.get(r, {}).get(screen, False)))
        messagebox.showinfo("Done", "Defaults restored")

    def _add_user(self):
        self._user_dialog()

    def _edit_user(self):
        """Edit the selected user (role = dropdown, password optional)."""
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Select a user to edit")
            return
        uid = int(self.tree.item(sel[0], "values")[0])
        user = next((u for u in self.auth.get_all_users() if u.get("id") == uid),
                    None)
        if not user:
            messagebox.showerror("Error", "User not found")
            return
        self._user_dialog(user)

    def _user_dialog(self, user=None):
        editing = user is not None
        win = tk.Toplevel(self.frame)
        win.title("Edit User" if editing else "Add User")
        win.configure(bg=PANEL)
        win.geometry("460x420")
        win.transient(self.frame)
        win.grab_set()

        tk.Label(win, text="EDIT USER" if editing else "ADD NEW USER",
                 bg=PANEL, fg=ACCENT, font=("Segoe UI", 13, "bold")).grid(
            row=0, column=0, columnspan=2, pady=(14, 8))

        fields = {}

        def add_entry(i, key, label, default="", show=""):
            tk.Label(win, text=label, bg=PANEL, fg=GRAY, font=FONT_LABEL).grid(
                row=i, column=0, sticky="w", padx=14, pady=5)
            e = tk.Entry(win, bg=FIELD_BG, fg=FG, font=FONT_MONO, width=28,
                         relief="flat", bd=0, insertbackground=FG, show=show)
            e.insert(0, default)
            if editing and key == "username":
                e.config(state="readonly", readonlybackground=FIELD_BG)
            e.grid(row=i, column=1, padx=14, pady=5, ipady=3)
            fields[key] = e

        add_entry(1, "username", "Username",
                  user.get("username", "") if editing else "")
        add_entry(2, "password",
                  "New Password (blank = keep)" if editing else "Password",
                  "", show="*")

        # ---- Role = DROPDOWN (all roles incl. developer) ----
        tk.Label(win, text="Role", bg=PANEL, fg=GRAY, font=FONT_LABEL).grid(
            row=3, column=0, sticky="w", padx=14, pady=5)
        role_var = tk.StringVar(value=(user.get("role", "operator")
                                       if editing else "operator"))
        ttk.Combobox(win, textvariable=role_var, width=26, state="readonly",
                     values=ROLES, font=FONT_MONO).grid(
            row=3, column=1, padx=14, pady=5, sticky="w")

        add_entry(4, "full_name", "Full Name",
                  user.get("full_name", "") if editing else "")
        add_entry(5, "email", "Email", user.get("email", "") if editing else "")
        add_entry(6, "default_model", "Default Model",
                  (user.get("default_model") or "") if editing else "")

        def save():
            try:
                username = fields["username"].get().strip()
                password = fields["password"].get()
                r = role_var.get().strip().lower()
                if r not in ROLES:
                    raise ValueError("Invalid role")
                if editing:
                    ok = self.auth.update_user(
                        user["id"], role=r,
                        full_name=fields["full_name"].get().strip(),
                        email=fields["email"].get().strip(),
                        default_model=fields["default_model"].get().strip() or None)
                    if ok and password:
                        ok = self.auth.change_password(user["id"], password)
                    if ok:
                        messagebox.showinfo("Saved", f"User {username} updated",
                                            parent=win)
                        win.destroy()
                        self._load_users()
                    else:
                        messagebox.showerror("Error", "Failed to update user",
                                             parent=win)
                    return
                if not username or not password:
                    raise ValueError("Username and password required")
                if self.auth.create_user(username, password, r,
                                          fields["full_name"].get().strip(),
                                          fields["email"].get().strip(),
                                          fields["default_model"].get().strip() or None):
                    messagebox.showinfo("Created", f"User {username} created",
                                        parent=win)
                    win.destroy()
                    self._load_users()
                else:
                    messagebox.showerror("Error", "User may already exist",
                                         parent=win)
            except Exception as ex:
                messagebox.showerror("Error", str(ex), parent=win)

        tk.Button(win, text="💾 SAVE" if editing else "➕ CREATE", bg=ACCENT, fg=BG,
                  font=("Segoe UI", 11, "bold"), relief="flat",
                  command=save).grid(row=7, column=0, columnspan=2,
                                     pady=18, ipady=7, padx=14, sticky="ew")

    def _delete_user(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Select a user to delete")
            return
        uid = int(self.tree.item(sel[0], "values")[0])
        uname = self.tree.item(sel[0], "values")[1]
        if uname == "admin":
            messagebox.showerror("Error", "Cannot delete admin user")
            return
        if messagebox.askyesno("Delete", f"Delete user {uname}?"):
            if self.auth.delete_user(uid):
                self._load_users()
            else:
                messagebox.showerror("Error", "Failed to delete user")

    def _reset_password(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Select a user")
            return
        uid = int(self.tree.item(sel[0], "values")[0])
        uname = self.tree.item(sel[0], "values")[1]

        win = tk.Toplevel(self.frame)
        win.title(f"Reset Password - {uname}")
        win.configure(bg=PANEL)
        win.geometry("380x170")
        win.transient(self.frame)
        win.grab_set()

        tk.Label(win, text="New Password:", bg=PANEL, fg=GRAY,
                 font=FONT_LABEL).grid(row=0, column=0, sticky="w", padx=14, pady=14)
        pw_entry = tk.Entry(win, bg=FIELD_BG, fg=FG, font=FONT_MONO, width=24,
                            show="*", relief="flat", bd=0, insertbackground=FG)
        pw_entry.grid(row=0, column=1, padx=14, pady=14, ipady=3)

        def save():
            pw = pw_entry.get()
            if len(pw) < 3:
                messagebox.showerror("Error", "Password too short", parent=win)
                return
            if self.auth.change_password(uid, pw):
                messagebox.showinfo("Done", "Password reset", parent=win)
                win.destroy()
            else:
                messagebox.showerror("Error", "Failed", parent=win)

        tk.Button(win, text="💾 SAVE", bg=ACCENT, fg=BG,
                  font=("Segoe UI", 11, "bold"), relief="flat",
                  command=save).grid(row=1, column=0, columnspan=2,
                                     pady=16, ipady=7, padx=14, sticky="ew")

    def on_show(self):
        self._load_users()

    def pack(self, **kwargs):
        self.frame.pack(**kwargs)

    def pack_forget(self):
        self.frame.pack_forget()
