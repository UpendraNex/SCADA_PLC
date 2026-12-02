"""One-off: remove the test residue value of the new Resistance Check
address (module.{nav}.res_check_reg) from the global map and every
recipe - the test wrote 120 and a later save resurrected it."""
import json

from database.db_handler import DatabaseHandler

db = DatabaseHandler()
removed = []

# 1) global map payload
raw = db.get_config("plc_map_global")
if raw:
    payload = json.loads(raw)
    changed = False
    for mod in payload.get("modules", []):
        if "res_check_reg" in mod:
            removed.append(("GLOBAL", mod.get("name", "?"),
                            mod.pop("res_check_reg")))
            changed = True
    if changed:
        db.set_config("plc_map_global", json.dumps(payload))

# 2) every recipe
for d in db.get_all_model_definitions():
    code = d.get("model_code", "?")
    changed = False
    for mod in d.get("modules", []):
        if "res_check_reg" in mod:
            removed.append((code, mod.get("name", "?"),
                            mod.pop("res_check_reg")))
            changed = True
    if changed:
        db.save_model_definition(code, d)

if removed:
    for code, name, val in removed:
        print(f"removed {code} / {name}: res_check_reg = {val}")
else:
    print("nothing to clean")
