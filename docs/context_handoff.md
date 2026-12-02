# Context Handoff

> This file is a **snapshot for any future session / developer** picking up the project. It
> captures the environment, verified facts, gotchas, work state and next moves. For the full
> feature guide see [`README.md`](README.md); for the requirements backlog see [`goal.md`](goal.md).

---

## 1. Environment & locations

- **Active codebase:** `C:\Users\upend\Desktop\SCADA_VB_STYLE`
  - Older folders `C:\Users\upend\Desktop\SCADA PYTHON` and `SCADA PROJECT` are **stale** — do
    not work in them.
- **Session working dir** may be `C:\Users\upend\Documents\Default Project`; always operate on
  the Desktop path above.
- **Python:** use `.\venv\Scripts\python.exe` from the active codebase (Python 3.12).
- **Platform:** Windows; screen 1536×864; PowerShell.
- **Today's date:** 2026-11-18 (docs created); earlier rounds dated 04-Nov / 17-Nov 2026.

### Run

```powershell
cd "C:\Users\upend\Desktop\SCADA_VB_STYLE"
.\venv\Scripts\python.exe main.py
```

Bring an already-running window to front: `New-Object -ComObject WScript.Shell` →
`.AppActivate("SCADA System")` (returns True when successful). App last confirmed under PID
10520 on 17-Nov; a later launch attempt returned ambiguous PIDs (9120 / 11784) — verify by
process path if stale.

### Verified logins (live `auth.db`, 2026-11-18)

| User | Password | Role |
|---|---|---|
| `admin` | `admin` | admin |
| `engineer` | `engineer` | engineer |
| `viewer` | `viewer` | viewer |
| `nexgensis` | `nexgensis` | developer |
| `operator` | **unknown** (not `operator`) | operator |

- Source seeds only admin/engineer/operator/viewer; developer (`nexgensis`) was added manually.
- There is **no** `developer/developer` login despite older notes.
- `operator` password was changed; reset via User Configuration as admin.

---

## 2. Architecture quick reference

- Entry: `main.py` (`SCADASystem`). Login → `_show_menu()` → `_navigate(key, model_code)`.
- Navigation keys map to: `testing` / `manual` (both `TestingScreen`, manual via subclass),
  `report`, `general` (`SettingsScreen` mode `params`), `plcmap` (mode `plcmap`), `users`,
  `print`, `change`, `io`, `comments`.
- Polling core: `core/data_manager.py` — `COIL_BLOCK_START=0`, `COIL_BLOCK_SIZE=64`,
  `REG_BLOCKS=[(0,100),(100,120)]`, `IO_X_BASE=6000`, `IO_Y_BASE=6100`, `IO_BLOCK_SIZE=64`,
  `RECONNECT_INTERVAL_S=5`, scan 100 ms. Offline = zeros/gray, `simulated` always False.
- Transports: `communication/modbus_tcp.py`, `communication/modbus_rtu.py` — **both currently
  pass `slave=self.unit_id` which pymodbus 3.15 rejects** (expects `device_id`); live reads are
  therefore broken until fixed.
- DB: `auth.db` (`users`, `models`, `user_model_access`, `role_access`); `scada.db`
  (`model_definitions`, `counter_values`, `tests`, `io_tags`, `comments`, `app_config`,
  `tag_history`, `alarms`). Table is `model_definitions`, **not** `models`.
- Global PLC map: `app_config` row `plc_map_global` = `{plc_map, addr_meta, custom_map, modules}`.

### Key algorithms (do not regress)

- **Common map save** (`settings_screen.py`): name-based state matching, order-based module
  matching; pushes `("status_reg","res_check_reg")` + per-state
  `coil/amp_reg/volt_reg/res_reg/status_reg` into every recipe.
- **Nav order migration** (`model_manager.py` `_migrate_nav_order`): reorders whole state dicts
  (each keeps its fields); called in `ensure_definition` **before** self-heal and in
  `get_or_create`. Seed order `["OFF","UP","DOWN","LEFT","RIGHT"]`.
- **Global payload heal** (`settings_screen.py` `_fix_nav_order`): reorders payload nav states
  but keeps addresses **by position** (matches pushed recipes:
  OFF=14/192, UP=15/193, DOWN=16/194, LEFT=17/195, RIGHT=18/196).
- **Compact nav** in Testing: `compact=True` (font 9/6, csp=2, btn_wrap pady 2/2, cell pady
  4); other modules use cell pady 8. Limits strip shares modules-grid row 1 for alignment.
- **Contact colors:** small box coil 0 faint gray / 1 blue `#2D7FF9`; big check 0 dark gray /
  1 yellow (strip behind small box only); header reg 0/1/2/3 gray/yellow/green/red;
  TEST lamp 0/1/2 gray/green/red.

---

## 3. Current work state (as of 2026-11-18)

### Completed
- All prior rounds (colors, Settings, comm, user config, developer gating, illum/PCB, IO,
  Comments, common PLC map, Recipe No Reg, photo-accurate map table, MSG Reg, tag export,
  limits strip, Resistance Check).
- Nav single-column round: seed + migration (all 10 recipes
  `['OFF','UP','DOWN','LEFT','RIGHT']`), cross layout removed, name-based push, tests updated.
- All 5 suites PASS: `test_screen.py`, `test_plcmap.py`, `test_settings.py`,
  `test_text_audit.py`, `test_io_comments.py`.
- Final screenshot verified visually (9 modules, nav single column fully visible, limits
  aligned, bottom bar visible) → `RESULT_TESTING_SCREEN.png`.
- Docs created: `docs/README.md`, `docs/goal.md`, `docs/context_handoff.md`.

### Active / awaiting user
- Answer to bypass-reset question (SW-1268T: Dipper, Blinker, CNG, Navigation, Hazard;
  SW-1267G: Dipper; SW-1257J: CNG, Call, Start, Keyless; 1273E: those 4 + Hazard) — clear
  `mod["bypass"]` only after confirming scope.
- Filled `TAGS_ALL_SCREENS.xlsx` (1400 tags exported) → then build Excel Import for PLC map.
- User's latest direction: **"WPL soft simulator Modbus serial RTU COM1 COM2"**.

### Blocked
- Cannot open `.mp4` videos in `C:\Users\upend\Downloads\` — user supplies screenshots/text.
- PLC `192.168.1.10` unreachable → app runs offline until a real PLC is configured.
- WPLSoft simulator cannot be connected directly (see §5).
- Typed live reads (FLOAT/BIN32 decode) not implemented.

---

## 4. Next moves

1. **Follow-up on "one change at a time":** implement → `py_compile` → run 5 suites → relaunch
   or capture screenshots (`_snap.py`, `_snap_io.py`, `_snap_plcmap.py`) + preview.
2. **If user says yes to bypass reset:** clear `mod["bypass"]` flags in `model_definitions`
   via `model_mgr` (confirm scope first).
3. **When `TAGS_ALL_SCREENS.xlsx` is returned filled:** build **Import Excel** for the PLC map
   (Model/Name/Address/Data Type/Access/Decimal-Chars → `plc_widgets`/`addr_meta`/`custom_map`).
4. **Live-test path (current user request):** fix pymodbus `slave=`→`device_id` first, then
   establish Modbus RTU on a COM pair. Note ELTIMA currently exposes only COM1 (no COM2);
   COM2 must be created in ELTIMA VSPort or a different port chosen before the SCADA's RTU
   client can connect.
5. **Unanswered offers:** Export Tags button on PLC map; MSG→message-bar wiring; wire
   `resistance_check` flag into Testing behavior.

---

## 5. WPLSoft / live-PLC investigation (important, 2026-11-17)

- WPLSoft (PID 24824) runs simulation via `DVPSimulator_SS2` (PID 25380), which listens on
  `0.0.0.0:10000`; WPLSoft connects to it from an ephemeral port.
- Probes: Modbus TCP (units 0/1/255), RTU-over-TCP (CRC, units 0/1), ASCII-over-TCP, FC1/FC3 —
  **all got zero bytes back**. Port 10000 is Delta's private WPLSoft↔simulator link.
- No listener on 502 anywhere; COMMGR not installed (only DCISoft, Virtual COM, WPLSoft 2.50,
  DOPSoft). Delta exposes Modbus TCP only on real PLCs with Ethernet modules.
- COM inventory: registry `SERIALCOMM` lists `VSerial_0 : COM1` (ELTIMA Virtual Serial Port)
  plus Bluetooth COM3–COM11. **COM2 does not exist.** No process holds COM1; WPLSoft opens no
  COM port. So "Modbus RTU on COM1/COM2" needs a virtual pair created and a Modbus-speaking
  endpoint on the far side — it cannot reach the WPLSoft simulator directly.
- `config.yaml` already has a disabled `PLC_RTU` entry (COM3, 9600 8N1, unit 1) usable once a
  Modbus slave exists on that port.

---

## 6. Known bugs / gotchas (verify before trusting)

1. `pymodbus 3.15`: `slave=` → `TypeError` in both Modbus clients; live reads silently fail.
2. `TestingScreen._check_result()`: loop var `res` overwritten by measured resistance at
   ~line 787, so saved result/counter uses resistance, not OK(1)/NG(2).
3. Global map Result Reg = 200 collides with Hazard Module/ON CHECK REG = 200.
4. `role_access` matrix is authoritative via `MenuScreen`; legacy `ROLE_SCREENS` /
   `ROLE_PERMISSIONS` are dead code. Menu forces `testing`/`exit` on for every role (developer
   can enter Testing even though `role_access` says 0).
5. Login `lockout_minutes` config unused; `locked_until = now` → effective lockout nil;
   `max_failed_attempts` hard-coded 5.
6. `SettingsScreen._refresh_recipe_table()` finds no `recipe_table` widget → renders nothing;
   `mode="counters"` unreachable; `SELECT CAM 1/2/3` and `MOTOR HOMING` unwired.
7. `CommSettingsScreen` saves `config.yaml` but clients are built at startup → restart needed.
8. `AlarmManager` never instantiated (screens get `alarm_manager=None`); `tag_history` /
   `cleanup_old_data()` never called.
9. PowerShell: `Select-Object -Last N` exit code 1 is a pipeline artifact — check output for
   "PASSED"; inline `python -c` with nested quotes gets mangled — use script files.
10. Image reads occasionally return a stale/wrong attached image — re-read or compare
    file size/timestamp before trusting a capture.
11. Screenshot scripts are standalone; `_snap.py` clears bypasses in memory only (never saves).
    `_snap_plcmap.py` / `_snap_io.py` still use old capture path (not own-window).
12. `TAGS_ALL_SCREENS.xlsx` and `_export_tags.py` — do NOT regenerate the Excel while the user
    may be filling it in.

---

## 7. Handoff checklist for a new session

- [ ] Read `README.md` (features) and `goal.md` (backlog) before making changes.
- [ ] Confirm which single change the user wants; do not batch multiple changes.
- [ ] Verify credentials if login is involved (developer = `nexgensis/nexgensis`).
- [ ] After any code change: `py_compile` → 5 test suites → relaunch/capture → preview.
- [ ] Update `goal.md` status + change log when a requirement is completed or added.
- [ ] Keep all edits inside `C:\Users\upend\Desktop\SCADA_VB_STYLE`.
