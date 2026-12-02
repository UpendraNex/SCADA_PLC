"""
Testing Screen (Auto) - matches VB reference layout:
 - module NAME header = data register block bound to the module status
   register: 0 faint gray, 1 yellow, 2 green, 3 red
 - contact = ONE unit as in the photos: the SMALL contact box (name text
   over it, slightly inset so it is a little smaller) sits OVER the BIG
   check box.  TWO sources drive it:
     small box:  coil memory bit -> 0 faint gray / 1 blue
     big check box: CHECK REG (per-contact register) -> 0 dark gray /
     1 yellow; the yellow shows ONLY as the strip behind the small
     contact box - it NEVER covers the measured rows
   The measured zone stays dark gray; Mesured Amp/Volt(/Res) values are
   plain - NO colors.
 - ONE whole-test OK/NG lamp at the bottom-right of the screen, below the
   counters, from the Result register: 0 gray, 1 green "OK", 2 red "NG"
 - Navigation module = the SAME single column as the other modules,
   states in the sequence OFF, UP, DOWN, LEFT, RIGHT (every contact
   shows A / V / R rows)
 - min/max limits strip: a row INSIDE the modules grid, exactly under
   each module column - ONLY the limit values (the same values as on the
   Setting screen for the selected switch), per state
 - Illumination Current + PCB Voltage panels: HORIZONTAL (title | lamp |
   value), below the limits strip - shown only when NOT bypassed in
   Settings; big status lamp 0 gray, 1 green, 2 red
 - PLC addresses (coil / register numbers) are shown ONLY to the
   DEVELOPER role; every other role sees plain names
 - right panel: Date/Time/Operator/Model/PLC,
   Batch/Coupler counters, OK/NG/Production/Target (read-only from PLC)
 NO editable fields - everything comes from PLC. No scrolling - fits screen.
 When PLC NOT connected: no colors, registers 0, counters 00.
"""
import tkinter as tk
from tkinter import ttk
import logging
import time
from datetime import datetime

from screens.theme import *

logger = logging.getLogger(__name__)

# small contact box (sits OVER the big box, name text over it):
# 0 = faint gray body, 1 = green
BIT_OFF_CLR = "#3A4150"      # faint gray body
BIT_OFF_FG = "#C8D2E0"       # light text on faint gray
BIT_OFF_EDGE = "#4A5262"     # border so it's seen over the big box
BIT_ON_CLR = "#2D7FF9"     # blue when the coil bit is 1
BIT_ON_FG = "#052E16"        # dark text on blue -> high contrast

# big check box (the whole measured block of the contact):
# 0 = dark gray body, 1 = yellow. Measured A/V/R values carry NO colors.
BIG_OFF_CLR = "#2E3542"      # dark gray body
BIG_OFF_FG = "#C8D2E0"       # light text on dark gray
BIG_ON_CLR = YELLOW          # yellow when the bit is 1
BIG_ON_FG = BG               # dark text on yellow -> high contrast

# data register block colors (by raw register value)
REG_CLR = {
    0: ("#3A4150", "#C8D2E0"),   # gray
    1: (YELLOW, BG),             # yellow
    2: (GREEN, BG),              # green
    3: (RED, FG),                # red
}
NEUTRAL_CLR = ("#3A4150", "#C8D2E0")   # offline / 0

# status colors: OK=green, NG=red, 0=gray
STATUS_CLR = {
    0: ("#3A4150", "#C8D2E0"),   # gray
    1: (GREEN, BG),              # OK green
    2: (RED, FG),                # NG red
}

# plc_map defaults (used when model definition lacks them)
PLC_DEFAULTS = {
    "illum_amp": 30, "illum_volt": 31, "illum_status": 32,
    "pcb_volt": 33, "pcb_status": 34,
}


class TestingScreen:
    manual_mode = False

    def __init__(self, parent, auth, data_manager, db, model_code, on_close,
                 alarm_manager=None):
        self.parent = parent
        self.auth = auth
        self.dm = data_manager
        self.db = db
        self.model_code = model_code
        self.on_close = on_close
        self.am = alarm_manager
        # ALWAYS the switch selected for this screen: dm.current_def may
        # still hold another model (e.g. after Settings) - limits, PLC map
        # and polled registers must follow the SELECTED switch
        self.dm.set_model(model_code)
        self.definition = (self.dm.current_def
                           or self.dm.model_mgr.get_or_create(model_code))
        self.frame = tk.Frame(parent, bg=BG)

        self._state_widgets = {}   # (module_idx, state_idx) -> dict
        self._module_widgets = {}  # module_idx -> {"header": Label, ...}
        # PLC addresses (coil / register numbers) are shown ONLY to the
        # developer role - everyone else sees plain names
        self._show_addr = ((self.auth.current_user or {}).get("role", "")
                           == "developer")
        self._last_test_lamp = None      # whole-test OK/NG lamp cache
        self._counter_labels = {}
        self._last_result = None
        self._running = False

        self._build_ui()

    def _pm(self, key):
        """PLC register address from model map (with default)."""
        pm = self.definition.get("plc_map", {})
        return pm.get(key, PLC_DEFAULTS.get(key))

    # ------------------------------------------------ UI
    def _build_ui(self):
        # Title bar (blue like reference)
        title = tk.Frame(self.frame, bg="#2745A8", height=52)
        title.pack(fill="x")
        title.pack_propagate(False)
        mname = self.definition.get("model_name", self.model_code)
        mode = "MANUAL TEST" if self.manual_mode else "TESTING"
        tk.Label(title, text=f"{mname} {mode}", bg="#2745A8", fg="#FFFFFF",
                 font=("Segoe UI", 18, "bold")).pack(expand=True)

        # window controls (right)
        wctl = tk.Frame(title, bg="#2745A8")
        wctl.pack(side="right", padx=10)
        tk.Label(wctl, text="Cycle Time", bg="#2745A8", fg="#B9C6FF",
                 font=FONT_LABEL).pack(side="left", padx=(0, 4))
        self.cycle_var = tk.StringVar(value="0.0 ms")
        tk.Label(wctl, textvariable=self.cycle_var, bg="#2745A8", fg=YELLOW,
                 font=FONT_MONO).pack(side="left", padx=(0, 10))
        for txt, cmd in [("Min", self._minimize), ("Max", self._maximize),
                         ("Full", self._toggle_fullscreen)]:
            tk.Button(wctl, text=txt, bg=BTN_BG, fg=FG, font=("Segoe UI", 8, "bold"),
                      relief="flat", cursor="hand2", command=cmd).pack(
                side="left", padx=1, ipady=2, ipadx=6)
        tk.Button(wctl, text="HOME", bg=ACCENT, fg=BG, font=("Segoe UI", 9, "bold"),
                  relief="flat", cursor="hand2",
                  command=self.on_close).pack(side="left", padx=(10, 0), ipady=3,
                                              ipadx=12)
        top = self.frame.winfo_toplevel()
        top.bind("<F11>", lambda e: self._toggle_fullscreen(), add="+")
        top.bind("<Escape>", lambda e: self._exit_fullscreen(), add="+")

        # Body: left (modules + bottom strip) | right info panel
        body = tk.Frame(self.frame, bg=BG)
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(0, weight=1)

        left = tk.Frame(body, bg=BG)
        left.grid(row=0, column=0, sticky="nsew")
        left.grid_rowconfigure(0, weight=1)
        left.grid_columnconfigure(0, weight=1)

        # ---- modules area: NO scrolling, columns fit the width ----
        # the min/max limits strip lives INSIDE this grid (row 1) so every
        # limits cell sits EXACTLY under its module column
        self.modules_frame = tk.Frame(left, bg=BG)
        self.modules_frame.grid(row=0, column=0, sticky="nsew", padx=6, pady=(6, 2))
        self._build_modules()

        # ---- Illumination + PCB Voltage: HORIZONTAL panels below the
        # limits strip - shown only when NOT bypassed in Settings
        # (status lamp 0 gray / 1 green / 2 red)
        header_color = HEADER_MANUAL if self.manual_mode else HEADER_AUTO
        mod_row = tk.Frame(left, bg=BG)
        mod_row.grid(row=1, column=0, sticky="ew", padx=6, pady=2)
        self._mod_row = mod_row
        self.illum_box, self.illum_val, self.illum_lamp = self._status_box(
            mod_row, "Illumination Current", "mA", "Illum.mA", header_color)
        self.pcb_box, self.pcb_val, self.pcb_lamp = self._status_box(
            mod_row, "PCB Voltage", "V", "", header_color)
        self._apply_panel_visibility()

        # ---- scanner strip (bottom of the left area) ----
        strip = tk.Frame(left, bg=CARD)
        strip.grid(row=2, column=0, sticky="ew", padx=6, pady=(0, 6))
        strip.grid_columnconfigure(0, weight=1)

        # Scan Data (keyboard-wedge scanner input)
        scan_frame = tk.Frame(strip, bg=CARD)
        scan_frame.grid(row=0, column=0, padx=8, pady=6, sticky="ew")
        tk.Label(scan_frame, text="Scanner data :", bg=CARD, fg=FG,
                 font=("Segoe UI", 12, "bold")).pack(side="left", padx=(0, 8))
        self.barcode_var = tk.StringVar()
        tk.Entry(scan_frame, textvariable=self.barcode_var, bg=FIELD_BG, fg=GREEN,
                 font=("Consolas", 13, "bold"), relief="flat", bd=0,
                 insertbackground=GREEN, highlightthickness=1,
                 highlightbackground=CARD, highlightcolor=GREEN).pack(
            side="left", fill="x", expand=True, ipady=5)

        # ---- right info panel ----
        self._build_info_panel(body)

        # Message bar + maintenance/exit (bottom)
        bottom = tk.Frame(self.frame, bg=CARD, height=52)
        bottom.pack(fill="x")
        bottom.pack_propagate(False)
        msg_box = tk.Frame(bottom, bg="#F4F6FA")
        msg_box.pack(side="left", fill="both", expand=True, padx=(10, 6), pady=8)
        self.message_var = tk.StringVar(value="MACHINE READY FOR NEXT CYCLE")
        tk.Label(msg_box, textvariable=self.message_var, bg="#F4F6FA", fg="#2745A8",
                 font=("Segoe UI", 14, "bold")).pack(expand=True)
        tk.Button(bottom, text="Maintenance", bg=BTN_BG, fg=FG,
                  font=("Segoe UI", 9), relief="flat", cursor="hand2",
                  command=self._maintenance).pack(side="left", padx=4, pady=12,
                                                   ipady=4, ipadx=10)
        tk.Button(bottom, text="X  Exit", bg=RED, fg=FG,
                  font=("Segoe UI", 10, "bold"), relief="flat", cursor="hand2",
                  command=self.on_close).pack(side="right", padx=(4, 10), pady=12,
                                               ipady=4, ipadx=14)

    def _status_box(self, parent, title, unit, caption, header_color):
        """HORIZONTAL module-style panel: title/caption | BIG status lamp
        (0 gray, 1 green, 2 red) | value + unit - as in the photos."""
        box = tk.Frame(parent, bg=PANEL, bd=1, relief="flat", padx=8, pady=4)
        left = tk.Frame(box, bg=PANEL)
        left.pack(side="left", fill="both", expand=True)
        tk.Label(left, text=title, bg=header_color, fg=BG,
                 font=("Segoe UI", 10, "bold"), relief="flat").pack(
            fill="x", pady=(0, 2))
        tk.Label(left, text=caption, bg=PANEL, fg=GRAY,
                 font=("Segoe UI", 8)).pack(anchor="w")
        lamp = tk.Canvas(box, width=44, height=44, bg=PANEL,
                         highlightthickness=0)
        lamp.pack(side="left", padx=(6, 10))
        lamp.create_oval(2, 2, 42, 42, fill=NEUTRAL_CLR[0], outline="",
                         tags=("lamp",))
        vr = tk.Frame(box, bg=PANEL)
        vr.pack(side="right")
        tk.Label(vr, text=unit, bg=PANEL, fg=GRAY,
                 font=("Segoe UI", 10, "bold")).pack(side="right")
        val = tk.Label(vr, text="0.000", bg=NEUTRAL_CLR[0],
                       fg=NEUTRAL_CLR[1], font=("Consolas", 14, "bold"),
                       anchor="e", padx=4)
        val.pack(side="right")
        return box, val, lamp

    def _build_modules(self):
        for w in self.modules_frame.winfo_children():
            w.destroy()
        self._state_widgets.clear()
        self._module_widgets.clear()

        modules = self.definition.get("modules", [])
        # Bypassed modules are hidden from the testing screen; settings always
        # shows every module (bypass toggles visibility here).
        visible = [(mi, mod) for mi, mod in enumerate(modules)
                   if not mod.get("bypass")]
        n = max(1, len(visible))
        for c in range(n):
            self.modules_frame.grid_columnconfigure(c, weight=2, uniform="mod")
        # modules stretch vertically; the limits row below stays compact
        self.modules_frame.grid_rowconfigure(0, weight=1)
        self.modules_frame.grid_rowconfigure(1, weight=0)

        for col_i, (mi, mod) in enumerate(visible):
            col = tk.Frame(self.modules_frame, bg=PANEL, bd=1, relief="flat",
                           padx=6, pady=6)
            col.grid(row=0, column=col_i, sticky="nsew", padx=4, pady=2)

            # module NAME = data register block bound to status_reg:
            # 0 faint gray, 1 yellow, 2 green, 3 red (address for developer)
            sreg = mod.get("status_reg")
            hdr_text = mod.get("name", f"Module {mi+1}")
            if self._show_addr and isinstance(sreg, int):
                hdr_text += f" [{sreg:03d}]"
            hdr = tk.Label(col, text=hdr_text, bg=NEUTRAL_CLR[0],
                           fg=NEUTRAL_CLR[1], font=("Segoe UI", 10, "bold"),
                           height=2, relief="flat")
            hdr.pack(fill="x", pady=(0, 8))
            self._module_widgets[mi] = {"header": hdr, "status_reg": sreg,
                                        "last_clr": None}

            # EVERY module - Navigation included - is a single column of
            # contacts (Navigation: OFF, UP, DOWN, LEFT, RIGHT); the R row
            # shows only on states that carry resistance limits. Navigation
            # stacks FIVE contacts with three measured rows each, so its
            # contacts use the COMPACT size (as the old cross did) - the
            # whole screen must still fit without scrolling.
            for si, st in enumerate(mod.get("states", [])):
                with_res = "res_min" in st
                cell = tk.Frame(col, bg=PANEL)
                cell.pack(fill="x", pady=(0, 4 if with_res else 8))
                self._build_contact(cell, mi, mod, si, st,
                                    compact=with_res, with_res=with_res)
        # min/max limits strip follows exactly the modules on screen
        self._build_limits(visible)

    def _build_limits(self, visible):
        """min/max limits strip INSIDE the modules grid (row 1) so every
        cell sits EXACTLY under its module column: ONLY the limit values of
        every module present on this screen (respectively, per state) -
        the same values as on the Setting screen for the selected switch."""
        for w in self.modules_frame.winfo_children():
            if w.grid_info().get("row") == 1:
                w.destroy()
        for col_i, (mi, mod) in enumerate(visible):
            cell = tk.Frame(self.modules_frame, bg=PANEL, bd=1,
                            relief="flat", padx=4, pady=2)
            cell.grid(row=1, column=col_i, sticky="nsew", padx=4, pady=(0, 2))
            tk.Label(cell, text=mod.get("name", f"Module {mi + 1}"),
                     bg=HEADER, fg=FG, font=("Segoe UI", 8, "bold"),
                     anchor="w").pack(fill="x")
            for st in mod.get("states", []):
                txt = (f"{st.get('name', '')}: "
                       f"A {float(st.get('cur_min', 0)):.3f}"
                       f"-{float(st.get('cur_max', 0)):.3f}  "
                       f"V {float(st.get('mvd_min', 0)):.3f}"
                       f"-{float(st.get('mvd_max', 0)):.3f}")
                if "res_min" in st:
                    txt += (f"  R {float(st.get('res_min', 0)):.2f}"
                            f"-{float(st.get('res_max', 0)):.2f}")
                tk.Label(cell, text=txt, bg=PANEL, fg="#C8D2E0",
                         font=("Consolas", 7), anchor="w").pack(fill="x")

    def _apply_panel_visibility(self):
        """Illumination / PCB panels show only when NOT bypassed in
        Settings (bypass = hidden on this screen)."""
        byps = self.definition.get("bypasses", {}) or {}
        show_i = not byps.get("ILLumination Current ByPass")
        show_p = not byps.get("PCB Voltage ByPass")
        for w in (self.illum_box, self.pcb_box):
            w.grid_forget()
        self._mod_row.grid_columnconfigure(0, weight=0, uniform="")
        self._mod_row.grid_columnconfigure(1, weight=0, uniform="")
        if show_i and show_p:
            # equal halves, side by side (horizontal)
            self._mod_row.grid_columnconfigure((0, 1), weight=1,
                                               uniform="lampcol")
            self.illum_box.grid(row=0, column=0, sticky="nsew", padx=(0, 3))
            self.pcb_box.grid(row=0, column=1, sticky="nsew", padx=(3, 0))
        elif show_i:
            self._mod_row.grid_columnconfigure(0, weight=1)
            self.illum_box.grid(row=0, column=0, sticky="nsew")
        elif show_p:
            self._mod_row.grid_columnconfigure(1, weight=1)
            self.pcb_box.grid(row=0, column=1, sticky="nsew")
        if show_i or show_p:
            self._mod_row.grid()
        else:
            self._mod_row.grid_remove()

    def _build_contact(self, parent, mi, mod, si, st, compact, with_res):
        """ONE contact unit as in the photo:
         - BIG check box (the whole measured block):
           memory bit 0 dark gray / 1 yellow
         - SMALL contact box OVER the big box, name text over it:
           memory bit 0 faint gray / 1 blue
         Measured Amp/Volt(/Res) values are plain - NO colors.
        """
        sf = tk.Frame(parent, bg=PANEL)
        sf.pack(fill="x")
        coil = st.get("coil", 0)

        # BIG check box = outer container of the whole contact. Its
        # measured zone stays DARK GRAY always - the yellow covers ONLY
        # the strip behind the small contact box (see below).
        # compact = Navigation (5 stacked contacts): tighter paddings so
        # the whole screen still fits without scrolling
        csp = 2 if compact else 3
        mf = tk.Frame(sf, bg=BIG_OFF_CLR, padx=4, pady=csp,
                      highlightthickness=1, highlightbackground="#0F1724")
        mf.pack(fill="x", pady=(csp, 0))

        # strip behind the SMALL contact box: yellow when the bit is 1,
        # gray edge when 0 - never covers the measured rows
        btn_wrap = tk.Frame(mf, bg=BIT_OFF_EDGE, padx=6,
                            pady=2 if compact else 4)
        btn_wrap.pack(fill="x", pady=(0, 2 if compact else 3))
        btn_text = st["name"]
        if self._show_addr and not compact:
            btn_text += f"  [{coil:03d}]"
        btn = tk.Button(btn_wrap, text=btn_text,
                        bg=BIT_OFF_CLR, fg=BIT_OFF_FG,
                        activebackground=BIT_ON_CLR,
                        activeforeground=BIT_ON_FG,
                        font=("Segoe UI", 9 if compact else 12, "bold"),
                        relief="flat", cursor="hand2", bd=0,
                        command=lambda m=mi, s=si: self._on_state_click(m, s))
        btn.pack(fill="x")
        if compact and self._show_addr:
            # narrow cross cells: bit address under the button
            tk.Label(mf, text=f"BIT {coil:03d}", bg=BIG_OFF_CLR, fg=GRAY,
                     font=("Segoe UI", 6)).pack(anchor="e")

        # measured rows inside the big box - plain values, NO colors.
        # R row only on the Navigation states (they carry resistance limits)
        cfont = ("Segoe UI", 6) if compact else ("Segoe UI", 7)
        vfont = ("Consolas", 7, "bold") if compact else ("Consolas", 8, "bold")
        rows = [("amp", "Mesured Amp", "A", st.get("amp_reg")),
                ("volt", "Mesured Volt", "V", st.get("volt_reg"))]
        if with_res:
            rows.append(("res", "Mesured Res.", "Ω", st.get("res_reg")))
        vals = {}
        for key, caption, unit, reg in rows:
            addr = ""
            if self._show_addr and isinstance(reg, int):
                addr = f" [{reg:03d}]"
            row = tk.Frame(mf, bg=BIG_OFF_CLR)
            row.pack(fill="x")
            tk.Label(row, text=caption + addr, bg=BIG_OFF_CLR, fg=BIG_OFF_FG,
                     font=cfont).pack(side="left")
            right = tk.Frame(row, bg=BIG_OFF_CLR)
            right.pack(side="right")
            val = tk.Label(right, text="0.000", bg=BIG_OFF_CLR, fg=BIG_OFF_FG,
                           font=vfont, anchor="e")
            val.pack(side="left")
            tk.Label(right, text=unit, bg=BIG_OFF_CLR, fg=BIG_OFF_FG,
                     font=cfont + ("bold",)).pack(side="left", padx=(1, 0))
            vals[key] = val

        self._state_widgets[(mi, si)] = {
            "button": btn, "wrap": btn_wrap,
            "meas_blk": mf,
            "amp": vals.get("amp"), "volt": vals.get("volt"),
            "res": vals.get("res"),
            "coil": coil,
            "amp_reg": st.get("amp_reg"), "volt_reg": st.get("volt_reg"),
            "res_reg": st.get("res_reg"), "status_reg": st.get("status_reg"),
            "last_bit": None,
            "name": st["name"], "module": mod.get("name", ""),
        }

    @staticmethod
    def _recolor(widget, bg, fg):
        """Paint a whole measured block tree (frames + labels) one color."""
        widget.configure(bg=bg)
        if isinstance(widget, (tk.Label, tk.Button)):
            widget.configure(fg=fg)
        for c in widget.winfo_children():
            TestingScreen._recolor(c, bg, fg)

    def _build_info_panel(self, parent):
        panel = tk.Frame(parent, bg=PANEL, padx=8, pady=8, width=280)
        panel.grid(row=0, column=1, sticky="ns", padx=(0, 6), pady=6)
        panel.grid_propagate(False)

        def val_row(label, value_clr=YELLOW, width=14):
            r = tk.Frame(panel, bg=PANEL)
            r.pack(fill="x", pady=2)
            tk.Label(r, text=label, bg=PANEL, fg=FG, font=FONT_LABEL,
                     anchor="w").pack(side="left")
            var = tk.StringVar(value="---")
            # dark text only on bright backgrounds (yellow/amber); light text otherwise
            vfg = BG if value_clr in (YELLOW, ACCENT2, GREEN) else FG
            tk.Label(r, textvariable=var, bg=value_clr, fg=vfg,
                     font=("Consolas", 9, "bold"), width=width, anchor="e").pack(
                side="right")
            return var

        # Date / Time / Operator / Model / PLC
        self.date_var = val_row("Date:")
        self.time_var = val_row("Time:")
        op = (self.auth.current_user or {}).get("username", "")
        self.op_var = val_row("Operator Name:", CARD)
        self.model_lbl_var = val_row("Model Name:", CARD)

        # PLC connection bar
        r = tk.Frame(panel, bg=PANEL)
        r.pack(fill="x", pady=2)
        tk.Label(r, text="PLC Connection", bg=PANEL, fg=FG, font=FONT_LABEL,
                 anchor="w").pack(side="left")
        self.plc_canvas = tk.Canvas(r, width=90, height=16, bg=NEUTRAL_CLR[0],
                                     highlightthickness=0)
        self.plc_canvas.pack(side="right")

        # Batch / Coupler counters (read-only, from PLC)
        self._counter_group(panel, "Batch Counter", "batch")
        self._counter_group(panel, "Coupler Counter", "coupler")

        # Counters group (OK / NG / Production) - read-only
        tk.Label(panel, text="Counters", bg=PANEL, fg=GRAY,
                 font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x",
                                                                 pady=(8, 2))
        for key, label in [("ok", "OK"), ("ng", "NG"), ("prod", "Production"),
                           ("target", "Target")]:
            r = tk.Frame(panel, bg=PANEL)
            r.pack(fill="x", pady=2)
            tk.Label(r, text=label, bg=PANEL, fg=FG, font=FONT_LABEL,
                     width=10, anchor="w").pack(side="left")
            var = tk.StringVar(value="00")
            tk.Label(r, textvariable=var, bg=CARD,
                     fg=YELLOW if key == "target" else FG,
                     font=("Consolas", 10, "bold"), width=8, anchor="e").pack(
                side="right")
            self._counter_labels[key] = var

        # buttons (actions only - no editable fields)
        if self.manual_mode:
            tk.Button(panel, text="Reset All Bits", bg=RED, fg=FG,
                      font=("Segoe UI", 9, "bold"), relief="flat",
                      cursor="hand2", command=self._reset_bits).pack(
                fill="x", pady=(8, 2), ipady=4)
        tk.Button(panel, text="Reset Counters", bg=BTN_BG, fg=FG,
                  font=("Segoe UI", 9), relief="flat", cursor="hand2",
                  command=self._reset_counters).pack(fill="x", pady=2, ipady=4)

        # ---- ONE whole-test OK/NG block: TEST label + result circle,
        # BELOW the Reset Counters button (bottom-right of the screen).
        # Bound to the Result register: 0 gray, 1 green "OK", 2 red "NG" ----
        res_reg = self._pm("result")
        r = tk.Frame(panel, bg=PANEL)
        r.pack(fill="x", pady=(10, 4))
        tk.Label(r, text="TEST", bg=PANEL, fg=FG, font=("Segoe UI", 10, "bold"),
                 anchor="w").pack(side="left")
        if self._show_addr and isinstance(res_reg, int):
            tk.Label(r, text=f"REG {res_reg:03d}", bg=PANEL, fg=GRAY,
                     font=("Segoe UI", 7)).pack(side="left", padx=(6, 0))
        self.test_lamp = tk.Canvas(r, width=56, height=56, bg=PANEL,
                                   highlightthickness=0)
        self.test_lamp.pack(side="right")
        self.test_lamp.create_oval(2, 2, 54, 54, fill=NEUTRAL_CLR[0],
                                   outline="", tags=("c",))
        self.test_lamp.create_text(28, 28, text="", fill=NEUTRAL_CLR[1],
                                   font=("Segoe UI", 13, "bold"),
                                   tags=("t",))

        tk.Label(panel,
                 text="All values read live from PLC" if not self.manual_mode
                 else "Click states to force memory bits",
                 bg=PANEL, fg=GRAY, font=FONT_SMALL, wraplength=240,
                 justify="center").pack(side="bottom", pady=(8, 0))

    def _counter_group(self, parent, title, cid):
        tk.Label(parent, text=title, bg=PANEL, fg=GRAY,
                 font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x",
                                                                 pady=(6, 2))
        for suffix, label in [("preset", "Total"), ("value", "Actual")]:
            r = tk.Frame(parent, bg=PANEL)
            r.pack(fill="x", pady=2)
            tk.Label(r, text=label, bg=PANEL, fg=FG, font=FONT_LABEL,
                     width=10, anchor="w").pack(side="left")
            var = tk.StringVar(value="00")
            tk.Label(r, textvariable=var, bg=CARD, fg=FG,
                     font=("Consolas", 10, "bold"), width=8, anchor="e").pack(
                side="right")
            self._counter_labels[f"{cid}_{suffix}"] = var
        tk.Button(parent, text="Reset", bg=ACCENT2, fg=BG, font=FONT_LABEL,
                  relief="flat", cursor="hand2",
                  command=lambda c=cid: self._reset_group(c)).pack(
            fill="x", pady=(2, 4), ipady=2)

    # ------------------------------------------------ window controls
    def _minimize(self):
        self.frame.winfo_toplevel().iconify()

    def _maximize(self):
        top = self.frame.winfo_toplevel()
        try:
            if top.state() == "zoomed":
                top.state("normal")
                top.geometry("1366x768")
            else:
                top.state("zoomed")
        except Exception:
            geo = top.geometry()
            top.geometry("1024x600" if geo != "1024x600" else "1366x768")

    def _toggle_fullscreen(self):
        top = self.frame.winfo_toplevel()
        top.attributes("-fullscreen", not top.attributes("-fullscreen"))

    def _exit_fullscreen(self):
        top = self.frame.winfo_toplevel()
        if top.attributes("-fullscreen"):
            top.attributes("-fullscreen", False)

    # ------------------------------------------------ actions
    def _on_state_click(self, mi, si):
        w = self._state_widgets.get((mi, si))
        if not w:
            return
        if not self.manual_mode:
            st = self.definition["modules"][mi]["states"][si]
            self._set_message(
                f"{w['module']} / {w['name']}: "
                f"MVD {st.get('mvd_min',0):.3f}-{st.get('mvd_max',0):.3f}V, "
                f"Cur {st.get('cur_min',0):.3f}-{st.get('cur_max',0):.3f}A")
            return
        cur = self.dm.get_bit(w["coil"]) or False
        ok = self.dm.force_bit(w["coil"], not cur)
        if ok:
            self._set_message(f"{w['module']} / {w['name']} -> "
                              f"{'ON' if not cur else 'OFF'}")
        else:
            self._set_message("PLC not connected - cannot force bit")

    def _reset_bits(self):
        for w in self._state_widgets.values():
            self.dm.force_bit(w["coil"], False)
        self._set_message("All bits reset to OFF")

    def _reset_counters(self):
        for cid in ("ok", "ng", "prod"):
            self.db.set_counter(self.model_code, cid, value=0)
            if cid in self.definition.get("plc_map", {}) and self.dm.connected():
                self.dm.write_reg(self.definition["plc_map"][cid], 0)
        self._set_message("OK/NG/Production counters reset")

    def _reset_group(self, cid):
        self.db.set_counter(self.model_code, cid, value=0)
        if cid in self.definition.get("plc_map", {}) and self.dm.connected():
            self.dm.write_reg(self.definition["plc_map"][cid], 0)
        self._set_message(f"{cid.title()} counter reset")

    def _maintenance(self):
        self._set_message("Maintenance: use Change Settings for PLC/printer setup")

    def _set_message(self, msg: str):
        self.message_var.set(msg)

    # ------------------------------------------------ refresh
    def on_show(self):
        self._running = True
        self._refresh()

    def on_hide(self):
        self._running = False

    def _refresh(self):
        if not self._running:
            return
        try:
            self._update_states()
            self._update_counters()
            self._check_result()
        except Exception as e:
            logger.error(f"Refresh error: {e}")
        self.frame.after(200, self._refresh)

    def _apply_clr(self, widget_holder, key_blk, key_fg, bg, fg):
        if widget_holder.get(key_fg) != (bg, fg):
            widget_holder[key_fg] = (bg, fg)
            blk = widget_holder[key_blk]
            blk.config(bg=bg)
            for c in blk.winfo_children():
                c.config(bg=bg, fg=fg)

    def _update_states(self):
        online = self.dm.online()

        # date/time (always live)
        now = datetime.now()
        self.date_var.set(now.strftime("%d-%b-%y"))
        self.time_var.set(now.strftime("%H:%M:%S"))

        # ---- module NAME header = data register block ----
        # 0 faint gray, 1 yellow, 2 green, 3 red (offline: no colors)
        for mw in self._module_widgets.values():
            raw = 0
            if online and mw["status_reg"] is not None:
                raw = self.dm.get_reg(mw["status_reg"]) or 0
            bg, fg = REG_CLR.get(raw, NEUTRAL_CLR) if online else NEUTRAL_CLR
            if mw["last_clr"] != (bg, fg):
                mw["last_clr"] = (bg, fg)
                mw["header"].config(bg=bg, fg=fg)

        for w in self._state_widgets.values():
            # ---- ONE contact unit, TWO sources:
            #  small box (name text): coil memory bit -> 0 faint gray /
            #                          1 blue (Manual screen forces this)
            #  big check box:        CHECK REG (per-contact register) ->
            #                          0 dark gray / 1 yellow; the yellow
            #                          shows ONLY as the strip behind the
            #                          small box - NEVER over the measured
            #  measured zone:         always dark gray, values NO colors
            #  Offline (no PLC): gray everywhere, no colors ----
            bit = self.dm.get_bit(w["coil"]) if online else None
            chk = self.dm.get_reg(w["status_reg"]) if online else None
            strip = BIG_ON_CLR if chk == 1 else BIT_OFF_EDGE
            if bit:
                small = (BIT_ON_CLR, BIT_ON_FG)
            else:   # bit 0 or offline -> gray only
                small = (BIT_OFF_CLR, BIT_OFF_FG)
            if w.get("last_bit") != (strip, small):
                w["last_bit"] = (strip, small)
                w["wrap"].config(bg=strip)
                w["button"].config(bg=small[0], fg=small[1],
                                   activebackground=small[0])
            for suffix, reg_key in (("amp", "amp_reg"), ("volt", "volt_reg"),
                                    ("res", "res_reg")):
                lbl = w.get(suffix)
                if lbl is None:       # R row only exists on Navigation
                    continue
                val = self.dm.get_float(w[reg_key]) if (
                    online and w[reg_key] is not None) else 0.0
                lbl.config(text=f"{val or 0.0:.3f}")

        # ---- ONE whole-test OK/NG lamp (bottom-right, below counters):
        # Result register 0 gray, 1 green "OK", 2 red "NG" ----
        res_reg = self._pm("result")
        raw = 0
        if online and res_reg is not None:
            raw = self.dm.get_reg(res_reg) or 0
        if raw == 1:
            fill, txt, tf = GREEN, "OK", BG
        elif raw == 2:
            fill, txt, tf = RED, "NG", FG
        else:
            fill, txt, tf = NEUTRAL_CLR[0], "", NEUTRAL_CLR[1]
        if self._last_test_lamp != (fill, txt):
            self._last_test_lamp = (fill, txt)
            self.test_lamp.itemconfig("c", fill=fill)
            self.test_lamp.itemconfig("t", text=txt, fill=tf)

        # ---- Illumination Current lamp: 0 gray, 1 green, 2 red ----
        self._update_status_box(
            online, self.illum_box, self.illum_val, self.illum_lamp,
            self._pm("illum_amp"), self._pm("illum_status"))

        # ---- PCB Voltage lamp: 0 gray, 1 green, 2 red ----
        self._update_status_box(
            online, self.pcb_box, self.pcb_val, self.pcb_lamp,
            self._pm("pcb_volt"), self._pm("pcb_status"))

        # PLC connection bar
        self.plc_canvas.config(bg=GREEN if online else NEUTRAL_CLR[0])
        self.cycle_var.set(f"{self.dm.cycle_time_ms:.1f} ms")

    def _update_status_box(self, online, box, val_lbl, lamp, val_addr, st_addr):
        if online and val_addr is not None:
            val = self.dm.get_float(val_addr) or 0.0
            status = (self.dm.get_reg(st_addr) or 0) if st_addr is not None else 0
        else:
            val, status = 0.0, 0
        # lamp: 0 gray, 1 green, 2 red
        bg, fg = STATUS_CLR.get(status, NEUTRAL_CLR)
        if lamp.itemcget("lamp", "fill") != bg:
            lamp.itemconfig("lamp", fill=bg)
        # the VALUE has NO colors - plain neutral text
        if val_lbl.cget("bg") != NEUTRAL_CLR[0]:
            val_lbl.config(bg=NEUTRAL_CLR[0], fg=NEUTRAL_CLR[1])
        val_lbl.config(text=f"{val:.3f}")

    def _update_counters(self):
        online = self.dm.online()
        pm = self.definition.get("plc_map", {})
        db_counters = self.db.get_counter_values(self.model_code)
        defs = self.definition.get("counters", {})

        def fmt(v):
            return f"{int(v):02d}" if v is not None else "00"

        # OK / NG / Production / Target - from PLC only (00 offline)
        for key in ("ok", "ng", "prod", "target"):
            val = None
            if online and key in pm:
                val = self.dm.get_reg(pm[key])
            if val is None:
                val = 0
            if key in self._counter_labels:
                self._counter_labels[key].set(fmt(val))

        # Batch / Coupler: Total (preset from recipe) + Actual (from PLC)
        for cid in ("batch", "coupler"):
            preset_var = self._counter_labels.get(f"{cid}_preset")
            value_var = self._counter_labels.get(f"{cid}_value")
            actual = self.dm.get_reg(pm[cid]) if (online and cid in pm) else None
            if value_var:
                value_var.set(fmt(actual if actual is not None else 0))
            if preset_var:
                stored = db_counters.get(cid, {})
                preset = stored.get("preset") or defs.get(f"{cid}_preset", 0) or 0
                preset_var.set(fmt(preset))

    def _check_result(self):
        """Detect OK(1)/NG(2) result from PLC and record a test"""
        pm = self.definition.get("plc_map", {})
        if "result" not in pm or not self.dm.online():
            return
        res = self.dm.get_reg(pm["result"])
        if res is None:
            return
        if res in (1, 2) and self._last_result != res:
            barcode = self.barcode_var.get().strip()
            measurements = {}
            for (mi, si), w in self._state_widgets.items():
                amp = self.dm.get_float(w["amp_reg"]) if w["amp_reg"] is not None else None
                volt = self.dm.get_float(w["volt_reg"]) if w["volt_reg"] is not None else None
                res = (self.dm.get_float(w["res_reg"])
                       if w.get("res_reg") is not None else None)
                mod = self.definition["modules"][mi]
                measurements[f"{mod['name']}/{mod['states'][si]['name']}"] = {
                    "amp": amp, "volt": volt, "resistance": res}
            operator = (self.auth.current_user or {}).get("username", "")
            if self.db.add_test(self.model_code, operator, barcode, res, measurements):
                cid = "ok" if res == 1 else "ng"
                cur = self.db.get_counter_values(self.model_code)
                cur_ok = cur.get("ok", {}).get("value", 0)
                cur_ng = cur.get("ng", {}).get("value", 0)
                cur_prod = cur.get("prod", {}).get("value", 0)
                self.db.set_counter(self.model_code, "ok", value=cur_ok + (1 if res == 1 else 0))
                self.db.set_counter(self.model_code, "ng", value=cur_ng + (1 if res == 2 else 0))
                self.db.set_counter(self.model_code, "prod", value=cur_prod + 1)
                self._set_message("TEST OK - recorded" if res == 1 else "TEST NG - recorded")
                logger.info(f"Test recorded: model={self.model_code} result={res}")
            self._last_result = res
        elif res == 0:
            self._last_result = None

    # ------------------------------------------------ lifecycle
    def pack(self, **kwargs):
        self.frame.pack(**kwargs)

    def pack_forget(self):
        self._running = False
        self.frame.pack_forget()
