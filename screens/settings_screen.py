"""
Settings screens (recipe style):
 mode="params"  -> General Settings: test limits per module, bypasses, counters,
                   camera/angle params, model info, printer
 mode="plcmap"  -> PLC Address Mapping screen
"""
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import logging
import copy
import json

from screens.theme import *
from models.recipe_manager import (flatten_definition, apply_rows,
                                   export_recipes_excel, import_recipes_excel)

logger = logging.getLogger(__name__)

# Address Data Type / Access options for the PLC map - as in the PLC recipe
# editor photo: Bit / Signed+Unsigned BIN16 / Signed+Unsigned BIN32 / Real /
# String, plus SCALED INT (integer shown with a decimal point)
TYPE_OPTS = ["MEMORY BIT", "SIGNED BIN16", "UNSIGNED BIN16",
             "SIGNED BIN32", "UNSIGNED BIN32", "FLOAT",
             "SCALED INT", "STRING"]
ACCESS_OPTS = ["READ ONLY", "EDITABLE"]
# old type names (Excel era) -> new device types
LEGACY_TYPES = {"INT": "SIGNED BIN16", "DINT": "SIGNED BIN32",
                "FLOAT": "FLOAT", "DINT-FLOAT": "SCALED INT",
                "BIT": "MEMORY BIT"}
# types that carry a Decimal Point option (0-4 decimal places)
DECIMAL_TYPES = ("FLOAT", "SCALED INT")
# registers occupied per type (STRING: 2 characters per data register)
TYPE_POINTS = {"MEMORY BIT": 1, "SIGNED BIN16": 1, "UNSIGNED BIN16": 1,
               "SIGNED BIN32": 2, "UNSIGNED BIN32": 2, "FLOAT": 2,
               "SCALED INT": 1}


def norm_type(t):
    """Old saved type names map onto the new device types."""
    t = (t or "").strip().upper()
    if t in TYPE_OPTS:
        return t
    return LEGACY_TYPES.get(t, "SIGNED BIN16")


def type_points(t, chars=None):
    """Registers the tag occupies (STRING: 2 chars per data register)."""
    if t == "STRING":
        try:
            n = int(chars or 0)
        except (TypeError, ValueError):
            n = 0
        return max(1, -(-n // 2)) if n > 0 else 1
    return TYPE_POINTS.get(t, 1)


GLOBAL_TYPES = {
    "recipe_no": ("SIGNED BIN16", "READ ONLY"),
    "msg": ("SIGNED BIN16", "READ ONLY"),
    "result": ("SIGNED BIN16", "EDITABLE"), "ok": ("SIGNED BIN16", "EDITABLE"),
    "ng": ("SIGNED BIN16", "EDITABLE"), "prod": ("SIGNED BIN16", "EDITABLE"),
    "target": ("SIGNED BIN16", "EDITABLE"), "batch": ("SIGNED BIN16", "EDITABLE"),
    "coupler": ("SIGNED BIN16", "EDITABLE"), "cycle": ("SIGNED BIN16", "READ ONLY"),
    "illum_amp": ("FLOAT", "READ ONLY"), "illum_volt": ("FLOAT", "READ ONLY"),
    "illum_status": ("SIGNED BIN16", "READ ONLY"),
    "pcb_volt": ("FLOAT", "READ ONLY"),
    "pcb_status": ("SIGNED BIN16", "READ ONLY"),
}
FIELD_TYPES = {
    "status_reg": ("SIGNED BIN16", "READ ONLY"),
    "coil": ("MEMORY BIT", "EDITABLE"),
    "amp_reg": ("FLOAT", "READ ONLY"),
    "volt_reg": ("FLOAT", "READ ONLY"),
    "res_reg": ("FLOAT", "READ ONLY"),
    "res_check_reg": ("MEMORY BIT", "EDITABLE"),
}
GLOBAL_REGS = [
    ("recipe_no", "Recipe No Reg",
     "unique recipe number of the recipe (shown on Setting screen)"),
    ("msg", "MSG Reg (message)",
     "message code for the message bar (0 = none)"),
    ("result", "Result Reg", "1=OK / 2=NG, triggers report save"),
    ("ok", "OK Count Reg"), ("ng", "NG Count Reg"),
    ("prod", "Production Count Reg"), ("target", "Target Reg"),
    ("batch", "Batch Actual Reg"), ("coupler", "Coupler Actual Reg"),
    ("cycle", "Cycle Time Reg"),
    ("illum_amp", "Illumination Amp Reg"), ("illum_volt", "Illumination Volt Reg"),
    ("illum_status", "Illumination Status Reg", "1=OK / 2=NG / 0=gray"),
    ("pcb_volt", "PCB Voltage Reg"), ("pcb_status", "PCB Status Reg",
                                      "1=OK / 2=NG / 0=gray"),
]


class SettingsScreen:
    def __init__(self, parent, auth, data_manager, db, model_codes, on_close,
                 mode="params", start_model=None):
        self.parent = parent
        self.auth = auth
        self.dm = data_manager
        self.db = db
        self.model_codes = model_codes
        self.on_close = on_close
        self.mode = mode
        self.frame = tk.Frame(parent, bg=BG)
        self.current_model = None
        self.definition = None
        self._field_vars = {}
        self._model_list_sel = None
        self._build_ui()
        if self.mode == "plcmap":
            # PLC mapping is COMMON for all screens and all models
            self._load_global_map()
            self._render_plcmap()
        else:
            self._load_model(start_model or (model_codes[0] if model_codes else None))

    # ------------------------------------------------ common UI
    def _build_ui(self):
        head = tk.Frame(self.frame, bg=TITLE_BG, height=52)
        head.pack(fill="x")
        head.pack_propagate(False)
        title = ("PLC Address Mapping" if self.mode == "plcmap"
                 else "SETTING")
        # logo placeholder (left)
        logo = tk.Label(head, text="UNO MINDA", bg="#F2F5FA", fg="#C0392B",
                        font=("Segoe UI", 12, "bold"), padx=10, pady=4,
                        relief="flat")
        logo.pack(side="left", padx=10, pady=6)
        tk.Label(head, text=" DRIVING THE NEW", bg="#F2F5FA", fg="#7F8C9A",
                 font=("Segoe UI", 6, "bold")).pack(side="left")
        # centered title
        tk.Label(head, text=title, bg=TITLE_BG, fg=FG,
                 font=("Segoe UI", 20, "bold")).pack(expand=True)
        tk.Button(head, text="HOME", bg=ACCENT, fg=BG,
                  font=("Segoe UI", 10, "bold"), relief="flat", cursor="hand2",
                  command=self.on_close).pack(side="right", padx=12, ipady=3,
                                              ipadx=14)

        body = tk.Frame(self.frame, bg=BG)
        body.pack(fill="both", expand=True, padx=6, pady=6)

        # right side: Recipe panel (name, data record list, entry table, actions)
        right = tk.Frame(body, bg=PANEL, bd=2, relief="groove", width=340, padx=8, pady=8)
        self.right_panel = right
        right.pack(side="right", fill="y", padx=(6, 0))
        right.pack_propagate(False)

        tk.Label(right, text="Recipe Name", bg=PANEL, fg=GRAY,
                 font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x")
        self.model_name_var = tk.StringVar()
        tk.Entry(right, textvariable=self.model_name_var, bg=FIELD_BG, fg=YELLOW,
                 font=("Segoe UI", 11, "bold"), state="readonly",
                 relief="flat", bd=0).pack(fill="x", pady=(2, 6))

        tk.Label(right, text="Data Record Name", bg=PANEL, fg=GRAY,
                 font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x")
        self.model_list = tk.Listbox(right, bg=FIELD_BG, fg=FG, font=("Segoe UI", 10),
                                      height=10, selectbackground=TITLE_BG,
                                      selectforeground=FG, relief="flat", bd=0,
                                      exportselection=False)
        self.model_list.pack(fill="x", pady=(2, 2))
        for m in self.model_codes:
            self.model_list.insert("end", m)
        self.model_list.bind("<<ListboxSelect>>", self._on_model_select)
        self.model_list.bind("<Double-Button-1>", self._on_model_double)

        tk.Label(right, text="Click a record to load its recipe",
                 bg=PANEL, fg=GRAY, font=("Segoe UI", 8)).pack(fill="x", pady=(2, 0))

        # action buttons: New / Delete / Export / Import
        ab = tk.Frame(right, bg=PANEL)
        ab.pack(fill="x", pady=(8, 0))
        tk.Button(ab, text="New Recipe", bg=GREEN, fg=BG, font=("Segoe UI", 9, "bold"),
                  relief="flat", cursor="hand2", command=self._new_recipe).pack(
            side="left", fill="x", expand=True, padx=(0, 3), ipady=4)
        tk.Button(ab, text="Delete", bg=RED, fg=FG, font=("Segoe UI", 9, "bold"),
                  relief="flat", cursor="hand2", command=self._delete_recipe).pack(
            side="left", fill="x", expand=True, padx=3, ipady=4)
        ab2 = tk.Frame(right, bg=PANEL)
        ab2.pack(fill="x", pady=(4, 0))
        tk.Button(ab2, text="Export Excel", bg=CARD, fg=FG, font=("Segoe UI", 9),
                  relief="flat", cursor="hand2", command=self._export_excel).pack(
            side="left", fill="x", expand=True, padx=(0, 3), ipady=4)
        tk.Button(ab2, text="Import Excel", bg=CARD, fg=FG, font=("Segoe UI", 9),
                  relief="flat", cursor="hand2", command=self._import_excel).pack(
            side="left", fill="x", expand=True, padx=3, ipady=4)
        if self.mode == "plcmap":
            # the PLC mapping is COMMON for all screens and all models -
            # no recipe panel (New/Delete/Export/Import) on this screen
            right.pack_forget()

        # left: scrollable content. The content frame is forced to the
        # canvas width so wide module grids never clip columns off-screen
        # (vertical scrolling only).
        canvas = tk.Canvas(body, bg=BG, highlightthickness=0)
        sb = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
        self.content = tk.Frame(canvas, bg=BG)
        self.content.bind("<Configure>", lambda e: canvas.configure(
            scrollregion=canvas.bbox("all")))
        win = canvas.create_window((0, 0), window=self.content, anchor="nw")
        canvas.bind("<Configure>", lambda e: (
            canvas.itemconfigure(win, width=e.width),
            canvas.configure(scrollregion=canvas.bbox("all"))))
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        canvas.bind_all("<MouseWheel>",
                        lambda e: canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"))

        # bottom buttons
        btns = tk.Frame(self.frame, bg=BG)
        btns.pack(fill="x", padx=8, pady=(0, 8))
        btn_defs = [("Reset", self._reset, CARD),
                    ("Save", self._save, GREEN)]
        if self.mode != "plcmap":
            btn_defs.append(("Delete Row", self._delete_model, RED))
        for label, cmd, color in btn_defs:
            tk.Button(btns, text=label, width=12, bg=color, fg=FG,
                      font=("Segoe UI", 10, "bold"), relief="raised", bd=2,
                      cursor="hand2", command=cmd).pack(side="left", padx=4, ipady=3)
        tk.Label(btns, text="", bg=BG).pack(side="right")

        if self.mode == "plcmap":
            self._build_plcmap_content()
        else:
            self._build_params_content()

    # ------------------------------------------------ params mode
    def _build_params_content(self):
        c = self.content
        self._module_frames = []

        # recipe number - UNIQUE per recipe, entered by the user or assigned
        # automatically by the software (blank on save = auto)
        rn = tk.Frame(c, bg=PANEL)
        rn.pack(fill="x", padx=4, pady=(4, 2))
        tk.Label(rn, text="RECIPE NUMBER", bg=PANEL, fg=GRAY,
                 font=("Segoe UI", 9, "bold")).pack(side="left", padx=(8, 6))
        self._recipe_no_var = tk.StringVar()
        tk.Entry(rn, textvariable=self._recipe_no_var, bg=FIELD_BG, fg=YELLOW,
                 font=("Consolas", 13, "bold"), width=8, relief="flat",
                 bd=0).pack(side="left", ipady=2)
        tk.Label(rn, text="unique - entered by you, or auto by the software "
                          "(blank = auto)",
                 bg=PANEL, fg=GRAY, font=FONT_SMALL).pack(side="left", padx=8)

        # modules area: 3 columns of group frames
        mod_area = tk.Frame(c, bg=BG)
        mod_area.pack(fill="x", padx=4, pady=4)
        self.modules_grid = mod_area

        # right column extras (global + printer)
        extra = tk.Frame(c, bg=BG)
        extra.pack(fill="x", padx=4, pady=4)
        self.extra_frame = extra

        # counter settings (moved here from the removed Counter Setting screen)
        self._build_counters_panel()

        # bypasses
        self.bypass_frame = tk.LabelFrame(c, text=" Bypasses ", bg=PANEL, fg=ACCENT,
                                           font=("Segoe UI", 9, "bold"), bd=1)
        self.bypass_frame.pack(fill="x", padx=4, pady=6)

    def _render_modules(self):
        for w in self.modules_grid.winfo_children():
            w.destroy()
        self._field_vars.clear()
        self._bypass_btns = {}
        if not self.definition:
            return
        modules = self.definition.get("modules", [])
        g = self.definition.get("global", {})
        bypasses = self.definition.get("bypasses", {})
        # 2 columns: at 1080p each column is ~735px, wide enough for the
        # biggest panel (Navigation with 4 states + RESISTANCE row)
        cols = 2
        for c in range(cols):
            self.modules_grid.grid_columnconfigure(c, weight=1, uniform="mod")
        for mi, mod in enumerate(modules):
            r, cc = divmod(mi, cols)
            gf = tk.LabelFrame(self.modules_grid,
                                text=f" {mod.get('name','')} ",
                                bg=PANEL, fg=FG, font=("Segoe UI", 10, "bold"),
                                bd=1, padx=6, pady=4)
            gf.grid(row=r, column=cc, padx=4, pady=4, sticky="nsew")

            states = mod.get("states", [])
            has_res = any("res_min" in s for s in states)
            # BYPASS toggle button (top-left, like photo)
            bwrap = tk.Frame(gf, bg=PANEL)
            bwrap.grid(row=0, column=0, columnspan=20, sticky="w", pady=(0, 2))
            self._make_bypass_toggle(bwrap, f"module.{mi}.bypass",
                                     "BYPASS", bool(mod.get("bypass")))
            # Navigation (the only module with resistance): a second toggle
            # styled exactly like BYPASS - turns the resistance check on/off
            if has_res:
                self._make_bypass_toggle(
                    bwrap, f"module.{mi}.resistance_check",
                    "RESISTANCE CHECK",
                    bool(mod.get("resistance_check", True)))

            # measurement rows: CURRENT + MVD (+ RESISTANCE on navigation)
            rows = [("CURRENT", "cur"), ("MVD", "mvd")]
            if has_res:
                rows.append(("RESISTANCE", "res"))
            # column 0 spacer
            tk.Label(gf, text="", bg=PANEL).grid(row=1, column=0)
            # state name headers
            for si, st in enumerate(states):
                tk.Label(gf, text=st["name"], bg=PANEL, fg=ACCENT,
                         font=("Segoe UI", 8, "bold")).grid(row=1, column=si + 1,
                                                             padx=3, pady=(2, 0))
            # per-state Min & Max entries for each measurement row
            for ri, (label, suffix) in enumerate(rows):
                tk.Label(gf, text=label, bg=PANEL, fg=FG,
                         font=("Segoe UI", 8, "bold"), anchor="e").grid(
                    row=2 + ri, column=0, sticky="e", padx=2)
                for si, st in enumerate(states):
                    f = tk.Frame(gf, bg=PANEL)
                    f.grid(row=2 + ri, column=si + 1, padx=2, pady=1)
                    tk.Label(f, text="Min", bg=PANEL, fg=GRAY,
                             font=("Segoe UI", 6)).pack(side="left")
                    vmin = tk.StringVar(value=f"{st.get(suffix + '_min', 0):.3f}")
                    tk.Entry(f, textvariable=vmin, width=6, font=("Consolas", 8),
                             bg=FIELD_BG, fg=FG, justify="center",
                             relief="flat", bd=0).pack(side="left", padx=(1, 3))
                    tk.Label(f, text="Max", bg=PANEL, fg=GRAY,
                             font=("Segoe UI", 6)).pack(side="left")
                    vmax = tk.StringVar(value=f"{st.get(suffix + '_max', 0):.3f}")
                    tk.Entry(f, textvariable=vmax, width=6, font=("Consolas", 8),
                             bg=FIELD_BG, fg=FG, justify="center",
                             relief="flat", bd=0).pack(side="left")
                    self._field_vars[f"module.{mi}.state.{si}.{suffix}_min"] = vmin
                    self._field_vars[f"module.{mi}.state.{si}.{suffix}_max"] = vmax

            # offsets + test cycle row
            rowf = tk.Frame(gf, bg=PANEL)
            rowf.grid(row=2 + len(rows), column=0, columnspan=len(states) + 1,
                      sticky="w", pady=(4, 0))
            for lbl, key, wdt in [("MVD Offset", "voltage_offset", 6),
                                  ("Curr Offset", "current_offset", 6),
                                  ("Test Cycle", "test_cycle", 4)]:
                tk.Label(rowf, text=lbl, bg=PANEL, fg=FG,
                         font=("Segoe UI", 8)).pack(side="left")
                var = (tk.StringVar(value=str(mod.get(key, 0)))
                       if key == "test_cycle"
                       else tk.StringVar(value=f"{mod.get(key, 0):.3f}"))
                tk.Entry(rowf, textvariable=var, width=wdt, font=("Consolas", 8),
                         bg=FIELD_BG, fg=FG, justify="center", relief="flat",
                         bd=0).pack(side="left", padx=(2, 8))
                self._field_vars[f"module.{mi}.{key}"] = var
            if "resistance_off" in mod:
                tk.Label(rowf, text="Resistance Off", bg=PANEL, fg=FG,
                         font=("Segoe UI", 8)).pack(side="left")
                ro = tk.StringVar(value=f"{mod.get('resistance_off', 0):.1f}")
                tk.Entry(rowf, textvariable=ro, width=6, font=("Consolas", 8),
                         bg=FIELD_BG, fg=FG, justify="center", relief="flat",
                         bd=0).pack(side="left", padx=(2, 8))
                self._field_vars[f"module.{mi}.resistance_off"] = ro

        # ---- pseudo panels: Illumination + PCB Voltage (like photo) ----
        pseudo = [
            ("Illumination", "bypass.ILLumination Current ByPass",
             bool(bypasses.get("ILLumination Current ByPass", False)),
             [("global.illum_min", "Current Min", g.get("illum_min", 0)),
              ("global.illum_max", "Current Max", g.get("illum_max", 0)),
              ("global.illum_offset", "Current Offset", g.get("illum_offset", 0))]),
            ("PCB Voltage", "bypass.PCB Voltage ByPass",
             bool(bypasses.get("PCB Voltage ByPass", False)),
             [("global.pcb_volt_min", "Volt Min", g.get("pcb_volt_min", 0)),
              ("global.pcb_volt_max", "Volt Max", g.get("pcb_volt_max", 0)),
              ("global.pcb_volt_offset", "Volt Offset", g.get("pcb_volt_offset", 0))]),
        ]
        for pi, (title, bkey, bval, fields) in enumerate(pseudo):
            r, cc = divmod(len(modules) + pi, cols)
            gf = tk.LabelFrame(self.modules_grid, text=f" {title} ",
                               bg=PANEL, fg=FG, font=("Segoe UI", 10, "bold"),
                               bd=1, padx=6, pady=4)
            gf.grid(row=r, column=cc, padx=4, pady=4, sticky="nsew")
            bwrap = tk.Frame(gf, bg=PANEL)
            bwrap.pack(fill="x", pady=(0, 2))
            self._make_bypass_toggle(bwrap, bkey, "BYPASS", bval)
            for fkey, label, value in fields:
                row = tk.Frame(gf, bg=PANEL)
                row.pack(fill="x", pady=1)
                tk.Label(row, text=label, bg=PANEL, fg=FG,
                         font=("Segoe UI", 8), width=12, anchor="w").pack(
                    side="left")
                var = tk.StringVar(value=f"{value:.3f}")
                tk.Entry(row, textvariable=var, width=6, font=("Consolas", 8),
                         bg=FIELD_BG, fg=FG, justify="center", relief="flat",
                         bd=0).pack(side="left")
                self._field_vars[fkey] = var

        self._render_extra()

    def _make_bypass_toggle(self, parent, key, label, value):
        """Bypass as a select/tick button that turns green when ON. Several
        buttons can share one key (e.g. the Illumination bypass appears on
        its panel and in the bypass list); they share one variable and
        repaint together. No fixed width - the button sizes to its text."""
        var = self._field_vars.get(key)
        if var is None:
            var = tk.BooleanVar(value=bool(value))
            self._field_vars[key] = var
        btn = tk.Button(parent, text=label, font=("Segoe UI", 8, "bold"),
                        relief="flat", bd=0, cursor="hand2",
                        command=lambda: self._toggle_bypass(key))
        btn.pack(side="left", padx=(0, 4), ipady=2)
        self._bypass_btns.setdefault(key, []).append((btn, var))
        self._paint_bypass(btn, var.get())
        return btn

    def _paint_bypass(self, btn, on):
        if on:
            btn.config(bg=GREEN, fg=BG, activebackground=GREEN, activeforeground=BG)
        else:
            btn.config(bg="#31445C", fg=FG, activebackground=ACCENT,
                       activeforeground=BG)

    def _toggle_bypass(self, key):
        entries = self._bypass_btns.get(key) or []
        if not entries:
            return
        var = entries[0][1]
        var.set(not var.get())
        for btn, _ in entries:
            self._paint_bypass(btn, var.get())

    def _render_extra(self):
        for w in self.extra_frame.winfo_children():
            w.destroy()
        if not self.definition:
            return
        g = self.definition.get("global", {})
        pr = self.definition.get("printer", {})

        left = tk.Frame(self.extra_frame, bg=BG)
        left.pack(side="left", fill="x", expand=True, padx=(0, 6))
        gf = tk.LabelFrame(left, text=" Global Test Parameters ", bg=PANEL, fg=FG,
                            font=("Segoe UI", 9, "bold"), bd=1, padx=8, pady=6)
        gf.pack(fill="x")
        # left column: timing params (illum/pcb limits live on their own
        # Illumination / PCB Voltage panels in the modules grid)
        left_fields = [("debounce", "Debounce Time"), ("hold", "Hold Time"),
                       ("check_time", "Curr/MVD Check Time"),
                       ("dot_mark", "Dot Mark Time")]
        for i, (key, label) in enumerate(left_fields):
            row = tk.Frame(gf, bg=PANEL)
            row.pack(fill="x", pady=1)
            tk.Label(row, text=label, bg=PANEL, fg=FG, font=("Segoe UI", 9),
                     width=22, anchor="w").pack(side="left")
            var = tk.StringVar(value=f"{g.get(key, 0):.3f}")
            tk.Entry(row, textvariable=var, width=8, font=("Consolas", 9),
                     bg=FIELD_BG, fg=FG, justify="center", relief="flat", bd=0).pack(side="left")
            self._field_vars[f"global.{key}"] = var

        right = tk.Frame(self.extra_frame, bg=BG)
        right.pack(side="left", fill="x", expand=True)
        # Camera Settings: one group - per camera Angle + Position + select
        caf = tk.LabelFrame(right, text=" Camera Settings ", bg=PANEL, fg=FG,
                            font=("Segoe UI", 9, "bold"), bd=1, padx=8, pady=6)
        caf.pack(fill="x")
        for i in (1, 2, 3):
            row = tk.Frame(caf, bg=PANEL)
            row.pack(fill="x", pady=1)
            tk.Label(row, text=f"Camera {i}", bg=PANEL, fg=FG,
                     font=("Segoe UI", 9, "bold"), width=8, anchor="w").pack(
                side="left")
            tk.Label(row, text="Angle", bg=PANEL, fg=GRAY,
                     font=("Segoe UI", 8)).pack(side="left")
            avar = tk.StringVar(value=f"{g.get('cam%d_angle' % i, 0):.2f}")
            tk.Entry(row, textvariable=avar, width=6, font=("Consolas", 9),
                     bg=FIELD_BG, fg=FG, justify="center", relief="flat",
                     bd=0).pack(side="left", padx=(2, 10))
            self._field_vars[f"global.cam{i}_angle"] = avar
            tk.Label(row, text="Position", bg=PANEL, fg=GRAY,
                     font=("Segoe UI", 8)).pack(side="left")
            # camera position is an INTEGER (no decimals)
            pvar = tk.StringVar(value=f"{g.get('cam%d_pos' % i, 0):.0f}")
            tk.Entry(row, textvariable=pvar, width=6, font=("Consolas", 9),
                     bg=FIELD_BG, fg=FG, justify="center", relief="flat",
                     bd=0).pack(side="left", padx=(2, 10))
            self._field_vars[f"global.cam{i}_pos"] = pvar
            tk.Button(row, text=f"SELECT CAM {i}", bg="#31445C", fg=FG,
                      relief="flat", font=("Segoe UI", 8, "bold"),
                      cursor="hand2").pack(side="left", padx=(4, 0), ipady=2)

        # Testing / Marking Angle panel
        angf = tk.LabelFrame(right, text=" Testing / Marking Angle ", bg=PANEL,
                             fg=FG, font=("Segoe UI", 9, "bold"), bd=1,
                             padx=8, pady=6)
        angf.pack(fill="x", pady=(6, 0))
        for key, label in [("testing_angle", "Testing Angle"),
                           ("marking_angle", "Marking Angle")]:
            row = tk.Frame(angf, bg=PANEL)
            row.pack(fill="x", pady=1)
            tk.Label(row, text=label, bg=PANEL, fg=FG, font=("Segoe UI", 9),
                     width=18, anchor="w").pack(side="left")
            var = tk.StringVar(value=f"{g.get(key, 0):.2f}")
            tk.Entry(row, textvariable=var, width=8, font=("Consolas", 9),
                     bg=FIELD_BG, fg=FG, justify="center", relief="flat",
                     bd=0).pack(side="left")
            self._field_vars[f"global.{key}"] = var

        # action buttons (camera selects moved into Camera Settings above)
        actf = tk.LabelFrame(right, text=" Actions ", bg=PANEL, fg=FG,
                              font=("Segoe UI", 9, "bold"), bd=1, padx=8, pady=6)
        actf.pack(fill="x", pady=(6, 0))
        for label in ("MOTOR HOMING",):
            tk.Button(actf, text=label, bg="#31445C", fg=FG, relief="flat",
                      font=("Segoe UI", 8, "bold"), cursor="hand2").pack(
                fill="x", pady=1, ipady=2)

        pf = tk.LabelFrame(right, text=" Printer Detail ", bg=PANEL, fg=FG,
                            font=("Segoe UI", 9, "bold"), bd=1, padx=8, pady=6)
        pf.pack(fill="x", pady=(6, 0))
        pr_fields = [("qr_part", "QR Cust. Part No"), ("out_part", "Out Cust Part No"),
                     ("index_rev", "Index Rev. No"), ("supplier", "Supplier Code"),
                     ("bal_part", "Bal Part No")]
        for i, (key, label) in enumerate(pr_fields):
            row = tk.Frame(pf, bg=PANEL)
            row.pack(fill="x", pady=1)
            tk.Label(row, text=label, bg=PANEL, fg=FG, font=("Segoe UI", 9),
                     width=16, anchor="w").pack(side="left")
            var = tk.StringVar(value=str(pr.get(key, "")))
            tk.Entry(row, textvariable=var, font=("Consolas", 9),
                     bg=FIELD_BG, fg=FG, relief="flat", bd=0).pack(side="left", fill="x",
                                                               expand=True)
            self._field_vars[f"printer.{key}"] = var

        # model info
        mf = tk.LabelFrame(right, text=" Model Info ", bg=PANEL, fg=FG,
                            font=("Segoe UI", 9, "bold"), bd=1, padx=8, pady=6)
        mf.pack(fill="x", pady=(6, 0))
        for i, (key, label) in enumerate([("model_name", "Model Desc"),
                                          ("model_no", "Model No"),
                                          ("barcode_type", "Barcode Type")]):
            row = tk.Frame(mf, bg=PANEL)
            row.pack(fill="x", pady=1)
            tk.Label(row, text=label, bg=PANEL, fg=FG, font=("Segoe UI", 9),
                     width=16, anchor="w").pack(side="left")
            var = tk.StringVar(value=str(self.definition.get(key, "")))
            tk.Entry(row, textvariable=var, font=("Consolas", 9),
                     bg=FIELD_BG, fg=FG, relief="flat", bd=0).pack(side="left", fill="x",
                                                               expand=True)
            self._field_vars[f"info.{key}"] = var

        self._render_bypasses()

    def _render_bypasses(self):
        for w in self.bypass_frame.winfo_children():
            w.destroy()
        if not self.definition:
            return
        # reset bypass button registry (rebuilt on each render)
        self._bypass_btns = getattr(self, "_bypass_btns", {})
        bypasses = self.definition.get("bypasses", {})
        self.bypass_frame.config(text=" Bypasses (click to toggle) ")
        # single column like the photo's bypass buttons - each button is
        # sized to its full text so nothing is cut off
        wrap = tk.Frame(self.bypass_frame, bg=PANEL)
        wrap.pack(fill="x")
        for name, val in bypasses.items():
            cell = tk.Frame(wrap, bg=PANEL)
            cell.pack(fill="x", pady=1)
            self._make_bypass_toggle(cell, f"bypass.{name}", name.upper(),
                                     bool(val))

    def _refresh_recipe_table(self):
        """Fill the Entry Name / Value table from the current definition."""
        if not hasattr(self, "recipe_table"):
            return
        for iid in self.recipe_table.get_children():
            self.recipe_table.delete(iid)
        if not self.definition:
            return
        for key, label, value in flatten_definition(self.definition):
            self.recipe_table.insert("", "end", values=(label, value))

    # ------------------------------------------------ counters panel (params)
    def _build_counters_panel(self):
        c = self.content
        box = tk.LabelFrame(c, text=" Counters ", bg=PANEL, fg=FG,
                             font=("Segoe UI", 11, "bold"), bd=1, padx=16, pady=12)
        box.pack(fill="x", padx=8, pady=8)

        counter_defs = [
            ("prod", "Production Counter", False, True, True),
            ("batch", "Batch Counter", True, True, True),
            ("coupler", "Coupler Counter", True, True, True),
            ("ok", "OK Counter", False, True, True),
            ("ng", "NG Counter", False, True, True),
            ("target", "Target Counter", False, False, True),
            ("line_speed", "Line Speed (Qty per hour)", True, True, False),
        ]
        self._counter_widgets = {}
        for i, (cid, label, has_preset, has_set, has_reset) in enumerate(counter_defs):
            row = tk.Frame(box, bg=PANEL)
            row.pack(fill="x", pady=5)
            tk.Label(row, text=label, bg=PANEL, fg=FG, font=("Segoe UI", 11, "bold"),
                     width=26, anchor="w").pack(side="left")

            if has_preset:
                pv = tk.StringVar()
                ent = tk.Entry(row, textvariable=pv, width=9, font=("Consolas", 11),
                               bg=FIELD_BG, fg=FG, justify="center", relief="flat", bd=0)
                ent.pack(side="left", padx=4)
                tk.Button(row, text="SAVE", width=6, bg=CARD, fg=FG,
                          font=("Segoe UI", 9, "bold"), relief="raised", bd=1,
                          command=lambda k=cid: self._save_preset(k)).pack(side="left",
                                                                            padx=2)
                self._counter_widgets[f"{cid}_preset"] = pv

            cv = tk.StringVar(value="0")
            tk.Entry(row, textvariable=cv, width=9, font=("Consolas", 11),
                     bg=FIELD_BG, fg=FG, justify="center", relief="flat", bd=0).pack(
                side="left", padx=(14, 4))
            self._counter_widgets[f"{cid}_value"] = cv

            if has_set:
                tk.Button(row, text="SET", width=6, bg=CARD, fg=FG,
                          font=("Segoe UI", 9, "bold"), relief="raised", bd=1,
                          command=lambda k=cid: self._set_counter(k)).pack(side="left",
                                                                            padx=2)
            if has_reset:
                tk.Button(row, text="RESET", width=7, bg=CARD, fg=FG,
                          font=("Segoe UI", 9, "bold"), relief="raised", bd=1,
                          command=lambda k=cid: self._reset_counter(k)).pack(side="left",
                                                                              padx=2)

        self._refresh_counters()

    def _refresh_counters(self):
        if not self.current_model or not getattr(self, "_counter_widgets", None):
            return
        vals = self.db.get_counter_values(self.current_model)
        defs = self.definition.get("counters", {}) if self.definition else {}
        for cid in ("prod", "batch", "coupler", "ok", "ng", "target", "line_speed"):
            if f"{cid}_value" in self._counter_widgets:
                v = vals.get(cid, {}).get("value", 0)
                self._counter_widgets[f"{cid}_value"].set(str(int(v)))
            if f"{cid}_preset" in self._counter_widgets:
                p = vals.get(cid, {}).get("preset",
                                          defs.get(f"{cid}_preset",
                                                   defs.get(cid, 0)) or 0)
                self._counter_widgets[f"{cid}_preset"].set(str(int(p)))

    def _save_preset(self, cid):
        try:
            val = float(self._counter_widgets[f"{cid}_preset"].get())
        except Exception:
            messagebox.showwarning("Invalid", "Enter a number")
            return
        self.db.set_counter(self.current_model, cid, preset=val)
        messagebox.showinfo("Saved", f"{cid} preset = {val}")

    def _set_counter(self, cid):
        try:
            val = float(self._counter_widgets[f"{cid}_value"].get())
        except Exception:
            messagebox.showwarning("Invalid", "Enter a number")
            return
        self.db.set_counter(self.current_model, cid, value=val)
        pm = (self.definition or {}).get("plc_map", {})
        if self.dm.connected() and cid in pm:
            self.dm.write_reg(pm[cid], int(val))
        self._refresh_counters()

    def _reset_counter(self, cid):
        self.db.set_counter(self.current_model, cid, value=0)
        pm = (self.definition or {}).get("plc_map", {})
        if self.dm.connected() and cid in pm:
            self.dm.write_reg(pm[cid], 0)
        self._refresh_counters()

    # ------------------------------------------------ plcmap mode
    def _build_plcmap_content(self):
        c = self.content
        for child in c.winfo_children():     # rebuild from scratch
            child.destroy()
        # dark combobox style for Data Type / Access dropdowns
        st = ttk.Style(c)
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        st.configure("Map.TCombobox", fieldbackground=FIELD_BG,
                     background=CARD, foreground=FG, arrowcolor=FG)
        st.map("Map.TCombobox",
               fieldbackground=[("readonly", FIELD_BG)],
               foreground=[("readonly", FG)])
        self._plc_widgets = {}      # fkey -> address StringVar
        self._meta_widgets = {}     # fkey -> (Data Type Var, Access Var)
        self._custom_rows = []      # user-defined rows (add / edit / remove)
        meta = (self.definition or {}).get("addr_meta", {})

        # toolbar: add user-defined addresses + guidance
        tb = tk.Frame(c, bg=BG)
        tb.pack(fill="x", padx=4, pady=(4, 2))
        tk.Button(tb, text="+  ADD ADDRESS", bg=ACCENT, fg=BG,
                  font=("Segoe UI", 9, "bold"), relief="flat", cursor="hand2",
                  command=self._add_custom_row).pack(side="left")
        tk.Label(tb,
                 text="Edit any address, its Data Type and Access, then press "
                      "Save (bottom).  + ADD ADDRESS appends your own memory "
                      "bits / registers — ✕ removes them.",
                 bg=BG, fg=GRAY, font=("Segoe UI", 8)).pack(side="left", padx=10)

        # column captions (like the PLC recipe editor photo)
        cap = tk.Frame(c, bg=BG)
        cap.pack(fill="x", padx=4)
        for text, w in [("No.", 3), ("Name", 27), ("Address", 8),
                        ("Data Type", 13), ("Pts", 4), ("Dec./Chars", 8),
                        ("Access", 12)]:
            tk.Label(cap, text=text, bg=BG, fg=ACCENT,
                     font=("Segoe UI", 8, "bold"), width=w,
                     anchor="w").pack(side="left", padx=(6, 4))

        # ---- global registers ----
        self._group_band(c, "GLOBAL REGISTERS — counters / flags / "
                            "illumination / PCB")
        gf = tk.Frame(c, bg=PANEL)
        gf.pack(fill="x", padx=4, pady=2)
        pm = (self.definition or {}).get("plc_map", {})
        for gi, item in enumerate(GLOBAL_REGS):
            key, label = item[0], item[1]
            hint = item[2] if len(item) > 2 else ""
            self._map_row(gf, f"plcmap.{key}", label, pm.get(key, ""),
                          hint=hint, defaults=GLOBAL_TYPES.get(key),
                          meta=meta, no=gi + 1)

        # ---- per module / per state registers ----
        self._group_band(c, "PER-CONTACT REGISTERS — memory bit (coil) + "
                            "measured A / V / R")
        for mi, mod in enumerate((self.definition or {}).get("modules", [])):
            mf = tk.Frame(c, bg=PANEL)
            mf.pack(fill="x", padx=4, pady=2)
            tk.Label(mf, text=mod.get("name", f"Module {mi + 1}").upper(),
                     bg=HEADER, fg=FG, font=("Segoe UI", 9, "bold"),
                     anchor="w").pack(fill="x", pady=(1, 2))
            no = 1   # per-module row counter (column No.)
            # module NAME block register (colors the header on Testing)
            self._map_row(mf, f"module.{mi}.status_reg",
                          "Header Reg (name block)", mod.get("status_reg", ""),
                          hint="0 gray / 1 yellow / 2 green / 3 red",
                          defaults=FIELD_TYPES["status_reg"], meta=meta,
                          no=no)
            # Navigation (the only module with resistance): its check flag
            if any("res_min" in s for s in mod.get("states", [])):
                no += 1
                self._map_row(mf, f"module.{mi}.res_check_reg",
                              "Resistance Check",
                              mod.get("res_check_reg", ""),
                              hint="1 = check enabled / 0 = skipped",
                              defaults=FIELD_TYPES["res_check_reg"],
                              meta=meta, no=no)
            for si, st in enumerate(mod.get("states", [])):
                sname = st.get("name", f"S{si}")
                for field, fname in (("coil", "Coil (memory bit)"),
                                     ("amp_reg", "Mesured Amp Reg"),
                                     ("volt_reg", "Mesured Volt Reg"),
                                     ("res_reg", "Mesured Res Reg"),
                                     ("status_reg", "CHECK REG")):
                    no += 1
                    self._map_row(mf, f"module.{mi}.state.{si}.{field}",
                                  f"{sname} — {fname}", st.get(field, ""),
                                  defaults=FIELD_TYPES.get(field), meta=meta,
                                  no=no,
                                  # a coil is a memory bit - whatever an
                                  # old save stored (INT / DINT / BIN..)
                                  legacy_fix=({"INT": "MEMORY BIT",
                                               "DINT": "MEMORY BIT",
                                               "SIGNED BIN16": "MEMORY BIT",
                                               "UNSIGNED BIN16": "MEMORY BIT",
                                               "SIGNED BIN32": "MEMORY BIT",
                                               "UNSIGNED BIN32": "MEMORY BIT"}
                                              if field == "coil" else None))

        # ---- user-defined addresses (add / edit / remove) ----
        self._group_band(c, "USER DEFINED ADDRESSES — added by you "
                            "(any memory bit / data register)")
        self._custom_group = tk.Frame(c, bg=PANEL)
        self._custom_group.pack(fill="x", padx=4, pady=2)
        for cr in (self.definition or {}).get("custom_map", []):
            self._add_custom_row(cr.get("name", ""), str(cr.get("addr", "")),
                                 norm_type(cr.get("type", "SIGNED BIN16")),
                                 cr.get("access", "READ ONLY"),
                                 cr.get("dec", ""), cr.get("chars", ""))

        tk.Label(c,
                 text="Data Type: MEMORY BIT = coil; SIGNED / UNSIGNED BIN16 "
                      "= 16-bit integer (1 register); SIGNED / UNSIGNED "
                      "BIN32 = 32-bit integer (2 registers); FLOAT = 32-bit "
                      "real (2 registers, Dec. = decimal points); SCALED INT "
                      "= integer scaled by the decimal point; STRING = "
                      "2 characters per data register (Chars = total "
                      "characters, e.g. 10 chars = 5 registers).  "
                      "Pts = registers the tag occupies.  "
                      "Access: EDITABLE = the app may write this address, "
                      "READ ONLY = status / measurements.  "
                      "Header Reg = module NAME block (raw 0/1/2/3 → "
                      "gray/yellow/green/red).  Coil = contact memory bit "
                      "(small box 0 faint gray / 1 blue; yellow strip only "
                      "behind it, measured rows stay dark gray).  "
                      "Result Reg = whole-test OK/NG lamp (0 gray, 1 green "
                      "OK, 2 red NG).  CHECK REG = check contact bit "
                      "(big check box 0 dark gray / 1 yellow).  "
                      "Resistance Check = Navigation module resistance-test "
                      "flag (same button on Setting screen; memory bit, "
                      "1 = check enabled / 0 = skipped).  "
                      "Addresses are shown on the Testing screen "
                      "only for the developer role.",
                 bg=BG, fg=GRAY, font=("Segoe UI", 8), anchor="w",
                 wraplength=760, justify="left").pack(
            fill="x", padx=4, pady=(6, 2))

    def _group_band(self, c, text):
        tk.Label(c, text=f"  {text} ", bg=HEADER, fg=ACCENT,
                 font=("Segoe UI", 9, "bold"), anchor="w").pack(
            fill="x", padx=4, pady=(6, 1))

    def _map_row(self, parent, fkey, name, value, hint="", defaults=None,
                 meta=None, no=0, legacy_fix=None):
        """One address row (as in the PLC recipe editor photo):
        No | Name | Address | Data Type | Pts | Dec./Chars | Access [| hint]
        Dec. shows for FLOAT / SCALED INT, Chars for STRING (2 chars per
        data register); Pts = registers occupied (auto)."""
        row = tk.Frame(parent, bg=PANEL)
        row.pack(fill="x", pady=1)
        tk.Label(row, text=str(no) if no else "", bg=PANEL, fg=GRAY,
                 font=("Segoe UI", 8), width=3, anchor="e").pack(
            side="left", padx=(2, 2))
        tk.Label(row, text=name, bg=PANEL, fg=FG, font=("Segoe UI", 9),
                 anchor="w", width=27).pack(side="left", padx=(6, 4))
        var = tk.StringVar(value=str(value))
        tk.Entry(row, textvariable=var, width=6, font=("Consolas", 9),
                 bg=FIELD_BG, fg=YELLOW, justify="center",
                 relief="flat", bd=0).pack(side="left", padx=(0, 8))
        self._plc_widgets[fkey] = var
        saved = (meta or {}).get(fkey) or {}
        d_t, d_a = defaults or ("SIGNED BIN16", "READ ONLY")
        raw_t = str(saved.get("type", "")).strip().upper()
        if legacy_fix and raw_t in legacy_fix:
            raw_t = legacy_fix[raw_t]   # e.g. old "INT" on a coil
        tv = tk.StringVar(value=norm_type(raw_t or d_t))
        ttk.Combobox(row, textvariable=tv, values=TYPE_OPTS, width=12,
                     state="readonly", font=("Segoe UI", 8),
                     style="Map.TCombobox").pack(side="left", padx=(0, 4))
        # Pts = registers occupied (auto-computed)
        ptxt = tk.StringVar()
        tk.Label(row, textvariable=ptxt, bg=PANEL, fg=ACCENT,
                 font=("Consolas", 8, "bold"), width=3, anchor="e").pack(
            side="left", padx=(0, 6))
        # Decimal Point (FLOAT / SCALED INT) or Chars (STRING)
        xl = tk.Label(row, text="", bg=PANEL, fg=GRAY,
                      font=("Segoe UI", 8))
        xl.pack(side="left")
        xv = tk.StringVar(value=str(saved.get("dec",
                                              saved.get("chars", ""))))
        xe = tk.Entry(row, textvariable=xv, width=4, font=("Consolas", 9),
                      bg=FIELD_BG, fg=YELLOW, justify="center",
                      relief="flat", bd=0)
        xe.pack(side="left", padx=(2, 6))
        av = tk.StringVar(value=saved.get("access", d_a))
        ttk.Combobox(row, textvariable=av, values=ACCESS_OPTS, width=11,
                     state="readonly", font=("Segoe UI", 8),
                     style="Map.TCombobox").pack(side="left", padx=(0, 6))
        # (Data Type Var, Access Var, Dec/Chars Var, extra Label, Pts Var)
        self._meta_widgets[fkey] = (tv, av, xv, xl, ptxt)

        def refresh(*_):
            t = norm_type(tv.get())
            if t in DECIMAL_TYPES:
                xl.config(text="Dec.")
                xe.config(state="normal")
                if not xv.get().strip():
                    xv.set("2")
            elif t == "STRING":
                xl.config(text="Chars")
                xe.config(state="normal")
                if not xv.get().strip():
                    xv.set("10")
            else:
                xl.config(text="")
                xe.config(state="disabled")
                if xv.get().strip():
                    xv.set("")
            ptxt.set(str(type_points(t, xv.get())))

        tv.trace_add("write", refresh)
        xv.trace_add("write", refresh)
        refresh()
        if hint:
            tk.Label(row, text=hint, bg=PANEL, fg=GRAY,
                     font=("Segoe UI", 7), anchor="w").pack(
                side="left", padx=4)

    def _add_custom_row(self, name="", addr="", typ="SIGNED BIN16",
                        acc="READ ONLY", dec="", chars=""):
        """User-defined address row (add / edit / remove)."""
        row = tk.Frame(self._custom_group, bg=PANEL)
        row.pack(fill="x", pady=1)
        nolbl = tk.Label(row, text="", bg=PANEL, fg=GRAY,
                         font=("Segoe UI", 8), width=3, anchor="e")
        nolbl.pack(side="left", padx=(2, 2))
        nv = tk.StringVar(value=name)
        tk.Entry(row, textvariable=nv, font=("Segoe UI", 9), bg=FIELD_BG,
                 fg=FG, relief="flat", bd=0, width=27).pack(
            side="left", padx=(6, 4), ipady=1)
        av = tk.StringVar(value=str(addr))
        tk.Entry(row, textvariable=av, width=6, font=("Consolas", 9),
                 bg=FIELD_BG, fg=YELLOW, justify="center",
                 relief="flat", bd=0).pack(side="left", padx=(0, 8))
        tv = tk.StringVar(value=norm_type(typ))
        ttk.Combobox(row, textvariable=tv, values=TYPE_OPTS, width=12,
                     state="readonly", font=("Segoe UI", 8),
                     style="Map.TCombobox").pack(side="left", padx=(0, 4))
        ptxt = tk.StringVar()
        tk.Label(row, textvariable=ptxt, bg=PANEL, fg=ACCENT,
                 font=("Consolas", 8, "bold"), width=3, anchor="e").pack(
            side="left", padx=(0, 6))
        xl = tk.Label(row, text="", bg=PANEL, fg=GRAY,
                      font=("Segoe UI", 8))
        xl.pack(side="left")
        xv = tk.StringVar(value=str(dec if dec not in (None, "")
                                    else (chars if chars not in (None, "")
                                          else "")))
        xe = tk.Entry(row, textvariable=xv, width=4, font=("Consolas", 9),
                      bg=FIELD_BG, fg=YELLOW, justify="center",
                      relief="flat", bd=0)
        xe.pack(side="left", padx=(2, 6))
        accv = tk.StringVar(value=acc)
        ttk.Combobox(row, textvariable=accv, values=ACCESS_OPTS, width=11,
                     state="readonly", font=("Segoe UI", 8),
                     style="Map.TCombobox").pack(side="left", padx=(0, 6))
        tk.Button(row, text="✕ REMOVE", bg=RED, fg=FG,
                  font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2",
                  command=lambda r=row: self._remove_custom_row(r)).pack(
            side="left", padx=(0, 6))

        def refresh(*_):
            t = norm_type(tv.get())
            if t in DECIMAL_TYPES:
                xl.config(text="Dec.")
                xe.config(state="normal")
                if not xv.get().strip():
                    xv.set("2")
            elif t == "STRING":
                xl.config(text="Chars")
                xe.config(state="normal")
                if not xv.get().strip():
                    xv.set("10")
            else:
                xl.config(text="")
                xe.config(state="disabled")
                if xv.get().strip():
                    xv.set("")
            ptxt.set(str(type_points(t, xv.get())))

        tv.trace_add("write", refresh)
        xv.trace_add("write", refresh)
        refresh()
        self._custom_rows.append({"frame": row, "no": nolbl, "name": nv,
                                  "addr": av, "typ": tv, "acc": accv,
                                  "extra": xv, "pts": ptxt})
        self._renumber_custom()

    def _renumber_custom(self):
        for i, r in enumerate(self._custom_rows):
            r["no"].config(text=str(i + 1))

    def _extra_meta(self, fkey, t, xv):
        """Decimal Point option (FLOAT / SCALED INT) or Number of Chars
        option (STRING - 2 chars per data register). Returns the dict to
        store, or None when the input is invalid."""
        if t in DECIMAL_TYPES:
            try:
                dec = int((xv.get() or "0").strip() or "0")
            except ValueError:
                messagebox.showwarning(
                    "Invalid",
                    f"{fkey}: decimal point '{xv.get()}' "
                    "is not a whole number")
                return None
            if not 0 <= dec <= 4:
                messagebox.showwarning("Invalid",
                                       f"{fkey}: decimal point must be 0-4")
                return None
            return {"dec": dec}
        if t == "STRING":
            try:
                chars = int((xv.get() or "0").strip() or "0")
            except ValueError:
                messagebox.showwarning(
                    "Invalid",
                    f"{fkey}: number of chars '{xv.get()}' "
                    "is not a whole number")
                return None
            if chars < 1 or chars > 200:
                messagebox.showwarning(
                    "Invalid",
                    f"{fkey}: number of chars must be 1-200 "
                    "(2 chars per data register)")
                return None
            return {"chars": chars}
        return {}

    def _remove_custom_row(self, frame):
        self._custom_rows = [r for r in self._custom_rows
                             if r["frame"] is not frame]
        frame.destroy()
        self._renumber_custom()

    def _render_plcmap(self):
        if self.mode != "plcmap":
            return
        self._build_plcmap_content()

    # ------------------------------------------------ model load/save
    def _on_model_select(self, event=None):
        """Single click on a Data Record loads that recipe immediately
        (the photo's Data Record dropdown switches instantly)."""
        sel = self.model_list.curselection()
        if not sel:
            return
        code = self.model_list.get(sel[0])
        self._model_list_sel = code
        if code != self.current_model:
            self._load_model(code)

    def _on_model_double(self, event=None):
        self._on_model_select()
        if self._model_list_sel:
            self._load_model(self._model_list_sel)

    def _load_model(self, model_code):
        if not model_code:
            return
        self.current_model = model_code
        self.model_name_var.set(model_code)
        for i in range(self.model_list.size()):
            if self.model_list.get(i) == model_code:
                self.model_list.selection_clear(0, "end")
                self.model_list.selection_set(i)
                break
        self.definition = self.dm.model_mgr.get_or_create(model_code)
        if self.mode == "params":
            # show this recipe's unique number
            self._recipe_no_var.set(str(self.definition.get("recipe_no", 0)))
        if self.mode == "plcmap":
            self._render_plcmap()
        else:
            self._render_modules()
        self._refresh_counters()   # counters panel (params mode) follows the model
        self._refresh_recipe_table()

    # ---------------- common (global) PLC map ----------------
    GLOBAL_MAP_KEY = "plc_map_global"

    @staticmethod
    def _fix_nav_order(modules) -> bool:
        """Navigation states in the standard single-column sequence
        OFF / UP / DOWN / LEFT / RIGHT (it used to be a cross layout in
        the order OFF, LEFT, RIGHT, UP, DOWN). The stored addresses stay
        with their POSITION, so the map keeps its address sequence and
        still matches every recipe after a push."""
        want = ["OFF", "UP", "DOWN", "LEFT", "RIGHT"]
        addr_fields = ("coil", "amp_reg", "volt_reg", "res_reg",
                       "status_reg")
        changed = False
        for mod in modules or []:
            states = mod.get("states", [])
            if len(states) != len(want):
                continue
            names = [str(s.get("name", "")).strip().upper()
                     for s in states]
            if names == want or sorted(names) != sorted(want):
                continue
            seq = [{f: s[f] for f in addr_fields if f in s}
                   for s in states]
            by_name = {str(s.get("name", "")).strip().upper(): s
                       for s in states}
            new = [by_name[n] for n in want]
            for s, addr in zip(new, seq):
                s.update(addr)
            mod["states"] = new
            changed = True
        if changed:
            logger.info("PLC map: navigation states reordered to "
                        + " / ".join(want))
        return changed

    def _load_global_map(self):
        """PLC mapping is COMMON for all screens and all models."""
        payload = None
        try:
            raw = self.db.get_config(self.GLOBAL_MAP_KEY) if self.db else None
            payload = json.loads(raw) if raw else None
        except Exception:
            payload = None
        if not isinstance(payload, dict):
            # first run: take the map from the first recipe, store it global
            code = self.model_codes[0] if self.model_codes else None
            base = (self.dm.model_mgr.get_or_create(code) if code else {}) or {}
            payload = {"plc_map": copy.deepcopy(base.get("plc_map", {})),
                       "addr_meta": copy.deepcopy(base.get("addr_meta", {})),
                       "custom_map": copy.deepcopy(base.get("custom_map", [])),
                       "modules": copy.deepcopy(base.get("modules", []))}
            try:
                self.db.set_config(self.GLOBAL_MAP_KEY, json.dumps(payload))
            except Exception:
                pass
        # Navigation rows follow the standard single-column sequence in the
        # common map too (addresses stay with their row, so the map keeps
        # matching the recipes - it is the single source of truth)
        if isinstance(payload, dict) and \
                self._fix_nav_order(payload.get("modules")):
            try:
                self.db.set_config(self.GLOBAL_MAP_KEY, json.dumps(payload))
            except Exception:
                pass
        self.current_model = None
        self.model_name_var.set("COMMON MAP (all models)")
        self.definition = payload

    def _reset(self):
        if self.mode == "plcmap":
            self._load_global_map()
            self._render_plcmap()
            return
        if self.current_model:
            self.definition = self.dm.model_mgr.get_or_create(self.current_model)
            if self.mode == "plcmap":
                self._render_plcmap()
            else:
                self._render_modules()
            self._refresh_counters()

    def _save(self):
        if not self.definition:
            return
        if self.mode != "plcmap" and not self.current_model:
            return
        if self.mode == "counters":
            for cid in ("batch", "coupler", "line_speed"):
                key = f"{cid}_preset"
                if key in self._counter_widgets:
                    try:
                        self.db.set_counter(self.current_model, cid,
                                            preset=float(self._counter_widgets[key].get()))
                    except Exception:
                        pass
            messagebox.showinfo("Saved", "Counter settings saved")
            return
        if self.mode == "plcmap":
            d = copy.deepcopy(self.definition)
            d["model_code"] = self.current_model  # ensure saving to the opened model
            pm = dict(d.get("plc_map", {}))
            for fkey, var in self._plc_widgets.items():
                parts = fkey.split(".")
                try:
                    raw = var.get().strip()
                    if raw == "":
                        continue
                    val = int(raw)
                    if parts[0] == "plcmap":
                        pm[parts[1]] = val
                    elif parts[0] == "module":
                        if len(parts) == 3:   # module.{mi}.<module field>
                            d["modules"][int(parts[1])][parts[2]] = val
                        else:                 # module.{mi}.state.{si}.{field}
                            d["modules"][int(parts[1])]["states"][int(parts[3])][parts[4]] = val
                except ValueError:
                    messagebox.showwarning("Invalid",
                                           f"{fkey}: '{var.get()}' is not a whole number")
                    return
            # per-address Data Type + Access (memory bit / BIN16 / BIN32 /
            # FLOAT / SCALED INT / STRING + Decimal Point or Chars option,
            # READ ONLY / EDITABLE)
            am = dict(d.get("addr_meta", {}))
            for fkey, mw in self._meta_widgets.items():
                t = norm_type(mw[0].get())
                extra = self._extra_meta(fkey, t, mw[2])
                if extra is None:
                    return
                am[fkey] = {"type": t, "access": mw[1].get()}
                am[fkey].update(extra)
            d["addr_meta"] = am
            # user-defined addresses (added / edited / removed rows)
            custom = []
            for i, r in enumerate(self._custom_rows):
                cname = r["name"].get().strip()
                raw = r["addr"].get().strip()
                if not cname and not raw:
                    continue
                try:
                    caddr = int(raw)
                except ValueError:
                    messagebox.showwarning(
                        "Invalid",
                        f"Address row {i + 1}: '{raw}' is not a whole number")
                    return
                ct = norm_type(r["typ"].get())
                cextra = self._extra_meta(f"Address row {i + 1}", ct,
                                          r["extra"])
                if cextra is None:
                    return
                centry = {"id": i, "name": cname, "addr": caddr,
                          "type": ct, "access": r["acc"].get()}
                centry.update(cextra)
                custom.append(centry)
            d["custom_map"] = custom
            d["plc_map"] = pm
            # ONE common map for all screens and all models:
            #  1) store it globally, 2) push the same addresses into every
            #  recipe so Testing/Manual use them for every model
            payload = {"plc_map": copy.deepcopy(pm),
                       "addr_meta": copy.deepcopy(d.get("addr_meta", {})),
                       "custom_map": copy.deepcopy(custom),
                       "modules": copy.deepcopy(d.get("modules", []))}
            ok = self.db.set_config(self.GLOBAL_MAP_KEY, json.dumps(payload))
            pushed = 0
            if ok:
                for code in list(self.model_codes):
                    md = self.dm.model_mgr.get_or_create(code)
                    if not md:
                        continue
                    md["plc_map"] = copy.deepcopy(pm)
                    md["addr_meta"] = copy.deepcopy(d.get("addr_meta", {}))
                    md["custom_map"] = copy.deepcopy(custom)
                    for mm, src in zip(md.get("modules", []),
                                       d.get("modules", [])):
                        for mfield in ("status_reg", "res_check_reg"):
                            if mfield in src:
                                mm[mfield] = src[mfield]
                        # states matched BY NAME - the list order can
                        # differ between map and recipe
                        src_by = {str(s.get("name", "")).strip().upper(): s
                                  for s in src.get("states", [])}
                        for ms in mm.get("states", []):
                            ss = src_by.get(
                                str(ms.get("name", "")).strip().upper())
                            if not ss:
                                continue
                            for f in ("coil", "amp_reg", "volt_reg",
                                      "res_reg", "status_reg"):
                                if f in ss:
                                    ms[f] = ss[f]
                    if self.dm.model_mgr.save_definition(md):
                        pushed += 1
            if ok:
                self.definition = d
                messagebox.showinfo(
                    "Saved",
                    f"PLC mapping saved - COMMON for all models "
                    f"(applied to {pushed} recipes)")
            else:
                messagebox.showerror("Error", "Could not save mapping")
            return

        d = copy.deepcopy(self.definition)
        d["model_code"] = self.current_model  # ensure saving to the opened model
        # recipe number: unique per recipe (user entered or auto by software)
        raw_rcp = self._recipe_no_var.get().strip()
        try:
            rno = int(raw_rcp) if raw_rcp else 0
        except ValueError:
            messagebox.showwarning(
                "Invalid", f"Recipe number '{raw_rcp}' is not a whole number")
            return
        if rno < 0:
            messagebox.showwarning("Invalid",
                                   "Recipe number cannot be negative")
            return
        owner = (self.dm.model_mgr.recipe_no_owner(rno, self.current_model)
                 if rno else None)
        if owner:
            messagebox.showwarning(
                "Not unique",
                f"Recipe number {rno} is already used by {owner} - "
                "choose another or leave blank for auto")
            return
        d["recipe_no"] = rno   # 0 -> the software assigns a free number
        ok = True
        for fkey, var in self._field_vars.items():
            parts = fkey.split(".")
            try:
                if parts[0] == "module":
                    mi = int(parts[1])
                    if parts[2] == "state":
                        si = int(parts[3])
                        field = parts[4]
                        d["modules"][mi]["states"][si][field] = float(var.get())
                    elif parts[2] == "bypass":
                        d["modules"][mi]["bypass"] = bool(var.get())
                    elif parts[2] == "resistance_check":
                        d["modules"][mi]["resistance_check"] = bool(var.get())
                    elif parts[2] == "test_cycle":
                        d["modules"][mi]["test_cycle"] = int(float(var.get()))
                    elif parts[2] in ("current_offset", "voltage_offset",
                                      "resistance_off"):
                        d["modules"][mi][parts[2]] = float(var.get())
                elif parts[0] == "global":
                    # camera positions are integers, everything else float
                    if parts[1].endswith("_pos"):
                        d["global"][parts[1]] = int(float(var.get()))
                    else:
                        d["global"][parts[1]] = float(var.get())
                elif parts[0] == "printer":
                    d["printer"][parts[1]] = var.get()
                elif parts[0] == "info":
                    d[parts[1]] = var.get()
                elif parts[0] == "bypass":
                    key = fkey[len("bypass."):]
                    d.setdefault("bypasses", {})[key] = bool(var.get())
            except Exception as e:
                logger.error(f"Save field {fkey}: {e}")
                ok = False
        if ok and self.dm.model_mgr.save_definition(d):
            self.definition = d
            self.dm.current_def = d
            self._recipe_no_var.set(str(d.get("recipe_no", 0)))
            messagebox.showinfo("Saved", f"Parameters saved for {self.current_model}")
        else:
            messagebox.showerror("Error", "Some fields could not be saved")

    def _delete_model(self):
        if self.mode == "counters":
            return
        if not self.current_model:
            return
        if not messagebox.askyesno("Delete Row",
                                   f"Delete definition of {self.current_model}?"):
            return
        self.db.delete_model_definition(self.current_model)
        self.dm.model_mgr._defs.pop(self.current_model, None)
        self.auth.delete_model(self.current_model)
        messagebox.showinfo("Deleted", f"{self.current_model} definition deleted")

    # ------------------------------------------------ recipe management
    def _new_recipe(self):
        """Create a new recipe (model). Optionally copy the currently-open one."""
        dlg = tk.Toplevel(self.frame)
        dlg.title("New Recipe")
        dlg.configure(bg=PANEL)
        dlg.geometry("360x220")
        dlg.transient(self.frame.winfo_toplevel())
        dlg.grab_set()

        tk.Label(dlg, text="New Recipe", bg=PANEL, fg=FG,
                 font=("Segoe UI", 13, "bold")).pack(pady=(10, 6))
        form = tk.Frame(dlg, bg=PANEL)
        form.pack(fill="x", padx=16)

        tk.Label(form, text="Model Code", bg=PANEL, fg=FG,
                 font=("Segoe UI", 9), anchor="w").grid(row=0, column=0, sticky="w",
                                                        pady=3)
        code_var = tk.StringVar()
        tk.Entry(form, textvariable=code_var, bg=FIELD_BG, fg=YELLOW,
                 font=("Consolas", 10), width=18, relief="flat", bd=0).grid(
            row=0, column=1, pady=3, padx=6)

        tk.Label(form, text="Model Name", bg=PANEL, fg=FG,
                 font=("Segoe UI", 9), anchor="w").grid(row=1, column=0, sticky="w",
                                                        pady=3)
        name_var = tk.StringVar()
        tk.Entry(form, textvariable=name_var, bg=FIELD_BG, fg=FG,
                 font=("Consolas", 10), width=18, relief="flat", bd=0).grid(
            row=1, column=1, pady=3, padx=6)

        copy_var = tk.BooleanVar(value=True)
        tk.Checkbutton(dlg, text="Copy settings from current recipe",
                       variable=copy_var, bg=PANEL, fg=ACCENT,
                       selectcolor=FIELD_BG, activebackground=PANEL,
                       font=("Segoe UI", 9)).pack(pady=(6, 0))

        def create():
            code = code_var.get().strip()
            if not code:
                messagebox.showwarning("Invalid", "Enter a model code", parent=dlg)
                return
            codes = self._all_codes()
            if code in codes:
                messagebox.showwarning("Exists", f"{code} already exists", parent=dlg)
                return
            name = name_var.get().strip() or code
            # register in models table
            self.auth.create_model(code, name, "")
            # build definition
            if copy_var.get() and self.definition:
                d = copy.deepcopy(self.definition)
                d["model_code"] = code
                d["model_name"] = name
                d["recipe_no"] = 0   # software assigns a new unique number
            else:
                d = self.dm.model_mgr.build_default(code, name)
            self.dm.model_mgr.save_definition(d)
            # assign to all users so it is selectable
            model_row = next((m for m in self.auth.get_all_models()
                              if m["model_code"] == code), None)
            if model_row:
                for u in self.auth.get_all_users():
                    self.auth.assign_model_to_user(u["id"], model_row["id"])
            self._reload_code_list(select=code)
            dlg.destroy()
            messagebox.showinfo("Created", f"Recipe {code} created")

        tk.Button(dlg, text="Create", bg=GREEN, fg=BG, font=("Segoe UI", 10, "bold"),
                  relief="flat", cursor="hand2", command=create).pack(
            fill="x", padx=16, pady=(12, 4), ipady=4)
        tk.Button(dlg, text="Cancel", bg=CARD, fg=FG, font=("Segoe UI", 9),
                  relief="flat", command=dlg.destroy).pack(fill="x", padx=16, ipady=2)

    def _delete_recipe(self):
        if not self.current_model:
            return
        if not messagebox.askyesno("Delete Recipe",
                                   f"Delete recipe {self.current_model}?"):
            return
        self.db.delete_model_definition(self.current_model)
        self.dm.model_mgr._defs.pop(self.current_model, None)
        self.auth.delete_model(self.current_model)
        codes = [c for c in self._all_codes() if c != self.current_model]
        if codes:
            self._reload_code_list(select=codes[0])
        messagebox.showinfo("Deleted", f"Recipe {self.current_model} deleted")

    def _export_excel(self):
        # save current edits first
        self._save()
        codes = self._all_codes()
        recipes = []
        for c in codes:
            d = self.dm.model_mgr.get_or_create(c)
            if d:
                recipes.append(d)
        path = filedialog.asksaveasfilename(
            title="Export Recipes",
            defaultextension=".xlsx",
            filetypes=[("Excel Workbook", "*.xlsx"), ("All Files", "*.*")],
            initialfile="recipes.xlsx")
        if not path:
            return
        if export_recipes_excel(path, recipes):
            messagebox.showinfo("Exported",
                                f"{len(recipes)} recipes exported to:\n{path}")
        else:
            messagebox.showerror("Export Failed",
                                 "Could not write Excel file (is openpyxl installed?)")

    def _import_excel(self):
        path = filedialog.askopenfilename(
            title="Import Recipes",
            filetypes=[("Excel Workbook", "*.xlsx"), ("All Files", "*.*")])
        if not path:
            return
        imported = import_recipes_excel(path)
        if not imported:
            messagebox.showwarning("Import", "No recipes found in file")
            return
        count = 0
        for item in imported:
            code = item.get("model_code", "").strip()
            if not code:
                continue
            entries = item.pop("_entries", {})
            # start from the existing definition (deep copy): keeps PLC wiring
            # (plc_map) and state registers, which Excel export does not carry
            base = self.dm.model_mgr.get_or_create(code)
            if base:
                d = copy.deepcopy(base)
            else:
                d = {
                    "model_code": code, "model_name": code, "model_no": 0,
                    "description": "", "barcode_type": "Switch Old",
                    "image_path": "", "modules": [], "global": {},
                    "counters": {}, "printer": {}, "bypasses": {}, "plc_map": {},
                }
            d["model_code"] = code
            d["model_name"] = item.get("model_name", code)
            if item.get("description"):
                d["description"] = item["description"]
            if item.get("barcode_type"):
                d["barcode_type"] = item["barcode_type"]
            apply_rows(d, entries)
            self.dm.model_mgr.save_definition(d)
            # ensure models table + access
            if not any(m["model_code"] == code for m in self.auth.get_all_models()):
                self.auth.create_model(code, item.get("model_name", code), "")
                model_row = next((m for m in self.auth.get_all_models()
                                  if m["model_code"] == code), None)
                if model_row:
                    for u in self.auth.get_all_users():
                        self.auth.assign_model_to_user(u["id"], model_row["id"])
            count += 1
        self._reload_code_list()
        messagebox.showinfo("Imported", f"{count} recipes imported")

    # ------------------------------------------------ helpers
    def _all_codes(self):
        return [m["model_code"] for m in self.auth.get_all_models()]

    def _reload_code_list(self, select=None):
        codes = self._all_codes()
        self.model_codes = codes
        self.model_list.delete(0, "end")
        for m in codes:
            self.model_list.insert("end", m)
        target = select or (self.current_model if self.current_model in codes
                            else (codes[0] if codes else None))
        if target:
            self._load_model(target)

    def on_show(self):
        if self.mode == "counters":
            self._refresh_counters()

    def pack(self, **kwargs):
        self.frame.pack(**kwargs)

    def pack_forget(self):
        self.frame.pack_forget()
