"""
Modbus RTU Communication - Serial RS485/RS232
"""
import logging
import struct
from pymodbus.client import ModbusSerialClient
from pymodbus.exceptions import ModbusException
from typing import List, Optional, Dict, Any

logger = logging.getLogger(__name__)


class ModbusRTUClient:
    def __init__(self, plc_config: Dict):
        self.plc_id = plc_config["id"]
        self.name = plc_config["name"]
        self.serial_port = plc_config.get("serial_port", "COM3")
        self.baudrate = plc_config.get("baudrate", 9600)
        self.parity = plc_config.get("parity", "N")
        self.stopbits = plc_config.get("stopbits", 1)
        self.bytesize = plc_config.get("bytesize", 8)
        self.unit_id = plc_config.get("unit_id", 1)
        self.timeout = plc_config.get("timeout", 3)
        # "RTU" (default) or "ASCII" - both run on the same serial line
        self.mode = str(plc_config.get("protocol", "RTU")).upper()
        self.client = None
        self.connected = False

    @staticmethod
    def _ascii_framer():
        """pymodbus ASCII framer class (import path varies by version)."""
        try:
            from pymodbus.framer.ascii_framer import ModbusAsciiFramer
            return ModbusAsciiFramer
        except Exception:
            try:
                from pymodbus.framer import ModbusAsciiFramer
                return ModbusAsciiFramer
            except Exception:
                return None

    def connect(self) -> bool:
        try:
            kwargs = dict(port=self.serial_port,
                          baudrate=self.baudrate,
                          parity=self.parity,
                          stopbits=self.stopbits,
                          bytesize=self.bytesize,
                          timeout=self.timeout)
            if self.mode == "ASCII":
                framer = self._ascii_framer()
                if framer is not None:
                    kwargs["framer"] = framer
                else:
                    logger.warning(
                        f"[RTU] pymodbus has no ASCII framer - using RTU "
                        f"framing for {self.name}")
            try:
                self.client = ModbusSerialClient(**kwargs)
            except TypeError:
                # older/newer pymodbus without framer kwarg - RTU framing
                kwargs.pop("framer", None)
                self.client = ModbusSerialClient(**kwargs)
            result = self.client.connect()
            self.connected = result
            if result:
                logger.info(f"[{self.mode}] Connected to {self.name} @ "
                            f"{self.serial_port} {self.baudrate} baud")
            else:
                logger.error(f"[{self.mode}] Failed to connect to {self.name}")
            return result
        except Exception as e:
            self.connected = False
            logger.error(f"[RTU] Connection error: {e}")
            return False

    def disconnect(self):
        if self.client:
            try:
                self.client.close()
            except:
                pass
            self.connected = False
            logger.info(f"[RTU] Disconnected from {self.name}")

    def _ensure_connected(self) -> bool:
        if not self.connected or not self.client:
            return self.connect()
        return True

    def read_coils(self, address: int, count: int = 1) -> List[Optional[bool]]:
        if not self._ensure_connected():
            return [None] * count
        try:
            result = self.client.read_coils(address, count, slave=self.unit_id)
            if not result.isError():
                return result.bits[:count]
            logger.warning(f"[RTU] Read coil error @ {address}: {result}")
        except Exception as e:
            logger.error(f"[RTU] Read coil exception: {e}")
            self.connected = False
        return [None] * count

    def read_discrete_inputs(self, address: int, count: int = 1) -> List[Optional[bool]]:
        if not self._ensure_connected():
            return [None] * count
        try:
            result = self.client.read_discrete_inputs(address, count, slave=self.unit_id)
            if not result.isError():
                return result.bits[:count]
        except Exception as e:
            logger.error(f"[RTU] Read discrete input exception: {e}")
            self.connected = False
        return [None] * count

    def read_input_registers(self, address: int, count: int = 1) -> List[Optional[int]]:
        if not self._ensure_connected():
            return [None] * count
        try:
            result = self.client.read_input_registers(address, count, slave=self.unit_id)
            if not result.isError():
                return result.registers
        except Exception as e:
            logger.error(f"[RTU] Read input register exception: {e}")
            self.connected = False
        return [None] * count

    def read_holding_registers(self, address: int, count: int = 1) -> List[Optional[int]]:
        if not self._ensure_connected():
            return [None] * count
        try:
            result = self.client.read_holding_registers(address, count, slave=self.unit_id)
            if not result.isError():
                return result.registers
        except Exception as e:
            logger.error(f"[RTU] Read holding register exception: {e}")
            self.connected = False
        return [None] * count

    def write_coil(self, address: int, value: bool) -> bool:
        if not self._ensure_connected():
            return False
        try:
            result = self.client.write_coil(address, value, slave=self.unit_id)
            if not result.isError():
                logger.info(f"[RTU] Write coil @ {address} = {value}")
                return True
        except Exception as e:
            logger.error(f"[RTU] Write coil exception: {e}")
        return False

    def write_register(self, address: int, value: int) -> bool:
        if not self._ensure_connected():
            return False
        try:
            result = self.client.write_register(address, value, slave=self.unit_id)
            if not result.isError():
                logger.info(f"[RTU] Write register @ {address} = {value}")
                return True
        except Exception as e:
            logger.error(f"[RTU] Write register exception: {e}")
        return False

    def write_multiple_registers(self, address: int, values: List[int]) -> bool:
        if not self._ensure_connected():
            return False
        try:
            result = self.client.write_registers(address, values, slave=self.unit_id)
            if not result.isError():
                return True
        except Exception as e:
            logger.error(f"[RTU] Write multiple registers exception: {e}")
        return False

    def write_float(self, address: int, value: float) -> bool:
        try:
            packed = struct.pack(">f", value)
            hi, lo = struct.unpack(">HH", packed)
            return self.write_multiple_registers(address, [hi, lo])
        except Exception as e:
            logger.error(f"[RTU] Write float exception: {e}")
        return False

    def decode_float32(self, registers: List[int], index: int = 0) -> Optional[float]:
        try:
            if len(registers) >= index + 2 and registers[index] is not None:
                packed = struct.pack(">HH", registers[index], registers[index + 1])
                return round(struct.unpack(">f", packed)[0], 4)
        except Exception as e:
            logger.error(f"[RTU] Float decode error: {e}")
        return None

    def decode_int32(self, registers: List[int], index: int = 0) -> Optional[int]:
        try:
            if len(registers) >= index + 2 and registers[index] is not None:
                packed = struct.pack(">HH", registers[index], registers[index + 1])
                return struct.unpack(">i", packed)[0]
        except Exception as e:
            logger.error(f"[RTU] Int32 decode error: {e}")
        return None

    def batch_read(self, requests: List[Dict]) -> Dict[str, Any]:
        """Batch read for RTU - same logic as TCP"""
        results = {}
        if not self._ensure_connected():
            return {r["tag_id"]: None for r in requests}

        coils = []
        discrete = []
        input_regs = []
        holding_regs = []

        for req in requests:
            tag_id = req["tag_id"]
            addr = req["address"]
            count = req.get("count", 1)
            reg_type = req["type"]
            dtype = req.get("data_type", "uint16")

            if reg_type == "coil":
                coils.append((tag_id, addr, count))
            elif reg_type == "discrete_input":
                discrete.append((tag_id, addr, count))
            elif reg_type == "input_register":
                reg_count = 2 if dtype == "float32" else (2 if dtype in ("int32", "uint32") else count)
                input_regs.append((tag_id, addr, reg_count, dtype))
            elif reg_type == "holding_register":
                reg_count = 2 if dtype == "float32" else (2 if dtype in ("int32", "uint32") else count)
                holding_regs.append((tag_id, addr, reg_count, dtype))

        for tag_id, addr, count in coils:
            vals = self.read_coils(addr, count)
            results[tag_id] = vals[0] if count == 1 else vals

        for tag_id, addr, count in discrete:
            vals = self.read_discrete_inputs(addr, count)
            results[tag_id] = vals[0] if count == 1 else vals

        for tag_id, addr, count, dtype in input_regs:
            regs = self.read_input_registers(addr, count)
            if regs and regs[0] is not None:
                if dtype == "float32":
                    results[tag_id] = self.decode_float32(regs)
                elif dtype in ("int32", "uint32"):
                    results[tag_id] = self.decode_int32(regs)
                else:
                    val = regs[0] * req.get("scale", 1.0) + req.get("offset", 0.0)
                    results[tag_id] = round(val, 4)
            else:
                results[tag_id] = None

        for tag_id, addr, count, dtype in holding_regs:
            regs = self.read_holding_registers(addr, count)
            if regs and regs[0] is not None:
                if dtype == "float32":
                    results[tag_id] = self.decode_float32(regs)
                elif dtype in ("int32", "uint32"):
                    results[tag_id] = self.decode_int32(regs)
                else:
                    val = regs[0] * req.get("scale", 1.0) + req.get("offset", 0.0)
                    results[tag_id] = round(val, 4)
            else:
                results[tag_id] = None

        return results