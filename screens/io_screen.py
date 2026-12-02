"""
Input & Output Screen
- INPUTS:  X0-X77 (octal, 64 points) - col 1 address text,
          col 2 editable description, col 3 live PLC status
- OUTPUTS: Y0-Y77 (octal, 64 points) - same 3 columns
- PLC mapping: X = M6000-M6063, Y = M6100-M6163. These blocks are polled
  ONLY while this page is open (start_io_polling/stop_io_polling).
- Accessible to ALL roles; descriptions editable only by admin & developer.
  Coil addresses (M6000/M6100) are shown to the developer role only.
"""
import tkinter as tk
from tkinter import messagebox

from screens.theme import *

POINTS = 64          # octal X0..X77 / Y0..Y77


def octal_label(kind, i):
    """Mitsubishi octal numbering: X5 -> 'X5', X8 -> 'X10', X63 -> 'X77'."""
    return f"{kind}{i:o}"


class IOScreen:
    def __init__(self, parent, data_manager, config, db, auth, on_back):
        self.parent = parent
        self.dm = data_manager
        self.db = db
        self.auth = auth
        self.on_back_orig = on_back
        self.frame = tk.Frame(parent, bg=BG)
        self.rows = {}          # (kind, idx) -> {"entry", "lamp", "last"}
        self._alive = True
        user = auth.current_user or {}
        self.role = user.get("role", "viewer")
        self.editable = self.role in ("admin", "developer")
        self._labels = db.get_io_labels() if db else {}
        self._build_ui()
        self._load_labels()
        self._tick()

    # ---------------- navigation ----------------
    def pack(self, **kwargs):
        self.frame.pack(**kwargs)

    def pack_forget(self):
        self.frame.pack_forget()

    def on_show(self):
        """Start X/Y block polling ONLY while this page is open."""
        try:
            self.dm.start_io_polling()
        except Exception:
            pass

    def _back(self):
        self._alive = False
        try:
            self.dm.stop_io_polling()      # no more IO block reads
        except Exception:
            pass
        self.on_back_orig()

    # ---------------- UI ----------------
    def _build_ui(self):
        # header
        tb = tk.Frame(self.frame, bg=HEADER, height=54)
        tb.pack(fill="x")
        tb.pack_propagate(False)
        tk.Frame(tb, bg=ACCENT, width=6).pack(side="left", fill="y")
        tk.Label(tb, text="⚡  INPUT / OUTPUT STATUS", bg=HEADER, fg=FG,
                 font=("Segoe UI", 14, "bold")).pack(side="left", padx=18)
        if not self.editable:
            tk.Label(tb, text="VIEW ONLY", bg=HEADER, fg=GRAY,
                     font=("Segoe UI", 10, "bold")).pack(side="left")
        tk.Button(
            tb, text="💾 SAVE",
            bg=GREEN if self.editable else "#22303F",
            fg=BG if self.editable else GRAY,
            font=("Segoe UI", 10, "bold"), relief="flat",
            cursor="hand2" if self.editable else "arrow",
            command=self._save if self.editable else None).pack(
            side="right", padx=(6, 0), ipady=4, ipadx=12)
        tk.Button(tb, text="⌂ HOME", bg=CARD, fg=FG, font=("Segoe UI", 9, "bold"),
                  relief="flat", cursor="hand2", command=self._back).pack(
            side="right", padx=(6, 12), ipady=4, ipadx=10)

        # two equal sections: INPUTS | OUTPUTS
        body = tk.Frame(self.frame, bg=BG)
        body.pack(fill="both", expand=True, padx=8, pady=(8, 4))
        body.grid_columnconfigure(0, weight=1, uniform="sec")
        body.grid_columnconfigure(1, weight=1, uniform="sec")
        body.grid_rowconfigure(0, weight=1)
        self._build_section(body, "X", "INPUTS   —   X0 … X77", 0)
        self._build_section(body, "Y", "OUTPUTS  —   Y0 … Y77", 1)

        note = ("X = M6000–M6063, Y = M6100–M6163 — polled only while this "
                "page is open") if self.role == "developer" else \
               "Live PLC status of every input and output point"
        tk.Label(self.frame, text=note, bg=BG, fg=GRAY,
                 font=FONT_SMALL).pack(fill="x", padx=10, pady=(0, 6))

    def _build_section(self, parent, kind, title, col):
        sec = tk.LabelFrame(parent, text=f" {title} ", bg=PANEL, fg=ACCENT,
                            font=FONT_LABEL, bd=1, relief="flat")
        sec.grid(row=0, column=col, sticky="nsew",
                 padx=(0, 4) if col == 0 else (4, 0))

        grid = tk.Frame(sec, bg=PANEL)
        grid.pack(fill="both", expand=True, padx=6, pady=6)
        half = POINTS // 2                      # 32 rows per column group
        grid.grid_rowconfigure(0, weight=1)
        for g in range(2):
            grid.grid_columnconfigure(g, weight=1, uniform="grp")
            gf = tk.Frame(grid, bg=PANEL)
            gf.grid(row=0, column=g, sticky="nsew", padx=3)
            gf.grid_columnconfigure(1, weight=1)
            # column captions
            tk.Label(gf, text="ADDR", bg=CARD, fg=GRAY,
                     font=("Segoe UI", 8, "bold"), width=6).grid(
                row=0, column=0, sticky="ew")
            tk.Label(gf, text="DESCRIPTION", bg=CARD, fg=GRAY,
                     font=("Segoe UI", 8, "bold"), anchor="w").grid(
                row=0, column=1, sticky="ew", padx=3)
            tk.Label(gf, text="STATUS", bg=CARD, fg=GRAY,
                     font=("Segoe UI", 8, "bold"), width=5).grid(
                row=0, column=2, sticky="ew")
            # 32 rows
            for r in range(half):
                i = g * half + r
                tk.Label(gf, text=octal_label(kind, i), bg=PANEL, fg=FG,
                         font=FONT_MONO, width=6).grid(
                    row=r + 1, column=0, sticky="ew")
                entry = tk.Entry(gf, bg=FIELD_BG, fg=FG, font=FONT_SMALL,
                                 relief="flat", bd=0, insertbackground=FG,
                                 readonlybackground=FIELD_BG)
                entry.grid(row=r + 1, column=1, sticky="ew", padx=3, ipady=1)
                if not self.editable:
                    entry.configure(state="readonly")
                lamp = tk.Label(gf, text="OFF", bg="#3A4150", fg="#C8D2E0",
                                font=("Segoe UI", 7, "bold"), width=5)
                lamp.grid(row=r + 1, column=2, sticky="ew")
                self.rows[(kind, i)] = {"entry": entry, "lamp": lamp,
                                        "last": None}

    # ---------------- data ----------------
    def _load_labels(self):
        for (kind, i), w in self.rows.items():
            text = self._labels.get((kind, i), "")
            if text:
                w["entry"].insert(0, text)

    def _tick(self):
        """Refresh PLC status lamps (only while the screen is alive)."""
        if not self._alive:
            return
        try:
            for (kind, i), w in self.rows.items():
                bit = self.dm.get_io_bit(kind, i)
                if w["last"] != bit:
                    w["last"] = bit
                    w["lamp"].config(text="ON" if bit else "OFF",
                                     bg=GREEN if bit else "#3A4150",
                                     fg="#052E16" if bit else "#C8D2E0")
        except Exception:
            pass
        self.frame.after(500, self._tick)

    def _save(self):
        if not self.editable:
            return
        labels = {}
        for (kind, i), w in self.rows.items():
            labels[(kind, i)] = w["entry"].get().strip()
        if self.db and self.db.save_io_labels(labels):
            messagebox.showinfo("Input & Output", "Descriptions saved")
        else:
            messagebox.showerror("Input & Output", "Save failed")
