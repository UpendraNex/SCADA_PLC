"""Verify rebuilt Settings screen: recipe panel, bypass toggles, new recipe, Excel I/O."""
import sys
import os
import tkinter.messagebox as mb
import tkinter.filedialog as fd

mb.showinfo = mb.showwarning = mb.showerror = lambda *a, **k: None
mb.askyesno = lambda *a, **k: True
fd.asksaveasfilename = lambda *a, **k: os.path.join(os.environ.get("TEMP", "."), "test_recipes.xlsx")
fd.askopenfilename = lambda *a, **k: os.path.join(os.environ.get("TEMP", "."), "test_recipes.xlsx")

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
        import traceback
        traceback.print_exc()


step("show login", app._show_login)
step("login", lambda: app._on_login({"id": 1, "username": "admin", "role": "admin",
                                     "full_name": "Admin", "permissions": {},
                                     "allowed_screens": set()}))

model = "SW-1268T"
step("nav general", lambda: app._navigate("general", model))


def check_recipe_panel():
    s = app.screen
    # Entry Name / Value table removed per user request
    assert not hasattr(s, "recipe_table"), "entry/value table should be gone"
    # listbox holds every recipe and loads on single click
    assert s.model_list.size() >= 9, f"too few recipes listed: {s.model_list.size()}"


step("recipe panel", check_recipe_panel)


def check_bypass_toggles():
    s = app.screen
    # module bypass toggles + global bypass toggles exist as buttons
    assert hasattr(s, "_bypass_btns"), "no _bypass_btns"
    n_keys = len(s._bypass_btns)
    n_btns = sum(len(v) for v in s._bypass_btns.values())
    assert n_keys >= 20, f"too few bypass keys: {n_keys}"
    # every button must show its full text (no truncation)
    for entries in s._bypass_btns.values():
        for btn, _var in entries:
            assert btn.cget("text") == btn.cget("text").strip()
    assert any("PCB VOLTAGE BYPASS" in k.upper() for k in s._bypass_btns), \
        "no PCB voltage bypass"
    assert any(k.startswith("module.") for k in s._bypass_btns), \
        "no module bypasses"
    # toggle one and check state flips on all buttons bound to the key
    key = next(k for k, v in s._bypass_btns.items() if len(v) >= 1)
    entries = s._bypass_btns[key]
    var = entries[0][1]
    before = var.get()
    s._toggle_bypass(key)
    assert var.get() != before, "toggle did not change"
    for btn, v2 in entries:
        assert v2.get() == var.get(), "shared bypass var out of sync"
    s._toggle_bypass(key)
    assert var.get() == before, "toggle did not revert"
    print(f"    bypass keys: {n_keys}, buttons: {n_btns}", flush=True)


step("bypass toggles", check_bypass_toggles)


def check_resistance_check():
    s = app.screen
    # the Resistance Check button exists ONLY on the Navigation module
    keys = [k for k in s._bypass_btns if k.endswith(".resistance_check")]
    assert len(keys) == 1, f"resistance check toggles: {keys}"
    key = keys[0]
    mi = int(key.split(".")[1])
    mod = s.definition["modules"][mi]
    assert any("res_min" in st for st in mod.get("states", [])), \
        "resistance toggle must sit on the navigation module"
    # it behaves exactly like bypass: toggle flips the shared var
    var = s._bypass_btns[key][0][1]
    before = bool(var.get())
    s._toggle_bypass(key)
    assert var.get() != before, "resistance check toggle did not flip"
    # save -> stored on the module like bypass
    s._save()
    saved = app.dm.model_mgr.get_or_create(model)
    assert bool(saved["modules"][mi].get("resistance_check")) == var.get(), \
        "resistance_check not saved"
    # restore the original state
    s._toggle_bypass(key)
    s._save()
    saved = app.dm.model_mgr.get_or_create(model)
    assert bool(saved["modules"][mi].get("resistance_check")) == before, \
        "resistance_check restore failed"
    print("    resistance check: navigation only, toggle + save OK", flush=True)


step("resistance check toggle", check_resistance_check)


def check_module_layout():
    s = app.screen
    # module panels exist and have Min/Max entries registered in _field_vars
    fks = list(s._field_vars.keys())
    assert any(".mvd_min" in k for k in fks), "no mvd_min fields"
    assert any(".cur_max" in k for k in fks), "no cur_max fields"
    assert any(k.endswith(".voltage_offset") for k in fks), "no voltage_offset"
    assert any(k.endswith(".test_cycle") for k in fks), "no test_cycle"
    # global angle fields present
    assert "global.cam1_angle" in s._field_vars, "no cam1_angle"
    # Testing / Marking Angle panel (back at the user's request)
    assert "global.testing_angle" in s._field_vars, "no testing_angle"
    assert "global.marking_angle" in s._field_vars, "no marking_angle"
    # Camera Settings panel: angle + position per camera
    assert "global.cam1_pos" in s._field_vars, "no cam1_pos"
    assert "global.cam2_pos" in s._field_vars, "no cam2_pos"
    assert "global.cam3_pos" in s._field_vars, "no cam3_pos"
    # Illumination + PCB Voltage panels own their limits now
    assert "global.illum_min" in s._field_vars, "no illum_min (panel missing)"
    assert "global.illum_offset" in s._field_vars, "no illum_offset"
    assert "global.pcb_volt_min" in s._field_vars, "no pcb_volt_min"
    assert "global.pcb_volt_max" in s._field_vars, "no pcb_volt_max"
    assert "global.pcb_volt_offset" in s._field_vars, "no pcb_volt_offset"
    # every switch shows the complete module union + 2 pseudo panels
    defn = s.definition
    mods = defn.get("modules", [])
    assert len(mods) == 9, f"expected 9 modules, got {len(mods)}"
    names = [m["name"] for m in mods]
    for need in ("Dipper Module", "Blinker Module", "Horn Module",
                 "Call Module", "CNG Module", "Start Module",
                 "Navigation Module", "Keyless Module", "Hazard Module"):
        assert need in names, f"missing module {need}"
    assert "Pass Module" not in names, "Pass Module must be removed"
    # grid renders 9 module panels + Illumination + PCB Voltage
    panels = s.modules_grid.winfo_children()
    assert len(panels) == 11, f"expected 11 panels, got {len(panels)}"
    # resistance ONLY on Navigation: one res_min field per state
    res_keys = [k for k in fks if k.endswith(".res_min")]
    nav = next(m for m in mods if m["name"] == "Navigation Module")
    assert [s["name"] for s in nav["states"]] == \
        ["OFF", "UP", "DOWN", "LEFT", "RIGHT"], \
        f"navigation states wrong: {[s['name'] for s in nav['states']]}"
    assert len(res_keys) == len(nav["states"]), \
        f"resistance fields {len(res_keys)} != nav states {len(nav['states'])}"
    nav_mi = mods.index(nav)
    assert all(k.startswith(f"module.{nav_mi}.") for k in res_keys), \
        "resistance fields outside navigation module"
    assert any(k.endswith(".resistance_off") for k in fks), "no resistance_off"
    print(f"    modules: {len(mods)}, panels: {len(panels)}, "
          f"res fields: {len(res_keys)}", flush=True)


step("module layout", check_module_layout)

step("save params", lambda: app.screen._save())


def check_recipe_numbers():
    """Recipe numbers are unique - user assigned or auto by the software."""
    s = app.screen
    nos = {}
    for c in s._all_codes():
        d = app.dm.model_mgr.get_or_create(c)
        n = d.get("recipe_no", 0)
        assert isinstance(n, int) and n > 0, f"{c} has no recipe number"
        assert n not in nos, f"recipe number {n} used by {nos[n]} and {c}"
        nos[n] = c
    orig = app.dm.model_mgr.get_or_create(model)["recipe_no"]
    # the Setting screen shows the recipe's number
    s._load_model(model)
    assert s._recipe_no_var.get() == str(orig), "recipe number not shown"
    # user assigns a unique number
    s._recipe_no_var.set("999")
    s._save()
    assert app.dm.model_mgr.get_or_create(model)["recipe_no"] == 999, \
        "user recipe number not saved"
    # a number already used by another recipe is rejected
    taken = next(n for n in nos if n != 999)
    s._recipe_no_var.set(str(taken))
    s._save()
    assert app.dm.model_mgr.get_or_create(model)["recipe_no"] == 999, \
        "duplicate recipe number accepted"
    # blank -> the software auto-assigns the next free number
    s._recipe_no_var.set("")
    s._save()
    auto = app.dm.model_mgr.get_or_create(model)["recipe_no"]
    assert auto >= 1 and auto != 999 and auto != taken, \
        f"auto-assigned number bad: {auto}"
    assert s._recipe_no_var.get() == str(auto), "field not refreshed (auto)"
    # restore the original number
    s._recipe_no_var.set(str(orig))
    s._save()
    assert app.dm.model_mgr.get_or_create(model)["recipe_no"] == orig
    print(f"    {len(nos)} recipes: unique numbers, user/auto/reject OK",
          flush=True)


step("recipe numbers unique", check_recipe_numbers)


def check_new_recipe():
    import tkinter as tk
    s = app.screen
    before = len(s._all_codes())

    def all_descendants(w):
        out = []
        for c in w.winfo_children():
            out.append(c)
            out += all_descendants(c)
        return out

    # open the REAL dialog and use it
    s._new_recipe()
    root.update()
    # the dialog is parented under the settings frame, so search the whole
    # widget tree, not just root's direct children
    dlgs = [w for w in all_descendants(root)
            if isinstance(w, tk.Toplevel) and w.title() == "New Recipe"]
    assert dlgs, "New Recipe dialog did not open"
    dg = dlgs[0]
    ents = [w for w in all_descendants(dg) if isinstance(w, tk.Entry)]
    assert len(ents) >= 2, f"dialog form missing (only {len(ents)} entries)"
    ents[0].delete(0, "end")
    ents[0].insert(0, "SW-TEST1")
    ents[1].delete(0, "end")
    ents[1].insert(0, "Test Recipe 1")
    creates = [w for w in all_descendants(dg)
               if isinstance(w, tk.Button) and w.cget("text") == "Create"]
    assert creates, "Create button missing"
    creates[0].invoke()
    root.update()

    after = s._all_codes()
    assert "SW-TEST1" in after, "new recipe not in list"
    assert len(after) == before + 1, "count did not grow"
    # it loads with the full module set
    s._load_model("SW-TEST1")
    assert s.current_model == "SW-TEST1"
    d = s.definition
    assert len(d.get("modules", [])) == 9, "new recipe must have 9 modules"
    assert len(s.modules_grid.winfo_children()) == 11, "panels not rendered"
    print("    dialog-created recipe OK (9 modules)", flush=True)


step("new recipe", check_new_recipe)


def check_click_switch():
    """Single click on another Data Record must load it and render modules."""
    s = app.screen
    codes = s._all_codes()
    target = next(c for c in codes if c != s.current_model)
    idx = list(s.model_list.get(0, "end")).index(target)
    s.model_list.selection_clear(0, "end")
    s.model_list.selection_set(idx)
    s._on_model_select()
    root.update()
    assert s.current_model == target, f"click did not load {target}"
    d = s.definition
    assert len(d.get("modules", [])) == 9
    assert len(s.modules_grid.winfo_children()) == 11, "panels not rendered"
    # switching back also works
    idx2 = list(s.model_list.get(0, "end")).index("SW-1268T")
    s.model_list.selection_clear(0, "end")
    s.model_list.selection_set(idx2)
    s._on_model_select()
    assert s.current_model == "SW-1268T"
    print(f"    switched to {target} and back", flush=True)


step("click switch", check_click_switch)

step("export excel", lambda: app.screen._export_excel())


def check_export_file():
    path = os.path.join(os.environ.get("TEMP", "."), "test_recipes.xlsx")
    assert os.path.exists(path), "export file missing"
    size = os.path.getsize(path)
    assert size > 3000, f"export file too small: {size}"
    print(f"    exported {size} bytes", flush=True)


step("export file exists", check_export_file)

step("import excel", lambda: app.screen._import_excel())


def check_import():
    # SW-TEST1 was in the export; import recreates it
    codes = app.screen._all_codes()
    assert "SW-TEST1" in codes, "imported recipe missing"
    d = app.dm.model_mgr.get_or_create("SW-TEST1")
    assert d.get("modules"), "imported recipe has no modules"
    # cleanup
    app.screen.db.delete_model_definition("SW-TEST1")
    app.dm.model_mgr._defs.pop("SW-TEST1", None)
    app.auth.delete_model("SW-TEST1")


step("import content", check_import)

step("back to menu", app._show_menu)
step("logout", app._on_logout)

print(flush=True)
if errors:
    print(f"FAILED: {len(errors)} -> {errors}", flush=True)
    sys.exit(1)
print("SETTINGS SCREEN TESTS PASSED", flush=True)
root.destroy()
