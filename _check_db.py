import sqlite3, json
from models.recipe_manager import flatten_definition

c = sqlite3.connect("scada.db")
c.row_factory = sqlite3.Row
for code in ["SW-1268T", "SW-TEST1"]:
    r = c.execute("SELECT definition FROM model_definitions WHERE model_code=?",
                  (code,)).fetchone()
    if not r:
        print(code, ": NOT IN DB")
        continue
    d = json.loads(r["definition"])
    mods = d.get("modules", [])
    nstates = sum(len(m.get("states", [])) for m in mods)
    bypass = len(d.get("bypasses", {}))
    glob = len(d.get("global", {}))
    rows = len(flatten_definition(d))
    print(f"{code}: modules={len(mods)} states={nstates} "
          f"bypasses={bypass} global={glob} flatten_rows={rows}")
