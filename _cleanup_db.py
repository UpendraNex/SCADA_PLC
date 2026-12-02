"""One-time repair for pollution written by the old buggy save/import code:
  1. bypasses dict grew mangled duplicates each Save (off-by-one key slice
     dropped the first character: "Camera Bypass" -> "amera Bypass" -> ...)
  2. plc_map was overwritten with the whole definition on Excel import
     (operator-precedence bug: `a or {}.get(...)` returned `a`)
State registers (coil/amp/volt/res) are repaired automatically on load by
ModelManager._ensure_registers, so this script only fixes bypasses + plc_map.
Safe to run repeatedly.
"""
import json
import sqlite3
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from models.model_manager import DEFAULT_BYPASSES, COUNTER_REGS

DEFAULT_ON = {"Camera Bypass", "Wire Length Check ByPass", "Upper Cover Case ByPass"}
DEFAULT_PLC = dict(COUNTER_REGS, illum_amp=30, illum_volt=31, illum_status=32,
                   pcb_volt=33, pcb_status=34)

os.chdir(os.path.dirname(os.path.abspath(__file__)))


def fix_bypasses(d):
    old = d.get("bypasses") or {}
    clean = {name: bool(old.get(name, name in DEFAULT_ON))
             for name in DEFAULT_BYPASSES}
    dropped = []
    for k, v in old.items():
        if k in DEFAULT_BYPASSES:
            continue
        # mangled fragments are suffixes/substrings of a default name, or ""
        if k == "" or any(k in dn for dn in DEFAULT_BYPASSES):
            dropped.append(k)
            continue
        clean[k] = bool(v)          # keep any genuinely custom bypass
    d["bypasses"] = clean
    return len(dropped) or (set(clean) != set(old)), dropped


def fix_plc_map(d):
    pm = d.get("plc_map")
    if not isinstance(pm, dict):
        d["plc_map"] = dict(DEFAULT_PLC)
        return True, "missing"
    depth = 0
    while ("modules" in pm or "model_code" in pm) and depth < 10:
        inner = pm.get("plc_map")
        pm = dict(inner) if isinstance(inner, dict) else {}
        depth += 1
    if not depth:
        return False, None
    if not pm or not all(isinstance(v, int) for v in pm.values()):
        pm = dict(DEFAULT_PLC)
        note = "restored-default"
    else:
        note = "recovered-nested"
    d["plc_map"] = pm
    return True, note


def main():
    conn = sqlite3.connect("scada.db")
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT model_code, definition FROM model_definitions").fetchall()
    fixed = 0
    for r in rows:
        code = r["model_code"]
        d = json.loads(r["definition"])
        changed = False
        ok1, dropped = fix_bypasses(d)
        ok2, note = fix_plc_map(d)
        if dropped:
            print(f"  {code}: dropped {len(dropped)} mangled bypass keys "
                  f"e.g. {dropped[:3]}")
        if note:
            print(f"  {code}: plc_map -> {note}")
        changed = ok1 or ok2
        if changed:
            conn.execute(
                "UPDATE model_definitions SET definition=? WHERE model_code=?",
                (json.dumps(d), code))
            fixed += 1
    conn.commit()
    conn.close()

    # remove leftover test recipes from auth.db models table
    removed = 0
    if os.path.exists("auth.db"):
        a = sqlite3.connect("auth.db")
        a.row_factory = sqlite3.Row
        for r in a.execute(
                "SELECT id FROM models WHERE model_code LIKE 'SW-TEST%'").fetchall():
            a.execute("DELETE FROM user_model_access WHERE model_id=?", (r["id"],))
            a.execute("DELETE FROM models WHERE id=?", (r["id"],))
            removed += 1
        a.commit()
        a.close()
    print(f"repaired {fixed} definitions, removed {removed} leftover test models")


if __name__ == "__main__":
    main()
