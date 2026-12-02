# Goal / Requirements Tracker

> **Living document.** This file records everything the user has stated (past and future) and
> tracks status. Update it as new requirements arrive: add a row to §3, move items between
> status sections in §2, and append a dated entry to the change log (§5).
>
> Legend: **[DONE]** implemented & verified · **[ACTIVE]** in progress / awaiting reply ·
> **[BLOCKED]** cannot proceed until something external happens · **[OPEN]** stated but not
> started · **[CUT]** superseded / no longer wanted.

---

## 1. Overall objective

Iteratively build a Python SCADA app (Tkinter) that replicates the user's VB-based UNO MINDA
switch-testing machine. Refine one screen/change at a time → verify → wait for user confirmation.
PLC tag infrastructure (editable PLC map, tag Excel exchange) is central to the workflow.

---

## 2. Status summary

- **[DONE]** Navigation flow, roles, Testing/Manual look & feel, Settings, Communication,
  User Config, Reports, Printer/Scanner, PLC Address Mapping, I/O, Comments, common PLC map,
  recipe numbering, limits strip, Resistance Check, Nav single-column migration, typed map table,
  tag export, 5 passing test suites, screenshot pipeline.
- **[ACTIVE]** Awaiting user's answer on resetting bypass flags in recipes (last question asked).
- **[ACTIVE]** Awaiting user's filled `TAGS_ALL_SCREENS.xlsx` before building Excel Import.
- **[BLOCKED]** Live PLC connection — no PLC reachable; WPLSoft simulator cannot be linked
  (proprietary protocol); `pymodbus 3.15` `slave=` incompatibility must be fixed first.
- **[OPEN]** User's latest live-test direction: "WPL soft simulator Modbus serial RTU COM1 COM2".
- **[OPEN]** Wire MSG Reg into Testing message bar; wire `resistance_check` flag into Testing
  behavior; Export Tags button on PLC map screen.
- **[CUT]** Old cross-shaped Navigation layout (replaced by single column).

---

## 3. Requirement register

### 3.1 Workflow & screens

| ID | Requirement | Status |
|---|---|---|
| WF-01 | Login → Screen Selection (Model dropdown + icon buttons) → Testing / Manual / Reports / Settings / User Config / Printer / Exit / PLC Address Mapping / Input&Output / Comments | [DONE] |
| WF-02 | One change at a time → verify → wait for confirmation | [DONE] (process) |
| WF-03 | Role-gated menu; admin/engineer/operator/viewer/developer | [DONE] |
| WF-04 | PLC addresses shown only to developer role | [DONE] |

### 3.2 Testing screen

| ID | Requirement | Status |
|---|---|---|
| TS-01 | All data fits with no scrolling | [DONE] |
| TS-02 | Offline PLC → no colors, registers 0, counters "00", NO simulation | [DONE] |
| TS-03 | Small contact box (name above) sits OVER the big check box | [DONE] |
| TS-04 | Small box ← coil bit: 0 faint gray / 1 BLUE (#2D7FF9); Manual forces it | [DONE] |
| TS-05 | Big check box ← CHECK REG: 0 dark gray / 1 yellow; yellow only as strip behind small box, NEVER over measured rows; measured zone dark gray, plain values | [DONE] |
| TS-06 | Illum/PCB values plain; lamps 0 gray / 1 green / 2 red | [DONE] |
| TS-07 | Module NAME header ← data register: 0 gray / 1 yellow / 2 green / 3 red | [DONE] |
| TS-08 | One whole-test OK/NG lamp below Reset Counters (Result reg 0 gray / 1 green OK / 2 red NG) | [DONE] |
| TS-09 | Min/max limits strip inside modules grid row 1, each cell under its module column, values match Settings | [DONE] |
| TS-10 | Navigation module = single column like all others, states in sequence OFF, UP, DOWN, LEFT, RIGHT; A/V/R rows per contact; whole screen still fits | [DONE] |
| TS-11 | Resistance Check toggle on Navigation only (styled like BYPASS) + its tag row in PLC map | [DONE] |
| TS-12 | Wire MSG Reg into the message bar when online | [OPEN] |
| TS-13 | Wire `resistance_check` flag into Testing behavior (e.g. skip resistance row when OFF) | [OPEN] |

### 3.3 Settings / recipe system

| ID | Requirement | Status |
|---|---|---|
| ST-01 | Settings shows editable unique recipe number (user-assigned or blank = auto-assign; duplicates rejected) | [DONE] |
| ST-02 | Export/Import recipes to Excel | [DONE] |
| ST-03 | Per-contact min/max limits, offsets, test cycle, bypasses, camera/angle, printer detail, counters | [DONE] |
| ST-04 | New/Delete recipe | [DONE] |

### 3.4 PLC map (central)

| ID | Requirement | Status |
|---|---|---|
| PM-01 | PLC Address Mapping common for ALL screens and models — one global map (`plc_map_global` in `app_config`) pushed into every recipe on save | [DONE] |
| PM-02 | Map table per photo: No. / Name / Address / Data Type / Pts / Dec./Chars / Access | [DONE] |
| PM-03 | TYPE_OPTS: MEMORY BIT, SIGNED BIN16, UNSIGNED BIN16, SIGNED BIN32, UNSIGNED BIN32, FLOAT, SCALED INT, STRING | [DONE] |
| PM-04 | FLOAT/SCALED INT → Decimal Point 0–4 (default 2); STRING → Chars (2/register); Pts auto | [DONE] |
| PM-05 | + ADD ADDRESS / ✕ REMOVE user rows | [DONE] |
| PM-06 | Recipe No Reg row in map | [DONE] |
| PM-07 | MSG Reg row in map | [DONE] |
| PM-08 | Export Tags button on PLC map screen | [OPEN] |
| PM-09 | Import Excel for PLC map from user's filled `TAGS_ALL_SCREENS.xlsx` (Model/Name/Address/Data Type/Access/Decimal-Chars → `plc_widgets`/`addr_meta`/`custom_map`) | [BLOCKED — awaiting filled file] |
| PM-10 | Resolve Result Reg (200) collision with Hazard/ON CHECK REG (200) | [OPEN] |

### 3.5 I/O & Comments

| ID | Requirement | Status |
|---|---|---|
| IO-01 | IO screen for all; edit admin+developer; X0–X77/Y0–Y77 octal, 3 columns | [DONE] |
| IO-02 | X = M6000–M6063, Y = M6100–M6163, polled ONLY while page open | [DONE] |
| IO-03 | Developer-only M-mapping note | [DONE] |
| CM-01 | Comments screen admin+developer; ADD NEW COMMENT, No. starts 0, editable, EDIT/DELETE (renumber), SAVE; line spans half screen | [DONE] |

### 3.6 Data / infrastructure

| ID | Requirement | Status |
|---|---|---|
| DB-01 | SQLite auth.db + scada.db (table `model_definitions`), PBKDF2, roles incl. developer | [DONE] |
| DB-02 | openpyxl, Pillow, venv at project root | [DONE] |
| DB-03 | Common map self-heal + state-name matching on save; positional nav address healing | [DONE] |
| DB-04 | Nav order migration seed + `_migrate_nav_order` before self-heal | [DONE] |
| DB-05 | Fix `slave=` → `device_id` pymodbus 3.15 incompatibility in modbus_tcp/rtu | [OPEN — required for any live test] |
| DB-06 | Fix `TestingScreen._check_result()` result-code/resistance bug | [OPEN] |
| DB-07 | Login lockout config actually honored | [OPEN] |

### 3.7 Live PLC / testing (current focus)

| ID | Requirement | Status |
|---|---|---|
| LC-01 | Connect SCADA to a real Delta PLC at 192.168.1.10 when hardware available | [BLOCKED — PLC unreachable] |
| LC-02 | User asked to connect WPLSoft simulator (running). Investigation: DVPSimulator_SS2 listens TCP 10000, proprietary, no Modbus answer on 502/RTU/ASCII; COMMGR absent → direct link impossible | [DONE — investigated] |
| LC-03 | User's chosen path: "WPL soft simulator Modbus serial RTU COM1 COM2" — establish Modbus RTU over a COM pair | [OPEN] |
| LC-04 | ELTIMA virtual serial port: only COM1 (VSerial_0) exists; COM2 does not exist; no process holds COM1 | [DONE — investigated] |
| LC-05 | Typed live reads (FLOAT/BIN32 decode) for real PLC | [OPEN] |

### 3.8 Still-open offers (awaiting user)

- Reset bypass flags in recipes: SW-1268T (Dipper, Blinker, CNG, Navigation, Hazard),
  SW-1267G (Dipper), SW-1257J (CNG, Call, Start, Keyless), 1273E (those 4 + Hazard).
- Rebuild `_snap_plcmap.py` / `_snap_io.py` to use own-window `PrintWindow` capture.

---

## 4. Decisions locked in

1. **SQLite** for auth/data; `model_definitions` stores full recipe JSON.
2. **Common global PLC map** is the single source of truth; save pushes addresses into every
   recipe. States matched **by name**; modules matched **by order**.
3. **Nav migration** reorders whole state dicts, each keeping its own fields; runs before
   self-heal so PLC addresses are not wiped.
4. **Nav compact layout** (fonts 9/6, paddings reduced) — fits by size, never scroll.
5. **No simulation** inside SCADA — offline = zeros/gray.
6. Screenshots capture the app's **own window** via `PrintWindow` (immune to overlaps).
7. Limits strip shares the modules grid row 1 for exact column alignment.
8. `resistance_check` (bool flag) is distinct from `res_check_reg` (address row).

---

## 5. Change log

- **2026-11-18** — Created `docs/README.md`, `docs/goal.md`, `docs/context_handoff.md`.
  Verified live credentials (developer = `nexgensis/nexgensis`, operator password changed),
  both PLCs disabled, test suites present. (This session.)
- **2026-11-17** — WPLSoft-simulator investigation: port 10000 proprietary (no Modbus TCP/
  RTU/ASCII response); no port 502; COMMGR absent; ELTIMA only COM1. User chose Modbus RTU
  over COM1/COM2 path.
- **2026-11-17** — Nav single-column round completed; all 5 suites PASS; final screenshot
  verified; app relaunched.
- **2026-11-04** — Illum/PCB panels, IO+Comments, common PLC map, Recipe No Reg, map table per
  photo, MSG Reg, tag export (1400 tags), limits strip, Resistance Check completed.
