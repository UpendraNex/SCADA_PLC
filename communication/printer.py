"""
Zebra ZPL Printer - Ethernet / RS232 / USB connection types
"""
import logging
import socket

logger = logging.getLogger(__name__)


class ZebraPrinter:
    def __init__(self, config: dict = None):
        cfg = config or {}
        self.conn_type = cfg.get("conn_type", "ethernet")  # ethernet | rs232 | usb
        self.ip = cfg.get("ip", "192.168.1.50")
        self.port = int(cfg.get("port", 9100))
        self.serial_port = cfg.get("serial_port", "COM4")
        self.baudrate = int(cfg.get("baudrate", 9600))
        self.parity = cfg.get("parity", "N")
        self.stopbits = int(cfg.get("stopbits", 1))
        self.bytesize = int(cfg.get("bytesize", 8))
        self.printer_name = cfg.get("printer_name", "")

    # ---------------- test ----------------
    def test(self):
        try:
            if self.conn_type == "ethernet":
                return self._test_ethernet()
            if self.conn_type == "rs232":
                return self._test_rs232()
            if self.conn_type == "usb":
                return self._test_usb()
            return False, f"Unknown connection type: {self.conn_type}"
        except Exception as e:
            return False, str(e)

    def _test_ethernet(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(3)
        try:
            r = s.connect_ex((self.ip, self.port))
            if r == 0:
                return True, f"Ethernet OK: {self.ip}:{self.port}"
            return False, f"Cannot reach {self.ip}:{self.port}"
        finally:
            s.close()

    def _test_rs232(self):
        import serial
        try:
            ser = serial.Serial(self.serial_port, self.baudrate,
                                parity=self.parity, stopbits=self.stopbits,
                                bytesize=self.bytesize, timeout=2)
            ser.close()
            return True, (f"RS232 OK: {self.serial_port} {self.baudrate}"
                          f"{self.parity}{self.stopbits}")
        except Exception as e:
            return False, f"{self.serial_port}: {e}"

    def _test_usb(self):
        name = self.printer_name
        if not name:
            return False, "No USB printer selected"
        try:
            import win32print
            h = win32print.OpenPrinter(name)
            win32print.ClosePrinter(h)
            return True, f"USB OK: {name}"
        except ImportError:
            return True, "pywin32 not installed - cannot verify (will try print)"
        except Exception as e:
            return False, f"{name}: {e}"

    # ---------------- print ----------------
    def print_zpl(self, zpl: str):
        try:
            if not zpl.strip():
                return False, "Empty ZPL"
            if self.conn_type == "ethernet":
                return self._print_ethernet(zpl)
            if self.conn_type == "rs232":
                return self._print_rs232(zpl)
            if self.conn_type == "usb":
                return self._print_usb(zpl)
            return False, f"Unknown connection type: {self.conn_type}"
        except Exception as e:
            logger.error(f"Print error: {e}")
            return False, str(e)

    def _print_ethernet(self, zpl):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(5)
        try:
            s.connect((self.ip, self.port))
            s.sendall(zpl.encode("ascii", errors="ignore"))
            return True, f"Sent to {self.ip}:{self.port}"
        finally:
            s.close()

    def _print_rs232(self, zpl):
        import serial
        ser = serial.Serial(self.serial_port, self.baudrate, parity=self.parity,
                            stopbits=self.stopbits, bytesize=self.bytesize, timeout=5)
        try:
            ser.write(zpl.encode("ascii", errors="ignore"))
            ser.flush()
            return True, f"Sent to {self.serial_port}"
        finally:
            ser.close()

    def _print_usb(self, zpl):
        if not self.printer_name:
            return False, "No USB printer selected"
        try:
            import win32print
        except ImportError:
            return False, "pywin32 required for USB printing (pip install pywin32)"
        h = win32print.OpenPrinter(self.printer_name)
        try:
            win32print.StartDocPrinter(h, 1, ("SCADA Label", None, "RAW"))
            win32print.StartPagePrinter(h)
            win32print.WritePrinter(h, zpl.encode("ascii", errors="ignore"))
            win32print.EndPagePrinter(h)
            win32print.EndDocPrinter(h)
            return True, f"Sent to USB: {self.printer_name}"
        finally:
            win32print.ClosePrinter(h)

    # ---------------- helpers ----------------
    @staticmethod
    def list_usb_printers():
        try:
            import win32print
            return sorted(win32print.EnumPrinters(win32print.PRINTER_ENUM_LOCAL |
                                                  win32print.PRINTER_ENUM_CONNECTIONS))
        except Exception:
            return []

    @staticmethod
    def list_serial_ports():
        try:
            from serial.tools import list_ports
            return [p.device for p in list_ports.comports()]
        except Exception:
            return []
