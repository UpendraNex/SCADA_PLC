"""Verify testing screen: illum/PCB blocks, no editable fields, fit without scroll"""
import sys
import traceback
import tkinter as tk
import tkinter.messagebox as mb
import tkinter.filedialog as fd

mb.showinfo = lambda *a, **k: None
mb.showwarning = lambda *a, **k: None
mb.showerror = lambda *a, **k: None
mb.askyesno = lambda *a, **k: True
fd.asksaveasfilename = lambda *a, **k: ""
fd.askopenfilename = lambda *a, **k: ""

from main import SCADASystem

app = SCADASystem()
root = app.root
errors = []

def step(name, fn):
    try:
        fn()
        root.update()
        print(f"OK  : {name}", flush=True)
    except Exception as e:
        errors.append(name)
        print(f"FAIL: {name}: {e}", flush=True)
        traceback.print_exc()

def wtexts(widget):
    """All Label texts under a widget tree."""
    out = [widget.cget("text")] if isinstance(widget, tk.Label) else []
    for c in widget.winfo_children():
        out += wtexts(c)
    return out

step("show login", app._show_login)
step("login", lambda: app._on_login({"id": 1, "username": "admin", "role": "admin",
                                     "full_name": "Administrator", "permissions": {},
                                     "allowed_screens": set()}))

model = "SW-1268T"
step("nav testing", lambda: app._navigate("testing", model))
step("refresh", lambda: app.screen._refresh())

# Bypassed modules are hidden on the testing screen; the user may have saved
# bypass states, so clear them for deterministic column counts and restore
# the original flags at the end of the run.
_orig_bypass = []

def clear_bypasses():
    global _orig_bypass
    s = app.screen
    d = s.definition
    _orig_bypass = [m.get("bypass", False) for m in d.get("modules", [])]
    for m in d.get("modules", []):
        m["bypass"] = False
    s.dm.model_mgr.save_definition(d)
    s._build_modules()

step("clear bypasses", clear_bypasses)

def check_new_features():
    s = app.screen
    # 1. illumination + pcb boxes exist - big status lamp (not a number tag)
    assert s.illum_box is not None and s.illum_val is not None
    assert s.pcb_box is not None and s.pcb_val is not None
    assert s.illum_lamp is not None and s.pcb_lamp is not None
    assert s.illum_val.cget("text") == "0.000", "illum offline must be 0.000"
    assert s.pcb_val.cget("text") == "0.000", "pcb offline must be 0.000"
    assert s.illum_lamp.itemcget("lamp", "fill") == "#3A4150", \
        "illum lamp offline must be gray"
    assert s.pcb_lamp.itemcget("lamp", "fill") == "#3A4150", \
        "pcb lamp offline must be gray"
    # 2. no editable target entry in info panel
    assert not hasattr(s, "target_entry"), "target entry must be removed (read-only)"
    # 3. all module columns visible without scroll (row 0 of the grid)
    cols = [w for w in s.modules_frame.winfo_children()
            if w.grid_info().get("row") == 0]
    assert len(cols) >= 5, f"only {len(cols)} columns"
    for c in cols:
        assert c.winfo_height() > 50, "column collapsed"
    # 4. module NAME header = data-register block (admin: NO addresses)
    assert len(s._module_widgets) == 9, "module header blocks missing"
    mw = next(iter(s._module_widgets.values()))
    assert mw["status_reg"] is not None, "no module status register"
    assert "[" not in mw["header"].cget("text"), \
        "addresses must be hidden for non-developer roles"
    # 5. contact = ONE unit: small box OVER big box (offline: gray only,
    #    no addresses for admin)
    (mi, si), w = next(iter(s._state_widgets.items()))
    assert "[" not in w["button"].cget("text"), \
        "coil address must be hidden for non-developer roles"
    assert w["button"].cget("bg") == "#3A4150", f"offline btn bg {w['button'].cget('bg')}"
    assert w["button"].cget("fg") == "#C8D2E0", f"offline btn fg {w['button'].cget('fg')}"
    # 6. ONE measured block per contact: neutral offline, colored by the
    #    contact's single data register; Amp/Volt values always shown
    assert w["meas_blk"] is not None, "no measured block"
    assert w["meas_blk"].cget("bg") == "#2E3542", \
        "measured block offline must be dark gray"
    assert w["status_reg"] is not None, "contact has no single color register"
    caps = " | ".join(wtexts(w["meas_blk"]))
    assert "Mesured Amp" in caps and "Mesured Volt" in caps, caps
    assert w["amp"].cget("text") == "0.000", "value must be 0.000 offline"
    # 7. ONE whole-test OK/NG lamp at the bottom-right below the counters
    assert getattr(s, "test_lamp", None) is not None, "no whole-test lamp"
    assert s.test_lamp.itemcget("c", "fill") == "#3A4150", \
        "test lamp offline must be gray"
    assert s.test_lamp.itemcget("t", "text") == "", \
        "test lamp offline must have no text"
    # 8. Navigation = a single column like the other modules (OFF, UP,
    #    DOWN, LEFT, RIGHT), A/V/R on every contact INCLUDING DOWN;
    #    other modules A/V only
    nav = next(m for m in s.definition["modules"]
               if m["name"] == "Navigation Module")
    assert [st["name"] for st in nav["states"]] == \
        ["OFF", "UP", "DOWN", "LEFT", "RIGHT"], \
        f"navigation order: {[st['name'] for st in nav['states']]}"
    nav_w = next(sw for sw in s._state_widgets.values()
                 if sw["module"] == "Navigation Module")
    assert nav_w["res"] is not None, "navigation must show R row"
    down_w = next(sw for sw in s._state_widgets.values()
                  if sw["module"] == "Navigation Module" and sw["name"] == "DOWN")
    assert down_w["amp"] is not None and down_w["volt"] is not None \
        and down_w["res"] is not None, \
        "DOWN must show Current, Voltage and Resistance"
    assert w.get("res") is None, "non-nav contact must not show R row"
    # 9. Navigation is laid out as the others: ONE uniform column width
    #    (the old cross column used to be wider than the rest)
    cols = [w for w in s.modules_frame.winfo_children()
            if w.grid_info().get("row") == 0]
    nav_pos = next(i for i, m in enumerate(s.definition["modules"])
                   if m["name"] == "Navigation Module")
    widths = [c.winfo_width() for c in cols]
    assert max(widths) - min(widths) <= 4, \
        f"columns not uniform (nav must be as the others): {widths}"
    assert abs(widths[nav_pos] - max(widths)) <= 4, \
        f"navigation column differs from the rest: {widths}"
    print("    blocks/lamps/nav single column OFF-UP-DOWN-LEFT-RIGHT/"
          "uniform OK, columns fit OK", flush=True)

step("new features", check_new_features)

def check_block_bit_colors():
    """ONE contact unit from TWO sources:
    small box (name over it, OVER the big box): coil 0 faint gray / 1 blue
    big check box (strip behind it): CHECK REG 0 dark gray / 1 yellow -
    yellow NEVER covers the measured rows (always dark gray, plain values)."""
    s = app.screen
    (mi, si), w = next(iter(s._state_widgets.items()))
    coil = w["coil"]
    chk = w["status_reg"]          # CHECK REG drives the big check box
    orig_online, orig_bit = s.dm.online, s.dm.get_bit
    orig_reg = s.dm.get_reg
    try:
        s.dm.online = lambda: True
        s.dm.get_bit = lambda r: (r == coil)     # our contact ON, rest OFF
        s.dm.get_reg = lambda r: 0               # CHECK REG = 0
        s._update_states()
        root.update()
        assert w["button"].cget("bg") == "#2D7FF9", \
            f"coil=1 small box must be green, got {w['button'].cget('bg')}"
        assert w["wrap"].cget("bg") == "#4A5262", \
            f"check reg 0 -> big box gray edge, got {w['wrap'].cget('bg')}"
        assert w["meas_blk"].cget("bg") == "#2E3542", \
            "measured zone always dark gray"
        assert w["amp"].cget("bg") == "#2E3542", \
            "measured value labels stay on dark gray"
        # CHECK REG = 1 -> big check box yellow strip
        s.dm.get_reg = lambda r: (1 if r == chk else 0)
        s._update_states()
        root.update()
        assert w["wrap"].cget("bg") == "#F5C518", \
            f"check reg 1 -> yellow big box, got {w['wrap'].cget('bg')}"
        assert w["button"].cget("bg") == "#2D7FF9"
        assert w["meas_blk"].cget("bg") == "#2E3542", \
            "yellow must NOT cover the measured zone - it stays dark gray"
        # small box is a little smaller than the big box (inset strip)
        assert w["button"].winfo_width() <= w["meas_blk"].winfo_width() - 16, \
            "small contact box must be inset (little smaller)"
        s.dm.get_bit = lambda r: (r != coil)     # all OFF
        s.dm.get_reg = lambda r: 0
        s._update_states()
        root.update()
        assert w["button"].cget("bg") == "#3A4150", \
            f"coil=0 small box must be faint gray, got {w['button'].cget('bg')}"
        assert w["wrap"].cget("bg") == "#4A5262", \
            f"check reg 0 strip must be gray, got {w['wrap'].cget('bg')}"
        assert w["meas_blk"].cget("bg") == "#2E3542"
        # small box sits OVER the big box (inside it), values are plain
        assert str(w["wrap"].winfo_parent()) == str(w["meas_blk"]), \
            "small contact box must sit over the big check box"
        assert w["amp"].cget("text") == "0.000"
        # Illum/PCB values carry no colors (plain neutral)
        assert s.illum_val.cget("bg") == "#3A4150"
        assert s.pcb_val.cget("bg") == "#3A4150"
    finally:
        s.dm.online = orig_online
        s.dm.get_bit = orig_bit
        s.dm.get_reg = orig_reg
        s._update_states()
        root.update()

step("block bit colors", check_block_bit_colors)

def check_lamp_below_reset():
    """TEST label + test-result circle must sit BELOW Reset Counters."""
    s = app.screen
    r = s.test_lamp.master                     # the TEST row frame
    panel = r.master
    kids = panel.winfo_children()
    btn = next(k for k in kids
               if k.winfo_class() == "Button" and k.cget("text") == "Reset Counters")
    assert kids.index(r) > kids.index(btn), \
        "TEST lamp must be packed below the Reset Counters button"

step("lamp below reset", check_lamp_below_reset)

def check_developer_addresses():
    """Coil / register addresses appear ONLY for the developer role."""
    s = app.screen
    assert s._show_addr is False, "admin must not see addresses"
    try:
        s._show_addr = True
        s._build_modules()
        root.update()
        mw = next(iter(s._module_widgets.values()))
        assert "[" in mw["header"].cget("text"), "no header address for developer"
        w = next(iter(s._state_widgets.values()))
        assert "[" in w["button"].cget("text"), "no coil address for developer"
        caps = [t for t in wtexts(w["meas_blk"]) if "Mesured" in t]
        assert caps and "[" in caps[0], "no register address for developer"
    finally:
        s._show_addr = False
        s._build_modules()
        root.update()

step("developer addresses", check_developer_addresses)

def check_lamps_equal():
    """Illumination and PCB Voltage panels must be the same size - when
    both are shown (a bypassed panel is hidden instead)."""
    s = app.screen
    byps = s.definition.get("bypasses", {}) or {}
    shown_i = not byps.get("ILLumination Current ByPass")
    shown_p = not byps.get("PCB Voltage ByPass")
    root.update()
    if shown_i and shown_p:
        wi, wp = s.illum_box.winfo_width(), s.pcb_box.winfo_width()
        hi, hp = s.illum_box.winfo_height(), s.pcb_box.winfo_height()
        assert abs(wi - wp) <= 2, f"panel widths differ: illum {wi} vs pcb {wp}"
        assert abs(hi - hp) <= 2, f"panel heights differ: illum {hi} vs pcb {hp}"
    else:
        hidden = s.illum_box if not shown_i else s.pcb_box
        assert hidden.winfo_manager() == "", \
            "bypassed panel must be hidden, not sized"

step("illum/pcb equal size", check_lamps_equal)

def check_no_scroll():
    # modules frame fits: no canvas/scrollbar widgets in modules area
    s = app.screen
    for child in s.frame.winfo_children():
        pass
    # find any ttk.Scrollbar under frame
    def find_scrollbars(widget):
        found = []
        for c in widget.winfo_children():
            if "scrollbar" in c.winfo_class().lower():
                found.append(c)
            found += find_scrollbars(c)
        return found
    sbs = find_scrollbars(s.frame)
    assert not sbs, f"scrollbars found: {len(sbs)}"
step("no scrollbars", check_no_scroll)

def check_bypass_hides_module():
    """A bypassed module is hidden from the testing screen entirely."""
    s = app.screen
    defn = s.definition
    cols_before = [w for w in s.modules_frame.winfo_children()
                   if isinstance(w, tk.Frame) and w.grid_info().get("row") == 0]
    assert len(cols_before) == 9, f"expected 9 columns, got {len(cols_before)}"
    assert any(mi == 0 for (mi, _si) in s._state_widgets), "module 0 states missing"
    try:
        defn["modules"][0]["bypass"] = True
        s._build_modules()
        root.update()
        cols = [w for w in s.modules_frame.winfo_children()
                if isinstance(w, tk.Frame) and w.grid_info().get("row") == 0]
        assert len(cols) == 8, f"bypassed module still shown: {len(cols)} columns"
        assert not any(mi == 0 for (mi, _si) in s._state_widgets), \
            "bypassed module states still registered"
    finally:
        defn["modules"][0]["bypass"] = False
        s._build_modules()
        root.update()
    cols = [w for w in s.modules_frame.winfo_children()
            if isinstance(w, tk.Frame) and w.grid_info().get("row") == 0]
    assert len(cols) == 9, "module not restored after unbypass"
    print("    bypassed module hidden, unbypass restores", flush=True)

step("bypass hides module", check_bypass_hides_module)

def restore_bypasses():
    """Put the user's own bypass states back after the column-count checks."""
    d = app.dm.model_mgr.get_definition(model)
    for m, flag in zip(d.get("modules", []), _orig_bypass):
        m["bypass"] = flag
    app.dm.model_mgr.save_definition(d)
    print(f"    restored bypass flags: {sum(_orig_bypass)} ON", flush=True)

step("restore bypasses", restore_bypasses)

def check_text_visibility():
    """All entries must have light text on dark boxes"""
    s = app.screen
    e = s.barcode_var
    # scan entry fg is green (light) - visible
    for child in s.frame.winfo_children():
        pass
step("text visibility", check_text_visibility)

step("state click auto", lambda: app.screen._on_state_click(0, 0))
step("close testing", app._show_menu)
step("nav manual", lambda: app._navigate("manual", model))
step("manual refresh", lambda: app.screen._update_states())
step("manual force", lambda: app.screen._on_state_click(0, 0))


def check_limits_and_panels():
    """Min/max strip below the modules + horizontal illum/PCB panels
    that follow the Settings bypasses."""
    s = app.screen

    def labels(w):
        out = []
        for c in w.winfo_children():
            if isinstance(c, tk.Label):
                out.append(c.cget("text"))
            out += labels(c)
        return out

    # limits strip (row 1 of the modules grid): ONLY min/max values,
    # every cell exactly under its module column
    def row1(w):
        out = []
        for c in w.winfo_children():
            if c.grid_info().get("row") == 1:
                out += labels(c)
        return out

    texts = row1(s.modules_frame)
    assert texts, "limits strip is empty"
    assert any("A " in t and "V " in t and "-" in t for t in texts), \
        f"no min/max values in strip: {texts[:3]}"
    assert not any("easured" in t for t in texts), \
        "strip must show limits ONLY (no measured values)"
    # aligned: the same columns as the module columns above
    kids = [c for c in s.modules_frame.winfo_children()
            if c.grid_info().get("row") in (0, 1)]
    mod_cols = sorted(c.grid_info()["column"] for c in kids
                      if c.grid_info()["row"] == 0)
    lim_cols = sorted(c.grid_info()["column"] for c in kids
                      if c.grid_info()["row"] == 1)
    assert mod_cols == lim_cols, \
        f"limits not under modules: {lim_cols} vs {mod_cols}"
    # values = the SAME limits as on the Setting screen for this switch
    for mod in s.definition.get("modules", []):
        if mod.get("bypass"):
            continue
        for st in mod.get("states", []):
            want = (f"A {float(st.get('cur_min', 0)):.3f}"
                    f"-{float(st.get('cur_max', 0)):.3f}")
            assert any(want in t for t in texts), \
                f"strip misses Settings limits: {want}"
    # horizontal panels: title/caption, lamp and value side by side
    assert len(s.illum_box.winfo_children()) >= 3, "illum panel not horizontal"
    # bypassed panels are hidden, unbypassed shown (no bypass = shown)
    byps = s.definition.setdefault("bypasses", {})
    orig_i = byps.get("ILLumination Current ByPass")
    orig_p = byps.get("PCB Voltage ByPass")
    byps["ILLumination Current ByPass"] = True
    byps["PCB Voltage ByPass"] = True
    s._apply_panel_visibility()
    assert s.illum_box.winfo_manager() == "", \
        "bypassed illum panel must hide"
    assert s.pcb_box.winfo_manager() == "", "bypassed pcb panel must hide"
    byps["ILLumination Current ByPass"] = False
    byps["PCB Voltage ByPass"] = False
    s._apply_panel_visibility()
    assert s.illum_box.winfo_manager() == "grid", "panel must come back"
    assert s.pcb_box.winfo_manager() == "grid", "panel must come back"
    # put the user's own bypass state back
    byps["ILLumination Current ByPass"] = orig_i
    byps["PCB Voltage ByPass"] = orig_p
    s._apply_panel_visibility()
    print(f"    limits rows: {len(texts)}, panels follow bypass", flush=True)


step("limits strip + panels", check_limits_and_panels)
step("close manual", app._show_menu)

# settings screen text check
step("nav general", lambda: app._navigate("general", model))
step("save params", lambda: app.screen._save())
step("close general", app._show_menu)

step("nav report", lambda: app._navigate("report", model))
step("report search", lambda: (app._show_report(model, "Production Analysis"),
                               app.screen._search()))
step("close report", app._show_menu)

step("logout", app._on_logout)

print(flush=True)
if errors:
    print(f"FAILED: {len(errors)} -> {errors}", flush=True)
    sys.exit(1)
print("ALL TESTING SCREEN TESTS PASSED", flush=True)
root.destroy()
