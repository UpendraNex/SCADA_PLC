"""
Unified theme for all SCADA screens - modern dark, consistent colors
Import with: from screens.theme import *
"""

# backgrounds
BG = "#0F1724"          # main background (deep navy)
BG_DARK = BG
BG_SIDEBAR = "#0A111B"
PANEL = "#182433"       # panel bg
BG_PANEL = PANEL
CARD = "#1F3044"        # elevated card
BG_CARD = CARD
BG_CARD2 = "#252D3C"    # slightly lighter card (blocks, strips)
COL_BG = PANEL          # module column bg
HEADER = "#132B43"      # title/header bars
TITLE_BG = HEADER
HDR_BG = HEADER
FIELD_BG = "#0B111B"    # entry fields

# accents
ACCENT = "#22B8E6"      # cyan - primary actions
ACCENT2 = "#F5A623"     # amber - secondary/manual
ORANGE = ACCENT2
HEADER_AUTO = ACCENT2   # auto mode module headers (amber)
HEADER_MANUAL = "#25D07D"  # manual mode module headers (green)

# status
GREEN = "#25D07D"
RED = "#E5484D"
YELLOW = "#F5C518"

# text
FG = "#E8EEF5"
WHITE = "#E8EEF5"
TEXT = FG
TITLE_FG = FG
HDR_FG = FG
GRAY = "#7C93AB"
MUTED = GRAY
BTN_FG = FG

# buttons / rows
BTN_BG = "#24374D"
BTN_ON = GREEN
BTN_OFF = "#31445C"
ROW_ALT = "#14202E"
ROW_SEL = ACCENT

# fonts
FONT_MONO = ("Consolas", 10)
FONT_LABEL = ("Segoe UI", 9)
FONT_SMALL = ("Segoe UI", 8)
FONT_TITLE = ("Segoe UI", 11, "bold")
FONT_VALUE = ("Consolas", 13, "bold")

__all__ = [
    "BG", "BG_DARK", "BG_SIDEBAR", "PANEL", "BG_PANEL", "CARD", "BG_CARD",
    "BG_CARD2", "COL_BG", "HEADER", "TITLE_BG", "HDR_BG", "FIELD_BG",
    "ACCENT", "ACCENT2", "ORANGE", "HEADER_AUTO", "HEADER_MANUAL",
    "GREEN", "RED", "YELLOW",
    "FG", "WHITE", "TEXT", "TITLE_FG", "HDR_FG", "GRAY", "MUTED", "BTN_FG",
    "BTN_BG", "BTN_ON", "BTN_OFF", "ROW_ALT", "ROW_SEL",
    "FONT_MONO", "FONT_LABEL", "FONT_SMALL", "FONT_TITLE", "FONT_VALUE",
]


def style_treeview(style_name, style):
    """Apply theme to a ttk.Treeview style"""
    style.configure(style_name, background=PANEL, foreground=FG,
                    fieldbackground=PANEL, rowheight=24, font=("Segoe UI", 9))
    style.configure(style_name + ".Heading", background=HDR_BG, foreground=HDR_FG,
                    font=("Segoe UI", 9, "bold"))
    style.map(style_name, background=[("selected", ROW_SEL)],
              foreground=[("selected", BG)])
