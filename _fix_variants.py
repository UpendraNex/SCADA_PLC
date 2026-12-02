"""One-time structural repair: every model was stored with the variant-A
(5-module) structure regardless of its configured variant, because the old
Excel-import bug rebuilt definitions from a variant-A template.

Runs ModelManager.ensure_definition, which now self-heals the structure
(carries over limits / params / bypass values by name). Safe to run
repeatedly; also runs automatically on every app startup via main._seed.
"""
import os
import sys
import logging

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
logging.basicConfig(level=logging.WARNING, format="%(message)s")

import yaml

from database.db_handler import DatabaseHandler
from models.model_manager import ModelManager, MODULE_SETS

cfg = yaml.safe_load(open("config.yaml", encoding="utf-8")) or {}
db = DatabaseHandler()
mgr = ModelManager(db)

print(f"{'model':10} {'variant':8} {'modules':8} status")
problems = 0
for m in cfg.get("models", []):
    code = m["model_code"]
    name = m.get("model_name", code)
    variant = m.get("variant", "A")
    d = mgr.ensure_definition(code, name, variant)
    n = len(d.get("modules", []))
    exp_mods = MODULE_SETS.get(variant, MODULE_SETS["A"])
    by_name = {mm.get("name"): mm for mm in d.get("modules", [])}
    # module count AND per-module state lists must match the template
    states_ok = all(
        [s.get("name") for s in by_name.get(em["name"], {}).get("states", [])]
        == list(em.get("states", [])) for em in exp_mods)
    if n == len(exp_mods) and states_ok:
        status = "OK"
    else:
        status = f"MISMATCH (expected {len(exp_mods)} modules" + \
                ("" if n == len(exp_mods) else "") + \
                (", state lists differ)" if not states_ok else ")")
        problems += 1
    print(f"{code:10} {variant:8} {n:<8} {status}")

print(f"\n{problems} mismatches remaining")
sys.exit(1 if problems else 0)
