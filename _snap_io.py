"""Capture the Input&Output + Comments screens for visual review (admin)."""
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


app._navigate("io", "SW-1268T")
time.sleep(0.5)
snap("RESULT_IO_SCREEN.png")

app._show_menu()
app._navigate("comments", "SW-1268T")
time.sleep(0.5)
snap("RESULT_COMMENTS_SCREEN.png")

try:
    app._on_logout()
except Exception:
    pass
root.destroy()
