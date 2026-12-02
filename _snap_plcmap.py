"""Capture the PLC Address Mapping (common) + Setting screens for review."""
import time
import tkinter as tk
from PIL import Image
from PIL import ImageGrab

from main import SCADASystem

OUT = r"C:\Users\upend\Desktop\SCADA_VB_STYLE"

app = SCADASystem()
root = app.root

app._show_login()
app._on_login({"id": 1, "username": "admin", "role": "admin",
               "full_name": "Administrator", "permissions": {},
               "allowed_screens": set()})


def snap(name):
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    w, h = min(1600, sw - 20), min(880, sh - 60)
    root.geometry(f"{w}x{h}+10+10")
    root.deiconify()
    try:
        root.attributes("-topmost", True)
    except tk.TclError:
        pass
    root.lift()
    for _ in range(10):
        root.update_idletasks()
        root.update()
        time.sleep(0.08)
    x, y = root.winfo_rootx(), root.winfo_rooty()
    ww, hh = root.winfo_width(), root.winfo_height()
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(sw, x + ww), min(sh, y + hh)
    img = ImageGrab.grab(bbox=(x0, y0, x1, y1), all_screens=True)
    img.save(OUT + "\\" + name)
    print("saved:", OUT + "\\" + name, flush=True)
    return img


# PLC Address Mapping - COMMON map, no recipe panel
app._navigate("plcmap", "SW-1268T")
time.sleep(0.5)
snap("RESULT_PLC_MAP.png")


def _scroll_to_widget(w):
    """Scroll the screen's content canvas so widget w sits at the top."""
    canvas = app.screen.content.master
    for _ in range(6):
        root.update()
    y = w.winfo_rooty() - canvas.winfo_rooty() - 4
    total = max(1, app.screen.content.winfo_height())
    canvas.yview_moveto(max(0.0, min(1.0, y / total)))
    for _ in range(6):
        root.update()
    time.sleep(0.25)


def _find_frame_with_label(parent, text):
    for ch in parent.winfo_children():
        kids = ch.winfo_children()
        if kids:
            try:
                if str(kids[0].cget("text")).strip().upper() == text:
                    return ch
            except tk.TclError:
                pass
    return None


# ... Navigation band (Resistance Check row)
nav_band = _find_frame_with_label(app.screen.content, "NAVIGATION MODULE")
if nav_band is not None:
    _scroll_to_widget(nav_band)
    snap("RESULT_PLC_MAP_NAV.png")

# Setting screen - Recipe Number panel on top
app._show_menu()
app._navigate("general", "SW-1268T")
time.sleep(0.8)
img = snap("RESULT_SETTINGS.png")
# zoom of the Recipe No row (top of content)
scale = img.width / max(1, img.width)
crop = img.crop((0, int(60 * scale), int(700 * scale), int(120 * scale)))
crop = crop.resize((crop.width * 2, crop.height * 2), Image.LANCZOS)
crop.save(OUT + r"\RESULT_RECIPE_NO.png")
print("saved:", OUT + r"\RESULT_RECIPE_NO.png", flush=True)

# ... Navigation module panel - the RESISTANCE CHECK button (next to BYPASS)
nav_panel = next(
    (w for w in app.screen.modules_grid.winfo_children()
     if isinstance(w, tk.LabelFrame)
     and "navigation" in str(w.cget("text")).lower()), None)
if nav_panel is not None:
    _scroll_to_widget(nav_panel)
    snap("RESULT_SETTINGS_NAV.png")

try:
    app._on_logout()
except Exception:
    pass
root.destroy()
