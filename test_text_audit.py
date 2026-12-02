"""Audit all screens for dark-text-on-dark-background widgets (invisible text)."""
import sys
import tkinter.messagebox as mb
import tkinter.filedialog as fd

mb.showinfo = mb.showwarning = mb.showerror = lambda *a, **k: None
mb.askyesno = lambda *a, **k: True
fd.asksaveasfilename = fd.askopenfilename = lambda *a, **k: ""

from main import SCADASystem
from screens.theme import FG, BG, PANEL, CARD, FIELD_BG, HEADER

app = SCADASystem()
root = app.root


def parse_clr(c):
    if not c or not isinstance(c, str) or not c.startswith("#"):
        return None
    c = c.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) < 6:
        return None
    try:
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return None


def lum(rgb):
    r, g, b = (v / 255 for v in rgb)
    f = lambda u: u / 12.92 if u <= 0.03928 else ((u + 0.055) / 1.055) ** 2.4
    r, g, b = f(r), f(g), f(b)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(c1, c2):
    l1, l2 = lum(c1), lum(c2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


problems = []


def walk(widget, path):
    cls = widget.winfo_class()
    try:
        bg = parse_clr(str(widget.cget("bg")))
    except Exception:
        bg = None
    # text-bearing widget classes
    if cls in ("Label", "Button", "Entry", "Listbox", "Message", "Checkbutton", "Radiobutton"):
        try:
            fg = parse_clr(str(widget.cget("fg")))
        except Exception:
            fg = None
        if bg and fg:
            cr = contrast(bg, fg)
            # dark bg with insufficient contrast = invisible
            if lum(bg) < 0.18 and cr < 2.2:
                text = ""
                try:
                    text = str(widget.cget("text"))[:30]
                except Exception:
                    pass
                problems.append((path, cls, widget.cget("bg"), widget.cget("fg"),
                                 round(cr, 2), text))
    for c in widget.winfo_children():
        try:
            cname = c.winfo_class() + "." + (c.cget("text")[:12] if "text" in c.keys() else "")
        except Exception:
            cname = c.winfo_class()
        walk(c, path + "/" + cname)


screens = [
    ("login", lambda: app._show_login()),
    ("menu", lambda: app._on_login({"id": 1, "username": "admin", "role": "admin",
                                    "full_name": "Admin", "permissions": {},
                                    "allowed_screens": set()})),
    ("testing", lambda: app._navigate("testing", "SW-1268T")),
    ("manual", lambda: app._navigate("manual", "SW-1268T")),
    ("general", lambda: app._navigate("general", "SW-1268T")),
    ("plcmap", lambda: app._navigate("plcmap", "SW-1268T")),
    ("users", lambda: app._navigate("users", "SW-1268T")),
    ("print", lambda: app._navigate("print", "SW-1268T")),
    ("change", lambda: app._navigate("change", "SW-1268T")),
    ("report", lambda: app._show_report("SW-1268T", "Production Analysis")),
]

for name, nav in screens:
    try:
        nav()
        root.update()
    except Exception as e:
        print(f"SKIP {name}: {e}", flush=True)
        continue
    before = len(problems)
    walk(getattr(app.screen, "frame", app.root), name)
    new = len(problems) - before
    print(f"{'FAIL' if new else 'OK  '} {name}: {new} low-contrast widgets", flush=True)

print(flush=True)
if problems:
    with open("text_audit.txt", "w", encoding="utf-8") as fh:
        fh.write("LOW-CONTRAST (dark text on dark bg):\n")
        for p in problems:
            fh.write(repr(p) + "\n")
    print("wrote text_audit.txt", flush=True)
    sys.exit(1)
print("TEXT VISIBILITY AUDIT PASSED", flush=True)
root.destroy()
