"""Capture the testing screen for visual review (admin, offline, PLC=0)."""
import time
import tkinter as tk
from PIL import Image
from PIL import ImageGrab

from main import SCADASystem
from _grabwin import grab_window

OUT = r"C:\Users\upend\Desktop\SCADA_VB_STYLE"

app = SCADASystem()
root = app.root

app._show_login()
app._on_login({"id": 1, "username": "admin", "role": "admin",
               "full_name": "Administrator", "permissions": {},
               "allowed_screens": set()})
app._navigate("testing", "SW-1268T")
# review shot: show EVERY module (the stored recipe currently has several
# modules bypassed from the user's own Settings testing) - in-memory only,
# nothing is saved
for m in app.screen.definition.get("modules", []):
    m["bypass"] = False
app.screen._build_modules()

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
# own-window capture first (immune to overlapping windows on screen)
own = grab_window(root, ww, hh)
if own is not None:
    own.save(OUT + r"\_snap_own.png")
    img = own
    print("capture: own-window", flush=True)
else:
    img = ImageGrab.grab(bbox=(x0, y0, x1, y1), all_screens=True)
    print("capture: ImageGrab FALLBACK (overlap possible)", flush=True)
img.save(OUT + r"\RESULT_TESTING_SCREEN.png")

# zoomed crop of the right info panel (TEST lamp below Reset Counters)
scale = img.width / max(1, (x1 - x0))
cx0 = max(0, img.width - int(340 * scale))
crop = img.crop((cx0, 0, img.width, img.height))
crop = crop.resize((crop.width * 2, crop.height * 2), Image.LANCZOS)
crop.save(OUT + r"\RESULT_INFO_PANEL.png")

try:
    app._on_logout()
except Exception:
    pass
root.destroy()
print("saved:", OUT + r"\RESULT_TESTING_SCREEN.png")
