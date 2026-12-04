"""The Dobiss integration."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant

from .api import DobissClient
from .const import CONF_SCAN_INTERVAL, DEFAULT_PORT, DEFAULT_SCAN_INTERVAL
from .coordinator import DobissCoordinator

PLATFORMS = [Platform.LIGHT]

DobissConfigEntry = ConfigEntry[DobissCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: DobissConfigEntry) -> bool:
    client = DobissClient(entry.data[CONF_HOST], entry.data.get(CONF_PORT, DEFAULT_PORT))
    scan = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
    coordinator = DobissCoordinator(hass, entry, client, scan)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: DobissConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: DobissConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)