"""
High-Speed Data Manager - reads ALL memory bits + data registers every 100ms
Block reads: coils block + register blocks each cycle.
When no PLC is reachable, runs in SIMULATION mode so the UI shows live data.
"""
import threading
import time
import logging
from typing import Dict, List, Optional, Callable

from communication.modbus_tcp import ModbusTCPClient
from communication.modbus_rtu import ModbusRTUClient

logger = logging.getLogger(__name__)

COIL_BLOCK_START = 0
COIL_BLOCK_SIZE = 64
REG_BLOCKS = [(0, 100), (100, 120)]  # counters/flags, measurements

# Input/Output page blocks - polled ONLY while that page is open
IO_X_BASE = 6000   # X0-X77 (octal) <- M6000-M6063
IO_Y_BASE = 6100   # Y0-Y77 (octal) <- M6100-M6163
IO_BLOCK_SIZE = 64

RECONNECT_INTERVAL_S = 5.0


class HighSpeedDataManager:
    def __init__(self, db_handler, model_manager):
        self.db = db_handler
        self.model_mgr = model_manager
        self.plc_clients: Dict[str, object] = {}
        self.plc_configs: Dict[str, Dict] = {}
        self.plc_status: Dict[str, bool] = {}

        self.current_model_code: Optional[str] = None
        self.current_def: Optional[Dict] = None

        # Raw PLC image (refreshed every cycle)
        # When NOT connected: bits stay 0 (gray), registers stay 0 - NO simulation
        self.coils: List[bool] = [False] * COIL_BLOCK_SIZE
        self.regs: Dict[int, int] = {a: 0 for a in range(240)}  # addr -> value

        # Input/Output page image - polled ONLY while the IO page is open
        self.io_active = False
        self.x_bits: List[bool] = [False] * IO_BLOCK_SIZE
        self.y_bits: List[bool] = [False] * IO_BLOCK_SIZE

        self.running = False
        self.poll_thread: Optional[threading.Thread] = None
        self.scan_rate_ms = 100
        self.cycle_time_ms = 0.0
        self._stop_event = threading.Event()

        self.simulated = False   # always False - no simulation mode
        self._last_connect_try = 0.0

        self.data_callbacks: List[Callable] = []
        self.stats = {"total_polls": 0, "successful": 0, "failed": 0}

    # ---------------- PLC setup ----------------
    def initialize_plcs(self, plc_configs: List[Dict]):
        for plc in plc_configs:
            if not plc.get("enabled", True):
                continue
            pid = plc["id"]
            self.plc_configs[pid] = plc
            self.plc_status[pid] = False
            if plc.get("protocol", "TCP").upper() == "TCP":
                self.plc_clients[pid] = ModbusTCPClient(plc)
            else:
                self.plc_clients[pid] = ModbusRTUClient(plc)
            logger.info(f"Initialized PLC {pid} ({plc.get('protocol')})")

    @property
    def primary_client(self):
        if not self.plc_clients:
            return None
        return next(iter(self.plc_clients.values()), None)

    @property
    def primary_id(self):
        return next(iter(self.plc_clients), None)

    # ---------------- Model ----------------
    def set_model(self, model_code: str) -> bool:
        d = self.model_mgr.get_or_create(model_code)
        if not d:
            return False
        self.current_model_code = model_code
        self.current_def = d
        logger.info(f"Model set: {model_code} ({len(d.get('modules', []))} modules)")
        return True

    # ---------------- Polling ----------------
    def register_data_callback(self, cb: Callable):
        self.data_callbacks.append(cb)

    def start(self):
        if self.running:
            return
        self.running = True
        self._stop_event.clear()
        self.poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
        self.poll_thread.start()
        logger.info(f"Polling started: {self.scan_rate_ms}ms block reads")

    def stop(self):
        self.running = False
        self._stop_event.set()
        if self.poll_thread:
            self.poll_thread.join(timeout=2)
        for c in self.plc_clients.values():
            try:
                c.disconnect()
            except Exception:
                pass
        logger.info("Polling stopped")

    def _poll_loop(self):
        while self.running:
            t0 = time.time()
            try:
                self._poll_once()
            except Exception as e:
                logger.error(f"Poll error: {e}")
                self.stats["failed"] += 1
            elapsed_ms = (time.time() - t0) * 1000
            self.cycle_time_ms = round(elapsed_ms, 1)
            self.stats["total_polls"] += 1
            sleep = max(0.0, (self.scan_rate_ms - elapsed_ms) / 1000.0)
            self._stop_event.wait(sleep)

    def _poll_once(self):
        client = self.primary_client
        if client is None:
            self._mark_offline()
            return

        if not client.connected:
            # throttle reconnect attempts so failed connect doesn't stall the loop
            now = time.time()
            if now - self._last_connect_try >= RECONNECT_INTERVAL_S:
                self._last_connect_try = now
                try:
                    client.connect()
                except Exception as e:
                    logger.debug(f"Connect error: {e}")
            if not client.connected:
                self._mark_offline()
                return

        self.plc_status[self.primary_id] = True

        # 1) all memory bits
        bits = client.read_coils(COIL_BLOCK_START, COIL_BLOCK_SIZE)
        if bits and bits[0] is not None:
            self.coils = bits[:COIL_BLOCK_SIZE]
        else:
            client.connected = False
            self._mark_offline()
            return

        # 2) all data registers (block reads)
        ok = True
        for start, size in REG_BLOCKS:
            regs = client.read_holding_registers(start, size)
            if regs and regs[0] is not None:
                for i, v in enumerate(regs):
                    self.regs[start + i] = v
            else:
                ok = False
        if ok:
            self.stats["successful"] += 1
            self.simulated = False
        else:
            client.connected = False
            self._mark_offline()
            return

        # 3) Input/Output page blocks - ONLY while that page is open
        if self.io_active:
            xb = client.read_coils(IO_X_BASE, IO_BLOCK_SIZE)
            yb = client.read_coils(IO_Y_BASE, IO_BLOCK_SIZE)
            self.x_bits = xb[:IO_BLOCK_SIZE] if xb and xb[0] is not None \
                else [False] * IO_BLOCK_SIZE
            self.y_bits = yb[:IO_BLOCK_SIZE] if yb and yb[0] is not None \
                else [False] * IO_BLOCK_SIZE

        for cb in self.data_callbacks:
            try:
                cb()
            except Exception as e:
                logger.error(f"Data callback error: {e}")

    def _mark_offline(self):
        """Not connected: bits = 0 (gray), registers = 0 - no colors, no data."""
        if self.primary_id is not None:
            self.plc_status[self.primary_id] = False
        self.coils = [False] * COIL_BLOCK_SIZE
        for a in self.regs:
            self.regs[a] = 0
        self.x_bits = [False] * IO_BLOCK_SIZE
        self.y_bits = [False] * IO_BLOCK_SIZE

    # ---------------- Accessors ----------------
    def get_bit(self, addr: int) -> Optional[bool]:
        if 0 <= addr < len(self.coils):
            return self.coils[addr]
        return None

    def get_reg(self, addr: int) -> Optional[int]:
        return self.regs.get(addr)

    def get_float(self, addr: int, scale: float = 0.001) -> Optional[float]:
        v = self.get_reg(addr)
        if v is None:
            return None
        if v >= 32768:
            v -= 65536
        return round(v * scale, 3)

    # ---------------- Writes ----------------
    def force_bit(self, addr: int, value: bool) -> bool:
        client = self.primary_client
        if client is None or not client.connected:
            return False
        ok = client.write_coil(addr, value)
        if ok and 0 <= addr < len(self.coils):
            self.coils[addr] = value
        return ok

    def write_reg(self, addr: int, value: int) -> bool:
        client = self.primary_client
        if client is None or not client.connected:
            return False
        ok = client.write_register(addr, int(value))
        if ok:
            self.regs[addr] = int(value)
        return ok

    # ---------------- Status ----------------
    def connected(self) -> bool:
        return self.plc_status.get(self.primary_id, False)

    def online(self) -> bool:
        """True if reading from a real PLC (not simulation)."""
        return self.connected() and not self.simulated

    # ---------------- Input/Output page ----------------
    def start_io_polling(self):
        """Poll X (M6000+) and Y (M6100+) blocks ONLY while the IO page is open."""
        self.io_active = True

    def stop_io_polling(self):
        """IO page closed - stop the extra block reads, no data consumed."""
        self.io_active = False
        self.x_bits = [False] * IO_BLOCK_SIZE
        self.y_bits = [False] * IO_BLOCK_SIZE

    def get_io_bit(self, kind: str, idx: int) -> bool:
        """Live status of input point X / output point Y at octal index."""
        arr = self.x_bits if kind == "X" else self.y_bits
        if 0 <= idx < len(arr):
            return bool(arr[idx])
        return False

    def set_scan_rate(self, ms: int):
        self.scan_rate_ms = min(3000, max(10, int(ms)))
        logger.info(f"Scan rate -> {self.scan_rate_ms}ms")

    def get_stats(self) -> Dict:
        return dict(self.stats)
