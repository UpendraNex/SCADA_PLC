"""
Recipe manager - flattens a model definition to (key, label, value) rows,
applies rows back, and exports/imports recipes to/from Excel.

The flattened rows power:
  - the "Entry Name / Value" table on the settings screen
  - Excel export / import (openpyxl)
"""
import logging
from typing import Dict, List, Tuple

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Flatten / apply
# ---------------------------------------------------------------------------

def _mod_label(mod: dict, mi: int) -> str:
    return (mod.get("name") or f"MODULE{mi}").upper()


def _st_label(st: dict, si: int) -> str:
    return (st.get("name") or f"STATE{si}").upper()


def flatten_definition(d: Dict) -> List[Tuple[str, str, object]]:
    """Return list of (key, label, value). key is a stable machine path."""
    rows: List[Tuple[str, object]] = []

    # per-state measurement limits (include names so import is lossless)
    for mi, mod in enumerate(d.get("modules", [])):
        ml = _mod_label(mod, mi)
        rows.append((f"module.{mi}.name", f"{ml} MODULE NAME", mod.get("name", "")))
        for si, st in enumerate(mod.get("states", [])):
            sl = _st_label(st, si)
            rows.append((f"module.{mi}.state.{si}.name",
                         f"{ml} {sl} STATE NAME", st.get("name", "")))
            rows.append((f"module.{mi}.state.{si}.mvd_min",
                         f"{ml} {sl} MVD MIN", st.get("mvd_min", 0)))
            rows.append((f"module.{mi}.state.{si}.mvd_max",
                         f"{ml} {sl} MVD MAX", st.get("mvd_max", 0)))
            rows.append((f"module.{mi}.state.{si}.cur_min",
                         f"{ml} {sl} CURRENT MIN", st.get("cur_min", 0)))
            rows.append((f"module.{mi}.state.{si}.cur_max",
                         f"{ml} {sl} CURRENT MAX", st.get("cur_max", 0)))
            if "res_min" in st or "res_max" in st:
                rows.append((f"module.{mi}.state.{si}.res_min",
                             f"{ml} {sl} RESISTANCE MIN", st.get("res_min", 0)))
                rows.append((f"module.{mi}.state.{si}.res_max",
                             f"{ml} {sl} RESISTANCE MAX", st.get("res_max", 0)))
            if "status_reg" in st:
                rows.append((f"module.{mi}.state.{si}.status_reg",
                             f"{ml} {sl} BLOCK REG", st.get("status_reg", 0)))

    # per-module offsets / cycle / bypass
    for mi, mod in enumerate(d.get("modules", [])):
        ml = _mod_label(mod, mi)
        rows.append((f"module.{mi}.voltage_offset", f"{ml} MVD OFFSET",
                     mod.get("voltage_offset", 0)))
        rows.append((f"module.{mi}.current_offset", f"{ml} CURRENT OFFSET",
                     mod.get("current_offset", 0)))
        if "resistance_off" in mod:
            rows.append((f"module.{mi}.resistance_off", f"{ml} RESISTANCE OFF",
                         mod.get("resistance_off", 0)))
        rows.append((f"module.{mi}.test_cycle", f"{ml} TEST CYCLE",
                     mod.get("test_cycle", 0)))
        if "status_reg" in mod:
            rows.append((f"module.{mi}.status_reg", f"{ml} HEADER REG",
                         mod.get("status_reg", 0)))
        rows.append((f"module.{mi}.bypass", f"{ml} BYPASS",
                     1 if mod.get("bypass") else 0))

    # global params
    for k, v in (d.get("global") or {}).items():
        rows.append((f"global.{k}", k.replace("_", " ").upper(), v))

    # counters
    for k, v in (d.get("counters") or {}).items():
        rows.append((f"counter.{k}", k.replace("_", " ").upper(), v))

    # printer
    for k, v in (d.get("printer") or {}).items():
        rows.append((f"printer.{k}", k.replace("_", " ").upper(), v))

    # bypasses (0/1)
    for name, val in (d.get("bypasses") or {}).items():
        rows.append((f"bypass.{name}", name.upper(), 1 if val else 0))

    return rows


def apply_rows(d: Dict, entries: Dict[str, object]) -> Dict:
    """Apply {key: value} back into a definition dict (in place) and return it.

    The modules/states lists are grown to fit whatever indices appear in the
    keys, so importing a recipe with more modules/states than the template
    never fails with an index error. Module/state names are restored too.
    """
    _grow_structure(d, entries)
    for key, val in entries.items():
        parts = key.split(".")
        try:
            if parts[0] == "module":
                mi = int(parts[1])
                if len(parts) >= 5 and parts[2] == "state":
                    si = int(parts[3])
                    field = parts[4]
                    if field == "name":
                        d["modules"][mi]["states"][si]["name"] = str(val)
                    else:
                        d["modules"][mi]["states"][si][field] = _num(val, field)
                elif len(parts) == 3:
                    field = parts[2]
                    if field == "name":
                        d["modules"][mi]["name"] = str(val)
                    elif field == "bypass":
                        d["modules"][mi]["bypass"] = bool(_num(val))
                    else:
                        d["modules"][mi][field] = _num(val, field)
            elif parts[0] == "global":
                d.setdefault("global", {})[parts[1]] = _num(val)
            elif parts[0] == "counter":
                d.setdefault("counters", {})[parts[1]] = _num(val)
            elif parts[0] == "printer":
                d.setdefault("printer", {})[parts[1]] = str(val)
            elif parts[0] == "bypass":
                name = key[len("bypass."):]
                d.setdefault("bypasses", {})[name] = bool(_num(val))
        except (IndexError, KeyError, ValueError) as e:
            logger.error(f"apply_rows {key}: {e}")
    return d


def _grow_structure(d: Dict, entries: Dict[str, object]) -> None:
    """Ensure d['modules'] and each module's['states'] are large enough for the
    highest indices referenced in entries."""
    max_mod = -1
    max_state = {}  # mi -> max si
    for key in entries:
        parts = key.split(".")
        if parts[0] == "module" and len(parts) >= 2:
            try:
                mi = int(parts[1])
            except ValueError:
                continue
            max_mod = max(max_mod, mi)
            if len(parts) >= 5 and parts[2] == "state":
                try:
                    si = int(parts[3])
                except ValueError:
                    continue
                max_state[mi] = max(max_state.get(mi, -1), si)

    modules = d.setdefault("modules", [])
    while len(modules) <= max_mod:
        modules.append({})
    for mi, mod in enumerate(modules):
        si_needed = max_state.get(mi, -1)
        states = mod.setdefault("states", [])
        while len(states) <= si_needed:
            states.append({})


def _num(val, field: str = ""):
    """Coerce to int for register/cycle fields, else float."""
    try:
        if val is None or val == "":
            return 0
        if isinstance(val, str):
            val = val.strip()
        int_fields = ("coil", "amp_reg", "volt_reg", "res_reg", "status_reg",
                      "test_cycle", "model_no")
        if field in int_fields:
            return int(float(val))
        f = float(val)
        return int(f) if f.is_integer() and field in int_fields else f
    except (TypeError, ValueError):
        return 0.0


# ---------------------------------------------------------------------------
# Excel export / import
# ---------------------------------------------------------------------------
def export_recipes_excel(path: str, recipes: List[Dict]) -> bool:
    """Write one workbook: an 'Index' sheet + one sheet per recipe.
    Columns per recipe sheet: Key | Entry Name | Value"""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
    except ImportError:
        logger.error("openpyxl not installed")
        return False

    wb = Workbook()
    # Index sheet
    idx = wb.active
    idx.title = "Index"
    hdr_font = Font(bold=True, color="FFFFFF")
    hdr_fill = PatternFill("solid", fgColor="1F3044")
    idx.append(["Model Code", "Model Name", "Description", "Barcode Type"])
    for c in idx[1]:
        c.font = hdr_font
        c.fill = hdr_fill
    for d in recipes:
        idx.append([d.get("model_code", ""), d.get("model_name", ""),
                    d.get("description", ""), d.get("barcode_type", "")])
    idx.column_dimensions["A"].width = 16
    idx.column_dimensions["B"].width = 28
    idx.column_dimensions["C"].width = 30
    idx.column_dimensions["D"].width = 16

    # one sheet per recipe (sheet names max 31 chars, no special chars)
    used = {"Index"}
    for d in recipes:
        code = str(d.get("model_code", "RECIPE"))
        name = code
        n = 1
        while name in used:
            n += 1
            name = f"{code[:28]}_{n}"
        used.add(name)
        ws = wb.create_sheet(title=name[:31])
        ws.append(["Key", "Entry Name", "Value"])
        for c in ws[1]:
            c.font = hdr_font
            c.fill = hdr_fill
        for key, label, value in flatten_definition(d):
            ws.append([key, label, value])
        ws.column_dimensions["A"].width = 34
        ws.column_dimensions["B"].width = 30
        ws.column_dimensions["C"].width = 14
        for row in ws.iter_rows(min_row=2, min_col=3, max_col=3):
            for c in row:
                c.alignment = Alignment(horizontal="right")

    wb.save(path)
    logger.info(f"Exported {len(recipes)} recipes to {path}")
    return True


def import_recipes_excel(path: str) -> List[Dict]:
    """Read a workbook produced by export_recipes_excel (or compatible).
    Returns list of partial definitions: {model_code, model_name, ..., _entries}."""
    try:
        from openpyxl import load_workbook
    except ImportError:
        logger.error("openpyxl not installed")
        return []

    wb = load_workbook(path, data_only=True)
    # read index for names
    meta = {}
    if "Index" in wb.sheetnames:
        ws = wb["Index"]
        rows = list(ws.iter_rows(values_only=True))
        for r in rows[1:]:
            if not r or not r[0]:
                continue
            meta[str(r[0])] = {
                "model_code": str(r[0]),
                "model_name": str(r[1] or r[0]),
                "description": str(r[2] or ""),
                "barcode_type": str(r[3] or "Switch Old"),
            }

    results = []
    for sheet in wb.sheetnames:
        if sheet == "Index":
            continue
        ws = wb[sheet]
        entries = {}
        model_code = None
        model_name = None
        for r in ws.iter_rows(min_row=2, values_only=True):
            if not r or not r[0]:
                continue
            key, label, value = r[0], (r[1] or r[0]), r[2]
            entries[str(key)] = value
            # try to recover code/name from first info key if present
            if str(key).startswith("info."):
                pass
        # model code: prefer Index meta by sheet name, else sheet name
        code = None
        for c in meta:
            if c == sheet or sheet.startswith(c[:28]):
                code = c
                break
        if code is None:
            code = sheet
        base = meta.get(code, {})
        model_code = base.get("model_code", code)
        model_name = base.get("model_name", code)
        results.append({
            "model_code": model_code,
            "model_name": model_name,
            "description": base.get("description", ""),
            "barcode_type": base.get("barcode_type", "Switch Old"),
            "_entries": entries,
        })
    logger.info(f"Imported {len(results)} recipes from {path}")
    return results
