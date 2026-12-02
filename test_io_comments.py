"""Verify Input&Output screen + Comments screen + role access + IO polling"""
import sys
import traceback
import tkinter as tk
import tkinter.messagebox as mb

mb.showinfo = lambda *a, **k: None
mb.showwarning = lambda *a, **k: None
mb.showerror = lambda *a, **k: None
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
        traceback.print_exc()

def all_texts(widget):
    """All Label + Button texts under a widget tree."""
    out = []
    if isinstance(widget, (tk.Label, tk.Button)):
        out.append(str(widget.cget("text")))
    for c in widget.winfo_children():
        out += all_texts(c)
    return out

def login(role):
    app._show_login()
    user = {"id": 1, "username": role, "role": role,
            "full_name": role, "permissions": {}, "allowed_screens": set()}
    app.auth.current_user = user     # screens read the role from here
    app._on_login(user)

# preserve DB state touched by these tests
_orig_labels = app.db.get_io_labels()
_orig_comments = app.db.get_comments()
model = "SW-1268T"

step("login admin", lambda: login("admin"))

def check_menu_buttons():
    texts = " ".join(all_texts(app.menu.frame))
    assert "Input & Output" in texts, "menu must have Input & Output button"
    assert "Comments" in texts, "menu must have Comments button"
step("menu has io + comments buttons", check_menu_buttons)

def check_role_access():
    ra = app.auth
    for role in ("admin", "engineer", "operator", "viewer", "developer"):
        assert ra.get_role_access(role).get("io") is True, \
            f"io must be allowed for {role}"
    assert ra.get_role_access("admin").get("comments") is True
    assert ra.get_role_access("developer").get("comments") is True
    for role in ("engineer", "operator", "viewer"):
        assert not ra.get_role_access(role).get("comments"), \
            f"comments must NOT be allowed for {role}"
step("role access: io=all, comments=admin+developer", check_role_access)

step("nav io", lambda: app._navigate("io", model))
step("io on_show starts polling", lambda: (
    app.screen.on_show(),
    (_ for _ in ()).throw(AssertionError("io_active not set"))
    if not app.dm.io_active else None))

def check_io_screen():
    s = app.screen
    texts = all_texts(s.frame)
    # octal numbering X0..X7 / X10..X77, same for Y
    for t in ("X0", "X7", "X10", "X40", "X77", "Y0", "Y77"):
        assert t in texts, f"missing octal label {t}"
    assert "X8" not in texts, "octal numbering: after X7 comes X10"
    # 64 points per kind
    assert len([k for k in s.rows if k[0] == "X"]) == 64
    assert len([k for k in s.rows if k[0] == "Y"]) == 64
    # admin editable
    assert s.editable is True
    assert str(s.rows[("X", 0)]["entry"].cget("state")) == "normal"
    # lamps gray (offline -> no colors, no data)
    assert s.rows[("X", 5)]["lamp"].cget("bg") == "#3A4150"
    assert s.rows[("Y", 60)]["lamp"].cget("text") == "OFF"
    # coil addresses are DEVELOPER-only - not shown to admin
    joined = " ".join(texts)
    assert "M6000" not in joined, "M addresses must be developer-only"
step("io screen: octal labels, 64 pts, editable, no addresses", check_io_screen)

def check_io_status_drive():
    s = app.screen
    # X index 8 -> octal label X10, Y index 63 -> Y77
    app.dm.x_bits[8] = True
    app.dm.y_bits[63] = True
    s._tick()
    root.update()
    assert s.rows[("X", 8)]["lamp"].cget("text") == "ON", "X10 must show ON"
    assert s.rows[("X", 8)]["lamp"].cget("bg") == "#25D07D", "ON lamp green"
    assert s.rows[("Y", 63)]["lamp"].cget("text") == "ON", "Y77 must show ON"
    assert s.rows[("X", 9)]["lamp"].cget("text") == "OFF"
    app.dm.x_bits = [False] * 64
    app.dm.y_bits = [False] * 64
step("io status lamps driven by PLC bits", check_io_status_drive)

def check_io_save():
    s = app.screen
    s.rows[("X", 3)]["entry"].insert(0, "Door switch")
    s._save()
    labels = app.db.get_io_labels()
    assert labels.get(("X", 3)) == "Door switch", "description must persist"
step("io descriptions save to DB", check_io_save)

def check_io_back_stops_polling():
    s = app.screen
    s._back()
    root.update()
    assert app.dm.io_active is False, \
        "leaving the page must stop X/Y block polling"
step("io back stops polling", check_io_back_stops_polling)

def check_viewer_readonly():
    login("viewer")
    app._navigate("io", model)
    s = app.screen
    assert s.editable is False
    assert str(s.rows[("X", 0)]["entry"].cget("state")) == "readonly", \
        "viewer must not edit descriptions"
    texts = " ".join(all_texts(s.frame))
    assert "VIEW ONLY" in texts
    s._back()
    root.update()
step("viewer: io screen view-only", check_viewer_readonly)

def check_developer_addresses():
    login("developer")
    app._navigate("io", model)
    s = app.screen
    joined = " ".join(all_texts(s.frame))
    assert "M6000" in joined and "M6100" in joined, \
        "developer must see the M6000/M6100 mapping"
    s._back()
    root.update()
step("developer: sees M6000/M6100 mapping", check_developer_addresses)

# ---------------- Comments screen ----------------
step("login admin (comments)", lambda: login("admin"))
step("nav comments", lambda: app._navigate("comments", model))

def check_comments_start():
    s = app.screen
    texts = all_texts(s.frame)
    assert "No. 0" in texts, "comment numbering must start with 0"
    assert len(s.rows) >= 1, "at least comment No. 0 on first open"
    assert "+  ADD NEW COMMENT" in texts
    assert any("SAVE" in t for t in texts), "SAVE button must exist"
step("comments: starts with No. 0, add/save buttons", check_comments_start)

def check_comments_add_delete():
    s = app.screen
    n0 = len(s.rows)
    s._add_row("Line A")
    root.update()
    assert len(s.rows) == n0 + 1, "ADD NEW COMMENT must add one line"
    assert s.rows[-1]["frame"].winfo_children()[0].cget("text") == \
        f"No. {n0}", "new line gets next number"
    # delete middle line -> renumber contiguous
    s._delete(s.rows[0]["frame"])
    root.update()
    assert len(s.rows) == n0, "DELETE must remove the line"
    nums = [r["frame"].winfo_children()[0].cget("text") for r in s.rows]
    assert nums == [f"No. {i}" for i in range(len(s.rows))], \
        f"renumber after delete, got {nums}"
step("comments: add + delete + renumber", check_comments_add_delete)

def check_comments_save():
    s = app.screen
    s.rows[0]["entry"].delete(0, "end")
    s.rows[0]["entry"].insert(0, "First note")
    s._save()
    saved = app.db.get_comments()
    assert saved and saved[0] == "First note", f"comments must persist: {saved}"
step("comments: SAVE persists to DB", check_comments_save)

def check_viewer_no_comments():
    login("viewer")
    assert not app.auth.get_role_access("viewer").get("comments"), \
        "viewer must not get the Comments screen"
    texts = " ".join(all_texts(app.menu.frame))
    # button exists but is grayed out (not clickable)
    btn = [c for c in app.menu.frame.winfo_children()]
    assert app.menu._allowed("comments") is False, \
        "menu must block Comments for viewer"
step("viewer: comments blocked in menu", check_viewer_no_comments)

# restore DB state
app.db.save_io_labels(_orig_labels)
app.db.save_comments(_orig_comments)

if errors:
    print(f"\n{len(errors)} FAILED: {errors}", flush=True)
    sys.exit(1)
print("\nIO + COMMENTS SCREEN TESTS PASSED", flush=True)
root.destroy()
