"""
Printer & Scanner Screen
- Zebra ZPL printer: Ethernet / RS232 / USB connection types
- USB HID barcode scanner (keyboard wedge)
"""
import tkinter as tk
from tkinter import ttk, messagebox
import logging
import threading

from screens.theme import *
from communication.printer import ZebraPrinter

logger = logging.getLogger(__name__)

CONN_TYPES = ["Ethernet", "RS232", "USB"]


class PrinterScannerScreen:
    def __init__(self, parent, data_manager, alarm_manager, db, auth, on_back):
        self.parent = parent
        self.dm = data_manager
        self.am = alarm_manager
        self.db = db
        self.auth = auth
        self.on_back = on_back
        self.frame = tk.Frame(parent, bg=BG)
        self._build_ui()

    def _build_ui(self):
        # Header
        tb = tk.Frame(self.frame, bg=HEADER, height=54)
        tb.pack(fill="x")
        tb.pack_propagate(False)
        tk.Frame(tb, bg=ACCENT, width=6).pack(side="left", fill="y")
        tk.Label(tb, text="🖨  PRINT BARCODE LABEL", bg=HEADER, fg=FG,
                 font=("Segoe UI", 14, "bold")).pack(side="left", padx=18)
        tk.Button(tb, text="⌂ HOME", bg=CARD, fg=FG,
                  font=("Segoe UI", 9, "bold"), relief="flat",
                  command=self.on_back, cursor="hand2").pack(
            side="right", padx=(6, 12), ipady=4, ipadx=10)

        content = tk.Frame(self.frame, bg=BG)
        content.pack(fill="both", expand=True, padx=8, pady=8)

        left = tk.Frame(content, bg=BG)
        left.pack(side="left", fill="both", expand=True, padx=(0, 4))
        right = tk.Frame(content, bg=BG)
        right.pack(side="right", fill="both", expand=True, padx=(4, 0))

        self._build_printer_panel(left)
        self._build_scanner_panel(right)

    def _build_printer_panel(self, parent):
        frame = tk.LabelFrame(parent, text=" ZEBRA ZPL PRINTER ", bg=PANEL, fg=ACCENT,
                               font=FONT_LABEL, bd=1, relief="flat")
        frame.pack(fill="both", expand=True)

        inner = tk.Frame(frame, bg=PANEL)
        inner.pack(fill="both", expand=True, padx=16, pady=14)
        inner.columnconfigure(1, weight=1)

        # connection type
        tk.Label(inner, text="Connection Type:", bg=PANEL, fg=GRAY,
                 font=FONT_LABEL).grid(row=0, column=0, sticky="w", pady=6)
        self.conn_var = tk.StringVar(value="Ethernet")
        conn_cb = ttk.Combobox(inner, textvariable=self.conn_var, width=18,
                               state="readonly", values=CONN_TYPES)
        conn_cb.grid(row=0, column=1, sticky="w", padx=8, pady=6)
        conn_cb.bind("<<ComboboxSelected>>", lambda e: self._conn_changed())

        # ethernet fields
        self.eth_frame = tk.Frame(inner, bg=PANEL)
        self.eth_frame.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.eth_frame.columnconfigure(1, weight=1)
        tk.Label(self.eth_frame, text="Printer IP:", bg=PANEL, fg=GRAY,
                 font=FONT_LABEL).grid(row=0, column=0, sticky="w", pady=6)
        self.printer_ip_var = tk.StringVar(value="192.168.1.50")
        tk.Entry(self.eth_frame, bg=FIELD_BG, fg=FG, font=FONT_MONO,
                 textvariable=self.printer_ip_var, relief="flat", bd=0,
                 insertbackground=FG).grid(row=0, column=1, sticky="ew",
                                           padx=(8, 0), pady=6, ipady=3)
        tk.Label(self.eth_frame, text="Port:", bg=PANEL, fg=GRAY,
                 font=FONT_LABEL).grid(row=1, column=0, sticky="w", pady=6)
        self.printer_port_var = tk.StringVar(value="9100")
        tk.Entry(self.eth_frame, bg=FIELD_BG, fg=FG, font=FONT_MONO,
                 textvariable=self.printer_port_var, relief="flat", bd=0,
                 insertbackground=FG).grid(row=1, column=1, sticky="ew",
                                           padx=(8, 0), pady=6, ipady=3)

        # serial fields
        self.serial_frame = tk.Frame(inner, bg=PANEL)
        self.serial_frame.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.serial_frame.columnconfigure(1, weight=1)
        tk.Label(self.serial_frame, text="COM Port:", bg=PANEL, fg=GRAY,
                 font=FONT_LABEL).grid(row=0, column=0, sticky="w", pady=6)
        self.com_var = tk.StringVar(value="COM4")
        self.com_combo = ttk.Combobox(self.serial_frame, textvariable=self.com_var,
                                      width=18, font=FONT_MONO)
        self.com_combo.grid(row=0, column=1, sticky="w", padx=8, pady=6)
        tk.Label(self.serial_frame, text="Baudrate:", bg=PANEL, fg=GRAY,
                 font=FONT_LABEL).grid(row=1, column=0, sticky="w", pady=6)
        self.baud_var = tk.StringVar(value="9600")
        ttk.Combobox(self.serial_frame, textvariable=self.baud_var, width=18,
                     values=["1200", "2400", "4800", "9600", "19200", "38400",
                             "57600", "115200"], state="readonly").grid(
            row=1, column=1, sticky="w", padx=8, pady=6)
        tk.Button(self.serial_frame, text="⟳ Refresh Ports",
                  bg=CARD, fg=FG, font=FONT_SMALL, relief="flat", cursor="hand2",
                  command=self._refresh_ports).grid(row=2, column=0, columnspan=2,
                                                    pady=4)

        # usb fields
        self.usb_frame = tk.Frame(inner, bg=PANEL)
        self.usb_frame.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.usb_frame.columnconfigure(1, weight=1)
        tk.Label(self.usb_frame, text="Printer Name:", bg=PANEL, fg=GRAY,
                 font=FONT_LABEL).grid(row=0, column=0, sticky="w", pady=6)
        self.usb_var = tk.StringVar()
        self.usb_combo = ttk.Combobox(self.usb_frame, textvariable=self.usb_var,
                                      width=30, font=FONT_MONO)
        self.usb_combo.grid(row=0, column=1, sticky="ew", padx=8, pady=6)
        tk.Button(self.usb_frame, text="⟳ List Printers",
                  bg=CARD, fg=FG, font=FONT_SMALL, relief="flat", cursor="hand2",
                  command=self._refresh_usb).grid(row=1, column=0, columnspan=2,
                                                  pady=4)
        # warning for usb without pywin32
        tk.Label(self.usb_frame,
                 text="USB printing requires pywin32 (Windows spooler)",
                 bg=PANEL, fg=YELLOW, font=FONT_SMALL).grid(row=2, column=0,
                                                             columnspan=2, pady=2)

        # label ZPL
        tk.Label(inner, text="Label ZPL:", bg=PANEL, fg=GRAY,
                 font=FONT_LABEL, anchor="nw").grid(row=2, column=0, sticky="nw",
                                                    pady=8)
        self.label_text = tk.Text(inner, bg=FIELD_BG, fg=GREEN, font=FONT_MONO,
                                   width=48, height=11, relief="flat", bd=0,
                                   insertbackground=GREEN)
        self.label_text.grid(row=2, column=1, padx=8, pady=8, sticky="ew")
        self.label_text.insert(
            "1.0",
            "^XA\n^FO30,40^A0N,40,40^FDSW-1267G^FS\n"
            "^FO30,100^BY2^BCN,60,60,N,N,FD^FDQS7L329031^FS\n^XZ")

        btn_frame = tk.Frame(inner, bg=PANEL)
        btn_frame.grid(row=3, column=0, columnspan=2, pady=10)

        tk.Button(btn_frame, text="🔌 Test Connection", bg=ACCENT2, fg=FG,
                  font=("Segoe UI", 10, "bold"), relief="flat",
                  command=self._test_printer, cursor="hand2").pack(
            side="left", padx=6, ipady=6, ipadx=12)
        tk.Button(btn_frame, text="🖨 Print Label", bg=ACCENT, fg=BG,
                  font=("Segoe UI", 10, "bold"), relief="flat",
                  command=self._print_label, cursor="hand2").pack(
            side="left", padx=6, ipady=6, ipadx=12)

        self.printer_status = tk.Label(inner, text="Status: Not tested", bg=PANEL,
                                        fg=GRAY, font=FONT_LABEL)
        self.printer_status.grid(row=4, column=0, columnspan=2, pady=4)

        self._conn_changed()
        self._refresh_ports()

    def _conn_changed(self):
        t = self.conn_var.get()
        self.eth_frame.grid_remove()
        self.serial_frame.grid_remove()
        self.usb_frame.grid_remove()
        if t == "Ethernet":
            self.eth_frame.grid()
        elif t == "RS232":
            self.serial_frame.grid()
        else:
            self.usb_frame.grid()

    def _refresh_ports(self):
        ports = ZebraPrinter.list_serial_ports()
        if not ports:
            ports = [f"COM{i}" for i in range(1, 10)]
        self.com_combo.config(values=ports)
        if self.com_var.get() not in ports:
            self.com_var.set(ports[0])

    def _refresh_usb(self):
        printers = ZebraPrinter.list_usb_printers()
        self.usb_combo.config(values=printers)
        if printers and self.usb_var.get() not in printers:
            self.usb_var.set(printers[0])

    def _make_printer(self) -> ZebraPrinter:
        t = self.conn_var.get().lower()
        cfg = {"conn_type": t}
        if t == "ethernet":
            cfg["ip"] = self.printer_ip_var.get().strip()
            cfg["port"] = int(self.printer_port_var.get() or 9100)
        elif t == "rs232":
            cfg["serial_port"] = self.com_var.get().strip()
            cfg["baudrate"] = int(self.baud_var.get())
        else:
            cfg["printer_name"] = self.usb_var.get().strip()
        return ZebraPrinter(cfg)

    def _build_scanner_panel(self, parent):
        frame = tk.LabelFrame(parent, text=" USB BARCODE SCANNER (Keyboard Wedge) ",
                               bg=PANEL, fg=GREEN, font=FONT_LABEL, bd=1,
                               relief="flat")
        frame.pack(fill="both", expand=True)

        inner = tk.Frame(frame, bg=PANEL)
        inner.pack(fill="both", expand=True, padx=16, pady=14)

        tk.Label(inner, text="SCAN BARCODE:", bg=PANEL, fg=GRAY,
                 font=FONT_LABEL).pack(anchor="w")
        self.scan_entry = tk.Entry(inner, bg=FIELD_BG, fg=GREEN,
                                    font=("Consolas", 18, "bold"),
                                    insertbackground=GREEN, relief="flat", bd=0,
                                    highlightthickness=1,
                                    highlightbackground=CARD,
                                    highlightcolor=GREEN)
        self.scan_entry.pack(fill="x", pady=8, ipady=8)
        self.scan_entry.bind("<Key>", self._on_scanner_key)

        tk.Label(inner, text="(Scanner acts as keyboard — type fast then Enter)",
                 bg=PANEL, fg=GRAY, font=FONT_SMALL).pack(anchor="w")

        tk.Label(inner, text="Scan History:", bg=PANEL, fg=GRAY,
                 font=FONT_LABEL).pack(anchor="w", pady=(14, 4))
        self.scan_list = tk.Listbox(inner, bg=FIELD_BG, fg=GREEN, font=FONT_MONO,
                                     height=10, relief="flat", bd=0,
                                     highlightthickness=0,
                                     selectbackground=ACCENT2)
        self.scan_list.pack(fill="both", expand=True, pady=4)

        btn_frame = tk.Frame(inner, bg=PANEL)
        btn_frame.pack(fill="x", pady=8)
        tk.Button(btn_frame, text="🗑 Clear", bg=RED, fg=FG, font=FONT_LABEL,
                  relief="flat", command=lambda: self.scan_list.delete(0, tk.END)
                  ).pack(side="left", padx=4, ipady=4, ipadx=10)
        tk.Button(btn_frame, text="📋 Copy Last", bg=CARD, fg=FG, font=FONT_LABEL,
                  relief="flat", command=self._copy_last).pack(
            side="left", padx=4, ipady=4, ipadx=10)
        tk.Button(btn_frame, text="🖨 Print Scanned", bg=ACCENT, fg=BG,
                  font=FONT_LABEL, relief="flat",
                  command=self._print_scanned).pack(
            side="left", padx=4, ipady=4, ipadx=10)

    def _on_scanner_key(self, event):
        if event.keysym == "Return":
            code = self.scan_entry.get().strip()
            if code:
                self.scan_list.insert(0, code)
                self.scan_entry.delete(0, tk.END)
                logger.info(f"Scanned: {code}")

    def _copy_last(self):
        items = self.scan_list.get(0)
        if items:
            self.frame.clipboard_clear()
            self.frame.clipboard_append(items)
            messagebox.showinfo("Copied", f"Copied: {items}")

    def _print_scanned(self):
        code = self.scan_list.get(0)
        if not code:
            messagebox.showwarning("No Scan", "No scanned barcode to print")
            return
        zpl = (f"^XA\n^FO30,40^A0N,40,40^FD{code}^FS\n"
               f"^FO30,100^BY2^BCN,60,60,N,N,FD^FD{code}^FS\n^XZ")
        self._send_zpl(zpl)

    def _test_printer(self):
        prn = self._make_printer()

        def _test():
            ok, msg = prn.test()
            self.frame.after(0, lambda: self.printer_status.config(
                text=f"Status: {'✅ ' if ok else '❌ '}{msg}",
                fg=GREEN if ok else RED))

        threading.Thread(target=_test, daemon=True).start()

    def _print_label(self):
        zpl = self.label_text.get("1.0", tk.END).strip()
        if not zpl:
            messagebox.showwarning("Empty", "Label ZPL is empty")
            return
        self._send_zpl(zpl)

    def _send_zpl(self, zpl: str):
        prn = self._make_printer()

        def _send():
            ok, msg = prn.print_zpl(zpl)
            self.frame.after(0, lambda: self.printer_status.config(
                text=f"Status: {'✅ ' if ok else '❌ '}{msg}",
                fg=GREEN if ok else RED))

        threading.Thread(target=_send, daemon=True).start()

    def on_show(self):
        pass

    def pack(self, **kwargs):
        self.frame.pack(**kwargs)

    def pack_forget(self):
        self.frame.pack_forget()
