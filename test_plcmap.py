"""Verify PLC Address Mapping screen + resistance blocks + role access migration."""
import sys
import tkinter.messagebox as mb

mb.showinfo = mb.showwarning = mb.showerror = lambda *a, **k: None
mb.askyesno = lambda *a, **k: True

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


step("show login", app._show_login)
step("login", lambda: app._on_login({"id": 1, "username": "admin", "role": "admin",
                                     "full_name": "Admin", "permissions": {},
                                     "allowed_screens": set()}))

model = "SW-1268T"


def open_plcmap():
    app._navigate("plcmap", model)
    assert app.screen.mode == "plcmap", "mode not plcmap"
    assert hasattr(app.screen, "_plc_widgets"), "no _plc_widgets"
    assert len(app.screen._plc_widgets) > 10, (
        f"only {len(app.screen._plc_widgets)} mapping fields")
    # Navigation rows follow the standard sequence in the common map too
    nav = next(m for m in app.screen.definition["modules"]
               if m["name"] == "Navigation Module")
    assert [s["name"] for s in nav["states"]] == \
        ["OFF", "UP", "DOWN", "LEFT", "RIGHT"], \
        f"map nav order: {[s['name'] for s in nav['states']]}"


step("open plcmap", open_plcmap)


def check_fields():
    w = app.screen._plc_widgets
    # the mapping is COMMON - no recipe panel on this screen
    assert not app.screen.right_panel.winfo_ismapped(), \
        "recipe panel must be hidden on the common PLC map"
    assert "COMMON" in app.screen.model_name_var.get().upper(), \
        "map title must show it is common for all models"
    # Recipe No Reg exists
    assert "plcmap.recipe_no" in w, "Recipe No Reg missing"
    # global registers present
    for key in ("plcmap.result", "plcmap.ok", "plcmap.ng", "plcmap.prod",
                "plcmap.target", "plcmap.illum_amp", "plcmap.pcb_status"):
        assert key in w, f"missing {key}"
    # per-state registers present
    keys = list(w.keys())
    assert any(k.endswith(".coil") for k in keys), "no coil fields"
    assert any(k.endswith(".res_reg") for k in keys), "no res_reg fields"
    assert any(k.endswith(".status_reg") for k in keys), "no block-reg fields"
    # values pre-filled from definition
    d = app.screen.definition
    st0 = d["modules"][0]["states"][0]
    assert w["module.0.state.0.coil"].get() == str(st0["coil"])
    assert w["module.0.state.0.amp_reg"].get() == str(st0["amp_reg"])
    assert w["module.0.state.0.res_reg"].get() == str(st0.get("res_reg", ""))
    assert w["module.0.state.0.status_reg"].get() == str(st0.get("status_reg", ""))


step("field content", check_fields)


def check_resistance_row():
    w = app.screen._plc_widgets
    # Resistance Check (memory bit) exists ONLY on the Navigation module
    keys = [k for k in w if k.endswith(".res_check_reg")]
    assert len(keys) == 1, f"resistance check map rows: {keys}"
    k = keys[0]
    mi = int(k.split(".")[1])
    d = app.screen.definition
    assert any("res_min" in st for st in d["modules"][mi].get("states", [])), \
        "resistance row must be on the navigation module"
    # defaults: MEMORY BIT / EDITABLE, Pts = 1
    tv, av, xv, xl, ptxt = app.screen._meta_widgets[k]
    assert tv.get() == "MEMORY BIT", f"type: {tv.get()}"
    assert av.get() == "EDITABLE", f"access: {av.get()}"
    assert ptxt.get() == "1", f"pts: {ptxt.get()}"
    # address round-trip: saving pushes it into EVERY recipe (common map)
    orig_rc = str(d["modules"][mi].get("res_check_reg", ""))
    w[k].set("120")
    app.screen._save()
    for m in app.auth.get_all_models():
        dd = app.dm.model_mgr.get_or_create(m["model_code"])
        assert dd["modules"][mi].get("res_check_reg") == 120, \
            f"{m['model_code']} did not receive the resistance check address"
    # restore the original address (empty = remove the test value, since
    # the UI cannot clear an address with an empty field)
    if orig_rc:
        w[k].set(orig_rc)
        app.screen._save()
    else:
        import json as _json
        # drop it from the SCREEN definition too - otherwise any later
        # Save on this screen would push the test value back everywhere
        app.screen.definition["modules"][mi].pop("res_check_reg", None)
        for m in app.auth.get_all_models():
            dd = app.dm.model_mgr.get_or_create(m["model_code"])
            dd["modules"][mi].pop("res_check_reg", None)
            app.dm.model_mgr.save_definition(dd)
        payload = _json.loads(app.db.get_config("plc_map_global"))
        payload["modules"][mi].pop("res_check_reg", None)
        app.db.set_config("plc_map_global", _json.dumps(payload))
        w[k].set("")
    print("    resistance check row: navigation only, MEMORY BIT/EDITABLE, "
          "pushes to all recipes", flush=True)


step("resistance check row", check_resistance_row)

orig = {}


def save_new_map():
    # remember the real values so the test can restore them afterwards
    d0 = app.dm.model_mgr.get_or_create(model)
    orig["ok"] = d0["plc_map"]["ok"]
    orig["ng"] = d0["plc_map"]["ng"]
    orig["coil"] = d0["modules"][0]["states"][0]["coil"]
    w = app.screen._plc_widgets
    w["plcmap.ok"].set("10")
    w["plcmap.ng"].set("11")
    w["module.0.state.0.coil"].set("7")
    app.screen._save()


step("save mapping", save_new_map)


def verify_saved():
    d = app.dm.model_mgr.get_or_create(model)
    assert d["plc_map"]["ok"] == 10, f"ok reg {d['plc_map']['ok']}"
    assert d["plc_map"]["ng"] == 11, f"ng reg {d['plc_map']['ng']}"
    assert d["modules"][0]["states"][0]["coil"] == 7, "coil not saved"
    # reload UI reflects it
    app.screen._reset()
    assert app.screen._plc_widgets["plcmap.ok"].get() == "10"


step("verify saved", verify_saved)


def check_global_common_map():
    import json as _json
    # the map is stored GLOBALLY - one map for all screens / all models
    raw = app.db.get_config("plc_map_global")
    assert raw, "global PLC map must be stored in app_config"
    payload = _json.loads(raw)
    assert payload["plc_map"]["ok"] == 10, "global store must hold saved value"
    # ...and pushed into EVERY recipe
    for m in app.auth.get_all_models():
        code = m["model_code"]
        d = app.dm.model_mgr.get_or_create(code)
        assert d["plc_map"]["ok"] == 10, \
            f"{code} did not receive the common map"

step("common map: global store + all recipes", check_global_common_map)


def bad_input_rejected():
    app.screen._plc_widgets["plcmap.ok"].set("abc")
    app.screen._save()  # should warn, not save
    d = app.dm.model_mgr.get_or_create(model)
    assert d["plc_map"]["ok"] == 10, "bad input was saved!"
    app.screen._plc_widgets["plcmap.ok"].set("10")


step("reject bad input", bad_input_rejected)


def restore_original_map():
    w = app.screen._plc_widgets
    w["plcmap.ok"].set(str(orig["ok"]))
    w["plcmap.ng"].set(str(orig["ng"]))
    w["module.0.state.0.coil"].set(str(orig["coil"]))
    app.screen._save()
    d = app.dm.model_mgr.get_or_create(model)
    assert d["plc_map"]["ok"] == orig["ok"], "restore of ok reg failed"
    assert d["plc_map"]["ng"] == orig["ng"], "restore of ng reg failed"
    assert d["modules"][0]["states"][0]["coil"] == orig["coil"], \
        "restore of coil failed"


step("restore original map", restore_original_map)


def check_type_access_columns():
    from screens.settings_screen import TYPE_OPTS
    s = app.screen
    m = s._meta_widgets
    assert set(m) == set(s._plc_widgets), "every address needs Type/Access"
    # every row uses one of the new device types (photo: Bit / BIN16 /
    # BIN32 / Real / String ...)
    for k, mw in m.items():
        assert mw[0].get() in TYPE_OPTS, f"{k}: bad type {mw[0].get()}"
    assert m["plcmap.illum_amp"][0].get() == "FLOAT", "illum amp default FLOAT"
    assert m["plcmap.illum_amp"][1].get() == "READ ONLY"
    # FLOAT occupies 2 registers -> Pts column shows 2
    assert m["plcmap.illum_amp"][4].get() == "2", "FLOAT must show Pts 2"
    assert m["plcmap.result"][0].get() == "SIGNED BIN16"
    assert m["plcmap.result"][1].get() == "EDITABLE", "result must be editable"
    assert m["module.0.state.0.coil"][0].get() == "MEMORY BIT", \
        "coil must be a memory bit"
    assert m["module.0.state.0.coil"][1].get() == "EDITABLE", \
        "coil (written by Manual screen) must be EDITABLE"
    assert m["module.0.state.0.amp_reg"][0].get() == "FLOAT"

step("type + access columns", check_type_access_columns)

_orig_extra = {}


def custom_rows_add_save_remove():
    s = app.screen
    d0 = app.dm.model_mgr.get_or_create(model)
    _orig_extra["addr_meta"] = d0.get("addr_meta")
    _orig_extra["custom_map"] = d0.get("custom_map")
    # add a user-defined address + change a Data Type
    n0 = len(s._custom_rows)
    s._add_custom_row("My Sensor", "500", "FLOAT", "EDITABLE")
    assert len(s._custom_rows) == n0 + 1, "ADD ADDRESS must add a row"
    # FLOAT shows the Decimal Point option and Pts 2 (2 registers)
    assert s._custom_rows[-1]["pts"].get() == "2", "FLOAT row must show Pts 2"
    assert s._custom_rows[-1]["extra"].get() == "2", "FLOAT default dec"
    # STRING shows the Chars option; 2 chars per data register -> 10 = Pts 5
    s._add_custom_row("My Text", "510", "STRING", "READ ONLY")
    assert s._custom_rows[-1]["extra"].get() == "10", "STRING default chars"
    s._custom_rows[-1]["extra"].set("10")
    assert s._custom_rows[-1]["pts"].get() == "5", "10 chars must be Pts 5"
    # SCALED INT shows the Decimal Point option too
    s._add_custom_row("My Scaled", "520", "SCALED INT", "READ ONLY")
    assert s._custom_rows[-1]["extra"].get() == "2", "SCALED INT default dec"
    s._remove_custom_row(s._custom_rows[-1]["frame"])
    s._remove_custom_row(s._custom_rows[-1]["frame"])
    assert len(s._custom_rows) == n0 + 1, "REMOVE must delete the rows"
    s._meta_widgets["plcmap.cycle"][0].set("SIGNED BIN32")
    s._save()
    d = app.dm.model_mgr.get_or_create(model)
    cm = d.get("custom_map", [])
    assert len(cm) == 1, f"custom_map {cm}"
    assert cm[0]["name"] == "My Sensor" and cm[0]["addr"] == 500, \
        f"custom row content {cm[0]}"
    assert cm[0]["type"] == "FLOAT" and cm[0]["access"] == "EDITABLE"
    assert cm[0].get("dec") == 2, f"FLOAT decimal point not saved {cm[0]}"
    assert d["addr_meta"]["plcmap.cycle"]["type"] == "SIGNED BIN32", \
        "type not saved"
    # reload -> the saved row comes back with its options
    s._reset()
    assert len(s._custom_rows) == 1, "saved custom row must reload"
    assert s._custom_rows[0]["name"].get() == "My Sensor"
    assert s._custom_rows[0]["typ"].get() == "FLOAT"
    assert s._custom_rows[0]["extra"].get() == "2", "dec must reload"
    assert s._custom_rows[0]["pts"].get() == "2", "Pts must reload"
    # remove it
    s._remove_custom_row(s._custom_rows[0]["frame"])
    assert len(s._custom_rows) == 0, "REMOVE must delete the row"
    s._save()
    d = app.dm.model_mgr.get_or_create(model)
    assert d.get("custom_map") == [], "removed row must not save"

step("custom rows: add / save / reload / remove", custom_rows_add_save_remove)


def restore_extra():
    d = app.dm.model_mgr.get_or_create(model)
    if _orig_extra["addr_meta"] is None:
        d.pop("addr_meta", None)
    else:
        d["addr_meta"] = _orig_extra["addr_meta"]
    if _orig_extra["custom_map"] is None:
        d.pop("custom_map", None)
    else:
        d["custom_map"] = _orig_extra["custom_map"]
    app.dm.model_mgr.save_definition(d)
    app.screen._reset()

step("restore addr_meta / custom_map", restore_extra)

step("back to menu", app._show_menu)


def resistance_blocks():
    app._navigate("testing", model)
    s = app.screen
    # R block exists ONLY on the Navigation module (per the photos); make the
    # check deterministic even if the user saved a bypass on Navigation.
    orig = [m.get("bypass", False) for m in s.definition.get("modules", [])]
    try:
        for m in s.definition.get("modules", []):
            m["bypass"] = False
        s._build_modules()
        nav_w = next(w for w in s._state_widgets.values()
                     if w["module"] == "Navigation Module")
        assert nav_w["res"] is not None, \
            "navigation resistance row missing"
        assert nav_w["res"].cget("text") == "0.000"
        # res_reg maps to a register
        assert nav_w["res_reg"] is not None, "res_reg missing"
        # one single color register per contact (Block Reg)
        assert nav_w["status_reg"] is not None, "block reg missing"
        # contacts outside Navigation show A/V only (as in the photos)
        w = next(iter(s._state_widgets.values()))
        assert w.get("res") is None, "non-nav contact must not show R row"
        # update doesn't crash with R present
        s._update_states()
    finally:
        for m, flag in zip(s.definition.get("modules", []), orig):
            m["bypass"] = flag
        s.dm.model_mgr.save_definition(s.definition)
        s._build_modules()


step("resistance blocks", resistance_blocks)


def role_access_has_plcmap():
    ra = app.auth.get_role_access("admin")
    assert ra.get("plcmap") in (1, True), "admin lacks plcmap access"


step("role access migration", role_access_has_plcmap)

step("logout", app._on_logout)

print(flush=True)
if errors:
    print(f"FAILED: {len(errors)} -> {errors}", flush=True)
    sys.exit(1)
print("PLC MAPPING TESTS PASSED", flush=True)
root.destroy()
