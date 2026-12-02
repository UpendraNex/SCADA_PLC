# UNO MINDA Switch-Testing SCADA System

A Python/Tkinter desktop SCADA application that reproduces the look, feel and workflow of the
original VB-based UNO MINDA switch-testing machine. It polls a Delta (DVP-series) PLC over
Modbus, drives a live "Testing" mimic, stores test records in SQLite, and provides full
configuration screens for recipes, PLC addressing, users, I/O, comments, reports and printing.

> This document is the **user guide and feature reference**. See [`goal.md`](goal.md) for the
> living requirements tracker and [`context_handoff.md`](context_handoff.md) for developer /
> session handoff notes (including current PLC-connectivity status).

---

## 1. Quick start

### Run

```powershell
cd "C:\Users\upend\Desktop\SCADA_VB_STYLE"
.\venv\Scripts\python.exe main.py
```

One-liner:

```powershell
& "C:\Users\upend\Desktop\SCADA_VB_STYLE\venv\Scripts\python.exe" "C:\Users\upend\Desktop\SCADA_VB_STYLE\main.py"
```

The app opens maximized (`root.state("zoomed")`, minimum 1024×600) after login. Logs are written
to `logs/scada.log`.

### Dependencies (already installed in `venv`)

- Python 3.12
- `pymodbus` **3.15.0** — Modbus TCP + RTU/ASCII
- `pyserial` 3.5 — serial ports
- `openpyxl` — Excel recipe / tag exchange
- `PyYAML` — `config.yaml`
- `Pillow` — imaging for screenshots

> No `requirements.txt` is committed; the virtual environment at the project root is the
> source of truth. To rebuild: `python -m venv venv` then
> `venv\Scripts\pip install pymodbus pyserial openpyxl pyyaml pillow`.

### Logins (verified against the live `auth.db`)

| Username | Password | Role | Notes |
|---|---|---|---|
| `admin` | `admin` | admin | Full access, including role matrix and user management |
| `engineer` | `engineer` | engineer | Settings, communication, PLC map, I/O; no user config/comments |
| `operator` | *(changed — not `operator`)* | operator | Testing / Manual / Report / Print / I/O |
| `viewer` | `viewer` | viewer | Read-only: Testing, Report, I/O |
| `nexgensis` | `nexgensis` | developer | PLC Address Mapping, I/O, Comments, Testing |

Notes:
- The code seeds only `admin`, `engineer`, `operator`, `viewer`. The **developer** account
  (`nexgensis`) exists in the live DB, created earlier; there is no `developer/developer` login.
- The `operator` password was changed from its source default; `operator/operator` no longer
  works. Reset it from **User Configuration → Reset Password** while logged in as `admin`.
- Passwords are PBKDF2-HMAC-SHA256 (100 000 iterations, random salt).
- Menu access is controlled by the editable **Role Access** matrix; `Testing` and `Exit` are
  always available to every role. Role changes take effect at the next login.

---

## 2. What the app does (at a glance)

```
Login  ->  Screen Selection (Model dropdown + icon buttons)  ->  individual screens
```

- **100 ms block polling** of all memory coils (0–63) and holding registers (0–219) from the
  PLC; I/O page coils (M6000–M6163) are polled only while that page is open.
- **Offline behaviour is strict:** when no PLC responds, coils are all 0/false, registers 0,
  counters show `00`, colors are gray — **there is no simulated data** inside the SCADA.
- One PLC address map is **common to all screens and all models**; editing it in
  **PLC Address Mapping** pushes the addresses into every saved recipe.
- Roles gate which icon buttons appear; only the **developer** sees raw PLC addresses in the
  Testing screen.

---

## 3. Architecture / file map

| Path | Purpose |
|---|---|
| `main.py` | Entry point, login flow, screen switching, model seeding |
| `config.yaml` | Models, PLC connections, polling time, printer/scanner, auth settings |
| `auth/auth_manager.py` | Users, roles, password hashing, `role_access`, model access |
| `database/db_handler.py` | SQLite `auth.db` + `scada.db` helpers |
| `models/model_manager.py` | Model definitions, modules/states, migrations, recipe numbers |
| `models/recipe_manager.py` | Flatten/import/export recipes to Excel |
| `core/data_manager.py` | High-speed Modbus block polling, local image, online/offline logic |
| `core/alarm_manager.py` | Alarm evaluation/acknowledgement engine (present, not wired to UI) |
| `communication/modbus_tcp.py` | Modbus TCP client (pymodbus) |
| `communication/modbus_rtu.py` | Modbus RTU/ASCII serial client |
| `communication/printer.py` | Zebra ZPL printer transport (Ethernet/RS232/USB) |
| `screens/theme.py` | Color palette and fonts |
| `screens/login_screen.py` | Login dialog |
| `screens/menu_screen.py` | Screen-selection menu (model dropdown + role-gated buttons) |
| `screens/testing_screen.py` | Live testing mimic (also used by Manual mode) |
| `screens/manual_screen.py` | `TestingScreen` subclass with `manual_mode = True` |
| `screens/settings_screen.py` | General Settings + PLC Address Mapping (two modes) |
| `screens/user_mgmt_screen.py` | User Configuration + Role Access matrix |
| `screens/printer_scanner_screen.py` | Barcode-label printing + keyboard-wedge scanner |
| `screens/comm_settings_screen.py` | PLC communication settings |
| `screens/io_screen.py` | Input/Output X/Y status |
| `screens/comments_screen.py` | Numbered comments |
| `screens/reports_screen.py` | Report type dialog, calendar, report viewer, CSV export |
| `test_*.py` | Five headless test suites (tk messageboxes patched out) |
| `_snap*.py`, `_grabwin.py` | Screenshot helpers (own-window capture via `PrintWindow`) |
| `_export_tags.py`, `TAGS_ALL_SCREENS.xlsx` | Tag export awaiting user fill-in |
| `auth.db`, `scada.db` | SQLite databases |

### Databases

**`auth.db`** — `users`, `models`, `user_model_access`, `role_access`.

**`scada.db`** — `tag_history`, `alarms`, `model_definitions` (full recipe JSON, keyed by
`model_code`), `counter_values`, `tests`, `io_tags`, `comments`, `app_config`
(the global PLC map is stored here under key `plc_map_global`).

---

## 4. Configuration (`config.yaml`)

- **Models (9 configured):** `SW-1267G` (variant B), `SW-1267K` (A), `SW-1267M` (C),
  `SW-1267X` (A), `SW-1267Y` (B), `SW-1268T` (C), `SW-1271H` (A), `SW-1273D` (A),
  `SW-1257J` (C). A tenth recipe, `1273E`, exists only in the DB and is self-healed at startup.
- **PLCs (both shipped `enabled: false`):**
  - `PLC_01` "Main PLC" — Modbus TCP, `192.168.1.10:502`, unit 1, timeout 3 s.
  - `PLC_RTU` "RTU Controller" — Modbus RTU, `COM3`, 9600 8N1, unit 1, timeout 3 s.
- **Polling:** `scan_rate_ms: 100`, `polling_time_ms: 100`.
- **Printer:** `192.168.1.50:9100`, ZPL. **Scanner:** keyboard wedge.

Changing PLC settings in the app writes `config.yaml`, but PLC clients are created only at
startup — **restart the application to reconnect**.

---

## 5. Screen-by-screen user guide

### 5.1 Login

`USER NAME` / `PASSWORD` fields (Enter submits), `→ Login`, `✕ Cancel`. The default user name
is `admin`. A failed login increments a counter; after 5 failures the account is marked locked,
but note the effective lockout currently expires immediately (see Known Limitations).

### 5.2 Screen Selection (menu)

Header shows `👤 <name> [ROLE]`. A **MODEL NAME** dropdown lists all model codes; selecting a
model and clicking **Testing Screen** or **Manual Screen** loads that model. Buttons:

| Button | Key | Default roles |
|---|---|---|
| 🖥 Testing Screen | testing | all (forced) |
| 🎛 Manual Screen | manual | admin, engineer, operator |
| ⚙ General Settings | general | admin, engineer |
| ⇄ Change Settings (Communication) | change | admin, engineer |
| 👥 User Configuration | users | admin |
| 📊 Production Report | report | admin, engineer, operator, viewer |
| 🖨 Print BarCodeLabel | print | admin, engineer, operator |
| ⚡ Input & Output | io | admin, engineer, operator, viewer, developer |
| 📝 Comments | comments | admin, developer |
| 🔌 PLC Address Mapping | plcmap | admin, engineer, developer |
| ⏻ Exit | exit | all (forced) |

Denied buttons are drawn gray and are non-clickable. `Exit` asks "Logout and close?".

### 5.3 Testing Screen (Auto) and Manual Screen

Read-only live mimic; **no editable fields and no scrolling** — everything fits on one screen.

- Title bar: `<model name> TESTING` (blue) / `MANUAL TEST` (green), plus `Cycle Time`,
  `Min`, `Max`, `Full` (F11 fullscreen), `HOME`.
- One column per **non-bypassed** module. Each module has:
  - a **header block** whose color comes from the module's `status_reg`
    (`0 gray / 1 yellow / 2 green / 3 red`);
  - a **limits strip** directly under the header (per state: `A cur_min-cur_max`,
    `V mvd_min-mvd_max`, and on Navigation `R res_min-res_max`) — these are the same values as
    General Settings for the selected switch;
  - one row per state with a **small contact box** (state name above it) sitting over a
    **big check box**:
    - small box = coil bit: `0` faint gray, `1` **blue `#2D7FF9`**;
    - big check box = CHECK REG: `0` dark gray, `1` yellow — yellow appears only as a strip
      behind the small box, never over the measured rows;
    - measured rows `Mesured Amp`, `Mesured Volt`, and (Navigation) `Mesured Res.` are plain
      values on a dark-gray zone, with addresses shown only to `developer`.
  - **Navigation Module** is a single column like every other module, with states in the
    sequence **OFF, UP, DOWN, LEFT, RIGHT** (compact layout so the screen still fits).
- Panels: `Illumination Current` (mA) and `PCB Voltage` (V) with 0=gray / 1=green / 2=red
  lamps, hidden when the corresponding bypass is on.
- Scanner strip: `Scanner data :` entry (keyboard-wedge scanner).
- Right info panel: Date, Time, Operator Name, Model Name, PLC Connection indicator,
  Batch Counter and Coupler Counter (`Total` preset from recipe, `Actual` from PLC),
  counters `OK / NG / Production / Target`, **Reset Counters**, per-counter **Reset**,
  and a single whole-test **TEST** lamp below Reset Counters (`0 gray / 1 green OK / 2 red NG`).
  Manual mode additionally has **Reset All Bits**. Clicking a state in Manual forces its coil.
- Bottom bar: message area (default `MACHINE READY FOR NEXT CYCLE`), `Maintenance`, `X Exit`.

When a test result is written by the PLC (Result reg `1=OK / 2=NG`), a test record is saved to
`tests` with per-state `amp / volt / resistance` measurements.

### 5.4 General Settings

"SETTING" screen for the selected recipe. Right-side **Recipe Name** (read-only) and
**Data Record Name** list (single click loads, double click reloads). Buttons:
`New Recipe`, `Delete`, `Export Excel`, `Import Excel`, `Reset`, `Save`, `Delete Row`.

- **RECIPE NUMBER** — unique positive number; blank = auto-assign the smallest free number.
  Duplicates are rejected with a message naming the owning model.
- Two-column module grid with `CURRENT` / `MVD` `Min` / `Max` entries per state, plus
  `RESISTANCE` Min/Max on Navigation; `BYPASS` and (Navigation only) `RESISTANCE CHECK`
  toggle buttons (styled like BYPASS); `MVD Offset`, `Curr Offset`, `Test Cycle`, `Resistance Off`.
- **Illumination** / **PCB Voltage** pseudo-panels with bypass toggles and min/max/offset.
- **Global Test Parameters:** Debounce Time, Hold Time, Curr/MVD Check Time, Dot Mark Time.
- **Camera Settings:** angles/positions for cameras 1–3 (`SELECT CAM 1/2/3` buttons are present
  but currently unwired), Testing/Marking Angle, `MOTOR HOMING` (unwired).
- **Printer Detail:** QR Cust. Part No, Out Cust Part No, Index Rev. No, Supplier Code,
  Bal Part No.
- **Model Info:** Model Desc, Model No, Barcode Type; and a **Bypasses (click to toggle)** list.
- **Counters panel:** preset / value / reset for `prod`, `batch`, `coupler`, `ok`, `ng`,
  `target`, `line_speed`. `SET`/`RESET` write the PLC register when connected.

Excel Export writes one workbook with an `Index` sheet plus one sheet per recipe
(`Key | Entry Name | Value`). Import merges values into the current definition so the PLC map
and address metadata are preserved (Excel does not carry those).

### 5.5 PLC Address Mapping (all models, all screens)

A **single common map** — editing here applies globally; Save pushes the wiring into every
recipe. Columns exactly as in the reference photo:

`No. | Name | Address | Data Type | Pts | Dec./Chars | Access`

- **Data types:** `MEMORY BIT`, `SIGNED BIN16`, `UNSIGNED BIN16`, `SIGNED BIN32`,
  `UNSIGNED BIN32`, `FLOAT`, `SCALED INT`, `STRING`.
  - FLOAT / SCALED INT → `Dec.` (decimal points 0–4, default 2).
  - STRING → `Chars` (2 characters per register, 1–200).
  - `Pts` is auto-computed (1 register for bit/BIN16/SCALED INT, 2 for BIN32/FLOAT).
- **Access:** `READ ONLY` / `EDITABLE`.
- Bands: **GLOBAL REGISTERS** (Recipe No Reg, MSG Reg, Result Reg, OK/NG/Production/Target/
  Batch/Coupler/Cycle counters, illumination & PCB values/status), **PER-CONTACT REGISTERS**
  (module Header Reg, Navigation Resistance Check, then per state Coil, Mesured Amp/Volt/Res
  and CHECK REG), and **USER DEFINED ADDRESSES** with `+ ADD ADDRESS` / `✕ REMOVE`.
- Save confirms: `PLC mapping saved - COMMON for all models (applied to N recipes)`.
- Note: the live map currently has Result Reg = 200, which collides with the Hazard Module/ON
  CHECK REG = 200 — verify before relying on the result lamp (see Known Limitations).

### 5.6 User Configuration

- **Users tab:** Treeview of users; `➕ Add User`, `✏ Edit`, `🔑 Reset Password` (minimum 3
  chars), `🗑 Delete` (cannot delete your own account or `admin`).
  Add/Edit fields: Username, New Password (blank = keep), Role, Full Name, Email,
  Default Model.
- **Role Access tab:** checkbutton matrix (rows = screens, columns = the five roles),
  `💾 Save Access`, `↺ Reset to Defaults`. Only `admin` can change it; admin's own `users`
  access is forced on. Changes apply at next login.

### 5.7 Input & Output

- Sections `INPUTS — X0 … X77` and `OUTPUTS — Y0 … Y77`, 64 points each, octal labels
  (`X5`, `X8`→`X10`, `X63`→`X77`), with editable `DESCRIPTION` fields and live `STATUS` lamps
  (`OFF` gray, `ON` green).
- Descriptions are saved to `io_tags`. `admin` and `developer` can edit; other roles are
  view-only.
- Coils are polled **only while this page is open**: X = M6000–M6063, Y = M6100–M6163
  (note shown only to `developer`).

### 5.8 Comments

Numbered lines starting at **0**, each with a wide text Entry and `EDIT` / `DELETE` buttons;
`+ ADD NEW COMMENT` and `💾 SAVE`. DELETE renumbers the remaining lines. Accessible to
`admin` and `developer` only.

### 5.9 Production Report

- `ReportTypeDialog`: Production Analysis / Production Summary / Daily Production /
  BreakDown Summary.
- Filter bar: `Report By` (operators), `Report Type`, `Model`, `Check To Delete DATA`,
  `From` / `To` dates with `📅` calendar popup, `Search`, `Export To CSV`, `Delete`, `Close`.
- Production Analysis table: `sn, model, operator, date, time, barcode, result` plus dynamic
  per-module Result/Current columns; OK rows green, NG rows red; summary line
  `Total / OK / NG / Yield %`. Other report types show model/day breakdowns and NG details.
- CSV export uses `utf-8-sig` BOM; detail queries are capped at 3000 rows. Delete requires
  the checkbox and confirmation.

### 5.10 Print BarCodeLabel

- **Zebra ZPL printer:** Connection Type Ethernet / RS232 / USB; printer IP & port, COM port
  (with `⟳ Refresh Ports`), baud rate, or printer name (`⟳ List Printers`); editable `Label ZPL`
  text; `🔌 Test Connection`, `🖨 Print Label`, status label.
- **USB barcode scanner (keyboard wedge):** `SCAN BARCODE:` entry (large green mono text),
  `Scan History`, `🗑 Clear`, `📋 Copy Last`, `🖨 Print Scanned`.

### 5.11 Change Settings (Communication)

- `Polling Time (ms)` (10–3000), `Response Time (ms)` (PLC timeout, 100–10000).
- `PLC CONNECTIONS` table with `➕ Add PLC`, `✏ Edit`, `🗑 Delete`, `🔌 Test Selected`.
- PLC dialog: Connection Type `Ethernet` (Modbus TCP host/port), `Serial Port` or `USB`
  (Protocol RTU/ASCII, auto-detected COM Port, Baud Rate, Data Bits 7/8, Parity N/E/O,
  Unit ID, Enabled 1/0). Save writes `config.yaml`; **restart to reconnect**.

---

## 6. PLC communication & data model

- **Coils 0–63** — memory bits for every contact state (23 states across the 9 modules,
  Navigation states occupy coils 14–18), plus global coil fields.
- **Holding registers 0–219** — read in two blocks `(0,100)` and `(100,120)`:
  counters/flags, measured A/V/R values, module header status regs and per-state CHECK regs.
- **I/O coils 6000–6063 (X)** and **6100–6163 (Y)**, polled only while the I/O page is open.
- `get_float(addr, scale=0.001)` converts values ≥ 32768 to signed 16-bit and rounds to
  3 decimals (FLOAT/SCALED INT decode is handled at the display layer; raw typed decode for
  live PLC reads is not yet implemented).
- Reconnect is retried every 5 s. On failure the local image is zeroed (no simulation).

> **Compatibility warning:** `communication/modbus_tcp.py` and `modbus_rtu.py` pass
> `slave=self.unit_id` to pymodbus. The installed **pymodbus 3.15** renamed this keyword to
> `device_id` and rejects `slave=`, so every live read/write currently raises a `TypeError`
> that is swallowed as a failed poll. This must be fixed (version-adaptive keyword) before any
> real PLC or simulator can work. See `context_handoff.md`.

---

## 7. Development, tests and screenshots

Run the five headless suites (they patch out tkinter dialogs and instantiate `SCADASystem`):

```powershell
cd "C:\Users\upend\Desktop\SCADA_VB_STYLE"
.\venv\Scripts\python.exe test_screen.py
.\venv\Scripts\python.exe test_plcmap.py
.\venv\Scripts\python.exe test_settings.py
.\venv\Scripts\python.exe test_text_audit.py
.\venv\Scripts\python.exe test_io_comments.py
```

All five were last reported **PASS**. Use `Select-String PASSED` rather than relying on the
pipeline exit code (a known artifact).

Screenshot helpers:
- `_snap.py` — login → Testing → clear bypasses in memory → capture own window →
  `RESULT_TESTING_SCREEN.png` / `RESULT_INFO_PANEL.png`.
- `_snap_io.py` / `_snap_plcmap.py` — I/O and PLC-map screenshots.
- `_grabwin.grab_window()` uses `PrintWindow` with `PW_RENDERFULLCONTENT` so captures are
  immune to overlapping windows.

> Verify captured images by re-reading / checking timestamp: image reads have occasionally
> returned a stale/wrong attached image.

---

## 8. Known limitations (see `goal.md` for the live backlog)

1. Both PLCs are disabled by default → offline (gray/0) until a PLC is configured and enabled.
2. `pymodbus 3.15` `slave=` incompatibility breaks live polling (see §6).
3. WPLSoft's simulator cannot be linked directly: `DVPSimulator_SS2` listens on TCP 10000 with
   a proprietary protocol — it does not answer Modbus TCP/RTU/ASCII, nothing listens on 502,
   and COMMGR is not installed. Connecting requires a real PLC or a Modbus-speaking simulator.
4. Login lockout is effectively disabled (config `lockout_minutes` unused; `locked_until = now`).
5. `TestingScreen._check_result()` overwrites the result code with the last resistance reading,
   which corrupts saved results/counters — needs fixing.
6. Global PLC map Result Reg (200) collides with Hazard/ON CHECK REG (200).
7. `SELECT CAM 1/2/3` and `MOTOR HOMING` buttons are unwired; `mode="counters"` is unreachable;
   `_refresh_recipe_table()` renders nothing; `AlarmManager` is not wired to any screen.
8. `TAGS_ALL_SCREENS.xlsx` (1400 tags) was exported for the user to fill in; an **Import Excel**
   feature for the PLC map is planned once it is returned.
