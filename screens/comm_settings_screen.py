"""
Communication Settings - PLC connection configuration
Connection types: Ethernet (Modbus TCP), Serial Port (Modbus RTU/ASCII on a
COM port), USB (same serial settings through a USB serial adapter).
Polling Time 10-3000 ms, Response Time applied as the Modbus timeout.
"""
import tkinter as tk
from tkinter import ttk, messagebox
import logging
import yaml
import os

from screens.theme import *

logger = logging.getLogger(__name__)

CONFIG_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "config.yaml"))
CONN_TYPES = ["Ethernet", "Serial Port", "USB"]
PROTOCOLS = ["RTU", "ASCII"]
DATA_BITS = ["7", "8"]
PARITIES = ["N", "E", "O"]
BAUD_RATES = ["1200", "2400", "4800", "9600", "19200", "38400", "57600",
              "115200", "230400", "460800", "921600"]


class CommSettingsScreen:
    def __init__(self, parent, data_manager, alarm_manager, db, auth, on_back):
        self.parent = parent
        self.dm = data_manager
        self.am = alarm_manager
        self.db = db
        self.auth = auth
        self.on_back = on_back
        self.frame = tk.Frame(parent, bg=BG)
        self.config = self._load_config()
        self._build_ui()

    def _load_config(self):
        try:
            with open(CONFIG_PATH, "r") as f:
                return yaml.safe_load(f) or {}
        except Exception:
            return {"plcs": []}

    def _save_config(self):
        try:
            with open(CONFIG_PATH, "w") as f:
                yaml.dump(self.config, f, default_flow_style=False)
            return True
        except Exception as e:
            logger.error(f"Config save error: {e}")
            return False

    @staticmethod
    def _detect_com_ports():
        """COM ports present on this system (dropdown detection)."""
        try:
            from serial.tools import list_ports
            return sorted(p.device for p in list_ports.comports())
        except Exception:
            return []

    @staticmethod
    def _conn_type_of(plc) -> str:
        ct = plc.get("connection_type", "")
        if ct:
            # older configs stored RS232 - show it as Serial Port
            return "Serial Port" if ct.upper() == "RS232" else ct
        if str(plc.get("protocol", "TCP")).upper() == "TCP":
            return "Ethernet"
        return "Serial Port"

    def _build_ui(self):
        # Header
        tb = tk.Frame(self.frame, bg=HEADER, height=54)
        tb.pack(fill="x")
        tb.pack_propagate(False)
        tk.Frame(tb, bg=ACCENT, width=6).pack(side="left", fill="y")
        tk.Label(tb, text="\U0001F517  COMMUNICATION SETTINGS", bg=HEADER, fg=FG,
                 font=("Segoe UI", 14, "bold")).pack(side="left", padx=18)
        tk.Button(tb, text="\U0001F4BE Save Config", bg=ACCENT, fg=BG,
                  font=("Segoe UI", 9, "bold"), relief="flat",
                  command=self._save, cursor="hand2").pack(
            side="right", padx=(6, 12), ipady=4, ipadx=10)
        tk.Button(tb, text="⌂ HOME", bg=CARD, fg=FG,
                  font=("Segoe UI", 9, "bold"), relief="flat",
                  command=self.on_back, cursor="hand2").pack(
            side="right", padx=6, ipady=4, ipadx=10)

        # Polling time (10-3000 ms) + response time
        top = tk.Frame(self.frame, bg=PANEL)
        top.pack(fill="x", padx=8, pady=8)
        row1 = tk.Frame(top, bg=PANEL)
        row1.pack(fill="x", pady=(8, 3))
        row2 = tk.Frame(top, bg=PANEL)
        row2.pack(fill="x", pady=(3, 8))

        tk.Label(row1, text="Polling Time (ms):", bg=PANEL, fg=GRAY,
                 font=FONT_LABEL).pack(side="left", padx=14)
        self.poll_var = tk.StringVar(
            value=str(self.config.get("polling_time_ms", self.dm.scan_rate_ms)))
        tk.Entry(row1, bg=FIELD_BG, fg=FG, font=FONT_MONO, width=8,
                 textvariable=self.poll_var, relief="flat", bd=0,
                 insertbackground=FG).pack(side="left", ipady=3)
        tk.Label(row1, text="(10 - 3000 ms — reads ALL bits + registers "
                           "every cycle)", bg=PANEL, fg=GRAY,
                 font=FONT_SMALL).pack(side="left", padx=12)
        if self.dm.simulated:
            tk.Label(row1, text="● SIMULATION MODE (no PLC connected)", bg=PANEL,
                     fg=YELLOW, font=("Segoe UI", 9, "bold")).pack(
                side="right", padx=14)

        tk.Label(row2, text="Response Time (ms):", bg=PANEL, fg=GRAY,
                 font=FONT_LABEL).pack(side="left", padx=14)
        self.resp_var = tk.StringVar(
            value=str(self.config.get("response_time_ms", 3000)))
        tk.Entry(row2, bg=FIELD_BG, fg=FG, font=FONT_MONO, width=8,
                 textvariable=self.resp_var, relief="flat", bd=0,
                 insertbackground=FG).pack(side="left", ipady=3)
        tk.Label(row2, text="(PLC reply timeout — applied to every PLC on save)",
                 bg=PANEL, fg=GRAY, font=FONT_SMALL).pack(side="left", padx=12)

        # PLC list
        frame = tk.LabelFrame(self.frame, text=" PLC CONNECTIONS ", bg=PANEL, fg=ACCENT,
                               font=FONT_LABEL, bd=1, relief="flat")
        frame.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        cols = ("id", "name", "type", "host_port", "unit_id", "enabled")
        self.tree = ttk.Treeview(frame, columns=cols, show="headings")
        for col, text, w in [("id", "ID", 90), ("name", "Name", 140),
                             ("type", "Connection", 100),
                             ("host_port", "Host/Port/COM Settings", 230),
                             ("unit_id", "Slave Addr", 80), ("enabled", "Enabled", 70)]:
            self.tree.heading(col, text=text)
            self.tree.column(col, width=w, anchor="center")
        sb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=8)
        sb.pack(side="right", fill="y", padx=(0, 8), pady=8)

        # Edit buttons
        btns = tk.Frame(self.frame, bg=BG)
        btns.pack(fill="x", padx=8, pady=(0, 8))
        tk.Button(btns, text="➕ Add PLC", bg=ACCENT, fg=BG, font=FONT_LABEL,
                  relief="flat", command=self._add_plc, cursor="hand2").pack(
            side="left", padx=4, ipady=5, ipadx=12)
        tk.Button(btns, text="✏ Edit", bg=ACCENT2, fg=FG, font=FONT_LABEL,
                  relief="flat", command=self._edit_plc, cursor="hand2").pack(
            side="left", padx=4, ipady=5, ipadx=12)
        tk.Button(btns, text="🗑 Delete", bg=RED, fg=FG, font=FONT_LABEL,
                  relief="flat", command=self._delete_plc, cursor="hand2").pack(
            side="left", padx=4, ipady=5, ipadx=12)
        tk.Button(btns, text="🔌 Test Selected", bg=CARD, fg=FG, font=FONT_LABEL,
                  relief="flat", command=self._test_plc, cursor="hand2").pack(
            side="left", padx=4, ipady=5, ipadx=12)

        help_txt = ("Connection types — Ethernet: Modbus TCP over network (IP + port 502)  |  "
                    "Serial Port: Modbus RTU or ASCII — COM port, baud rate, data bits, "
                    "parity, slave address  |  "
                    "USB: same serial settings through a USB serial adapter (choose its COM port)")
        tk.Label(self.frame, text=help_txt, bg=BG, fg=GRAY, font=FONT_SMALL,
                 wraplength=1300, justify="left").pack(fill="x", padx=10)

        self._load_plcs()

    def _load_plcs(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for plc in self.config.get("plcs", []):
            ctype = self._conn_type_of(plc)
            if ctype == "Ethernet":
                hp = f"{plc.get('host','')}:{plc.get('port',502)}"
            else:
                hp = (f"{plc.get('serial_port', 'COM3')} @ "
                      f"{plc.get('baudrate', 9600)}  "
                      f"{plc.get('bytesize', 8)}{plc.get('parity', 'N')}1  "
                      f"{plc.get('protocol', 'RTU')}")
            self.tree.insert("", "end", values=(
                plc.get("id", ""), plc.get("name", ""), ctype, hp,
                plc.get("unit_id", 1), "Yes" if plc.get("enabled", True) else "No"))

    # ---------------- PLC dialog with connection type ----------------
    def _plc_dialog(self, plc=None):
        win = tk.Toplevel(self.frame)
        win.title("Edit PLC" if plc else "Add PLC")
        win.configure(bg=PANEL)
        win.geometry("470x560")
        win.transient(self.frame)
        win.grab_set()

        plc = dict(plc or {})
        orig_id = plc.get("id")
        current_type = self._conn_type_of(plc) if plc else "Ethernet"

        tk.Label(win, text="PLC CONNECTION", bg=PANEL, fg=ACCENT,
                 font=("Segoe UI", 13, "bold")).grid(
            row=0, column=0, columnspan=2, pady=(14, 6))

        # connection type selector
        tk.Label(win, text="Connection Type:", bg=PANEL, fg=GRAY,
                 font=FONT_LABEL).grid(row=1, column=0, sticky="w", padx=14, pady=6)
        ctype_var = tk.StringVar(value=current_type)
        ctype_cb = ttk.Combobox(win, textvariable=ctype_var, width=18,
                                state="readonly", values=CONN_TYPES)
        ctype_cb.grid(row=1, column=1, padx=14, pady=6, sticky="w")

        # fields: key -> (label_widget, value_widget, group); values read by _read
        fields = {}
        field_widgets = {}
        combo_vars = {}

        def _grid_common(w, i):
            w.grid(row=i, column=1, padx=14, pady=4, ipady=3)

        def add_field(i, key, label, default, group):
            lbl = tk.Label(win, text=label, bg=PANEL, fg=GRAY, font=FONT_LABEL)
            lbl.grid(row=i, column=0, sticky="w", padx=14, pady=4)
            e = tk.Entry(win, bg=FIELD_BG, fg=FG, font=FONT_MONO, width=28,
                         relief="flat", bd=0, insertbackground=FG)
            e.insert(0, str(default))
            _grid_common(e, i)
            fields[key] = e
            field_widgets[key] = (lbl, e, group)
            return i + 1

        def add_combo(i, key, label, default, values, group, state="readonly"):
            lbl = tk.Label(win, text=label, bg=PANEL, fg=GRAY, font=FONT_LABEL)
            lbl.grid(row=i, column=0, sticky="w", padx=14, pady=4)
            var = tk.StringVar(value=str(default))
            cb = ttk.Combobox(win, textvariable=var, width=26, state=state,
                              values=values)
            _grid_common(cb, i)
            fields[key] = cb
            combo_vars[key] = var
            field_widgets[key] = (lbl, cb, group)
            return i + 1

        def _read(key):
            if key in combo_vars:
                return combo_vars[key].get()
            return fields[key].get().strip()

        r = 2
        r = add_field(r, "id", "PLC ID", plc.get("id", "PLC_01"), "common")
        r = add_field(r, "name", "Name", plc.get("name", "Main PLC"), "common")
        r = add_field(r, "host", "Host / IP (Ethernet)",
                      plc.get("host", "192.168.1.10"), "eth")
        r = add_field(r, "port", "Port (Ethernet)", str(plc.get("port", 502)),
                      "eth")
        stored_proto = str(plc.get("protocol", "RTU")).upper()
        proto_default = "ASCII" if stored_proto == "ASCII" else "RTU"
        r = add_combo(r, "protocol", "Protocol", proto_default, PROTOCOLS, "ser")
        # COM port: dropdown of ports DETECTED on this system (still editable
        # so a port that appears later can be typed in)
        com_detected = self._detect_com_ports()
        com_stored = str(plc.get("serial_port", "COM3"))
        com_values = list(com_detected)
        if com_stored and com_stored not in com_values:
            com_values.insert(0, com_stored)
        if not com_values:
            com_values = ["COM1", "COM2", "COM3", "COM4"]
        r = add_combo(r, "serial_port", "COM Port", com_stored, com_values,
                      "ser", state="normal")
        hint = tk.Label(win, text=("(detected from system)" if com_detected
                                   else "(no COM ports detected on this system)"),
                        bg=PANEL, fg=GRAY, font=FONT_SMALL)
        hint.grid(row=r, column=0, columnspan=2, sticky="w", padx=14)
        # tracked so it hides together with the serial fields on Ethernet
        field_widgets["_com_hint"] = (hint, None, "ser")
        r += 1
        r = add_combo(r, "baudrate", "Baud Rate",
                      str(plc.get("baudrate", 9600)), BAUD_RATES, "ser")
        r = add_combo(r, "bytesize", "Data Bits", str(plc.get("bytesize", 8)),
                      DATA_BITS, "ser")
        r = add_combo(r, "parity", "Parity", plc.get("parity", "N"), PARITIES,
                      "ser")
        r = add_field(r, "unit_id", "Unit ID / Slave Address",
                      str(plc.get("unit_id", 1)), "common")
        r = add_field(r, "enabled", "Enabled (1/0)",
                      "1" if plc.get("enabled", True) else "0", "common")

        def update_visibility():
            # show/hide the KNOWN widgets directly - grid_slaves() cannot be
            # trusted once a widget has been grid_remove()'d (that was the old
            # "cannot switch USB -> Ethernet again" bug)
            t = ctype_var.get()
            serial_mode = t != "Ethernet"
            for lbl, w, group in field_widgets.values():
                show = (group == "common" or
                        (group == "eth" and not serial_mode) or
                        (group == "ser" and serial_mode))
                for widget in (lbl, w):
                    if widget is None:
                        continue
                    if show:
                        widget.grid()      # restores the original grid options
                    else:
                        widget.grid_remove()

        ctype_cb.bind("<<ComboboxSelected>>", lambda e: update_visibility())
        update_visibility()

        def save():
            try:
                t = ctype_var.get()
                new_plc = {
                    "id": _read("id"),
                    "name": _read("name"),
                    "connection_type": t,
                    "unit_id": int(_read("unit_id")),
                    "enabled": _read("enabled") == "1",
                    "timeout": round(
                        float(self.config.get("response_time_ms", 3000)) / 1000.0, 2),
                }
                if not new_plc["id"]:
                    raise ValueError("PLC ID required")
                if t == "Ethernet":
                    new_plc["protocol"] = "TCP"
                    new_plc["host"] = _read("host")
                    new_plc["port"] = int(_read("port"))
                else:
                    # Serial Port / USB - full serial line configuration
                    new_plc["protocol"] = _read("protocol")   # RTU or ASCII
                    new_plc["serial_port"] = _read("serial_port")
                    new_plc["baudrate"] = int(_read("baudrate"))
                    new_plc["bytesize"] = int(_read("bytesize"))  # data bits
                    new_plc["parity"] = _read("parity")
                    new_plc["stopbits"] = 1
                plcs = self.config.setdefault("plcs", [])
                # replace the edited entry even when its ID was changed
                target = orig_id or new_plc["id"]
                for idx, p in enumerate(plcs):
                    if p.get("id") == target:
                        plcs[idx] = new_plc
                        break
                else:
                    plcs.append(new_plc)
                self._load_plcs()
                win.destroy()
            except Exception as ex:
                messagebox.showerror("Error", str(ex), parent=win)

        tk.Button(win, text="\U0001F4BE SAVE", bg=ACCENT, fg=BG,
                  font=("Segoe UI", 11, "bold"), relief="flat",
                  command=save).grid(row=r, column=0, columnspan=2,
                                     pady=16, ipady=7, padx=14, sticky="ew")

    def _add_plc(self):
        self._plc_dialog()

    def _edit_plc(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Select a PLC to edit")
            return
        pid = self.tree.item(sel[0], "values")[0]
        for plc in self.config.get("plcs", []):
            if plc.get("id") == pid:
                self._plc_dialog(plc)
                return

    def _delete_plc(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Select a PLC to delete")
            return
        if not messagebox.askyesno("Delete", "Delete selected PLC?"):
            return
        pid = self.tree.item(sel[0], "values")[0]
        self.config["plcs"] = [p for p in self.config.get("plcs", [])
                               if p.get("id") != pid]
        self._load_plcs()

    def _test_plc(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Select a PLC to test")
            return
        pid = self.tree.item(sel[0], "values")[0]
        plc = None
        for p in self.config.get("plcs", []):
            if p.get("id") == pid:
                plc = p
                break
        if not plc:
            return

        if self._conn_type_of(plc) == "Ethernet":
            import socket
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(3)
                result = s.connect_ex((plc["host"], plc.get("port", 502)))
                s.close()
                if result == 0:
                    messagebox.showinfo("OK",
                                        f"Connected to {plc['host']}:"
                                        f"{plc.get('port',502)}")
                else:
                    messagebox.showerror("Fail",
                                         f"Cannot reach {plc['host']}:"
                                         f"{plc.get('port',502)}")
            except Exception as e:
                messagebox.showerror("Error", str(e))
        else:
            # Serial Port / USB - try opening the port with its configuration
            try:
                import serial
                ser = serial.Serial(
                    plc["serial_port"], plc.get("baudrate", 9600),
                    timeout=1, parity=plc.get("parity", "N"),
                    bytesize=int(plc.get("bytesize", 8)),
                    stopbits=int(plc.get("stopbits", 1)))
                ser.close()
                messagebox.showinfo("OK",
                                    f"Port {plc['serial_port']} opens OK "
                                    f"@ {plc.get('baudrate',9600)} "
                                    f"{plc.get('bytesize',8)}"
                                    f"{plc.get('parity','N')}1 "
                                    f"{plc.get('protocol','RTU')}")
            except Exception as e:
                messagebox.showerror("Fail", f"{plc.get('serial_port')}: {e}")

    def _save(self):
        try:
            poll = int(self.poll_var.get())
            if not 10 <= poll <= 3000:
                raise ValueError("Polling time must be between 10 and 3000 ms")
            resp = int(self.resp_var.get())
            if not 100 <= resp <= 10000:
                raise ValueError("Response time must be between 100 and 10000 ms")
        except ValueError as e:
            messagebox.showwarning("Invalid", str(e))
            return
        self.config["polling_time_ms"] = poll
        self.config["response_time_ms"] = resp
        # response time = Modbus reply timeout for every PLC
        for p in self.config.get("plcs", []):
            p["timeout"] = round(resp / 1000.0, 2)
        self.dm.set_scan_rate(poll)
        if self._save_config():
            messagebox.showinfo("Saved", "Configuration saved to config.yaml\n"
                                         "Restart the application to reconnect.")
        else:
            messagebox.showerror("Error", "Failed to save config")

    def on_show(self):
        self._load_plcs()

    def pack(self, **kwargs):
        self.frame.pack(**kwargs)

    def pack_forget(self):
        self.frame.pack_forget()
