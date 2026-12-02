"""
Model definitions - modules, states, limits, counters per model (recipe style)
Definition JSON structure:
{
  "model_code": "SW-1267G",
  "model_name": "Control Switch LH",
  "model_no": 3,
  "recipe_no": 1,         # UNIQUE per recipe (user assigned or auto)
  "description": "...",
  "barcode_type": "Switch Old",
  "modules": [
    {"name": "Dipper Module", "bypass": false, "test_cycle": 2,
     "current_offset": 0.0, "voltage_offset": 0.0,
     "states": [
        {"name": "LOW", "coil": 0, "amp_reg": 100, "volt_reg": 101,
         "mvd_min": 0.0, "mvd_max": 0.55, "cur_min": 0.5, "cur_max": 5.0},
        ...
     ]}
  ],
  "global": {"illum_min":0.0,"illum_max":0.08,"debounce":0.2,"hold":0.2,
             "check_time":0.6,"dot_mark":1.0,"test_voltage":12.0},
  "counters": {"batch":10000,"coupler":10000,"target":0,"line_speed":500},
  "printer": {"qr_part":"","out_part":"","index_rev":"","supplier":"","bal_part":""},
  "bypasses": {"camera":true, "scanner":false, ...},
  "plc_map": {"result_reg": 6, "batch_reg": 0, "coupler_reg": 1,
              "ok_reg": 2, "ng_reg": 3, "prod_reg": 4, "target_reg": 5,
              "cycle_reg": 7}
}
"""
import logging
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# Coil / register address layout
FIRST_COIL = 0
FIRST_AMP_REG = 100       # measurements: amp, volt pairs
COUNTER_REGS = {"batch": 0, "coupler": 1, "ok": 2, "ng": 3, "prod": 4, "target": 5, "result": 6, "cycle": 7}

# Every switch shows the complete union of modules (user requirement: settings
# shows all modules for any selected recipe; a module is only hidden on the
# Testing screen when its BYPASS is on). Order matters for the 2-column
# settings grid: Call/ABS sits below Horn, Start below CNG,
# Navigation (the widest panel) shares a row with Keyless.
# Navigation carries the RESISTANCE limits (per state + module offset).
# (Pass Module was removed at the user's request.)
UNI_MODULES = [
    {"name": "Dipper Module", "states": ["LOW", "HIGH", "PASS"]},
    {"name": "Blinker Module", "states": ["LEFT", "RIGHT", "OFF"]},
    {"name": "Horn Module", "states": ["OFF", "HORN"]},
    {"name": "CNG Module", "states": ["PETROL", "CNG"]},
    {"name": "Call Module", "states": ["OFF", "ABS"]},
    {"name": "Start Module", "states": ["OFF", "START"]},
    {"name": "Navigation Module", "states": ["OFF", "UP", "DOWN", "LEFT", "RIGHT"],
     "resistance": True},
    {"name": "Keyless Module", "states": ["FREE", "PUSH"]},
    {"name": "Hazard Module", "states": ["OFF", "ON"]},
]

# Module variants per model family (kept for compatibility - every variant
# now resolves to the same complete module set)
MODULE_SETS = {
    "A": UNI_MODULES,
    "B": UNI_MODULES,
    "C": UNI_MODULES,
}

DEFAULT_BYPASSES = [
    "Camera Bypass", "ILLumination Current ByPass", "Blinker Limit Switch Bypass",
    "Scanner ByPass", "Wire Length Check ByPass", "PID ByPass",
    "Body Short ByPass", "Pressure Guage ByPass", "Printer ByPass",
    "Upper Cover Case ByPass", "PCB Voltage ByPass",
]


def build_default_definition(model_code: str, model_name: str, variant: str = "A") -> Dict:
    modules_def = MODULE_SETS.get(variant, MODULE_SETS["A"])
    coil = FIRST_COIL
    amp_reg = FIRST_AMP_REG
    modules = []
    for md in modules_def:
        states = []
        for sname in md["states"]:
            st = {
                "name": sname,
                "coil": coil,
                "amp_reg": amp_reg,
                "volt_reg": amp_reg + 1,
                "res_reg": amp_reg + 2,
                # OK/NG lamp register: 0 gray, 1 green OK, 2 red NG
                "status_reg": amp_reg + 3,
                "mvd_min": 0.0, "mvd_max": 0.550,
                "cur_min": 0.500, "cur_max": 5.000,
            }
            if md.get("resistance"):
                st["res_min"] = 0.0
                st["res_max"] = 0.0
            states.append(st)
            coil += 1
            amp_reg += 4
        mod = {
            "name": md["name"],
            "bypass": False,
            "test_cycle": 2,
            "current_offset": 0.0,
            "voltage_offset": 0.0,
            # register that colors the module NAME block on the testing
            # screen (0 faint gray / 1 yellow / 2 green / 3 red)
            "status_reg": amp_reg,
            "states": states,
        }
        amp_reg += 1
        if md.get("resistance"):
            mod["resistance_off"] = 0.0
        modules.append(mod)
    return {
        "model_code": model_code,
        "model_name": model_name,
        "model_no": 0,
        "recipe_no": 0,     # unique per recipe - auto-assigned on save
        "description": model_name,
        "barcode_type": "Switch Old",
        "image_path": "",
        "modules": modules,
        "global": {
            "illum_min": 0.000, "illum_max": 0.080, "illum_offset": 0.000,
            "pcb_volt_min": 0.000, "pcb_volt_max": 0.000, "pcb_volt_offset": 0.000,
            "debounce": 0.200, "hold": 0.200,
            "check_time": 0.600, "dot_mark": 1.0,
            "test_voltage": 12.000,
            "cam1_angle": 0.0, "cam2_angle": 0.0, "cam3_angle": 0.0,
            "cam1_pos": 0.0, "cam2_pos": 0.0, "cam3_pos": 0.0,
            "testing_angle": 0.0, "marking_angle": 0.0,
        },
        "counters": {"batch_preset": 10000, "coupler_preset": 10000,
                     "target": 0, "line_speed": 500},
        "printer": {"qr_part": "96311070000", "out_part": "963.11.070.000",
                    "index_rev": "003", "supplier": "100221", "bal_part": "JP401417"},
        "bypasses": {name: (name in ("Camera Bypass", "Wire Length Check ByPass",
                                     "Upper Cover Case ByPass"))
                     for name in DEFAULT_BYPASSES},
        # plc_map: counters/flags + illumination + pcb voltage registers
        "plc_map": dict(COUNTER_REGS, **{
            "illum_amp": 30, "illum_volt": 31, "illum_status": 32,
            "pcb_volt": 33, "pcb_status": 34,
        }),
    }


def rebuild_for_variant(d: Dict, variant: str) -> Dict:
    """Rebuild a definition whose stored module structure does not match the
    configured variant (the old Excel-import bug flattened every model to the
    variant-A template). User data is carried over by name:
      - per-state limits (mvd/cur min/max) where module + state names match
      - global / counters / printer parameters (key-wise)
      - bypass values and module bypass flags (by name)
    The PLC map and coil/register layout reset to the fresh variant's defaults
    because renumbering the structure invalidates old addresses."""
    fresh = build_default_definition(d.get("model_code", ""),
                                     d.get("model_name")
                                     or d.get("model_code", ""), variant)
    fresh["description"] = d.get("description", fresh.get("description"))
    fresh["barcode_type"] = d.get("barcode_type", fresh.get("barcode_type"))
    fresh["model_no"] = d.get("model_no", 0)
    fresh["recipe_no"] = d.get("recipe_no", 0)  # keep its unique number
    fresh["image_path"] = d.get("image_path", "")
    for section in ("global", "counters", "printer"):
        fresh[section].update(d.get(section) or {})
    stored_bypasses = d.get("bypasses") or {}
    for name in fresh.get("bypasses", {}):
        if name in stored_bypasses:
            fresh["bypasses"][name] = bool(stored_bypasses[name])
    stored_mods = {m.get("name"): m for m in d.get("modules", [])}
    for fmod in fresh["modules"]:
        smod = stored_mods.get(fmod.get("name"))
        if not smod:
            continue
        fmod["bypass"] = bool(smod.get("bypass", False))
        for k in ("voltage_offset", "current_offset", "test_cycle",
                  "resistance_off"):
            if k in smod:
                fmod[k] = smod[k]
        stored_states = {s.get("name"): s for s in smod.get("states", [])}
        for fst in fmod["states"]:
            sst = stored_states.get(fst.get("name"))
            if not sst:
                continue
            for k in ("mvd_min", "mvd_max", "cur_min", "cur_max",
                      "res_min", "res_max"):
                if k in sst:
                    fst[k] = sst[k]
    return fresh


class ModelManager:
    def __init__(self, db_handler):
        self.db = db_handler
        self._defs: Dict[str, Dict] = {}
        self._rcp_checked: set = set()   # recipes whose number was validated

    def get_definition(self, model_code: str) -> Optional[Dict]:
        if model_code in self._defs:
            return self._defs[model_code]
        d = self.db.get_model_definition(model_code)
        if d:
            d = self._ensure_registers(d)
            self._defs[model_code] = d
        return d

    def save_definition(self, definition: Dict) -> bool:
        code = definition.get("model_code", "")
        if not code:
            return False
        # every recipe carries a UNIQUE recipe number: the user sets one in
        # Setting, otherwise the software assigns the next free number
        if not isinstance(definition.get("recipe_no"), int) \
                or definition["recipe_no"] < 1:
            definition["recipe_no"] = self.next_recipe_no(exclude_code=code)
        ok = self.db.save_model_definition(code, definition)
        if ok:
            self._defs[code] = definition
        return ok

    # ---------------- unique recipe numbers ----------------
    def _used_recipe_nos(self, exclude_code: str = "") -> set:
        used = set()
        for o in self.db.get_all_model_definitions():
            if o.get("model_code") == exclude_code:
                continue
            n = o.get("recipe_no")
            if isinstance(n, int) and n > 0:
                used.add(n)
        for c2, dd in self._defs.items():
            if c2 == exclude_code:
                continue
            n = dd.get("recipe_no")
            if isinstance(n, int) and n > 0:
                used.add(n)
        return used

    def next_recipe_no(self, exclude_code: str = "") -> int:
        """Smallest positive recipe number no other recipe uses."""
        used = self._used_recipe_nos(exclude_code)
        nn = 1
        while nn in used:
            nn += 1
        return nn

    def recipe_no_owner(self, number: int,
                        exclude: str = "") -> Optional[str]:
        """Model code that already uses this recipe number (None = free)."""
        if number < 1:
            return None
        for o in self.db.get_all_model_definitions():
            if o.get("model_code") != exclude and o.get("recipe_no") == number:
                return o.get("model_code")
        for c2, dd in self._defs.items():
            if c2 != exclude and dd.get("recipe_no") == number:
                return c2
        return None

    def _migrate_recipe_no(self, d: Optional[Dict]) -> Optional[Dict]:
        """Every recipe carries a UNIQUE positive recipe number; the software
        assigns one automatically when the user did not (yet)."""
        if not d:
            return d
        code = d.get("model_code", "")
        if code in self._rcp_checked:
            return d
        used = self._used_recipe_nos(exclude_code=code)
        self._rcp_checked.add(code)
        n = d.get("recipe_no")
        if isinstance(n, int) and n > 0 and n not in used:
            return d
        nn = 1
        while nn in used:
            nn += 1
        d["recipe_no"] = nn
        self.save_definition(d)
        logger.info(f"Assigned recipe number {nn} to {code}")
        return d

    def _migrate_nav_order(self, d: Optional[Dict]) -> Optional[Dict]:
        """Navigation states in the standard single-column sequence
        OFF / UP / DOWN / LEFT / RIGHT (it used to be a cross layout in
        the order OFF, LEFT, RIGHT, UP, DOWN). Reorders the stored states
        so every screen - Testing, Setting, map, export - shows the same
        sequence; each state keeps its own limits and PLC addresses."""
        if not d:
            return d
        want = ["OFF", "UP", "DOWN", "LEFT", "RIGHT"]
        changed = False
        for mod in d.get("modules", []):
            states = mod.get("states", [])
            if len(states) != len(want):
                continue
            names = [str(s.get("name", "")).strip().upper() for s in states]
            if names == want or sorted(names) != sorted(want):
                continue
            by_name = {str(s.get("name", "")).strip().upper(): s
                       for s in states}
            mod["states"] = [by_name[n] for n in want]
            changed = True
        if changed:
            self.save_definition(d)
            logger.info("Navigation states reordered to " + " / ".join(want))
        return d

    def build_default(self, model_code: str, model_name: str,
                      variant: str = "A") -> Dict:
        """Return a fresh default definition (not saved)."""
        return build_default_definition(model_code, model_name, variant)

    def ensure_definition(self, model_code: str, model_name: str, variant: str = "A") -> Dict:
        d = self.get_definition(model_code)
        if not d:
            d = build_default_definition(model_code, model_name, variant)
            self.save_definition(d)
            logger.info(f"Seeded definition for {model_code} (variant {variant})")
            return d
        # Navigation single-column sequence FIRST: the self-heal below
        # compares the stored state ORDER with the seed, so migrating
        # first prevents a rebuild (which would reset PLC addresses)
        d = self._migrate_nav_order(d)
        # self-heal: stored structure must match the configured variant
        # (module names AND each module's state list - e.g. Navigation
        # gained an OFF state, so matching names alone is not enough)
        expected_mods = MODULE_SETS.get(variant, MODULE_SETS["A"])
        expected = [m["name"] for m in expected_mods]
        stored = [m.get("name") for m in d.get("modules", [])]
        stored_by_name = {m.get("name"): m for m in d.get("modules", [])}
        states_ok = all(
            [s.get("name") for s in stored_by_name.get(em["name"], {})
             .get("states", [])] == list(em.get("states", []))
            for em in expected_mods)
        if stored != expected or not states_ok:
            d = rebuild_for_variant(d, variant)
            self.save_definition(d)
            logger.warning(
                f"Rebuilt {model_code} to variant {variant}: "
                f"{len(stored)} -> {len(expected)} modules"
                + ("" if states_ok else " (state list updated)"))
        return self._migrate_recipe_no(self._migrate_module_status(d))

    def get_or_create(self, model_code: str) -> Optional[Dict]:
        d = self.get_definition(model_code)
        if not d:
            d = self.db.get_model_definition(model_code)
            if d:
                self._defs[model_code] = d
            else:
                # auto-create a default definition so modules always visible
                d = build_default_definition(model_code, model_code, "A")
                self.save_definition(d)
                logger.info(f"Auto-created definition for {model_code}")
        d = self._ensure_registers(d)
        d = self._migrate_nav_order(d)
        d = self._migrate_resistance(d)
        d = self._migrate_bypasses(d)
        d = self._migrate_module_status(d)
        d = self._migrate_recipe_no(d)
        return d

    def _migrate_module_status(self, d: Optional[Dict]) -> Optional[Dict]:
        """Give every module a status_reg (register that colors its name
        block) and every contact a status_reg (its OK/NG lamp) when missing;
        assigned above the highest register in use."""
        if not d:
            return d
        mods = d.get("modules", [])
        if not mods:
            return d
        states = [st for m in mods for st in m.get("states", [])]
        if (all(m.get("status_reg") is not None for m in mods)
                and all(st.get("status_reg") is not None for st in states)):
            return d
        used = {FIRST_AMP_REG - 1}
        for mod in mods:
            if isinstance(mod.get("status_reg"), int):
                used.add(mod["status_reg"])
            for st in mod.get("states", []):
                for k in ("amp_reg", "volt_reg", "res_reg", "status_reg"):
                    if isinstance(st.get(k), int):
                        used.add(st[k])
        for v in (d.get("plc_map") or {}).values():
            if isinstance(v, int) and v >= FIRST_AMP_REG:
                used.add(v)
        nxt = max(used) + 1
        changed = False
        for mod in mods:
            if mod.get("status_reg") is None:
                mod["status_reg"] = nxt
                nxt += 1
                changed = True
        # per-contact OK/NG lamp registers (after the module headers)
        nxt = max(used | {m["status_reg"] for m in mods
                          if isinstance(m.get("status_reg"), int)}) + 1
        for mod in mods:
            for st in mod.get("states", []):
                if st.get("status_reg") is None:
                    st["status_reg"] = nxt
                    nxt += 1
                    changed = True
        if changed:
            self.save_definition(d)
            logger.warning(
                f"Added module/contact status registers for {d.get('model_code')}")
        return d

    def _ensure_registers(self, d: Optional[Dict]) -> Optional[Dict]:
        """Rebuild the sequential coil/amp/volt/res layout for definitions whose
        states lost their coil or measurement registers (e.g. an Excel import
        that did not carry register columns). States with a complete set are
        never touched when the whole definition is intact; missing res_reg only
        is left to _migrate_resistance."""
        if not d:
            return d
        states = [st for m in d.get("modules", []) for st in m.get("states", [])]
        if not states:
            return d
        if all(st.get("coil") is not None and st.get("amp_reg") is not None
               and st.get("volt_reg") is not None for st in states):
            return d
        coil, amp = FIRST_COIL, FIRST_AMP_REG
        for st in states:
            st["coil"] = coil
            coil += 1
            st["amp_reg"] = amp
            st["volt_reg"] = amp + 1
            st["res_reg"] = amp + 2
            amp += 3
        self.save_definition(d)
        logger.warning(f"Rebuilt state register layout for {d.get('model_code')}")
        return d

    def _migrate_resistance(self, d: Optional[Dict]) -> Optional[Dict]:
        """Add res_reg to any state that lacks it (definitions seeded before
        resistance existed). Assigns registers after the highest used one so
        nothing collides."""
        if not d:
            return d
        used = set()
        for mod in d.get("modules", []):
            for st in mod.get("states", []):
                for k in ("coil", "amp_reg", "volt_reg", "res_reg"):
                    if st.get(k) is not None:
                        used.add(st[k])
        pm = d.get("plc_map", {})
        used.update(v for v in pm.values() if isinstance(v, int))
        # start measuring registers above the amp/volt block
        nxt = (max((v for v in used if v >= FIRST_AMP_REG), default=FIRST_AMP_REG - 1)
               + 1)
        changed = False
        for mod in d.get("modules", []):
            for st in mod.get("states", []):
                if st.get("res_reg") is None:
                    # prefer volt_reg+1 when free, else the next free block
                    cand = (st.get("volt_reg") or 0) + 1
                    while cand in used:
                        cand = nxt
                        nxt += 1
                    st["res_reg"] = cand
                    used.add(cand)
                    changed = True
        if changed:
            self.save_definition(d)
            logger.info(f"Migrated resistance registers for {d.get('model_code')}")
        return d

    def _migrate_bypasses(self, d: Optional[Dict]) -> Optional[Dict]:
        """Add any bypass entries missing from a stored definition (e.g. the
        PCB Voltage bypass added later). Missing entries default to off."""
        if not d:
            return d
        byps = d.setdefault("bypasses", {})
        changed = False
        for name in DEFAULT_BYPASSES:
            if name not in byps:
                byps[name] = False
                changed = True
        if changed:
            self.save_definition(d)
            logger.info(f"Migrated bypass entries for {d.get('model_code')}")
        return d
