"""Polling coordinator for Dobiss."""
from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import DobissClient, DobissError, DobissModule, DobissOutput
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

# data = {(module, output): value 0-100}
Status = dict[tuple[int, int], int]


class DobissCoordinator(DataUpdateCoordinator[Status]):
    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, client: DobissClient, scan_interval: int
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval),
        )
        self.client = client
        self.modules: list[DobissModule] = []
        self.outputs: list[DobissOutput] = []

    async def _async_setup(self) -> None:
        """Discover modules and outputs once at startup."""
        try:
            async with self.client:
                self.modules = await self.client.fetch_modules()
                outputs: list[DobissOutput] = []
                for module in self.modules:
                    outputs.extend(await self.client.fetch_outputs(module))
                self.outputs = outputs
        except DobissError as err:
            raise UpdateFailed(f"Discovery failed: {err}") from err
        _LOGGER.debug("Dobiss modules: %s", self.modules)

    async def _async_update_data(self) -> Status:
        status: Status = {}
        try:
            async with self.client:
                for module in self.modules:
                    for idx, value in (await self.client.request_status(module)).items():
                        status[(module.index, idx)] = value
        except DobissError as err:
            raise UpdateFailed(str(err)) from err
        return status

    async def async_set_output(self, module: int, output: int, value: int) -> None:
        try:
            async with self.client:
                await self.client.set_output(module, output, value)
        except DobissError as err:
            raise HomeAssistantError(f"Failed to switch Dobiss output: {err}") from err
        # Optimistic update so the UI reacts instantly; next poll confirms.
        new = dict(self.data or {})
        new[(module, output)] = value
        self.async_set_updated_data(new)