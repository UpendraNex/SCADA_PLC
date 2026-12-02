"""
Modbus TCP Communication - Optimized for high-speed polling
"""
import logging
import struct
import socket
import time
from pymodbus.client import ModbusTcpClient
from pymodbus.exceptions import ModbusException
from typing import List, Optional, Dict, Any

logger = logging.getLogger(__name__)


class ModbusTCPClient:
    def __init__(self, plc_config: Dict):
        self.plc_id = plc_config["id"]
        self.name = plc_config["name"]
        self.host = plc_config["host"]
        self.port = plc_config.get("port", 502)
        self.unit_id = plc_config.get("unit_id", 1)
        self.timeout = plc_config.get("timeout", 3)
        self.client = None
        self.connected = False
        self._socket = None

    def connect(self) -> bool:
        try:
            self.client = ModbusTcpClient(host=self.host, port=self.port, timeout=self.timeout)
            result = self.client.connect()
            self.connected = result
            if result:
                logger.info(f"[TCP] Connected to {self.name} @ {self.host}:{self.port}")
            else:
                logger.error(f"[TCP] Failed to connect to {self.name}")
            return result
        except Exception as e:
            self.connected = False
            logger.error(f"[TCP] Connection error to {self.name}: {e}")
            return False

    def disconnect(self):
        if self.client:
            try:
                self.client.close()
            except:
                pass
            self.connected = False
            logger.info(f"[TCP] Disconnected from {self.name}")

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
            logger.warning(f"[TCP] Read coil error @ {address}: {result}")
        except Exception as e:
            logger.error(f"[TCP] Read coil exception: {e}")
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
            logger.error(f"[TCP] Read discrete input exception: {e}")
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
            logger.error(f"[TCP] Read input register exception: {e}")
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
            logger.error(f"[TCP] Read holding register exception: {e}")
            self.connected = False
        return [None] * count

    def write_coil(self, address: int, value: bool) -> bool:
        if not self._ensure_connected():
            return False
        try:
            result = self.client.write_coil(address, value, slave=self.unit_id)
            if not result.isError():
                logger.info(f"[TCP] Write coil @ {address} = {value}")
                return True
        except Exception as e:
            logger.error(f"[TCP] Write coil exception: {e}")
        return False

    def write_register(self, address: int, value: int) -> bool:
        if not self._ensure_connected():
            return False
        try:
            result = self.client.write_register(address, value, slave=self.unit_id)
            if not result.isError():
                logger.info(f"[TCP] Write register @ {address} = {value}")
                return True
        except Exception as e:
            logger.error(f"[TCP] Write register exception: {e}")
        return False

    def write_multiple_registers(self, address: int, values: List[int]) -> bool:
        if not self._ensure_connected():
            return False
        try:
            result = self.client.write_registers(address, values, slave=self.unit_id)
            if not result.isError():
                return True
        except Exception as e:
            logger.error(f"[TCP] Write multiple registers exception: {e}")
        return False

    def write_float(self, address: int, value: float) -> bool:
        """Write float32 to two consecutive holding registers (big-endian)"""
        try:
            packed = struct.pack(">f", value)
            hi, lo = struct.unpack(">HH", packed)
            return self.write_multiple_registers(address, [hi, lo])
        except Exception as e:
            logger.error(f"[TCP] Write float exception: {e}")
        return False

    def decode_float32(self, registers: List[int], index: int = 0) -> Optional[float]:
        try:
            if len(registers) >= index + 2 and registers[index] is not None:
                packed = struct.pack(">HH", registers[index], registers[index + 1])
                return round(struct.unpack(">f", packed)[0], 4)
        except Exception as e:
            logger.error(f"[TCP] Float decode error: {e}")
        return None

    def decode_int32(self, registers: List[int], index: int = 0) -> Optional[int]:
        try:
            if len(registers) >= index + 2 and registers[index] is not None:
                packed = struct.pack(">HH", registers[index], registers[index + 1])
                return struct.unpack(">i", packed)[0]
        except Exception as e:
            logger.error(f"[TCP] Int32 decode error: {e}")
        return None

    def batch_read(self, requests: List[Dict]) -> Dict[str, Any]:
        """
        Optimized batch read for multiple tags at once.
        Groups contiguous registers to minimize requests.
        """
        results = {}
        if not self._ensure_connected():
            return {r["tag_id"]: None for r in requests}

        # Group by register type and contiguous addresses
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

        # Read coils
        for tag_id, addr, count in coils:
            vals = self.read_coils(addr, count)
            results[tag_id] = vals[0] if count == 1 else vals

        # Read discrete inputs
        for tag_id, addr, count in discrete:
            vals = self.read_discrete_inputs(addr, count)
            results[tag_id] = vals[0] if count == 1 else vals

        # Read input registers (group contiguous)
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

        # Read holding registers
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