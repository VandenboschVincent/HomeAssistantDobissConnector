"""Light platform for Dobiss."""
from __future__ import annotations

from typing import Any

from homeassistant.components.light import ATTR_BRIGHTNESS, ColorMode, LightEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DobissConfigEntry
from .api import DobissOutput
from .const import DOMAIN
from .coordinator import DobissCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: DobissConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(DobissLight(coordinator, out) for out in coordinator.outputs)


class DobissLight(CoordinatorEntity[DobissCoordinator], LightEntity):
    _attr_has_entity_name = False   # was True

    def __init__(self, coordinator: DobissCoordinator, output: DobissOutput) -> None:
        super().__init__(coordinator)
        self._out = output
        self._key = (output.module, output.index)
        uid_base = coordinator.config_entry.unique_id or coordinator.config_entry.entry_id
        self._attr_unique_id = f"{uid_base}_{output.module}x{output.index}"
        self._attr_name = output.name or f"Output {output.index + 1}"
        # Unnamed outputs are usually unused: create them but keep them disabled.
        self._attr_entity_registry_enabled_default = bool(output.name)
        if output.dimmable:
            self._attr_color_mode = ColorMode.BRIGHTNESS
        else:
            self._attr_color_mode = ColorMode.ONOFF
        self._attr_supported_color_modes = {self._attr_color_mode}
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{uid_base}_module_{output.module}")},
            name=f"Dobiss module {output.module} ({output.module_type.name.lower()})",
            manufacturer="Dobiss",
            model=output.module_type.name,
        )

    @property
    def _value(self) -> int | None:
        return (self.coordinator.data or {}).get(self._key)

    @property
    def available(self) -> bool:
        return super().available and self._value is not None

    @property
    def is_on(self) -> bool | None:
        v = self._value
        return None if v is None else v > 0

    @property
    def brightness(self) -> int | None:
        if not self._out.dimmable or self._value is None:
            return None
        return round(self._value * 255 / 100)

    async def async_turn_on(self, **kwargs: Any) -> None:
        value = 100
        if self._out.dimmable and ATTR_BRIGHTNESS in kwargs:
            value = max(1, round(kwargs[ATTR_BRIGHTNESS] * 100 / 255))
        await self.coordinator.async_set_output(*self._key, value)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_output(*self._key, 0)