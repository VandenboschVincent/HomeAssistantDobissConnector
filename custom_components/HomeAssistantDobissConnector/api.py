"""Async client for Dobiss AmbiancePRO / EvolutionPRO (TCP, port 10001).

Python port of the protocol in VandenboschVincent/DobissConnector.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from enum import IntEnum

_LOGGER = logging.getLogger(__name__)

TIMEOUT = 5.0


class ModuleType(IntEnum):
    RELAY = 0x08
    DIMMER = 0x10
    ZERO_TO_TEN_VOLT = 0x18


class ActionType(IntEnum):
    OFF = 0x00
    ON = 0x01
    TOGGLE = 0x02


class DobissError(Exception):
    """Communication error with the Dobiss controller."""


@dataclass(frozen=True)
class DobissModule:
    index: int
    type: ModuleType
    is_master: bool
    output_count: int


@dataclass(frozen=True)
class DobissOutput:
    module: int
    index: int
    module_type: ModuleType
    name: str
    light_type: int
    group: int

    @property
    def dimmable(self) -> bool:
        return self.module_type == ModuleType.DIMMER


def _pad32(n: int) -> int:
    return n + ((32 - n % 32) % 32)


class DobissClient:
    """Opens a short-lived TCP connection per batch, like the original.

    The controller only handles one client at a time, so everything is
    serialised through a lock.
    """

    def __init__(self, host: str, port: int = 10001) -> None:
        self.host = host
        self.port = port
        self._lock = asyncio.Lock()
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None

    # ---- connection handling -------------------------------------------
    async def __aenter__(self) -> "DobissClient":
        await self._lock.acquire()
        try:
            self._reader, self._writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.port), TIMEOUT
            )
        except (OSError, asyncio.TimeoutError) as err:
            self._lock.release()
            raise DobissError(f"Cannot connect to {self.host}:{self.port}: {err}") from err
        return self

    async def __aexit__(self, *exc) -> None:
        try:
            if self._writer is not None:
                self._writer.close()
                try:
                    await self._writer.wait_closed()
                except OSError:
                    pass
        finally:
            self._reader = self._writer = None
            self._lock.release()

    async def _request(self, data: bytes, response_size: int) -> bytes:
        """Send data; controller echoes the (32-padded) request, then the reply."""
        if self._writer is None or self._reader is None:
            raise DobissError("Not connected")
        echo = _pad32(len(data))
        total = echo + _pad32(response_size)
        try:
            self._writer.write(data)
            await self._writer.drain()
            buf = bytearray()
            while len(buf) < total:
                chunk = await asyncio.wait_for(self._reader.read(1024), TIMEOUT)
                if not chunk:
                    break
                buf.extend(chunk)
        except (OSError, asyncio.TimeoutError) as err:
            raise DobissError(f"Request {data.hex()} failed: {err}") from err
        if len(buf) < total:
            raise DobissError(f"Short response for {data.hex()}: {len(buf)}/{total}")
        return bytes(buf[echo : echo + response_size])

    # ---- protocol ------------------------------------------------------
    async def fetch_modules(self) -> list[DobissModule]:
        data = await self._request(
            bytes.fromhex("AF0B00003000100110FFFFFFFFFFFFFFAF"), 16
        )
        addrs = [i + 1 for i in range(82) if (data[i // 8] >> (i % 8)) & 1]
        modules = []
        for addr in addrs:
            raw = await self._request(
                bytes.fromhex(f"AF10FF{addr:02X}0000100110FFFFFFFFFFFFAF"), 16
            )
            try:
                mtype = ModuleType(raw[14])
            except ValueError:
                _LOGGER.warning("Module %s has unsupported type 0x%02X, skipping", addr, raw[14])
                continue
            modules.append(
                DobissModule(
                    index=raw[0],
                    type=mtype,
                    is_master=bool(raw[2] & 1),
                    output_count=12 if mtype == ModuleType.RELAY else 4,
                )
            )
        return modules

    async def fetch_outputs(self, module: DobissModule) -> list[DobissOutput]:
        req = bytearray.fromhex("AF10FFFF0100200C20FFFFFFFFFFFFAF")
        req[2] = module.type
        req[3] = module.index
        req[7] = module.output_count
        size = 32 * module.output_count
        data = await self._request(bytes(req), size)
        outputs = []
        for i in range(module.output_count):
            line = data[i * 32 : (i + 1) * 32]
            name = (
                line[:30].decode("ascii", errors="replace")
                .strip("\x00\x01\x02\x03\ufffd").strip()
            )
            outputs.append(
                DobissOutput(module.index, i, module.type, name, line[30], line[31])
            )
        return outputs

    async def request_status(self, module: DobissModule) -> dict[int, int]:
        """Return {output_index: value 0-100}."""
        req = bytes.fromhex(f"AF01{module.type:02X}{module.index:02X}0000000100FFFFFFFFFFFFAF")
        data = await self._request(req, 16)
        return {
            i: (100 if data[i] == 1 else data[i]) for i in range(module.output_count)
        }

    async def send_action(
        self, module: int, output: int, value: int, action: ActionType
    ) -> None:
        header = bytes.fromhex(f"AF02FF{module:02X}0000080108FFFFFFFFFFFFAF")
        await self._request(header, 0)
        body = bytes([module, output, action, 0xFF, 0xFF, value & 0xFF, 0xFF, 0xFF])
        await self._request(body, 0)

    async def set_output(self, module: int, output: int, value: int) -> None:
        """value 0 = off, 100 = full on, 1-99 = dim level."""
        value = max(0, min(100, value))
        await self.send_action(
            module, output, value, ActionType.OFF if value == 0 else ActionType.ON
        )