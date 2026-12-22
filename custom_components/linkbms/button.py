"""Przyciski akcji BMS."""
from __future__ import annotations

import logging

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity


from .coordinator import LinkBMSCoordinator
from .sensor import system_device_info

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: LinkBMSCoordinator = entry.runtime_data
    async_add_entities([LinkBMSResetButton(coordinator, entry)])


class LinkBMSResetButton(CoordinatorEntity, ButtonEntity):
    """Przycisk resetu BMS."""

    _attr_has_entity_name = True
    _attr_name = "Reset BMS"
    _attr_device_class = ButtonDeviceClass.RESTART
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:restart"

    def __init__(self, coordinator: LinkBMSCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_reset"  # bez zmian — zgodność z istniejącą encją
        self._attr_device_info = system_device_info(entry, coordinator.data)

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.data is not None

    async def async_press(self) -> None:
        """Wyślij reset do BMS."""
        try:
            await self.coordinator.async_reset_bms()
        except ValueError as err:
            raise HomeAssistantError(f"Cannot reset BMS: {err}") from err
        _LOGGER.info("LinkBMS reset command sent")
