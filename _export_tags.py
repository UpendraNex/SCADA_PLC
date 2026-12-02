"""
Export ALL tags (memory bits + data registers) used by the Testing screen,
Manual screen and Settings screen for EVERY switch model (recipe) to one
Excel file.  Columns match the PLC Address Mapping screen so the filled
file can be imported back later.
"""
import os
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

from database.db_handler import DatabaseHandler
from screens.settings_screen import (GLOBAL_REGS, GLOBAL_TYPES, FIELD_TYPES,
                                     norm_type)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   "TAGS_ALL_SCREENS.xlsx")

db = DatabaseHandler()

# which screens use each global register
GLOBAL_USE = {
    "recipe_no": "Settings",
    "msg": "Testing, Manual",
    "result": "Testing", "ok": "Testing", "ng": "Testing",
    "prod": "Testing", "target": "Testing, Settings",
    "batch": "Testing, Settings", "coupler": "Testing, Settings",
    "cycle": "Testing, Settings",
    "illum_amp": "Testing", "illum_volt": "Testing",
    "illum_status": "Testing", "pcb_volt": "Testing",
    "pcb_status": "Testing",
}

rows = []   # Model | Used In | Group | Tag Name | Bit/Reg | Addr | Type |
            # Access | Decimal/Chars | Hint

models = db.get_all_model_codes_with_defs()
for code in sorted(models):
    d = db.get_model_definition(code)
    if not d:
        continue
    meta = d.get("addr_meta", {})
    pm = d.get("plc_map", {})

    def meta_of(fkey, default, _meta=meta):
        saved = _meta.get(fkey) or {}
        return (norm_type(saved.get("type", default[0])),
                saved.get("access", default[1]))

    def extra_of(fkey, _meta=meta):
        """Decimal Point (FLOAT / SCALED INT) or Chars (STRING) option."""
        m = _meta.get(fkey) or {}
        if "dec" in m:
            return m["dec"]
        if "chars" in m:
            return m["chars"]
        return ""

    # ---------------- global registers ----------------
    for item in GLOBAL_REGS:
        key, label = item[0], item[1]
        hint = item[2] if len(item) > 2 else ""
        typ, acc = meta_of(f"plcmap.{key}", GLOBAL_TYPES[key])
        rows.append((code, GLOBAL_USE.get(key, "Testing"), "Global Registers",
                     label, "Data Register", pm.get(key, ""), typ, acc,
                     extra_of(f"plcmap.{key}"), hint))

    # ---------------- per module / per state ----------------
    for mi, mod in enumerate(d.get("modules", [])):
        gname = mod.get("name", f"Module {mi + 1}")
        typ, acc = meta_of(f"module.{mi}.status_reg", FIELD_TYPES["status_reg"])
        rows.append((code, "Testing", gname, "Header Reg (name block)",
                     "Data Register", mod.get("status_reg", ""), typ, acc,
                     extra_of(f"module.{mi}.status_reg"),
                     "0 gray / 1 yellow / 2 green / 3 red"))
        # Navigation (only module with resistance): check on/off flag
        if any("res_min" in s for s in mod.get("states", [])):
            typ, acc = meta_of(f"module.{mi}.res_check_reg",
                               FIELD_TYPES["res_check_reg"])
            rows.append((code, "Testing, Settings", gname, "Resistance Check",
                         "Memory Bit (coil)", mod.get("res_check_reg", ""),
                         typ, acc, extra_of(f"module.{mi}.res_check_reg"),
                         "1 = resistance check enabled / 0 = skipped"))
        for si, st in enumerate(mod.get("states", [])):
            sname = st.get("name", f"S{si}")
            # memory bit (coil) - shown on Testing, FORCED on Manual
            typ, acc = meta_of(f"module.{mi}.state.{si}.coil",
                               FIELD_TYPES["coil"])
            raw_coil = str((meta.get(
                f"module.{mi}.state.{si}.coil") or {}).get("type", "")
                ).strip().upper()
            if raw_coil in ("INT", "DINT", "SIGNED BIN16", "UNSIGNED BIN16",
                            "SIGNED BIN32", "UNSIGNED BIN32"):
                typ = "MEMORY BIT"   # a coil is a memory bit
            rows.append((code, "Testing, Manual", gname,
                         f"{sname} - Coil (memory bit)",
                         "Memory Bit (coil)", st.get("coil", ""), typ, acc,
                         extra_of(f"module.{mi}.state.{si}.coil"),
                         "small box: 0 faint gray / 1 blue"))
            for field, fname, hint in (
                    ("amp_reg", "Mesured Amp Reg", ""),
                    ("volt_reg", "Mesured Volt Reg", ""),
                    ("res_reg", "Mesured Res Reg",
                     "displayed on the Navigation module only"),
                    ("status_reg", "CHECK REG",
                     "check contact bit: big check box 0 dark gray / "
                     "1 yellow")):
                typ, acc = meta_of(f"module.{mi}.state.{si}.{field}",
                                   FIELD_TYPES[field])
                rows.append((code, "Testing", gname, f"{sname} - {fname}",
                             "Data Register", st.get(field, ""), typ, acc,
                             extra_of(f"module.{mi}.state.{si}.{field}"),
                             hint))

# ---------------- write Excel ----------------
wb = Workbook()
ws = wb.active
ws.title = "ALL TAGS"

HDRS = ["Model", "Used In (Screen)", "Group / Module", "Tag Name",
        "Bit / Register", "Address", "Data Type", "Access",
        "Decimal / Chars", "Hint"]
ws.append([f"ALL TAGS of Testing / Manual / Settings screens - "
           f"{len(models)} switch models, {len(rows)} tags"])
ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(HDRS))
ws["A1"].font = Font(bold=True, size=12, color="FFFFFF")
ws["A1"].fill = PatternFill("solid", fgColor="132B43")
ws["A1"].alignment = Alignment(horizontal="left", vertical="center")
ws.row_dimensions[1].height = 22

ws.append(HDRS)
for c in range(1, len(HDRS) + 1):
    cell = ws.cell(row=2, column=c)
    cell.font = Font(bold=True, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor="22B8E6")
    cell.alignment = Alignment(horizontal="center", vertical="center")

thin = Side(style="thin", color="D0D7E2")
prev_model = None
shade = False
for r in rows:
    if r[0] != prev_model:      # alternate shading per model block
        prev_model = r[0]
        shade = not shade
    ws.append(list(r))
    rr = ws.max_row
    for c in (1, 5, 6, 7, 8):
        ws.cell(row=rr, column=c).alignment = Alignment(horizontal="center")
    if shade:
        for c in range(1, len(HDRS) + 1):
            ws.cell(row=rr, column=c).fill = PatternFill("solid",
                                                         fgColor="EEF3F9")
    for c in range(1, len(HDRS) + 1):
        ws.cell(row=rr, column=c).border = Border(left=thin, right=thin,
                                                   top=thin, bottom=thin)

widths = [12, 18, 20, 28, 18, 10, 12, 12, 44]
for c, w in enumerate(widths, start=1):
    ws.column_dimensions[ws.cell(row=2, column=c).column_letter].width = w
ws.freeze_panes = "A3"
ws.auto_filter.ref = f"A2:{ws.cell(row=2, column=len(HDRS)).column_letter}" \
                     f"{ws.max_row}"

wb.save(OUT)
print(f"saved: {OUT}  ({len(models)} models, {len(rows)} tags)", flush=True)
