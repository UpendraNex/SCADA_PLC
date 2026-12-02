"""
Production Report screen
Step 1: SELECT REPORT TYPE dialog (Production Analysis / Summary / Daily / BreakDown)
Step 2: filter bar (Report By, Model, From/To date, Search, Export CSV, Delete, Close)
"""
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import logging
import csv
from datetime import datetime, timedelta

from screens.theme import *

logger = logging.getLogger(__name__)

REPORT_TYPES = ["Production Analysis", "Production Summary",
                "Daily Production", "BreakDown Summary"]


class CalendarPopup(tk.Toplevel):
    def __init__(self, parent, entry: tk.Entry):
        super().__init__(parent)
        self.title("Select Date")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.entry = entry
        self.transient(parent)
        self.grab_set()

        try:
            cur = datetime.strptime(entry.get(), "%d-%m-%Y")
        except Exception:
            cur = datetime.now()
        self.year, self.month = cur.year, cur.month

        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", padx=8, pady=6)
        tk.Button(top, text="<", width=3, command=self._prev).pack(side="left")
        self.month_lbl = tk.Label(top, text="", bg=BG, fg=FG, font=("Segoe UI", 10, "bold"))
        self.month_lbl.pack(side="left", expand=True)
        tk.Button(top, text=">", width=3, command=self._next).pack(side="right")

        self.grid_frame = tk.Frame(self, bg=BG)
        self.grid_frame.pack(padx=8, pady=(0, 8))
        self._render()

        tk.Button(self, text="Today", command=self._today,
                  bg=PANEL, fg=FG, relief="raised", bd=1).pack(pady=(0, 8))

    def _prev(self):
        self.month -= 1
        if self.month < 1:
            self.month, self.year = 12, self.year - 1
        self._render()

    def _next(self):
        self.month += 1
        if self.month > 12:
            self.month, self.year = 1, self.year + 1
        self._render()

    def _render(self):
        for w in self.grid_frame.winfo_children():
            w.destroy()
        self.month_lbl.config(text=f"{datetime(self.year, self.month, 1):%B %Y}")
        for i, d in enumerate(["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]):
            tk.Label(self.grid_frame, text=d, bg=BG, fg=ACCENT,
                     font=("Segoe UI", 9, "bold"), width=4).grid(row=0, column=i)
        cal = datetime(self.year, self.month, 1)
        # days in month
        if self.month == 12:
            nxt = datetime(self.year + 1, 1, 1)
        else:
            nxt = datetime(self.year, self.month + 1, 1)
        days = (nxt - cal).days
        col = cal.weekday()
        row = 1
        for day in range(1, days + 1):
            btn = tk.Button(self.grid_frame, text=str(day), width=4,
                            command=lambda d=day: self._pick(d),
                            bg=PANEL, fg=FG, relief="flat", bd=1)
            btn.grid(row=row, column=col, padx=1, pady=1)
            col += 1
            if col > 6:
                col, row = 0, row + 1

    def _pick(self, day):
        self.entry.delete(0, tk.END)
        self.entry.insert(0, f"{day:02d}-{self.month:02d}-{self.year}")
        self.destroy()

    def _today(self):
        now = datetime.now()
        self.entry.delete(0, tk.END)
        self.entry.insert(0, now.strftime("%d-%m-%Y"))
        self.destroy()


class ReportTypeDialog(tk.Toplevel):
    def __init__(self, parent, on_select):
        super().__init__(parent)
        self.title("Report Generation")
        self.configure(bg=HEADER)
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.on_select = on_select

        tk.Label(self, text="SELECT REPORT TYPE", bg=HEADER, fg=ACCENT,
                 font=("Segoe UI", 20, "bold"), padx=30, pady=14).pack(padx=20, pady=(20, 16))

        grid = tk.Frame(self, bg=HEADER)
        grid.pack(padx=20, pady=(0, 20))
        for i, rt in enumerate(REPORT_TYPES):
            r, c = divmod(i, 2)
            tk.Button(grid, text=rt.replace(" ", "\n"), width=12, height=3,
                      bg=CARD, fg=FG, font=("Segoe UI", 10, "bold"),
                      relief="raised", bd=2, cursor="hand2",
                      command=lambda t=rt: self._pick(t)).grid(
                row=r, column=c, padx=8, pady=8)

    def _pick(self, t):
        self.destroy()
        self.on_select(t)


class ReportsScreen:
    def __init__(self, parent, auth, data_manager, db, model_codes, on_close,
                 report_type="Production Analysis"):
        self.parent = parent
        self.auth = auth
        self.dm = data_manager
        self.db = db
        self.model_codes = model_codes
        self.on_close = on_close
        self.report_type = report_type
        self.frame = tk.Frame(parent, bg=BG)
        self._build_ui()

    def _build_ui(self):
        # Header row: REPORT title
        head = tk.Frame(self.frame, bg=BG)
        head.pack(fill="x", padx=8, pady=(8, 4))
        tk.Label(head, text="REPORT", bg=BG, fg=ACCENT,
                 font=("Segoe UI", 18, "bold")).pack(side="left", padx=(4, 20))

        # Filter panel
        filt = tk.Frame(head, bg=PANEL, bd=2, relief="groove", padx=8, pady=6)
        filt.pack(side="left", fill="x", expand=True)

        r1 = tk.Frame(filt, bg=PANEL)
        r1.pack(fill="x")
        tk.Label(r1, text="Report By", bg=PANEL, fg=FG,
                 font=("Segoe UI", 9, "bold")).pack(side="left")
        self.operator_var = tk.StringVar(value="ALL")
        ttk.Combobox(r1, textvariable=self.operator_var, width=10, state="readonly",
                     values=self._operators()).pack(side="left", padx=(4, 12))
        tk.Label(r1, text="Report Type", bg=PANEL, fg=FG,
                 font=("Segoe UI", 9, "bold")).pack(side="left")
        self.type_var = tk.StringVar(value=self.report_type)
        ttk.Combobox(r1, textvariable=self.type_var, width=18, state="readonly",
                     values=REPORT_TYPES).pack(side="left", padx=(4, 12))
        tk.Label(r1, text="Model", bg=PANEL, fg=FG,
                 font=("Segoe UI", 9, "bold")).pack(side="left")
        self.model_var = tk.StringVar(value="ALL")
        ttk.Combobox(r1, textvariable=self.model_var, width=14, state="readonly",
                     values=["ALL"] + list(self.model_codes)).pack(side="left", padx=(4, 12))
        self.delete_var = tk.BooleanVar()
        tk.Checkbutton(r1, text="Check To Delete DATA", variable=self.delete_var,
                       bg=PANEL, fg=ACCENT, selectcolor=FIELD_BG,
                       activebackground=PANEL, font=("Segoe UI", 9, "bold")).pack(side="left")

        r2 = tk.Frame(filt, bg=PANEL)
        r2.pack(fill="x", pady=(4, 0))
        tk.Label(r2, text="From", bg=PANEL, fg=FG,
                 font=("Segoe UI", 9, "bold")).pack(side="left")
        self.from_entry = tk.Entry(r2, width=11, font=("Segoe UI", 9),
                                    bg=FIELD_BG, fg=FG, relief="flat", bd=0)
        self.from_entry.insert(0, (datetime.now() - timedelta(days=7)).strftime("%d-%m-%Y"))
        self.from_entry.pack(side="left", padx=4)
        tk.Button(r2, text="📅", width=2, command=lambda: CalendarPopup(self.frame, self.from_entry),
                  bg=PANEL, relief="flat").pack(side="left", padx=(0, 10))
        tk.Label(r2, text="To", bg=PANEL, fg=FG,
                 font=("Segoe UI", 9, "bold")).pack(side="left")
        self.to_entry = tk.Entry(r2, width=11, font=("Segoe UI", 9),
                                  bg=FIELD_BG, fg=FG, relief="flat", bd=0)
        self.to_entry.insert(0, datetime.now().strftime("%d-%m-%Y"))
        self.to_entry.pack(side="left", padx=4)
        tk.Button(r2, text="📅", width=2, command=lambda: CalendarPopup(self.frame, self.to_entry),
                  bg=PANEL, relief="flat").pack(side="left", padx=(0, 10))

        tk.Button(r2, text="Search", width=10, bg=PANEL, fg=FG,
                  font=("Segoe UI", 9, "bold"), relief="raised", bd=2,
                  cursor="hand2", command=self._search).pack(side="left", padx=6)

        # Action buttons
        for label, cmd, color in [("Export To\nCSV", self._export_csv, CARD),
                                  ("Delete", self._delete, CARD),
                                  ("Close", self.on_close, CARD)]:
            tk.Button(head, text=label, width=9, height=2, bg=color, fg=FG,
                      font=("Segoe UI", 9, "bold"), relief="raised", bd=2,
                      cursor="hand2", command=cmd).pack(side="right", padx=4, pady=4)

        # Table
        table_frame = tk.Frame(self.frame, bg=BG)
        table_frame.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        style = ttk.Style()
        style.configure("Rpt.Treeview", background=PANEL, foreground=FG,
                        fieldbackground=PANEL, rowheight=24, font=("Segoe UI", 9))
        style.map("Rpt.Treeview", background=[("selected", ROW_SEL)])
        style.configure("Rpt.Treeview.Heading", background=HDR_BG, foreground=HDR_FG,
                        font=("Segoe UI", 9, "bold"))

        self.cols = ("sn", "model", "operator", "date", "time", "barcode", "result")
        self.tree = ttk.Treeview(table_frame, columns=self.cols, show="headings",
                                  style="Rpt.Treeview")
        widths = {"sn": 45, "model": 110, "operator": 90, "date": 90,
                  "time": 100, "barcode": 260, "result": 60}
        for c in self.cols:
            self.tree.heading(c, text=c.upper().replace("SN", "Sn."))
            self.tree.column(c, width=widths.get(c, 80), anchor="center")

        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        table_frame.grid_rowconfigure(0, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)

        # summary label
        self.summary_var = tk.StringVar(value="")
        tk.Label(self.frame, textvariable=self.summary_var, bg=BG, fg=FG,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=12, pady=(0, 6))

        self._search()

    def _operators(self):
        ops = {"ALL"}
        for t in self.db.get_tests(limit=500):
            if t.get("operator"):
                ops.add(t["operator"])
        return sorted(ops)

    # ------------------------------------------------ actions
    def _search(self):
        for i in self.tree.get_children():
            self.tree.delete(i)

        rtype = self.type_var.get()
        model = self.model_var.get()
        op = self.operator_var.get()
        frm = self.from_entry.get().strip()
        to = self.to_entry.get().strip()

        if rtype == "Production Summary":
            self._load_summary(frm, to)
            return
        if rtype == "Daily Production":
            self._load_daily(frm, to)
            return
        if rtype == "BreakDown Summary":
            self._load_breakdown(model, op, frm, to)
            return

        # Production Analysis: detail rows
        tests = self.db.get_tests(model_code=model, operator=op,
                                  from_date=frm, to_date=to, limit=3000)
        # dynamic per-module columns
        module_keys = self._module_keys(tests)
        self._set_columns(self._module_columns(tests))
        ok = ng = 0
        for idx, t in enumerate(reversed(tests), 1):
            vals = [idx, t["model_code"], t["operator"] or "", t["test_date"],
                    t["test_time"], t["barcode"] or "",
                    "OK" if t["result"] == 1 else "NG"]
            meas = t.get("measurements") or {}
            for key in module_keys:
                m = meas.get(key, {})
                vals.append("PASS" if (m.get("amp") or 0) > 0 else "-")
                vals.append(f"{m.get('amp'):.3f}" if m.get("amp") is not None else "-")
            tag = "ok" if t["result"] == 1 else "ng"
            self.tree.insert("", "end", values=vals, tags=(tag,))
            ok += 1 if t["result"] == 1 else 0
            ng += 1 if t["result"] == 2 else 0
        self.tree.tag_configure("ok", foreground=GREEN)
        self.tree.tag_configure("ng", foreground=RED)
        self.summary_var.set(f"Total: {len(tests)}   OK: {ok}   NG: {ng}   "
                             f"Yield: {(ok/len(tests)*100 if tests else 0):.1f}%")

    def _module_keys(self, tests):
        keys = []
        for t in tests[:50]:
            for k in (t.get("measurements") or {}):
                if k not in keys:
                    keys.append(k)
        return keys

    def _module_columns(self, tests):
        keys = self._module_keys(tests)
        self._module_keys_list = keys
        cols = []
        for k in keys:
            short = k.split("/")[0].replace(" Module", "")
            cols.append((f"res_{k}", f"{short} Result", 70))
            cols.append((f"amp_{k}", f"{short} Current", 85))
        return cols

    def _set_columns(self, extra_cols):
        base = [("sn", "Sn.", 45), ("model", "Model Name", 110),
                ("operator", "Operator", 90), ("date", "Date", 90),
                ("time", "Time", 100), ("barcode", "Barcode", 260),
                ("result", "Result", 60)]
        self.cols = [c[0] for c in base] + [c[0] for c in extra_cols]
        self.tree.configure(columns=self.cols)
        for c, text, w in base + extra_cols:
            self.tree.heading(c, text=text)
            self.tree.column(c, width=w, anchor="center" if c != "barcode" else "w")

    def _load_summary(self, frm, to):
        self._set_columns([])
        rows = self.db.get_production_summary(frm, to)
        for i, r in enumerate(rows, 1):
            yld = (r["ok_count"] / r["total"] * 100) if r["total"] else 0
            self.tree.insert("", "end", values=(
                i, r["model_code"], "-", "-", "-", "-", f"{r['total']} tot / "
                f"{r['ok_count']} OK / {r['ng_count']} NG ({yld:.1f}%)"))
        self.summary_var.set(f"Models: {len(rows)}")

    def _load_daily(self, frm, to):
        self._set_columns([])
        rows = self.db.get_daily_production(frm, to)
        for i, r in enumerate(rows, 1):
            self.tree.insert("", "end", values=(
                i, "-", "-", r["test_date"], "-", "-",
                f"{r['total']} tot / {r['ok_count']} OK / {r['ng_count']} NG"))
        self.summary_var.set(f"Days: {len(rows)}")

    def _load_breakdown(self, model, op, frm, to):
        self._set_columns([("ng_mod", "Failed Module/State", 220)])
        tests = self.db.get_tests(model_code=model, operator=op,
                                  from_date=frm, to_date=to, limit=3000)
        ng_tests = [t for t in tests if t["result"] == 2]
        for idx, t in enumerate(reversed(ng_tests), 1):
            failed = []
            for k, m in (t.get("measurements") or {}).items():
                amp = m.get("amp")
                # mark failed if no current measured
                if amp is None or amp <= 0:
                    failed.append(k)
            self.tree.insert("", "end", values=(
                idx, t["model_code"], t["operator"] or "", t["test_date"],
                t["test_time"], t["barcode"] or "", "NG",
                ", ".join(failed) if failed else "-"), tags=("ng",))
        self.tree.tag_configure("ng", foreground=RED)
        self.summary_var.set(f"NG tests: {len(ng_tests)}")

    def _export_csv(self):
        rows = self.tree.get_children()
        if not rows:
            messagebox.showinfo("Empty", "Nothing to export")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv")],
            initialfile=f"Report_{self.type_var.get().replace(' ','_')}_"
                        f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv")
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(list(self.tree.heading(c, "text") for c in self.cols))
                for r in rows:
                    w.writerow(list(self.tree.item(r, "values")))
            messagebox.showinfo("Exported", f"Saved:\n{path}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _delete(self):
        if not self.delete_var.get():
            messagebox.showwarning("Protection",
                                   "Tick 'Check To Delete DATA' first")
            return
        if not messagebox.askyesno("Delete",
                                   "Delete data for selected filters?"):
            return
        n = self.db.delete_tests(model_code=self.model_var.get(),
                                 from_date=self.from_entry.get().strip(),
                                 to_date=self.to_entry.get().strip())
        self._search()
        messagebox.showinfo("Deleted", f"{n} records deleted")

    def on_show(self):
        self._search()

    def pack(self, **kwargs):
        self.frame.pack(**kwargs)

    def pack_forget(self):
        self.frame.pack_forget()
