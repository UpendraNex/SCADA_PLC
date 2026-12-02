"""Capture a Tk window's OWN pixels via PrintWindow - correct even when
another window (photo viewer, review pane) overlaps it on the screen.
Returns a PIL Image of the client area (w x h), or None on failure."""
import ctypes
from ctypes import wintypes

from PIL import Image


def grab_window(root, w, h):
    u32 = ctypes.windll.user32
    g32 = ctypes.windll.gdi32
    try:
        hwnd = wintypes.HWND(int(root.winfo_id()))
    except Exception:
        return None
    rect = wintypes.RECT()
    if not u32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None
    ww = rect.right - rect.left
    wh = rect.bottom - rect.top
    if ww <= 0 or wh <= 0 or w <= 0 or h <= 0:
        return None
    # client-area origin inside the window bitmap
    pt = wintypes.POINT(0, 0)
    u32.ClientToScreen(hwnd, ctypes.byref(pt))
    ox = pt.x - rect.left
    oy = pt.y - rect.top
    hdc = u32.GetWindowDC(hwnd)
    if not hdc:
        return None
    mem = g32.CreateCompatibleDC(hdc)
    hbmp = g32.CreateCompatibleBitmap(hdc, ww, wh)
    old = g32.SelectObject(mem, hbmp)
    ok = u32.PrintWindow(hwnd, mem, 2)   # PW_RENDERFULLCONTENT

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [
            ("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
            ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
            ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
            ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
            ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
            ("biClrImportant", wintypes.DWORD)]

    bi = BITMAPINFOHEADER()
    bi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bi.biWidth = ww
    bi.biHeight = -wh          # top-down
    bi.biPlanes = 1
    bi.biBitCount = 32
    buf = ctypes.create_string_buffer(ww * wh * 4)
    g32.SelectObject(mem, old)
    g32.GetDIBits(mem, hbmp, 0, wh, buf, ctypes.byref(bi), 0)
    g32.DeleteObject(hbmp)
    g32.DeleteDC(mem)
    u32.ReleaseDC(hwnd, hdc)
    if not ok:
        return None
    img = Image.frombuffer("RGB", (ww, wh), buf, "raw", "BGRX", 0, 1)
    x0, y0 = max(0, ox), max(0, oy)
    x1, y1 = min(ww, ox + w), min(wh, oy + h)
    if x1 <= x0 or y1 <= y0:
        return None
    img = img.crop((x0, y0, x1, y1))
    # all black = PrintWindow rendered nothing useful here
    if img.getextrema() == [(0, 0), (0, 0), (0, 0)]:
        return None
    return img
