"""
Comments Screen
- Numbered comment lines - No. starts with 0, each comment editable
- ADD NEW COMMENT adds one extra comment line; every line has
  EDIT (focus & select the line) and DELETE options
- SAVE persists all lines to the database (scada.db -> comments table)
- Access: admin & developer (role access matrix, admin editable)
"""
import tkinter as tk
from tkinter import messagebox

from screens.theme import *


class CommentsScreen:
    def __init__(self, parent, data_manager, config, db, auth, on_back):
        self.parent = parent
        self.dm = data_manager
        self.db = db
        self.auth = auth
        self.on_back = on_back
        self.frame = tk.Frame(parent, bg=BG)
        self.rows = []          # [{"frame", "entry"}] - index = comment No.
        self._build_ui()
        self._load()

    # ---------------- navigation ----------------
    def pack(self, **kwargs):
        self.frame.pack(**kwargs)

    def pack_forget(self):
        self.frame.pack_forget()

    # ---------------- UI ----------------
    def _build_ui(self):
        tb = tk.Frame(self.frame, bg=HEADER, height=54)
        tb.pack(fill="x")
        tb.pack_propagate(False)
        tk.Frame(tb, bg=ACCENT, width=6).pack(side="left", fill="y")
        tk.Label(tb, text="📝  COMMENTS", bg=HEADER, fg=FG,
                 font=("Segoe UI", 14, "bold")).pack(side="left", padx=18)
        tk.Button(tb, text="💾 SAVE", bg=GREEN, fg=BG,
                  font=("Segoe UI", 10, "bold"), relief="flat",
                  cursor="hand2", command=self._save).pack(
            side="right", padx=(6, 12), ipady=4, ipadx=12)
        tk.Button(tb, text="⌂ HOME", bg=CARD, fg=FG, font=("Segoe UI", 9, "bold"),
                  relief="flat", cursor="hand2", command=self.on_back).pack(
            side="right", padx=(6, 0), ipady=4, ipadx=10)

        bar = tk.Frame(self.frame, bg=PANEL, height=48)
        bar.pack(fill="x", padx=8, pady=(8, 4))
        bar.pack_propagate(False)
        tk.Button(bar, text="+  ADD NEW COMMENT", bg=ACCENT, fg=BG,
                  font=("Segoe UI", 10, "bold"), relief="flat", cursor="hand2",
                  command=self._add_row).pack(side="left", padx=10, pady=8,
                                              ipadx=12)
        tk.Label(bar, text="Comment No. starts with 0  •  EDIT / DELETE on every "
                           "line  •  SAVE stores all lines",
                 bg=PANEL, fg=GRAY, font=FONT_SMALL).pack(side="left")

        wrap = tk.Frame(self.frame, bg=BG)
        wrap.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self._ybar = tk.Scrollbar(wrap, orient="vertical")
        self._ybar.pack(side="right", fill="y")
        self.canvas = tk.Canvas(wrap, bg=BG, highlightthickness=0,
                                yscrollcommand=self._ybar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self._ybar.config(command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=BG)
        self._win = self.canvas.create_window((0, 0), window=self.inner,
                                              anchor="nw")
        self.inner.bind("<Configure>", lambda e: (
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))))
        # comment line spans about HALF the screen width
        self.canvas.bind("<Configure>", self._on_canvas)
        self.inner.grid_columnconfigure(0, weight=1)

    def _on_canvas(self, e):
        self.canvas.itemconfig(self._win, width=max(400, e.width // 2))

    # ---------------- comment lines ----------------
    def _add_row(self, text=""):
        n = len(self.rows)
        row = tk.Frame(self.inner, bg=CARD)
        row.grid(row=n, column=0, sticky="ew", pady=2)
        row.grid_columnconfigure(1, weight=1)
        tk.Label(row, text=f"No. {n}", bg=CARD, fg=ACCENT, font=FONT_MONO,
                 width=7).grid(row=0, column=0, padx=(10, 6))
        entry = tk.Entry(row, bg=FIELD_BG, fg=FG, font=FONT_LABEL,
                         relief="flat", bd=0, insertbackground=FG)
        entry.grid(row=0, column=1, sticky="ew", pady=5)
        if text:
            entry.insert(0, text)
        tk.Button(row, text="EDIT", bg=BTN_BG, fg=FG,
                  font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2",
                  command=lambda e=entry: self._edit(e)).grid(
            row=0, column=2, padx=(6, 2))
        tk.Button(row, text="DELETE", bg=RED, fg=FG,
                  font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2",
                  command=lambda f=row: self._delete(f)).grid(
            row=0, column=3, padx=(2, 10))
        self.rows.append({"frame": row, "entry": entry})
        entry.focus_set()

    def _edit(self, entry):
        entry.focus_set()
        entry.selection_range(0, "end")

    def _delete(self, frame):
        self.rows = [r for r in self.rows if r["frame"] is not frame]
        frame.destroy()
        self._renumber()

    def _renumber(self):
        for i, r in enumerate(self.rows):
            r["frame"].winfo_children()[0].configure(text=f"No. {i}")

    # ---------------- data ----------------
    def _load(self):
        texts = self.db.get_comments() if self.db else []
        if not texts:
            texts = [""]          # start with comment No. 0
        for t in texts:
            self._add_row(t)

    def _save(self):
        texts = [r["entry"].get() for r in self.rows]
        if self.db and self.db.save_comments(texts):
            messagebox.showinfo("Comments", f"Saved {len(texts)} comment(s)")
        else:
            messagebox.showerror("Comments", "Save failed")
