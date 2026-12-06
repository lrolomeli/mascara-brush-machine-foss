"""Implementacion Modbus TCP del adaptador PLC."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from typing import Any

from hmi.comms.plc_adapter.base import PLCAdapter
from hmi.comms.plc_adapter.profile import PLCProfile

logger = logging.getLogger(__name__)

MAX_BITS_PER_READ = 2000
MAX_REGISTERS_PER_READ = 125
MAX_ERRORES_SEGUIDOS = 3


class ModbusTCPAdapter(PLCAdapter):
    """Implementacion concreta: Modbus TCP via pymodbus."""

    def __init__(self, profile: PLCProfile, host: str = "127.0.0.1",
                 port: int = 502, unit_id: int = 1, timeout: float = 3.0):
        super().__init__(profile)
        self._host = host
        self._port = port
        self._unit_id = unit_id
        self._timeout = timeout
        self._client = None
        self._connected = False
        self._consecutive_errors = 0

    # ------------------------------------------------------------------
    # Conexion
    # ------------------------------------------------------------------
    def _make_client(self):
        from pymodbus.client import ModbusTcpClient
        return ModbusTcpClient(
            host=self._host,
            port=self._port,
            timeout=self._timeout,
        )

    def connect(self) -> bool:
        if self._client is not None:
            try:
                self._client.close()
            except Exception:
                pass
            self._client = None
        try:
            self._client = self._make_client()
            self._connected = bool(self._client.connect())
            if self._connected:
                self._consecutive_errors = 0
                logger.info("Conectado a PLC %s:%d", self._host, self._port)
            else:
                logger.warning("No se pudo conectar a %s:%d", self._host, self._port)
        except Exception as e:
            logger.error("Error de conexion: %s", e)
            self._connected = False
        return self._connected

    def disconnect(self) -> None:
        if self._client is not None:
            try:
                self._client.close()
            except Exception:
                pass
        self._client = None
        if self._connected:
            logger.info("Desconectado del PLC")
        self._connected = False

    def is_connected(self) -> bool:
        return self._connected

    def set_connection(self, host: str, port: int, unit_id: int = 1) -> None:
        self._host = host
        self._port = port
        self._unit_id = unit_id
        if self._connected:
            self.disconnect()

    # ------------------------------------------------------------------
    # Rangos y errores
    # ------------------------------------------------------------------
    @staticmethod
    def _merge_ranges(addresses: list[int]) -> list[tuple[int, int]]:
        if not addresses:
            return []
        sorted_addrs = sorted(set(addresses))
        ranges = []
        start = sorted_addrs[0]
        end = start
        for addr in sorted_addrs[1:]:
            if addr == end + 1:
                end = addr
            else:
                ranges.append((start, end))
                start = addr
                end = addr
        ranges.append((start, end))
        return ranges

    @staticmethod
    def _chunk_ranges(ranges: list[tuple[int, int]],
                      max_count: int) -> Iterator[tuple[int, int]]:
        for start, end in ranges:
            cursor = start
            while cursor <= end:
                chunk_end = min(end, cursor + max_count - 1)
                yield cursor, chunk_end
                cursor = chunk_end + 1

    def _note_ok(self) -> None:
        self._consecutive_errors = 0

    def _note_error(self, message: str) -> None:
        self._consecutive_errors += 1
        logger.error(message)
        if self._consecutive_errors >= MAX_ERRORES_SEGUIDOS and self._connected:
            logger.warning(
                "Se alcanzaron %d errores seguidos; marcando PLC desconectado",
                self._consecutive_errors)
            self._connected = False

    # ------------------------------------------------------------------
    # Lecturas
    # ------------------------------------------------------------------
    def _read_bits(self, names: list[str], reader: Callable[..., Any],
                   label: str) -> dict[str, bool]:
        result: dict[str, bool] = {}
        if not names or not self._connected:
            return result
        addresses = [(n, self._profile.get_tag(n).address) for n in names]
        ranges = self._merge_ranges([addr for _, addr in addresses])
        try:
            for start, end in self._chunk_ranges(ranges, MAX_BITS_PER_READ):
                count = end - start + 1
                resp = reader(start, count=count, device_id=self._unit_id)
                if resp.isError():
                    self._note_error(f"Error Modbus leyendo {label} {start}..{end}: {resp}")
                    continue
                self._note_ok()
                bits = resp.bits
                for name, addr in addresses:
                    if start <= addr <= end:
                        result[name] = bool(bits[addr - start])
        except Exception as e:
            self._note_error(f"Error leyendo {label}: {e}")
        return result

    def _read_registers(self, names: list[str], reader: Callable[..., Any],
                        label: str) -> dict[str, int]:
        result: dict[str, int] = {}
        if not names or not self._connected:
            return result
        addresses = [(n, self._profile.get_tag(n).address) for n in names]
        ranges = self._merge_ranges([addr for _, addr in addresses])
        try:
            for start, end in self._chunk_ranges(ranges, MAX_REGISTERS_PER_READ):
                count = end - start + 1
                resp = reader(start, count=count, device_id=self._unit_id)
                if resp.isError():
                    self._note_error(f"Error Modbus leyendo {label} {start}..{end}: {resp}")
                    continue
                self._note_ok()
                registers = resp.registers
                for name, addr in addresses:
                    if start <= addr <= end:
                        result[name] = registers[addr - start]
        except Exception as e:
            self._note_error(f"Error leyendo {label}: {e}")
        return result

    def read_coils(self, names: list[str]) -> dict[str, bool]:
        return self._read_bits(names, self._client.read_coils, "coils") \
            if self._client is not None else {}

    def read_discrete_inputs(self, names: list[str]) -> dict[str, bool]:
        return self._read_bits(names, self._client.read_discrete_inputs,
                               "discrete inputs") \
            if self._client is not None else {}

    def read_holding_registers(self, names: list[str]) -> dict[str, int]:
        return self._read_registers(names, self._client.read_holding_registers,
                                    "holding registers") \
            if self._client is not None else {}

    def read_input_registers(self, names: list[str]) -> dict[str, int]:
        return self._read_registers(names, self._client.read_input_registers,
                                    "input registers") \
            if self._client is not None else {}

    # ------------------------------------------------------------------
    # Escrituras
    # ------------------------------------------------------------------
    def write_coil(self, name: str, value: bool) -> bool:
        if not self._connected or self._client is None:
            return False
        try:
            tag = self._profile.get_tag(name)
        except KeyError as e:
            logger.error("Tag no valido para coil: %s", e)
            return False
        try:
            resp = self._client.write_coil(tag.address, value,
                                           device_id=self._unit_id)
            if resp.isError():
                self._note_error(f"Error escribiendo coil {name}: {resp}")
                return False
            self._note_ok()
            return True
        except Exception as e:
            self._note_error(f"Error escribiendo coil {name}: {e}")
            return False

    def write_register(self, name: str, value: int) -> bool:
        if not self._connected or self._client is None:
            return False
        try:
            tag = self._profile.get_tag(name)
        except KeyError as e:
            logger.error("Tag no valido para register: %s", e)
            return False
        try:
            resp = self._client.write_register(tag.address, value,
                                               device_id=self._unit_id)
            if resp.isError():
                self._note_error(f"Error escribiendo register {name}: {resp}")
                return False
            self._note_ok()
            return True
        except Exception as e:
            self._note_error(f"Error escribiendo register {name}: {e}")
            return False

    # ------------------------------------------------------------------
    # Lecturas crudas para diagnostico (sin tag de perfil)
    # ------------------------------------------------------------------
    def _ensure_connected(self) -> None:
        if not self._connected or self._client is None:
            raise RuntimeError("PLC sin conexion")

    def read_raw_holding(self, address: int, count: int = 1) -> list[int]:
        self._ensure_connected()
        if address < 0 or count < 1:
            raise ValueError("direccion/count invalidos")
        resp = self._client.read_holding_registers(
            address, count=count, device_id=self._unit_id)
        if resp.isError():
            raise RuntimeError(f"error Modbus holding {address}: {resp}")
        return list(resp.registers)

    def read_raw_coils(self, address: int, count: int = 1) -> list[bool]:
        self._ensure_connected()
        if address < 0 or count < 1:
            raise ValueError("direccion/count invalidos")
        resp = self._client.read_coils(
            address, count=count, device_id=self._unit_id)
        if resp.isError():
            raise RuntimeError(f"error Modbus coils {address}: {resp}")
        return [bool(b) for b in resp.bits[:count]]

    def read_raw_discrete(self, address: int, count: int = 1) -> list[bool]:
        self._ensure_connected()
        if address < 0 or count < 1:
            raise ValueError("direccion/count invalidos")
        resp = self._client.read_discrete_inputs(
            address, count=count, device_id=self._unit_id)
        if resp.isError():
            raise RuntimeError(f"error Modbus discrete {address}: {resp}")
        return [bool(b) for b in resp.bits[:count]]

    def read_raw(self, area: str, address: int, count: int = 1) -> list[int | bool]:
        if area == "holding":
            return self.read_raw_holding(address, count)
        if area == "coil":
            return self.read_raw_coils(address, count)
        if area == "discrete":
            return self.read_raw_discrete(address, count)
        raise ValueError(f"area raw desconocida: {area}")
