"""Encje number — parametry konfiguracyjne zapisywalne do BMS."""
from __future__ import annotations

import logging

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONFIG_FIELDS
from .coordinator import LinkBMSCoordinator, _num
from .sensor import system_device_info

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: LinkBMSCoordinator = entry.runtime_data
    async_add_entities(
        LinkBMSNumberEntity(coordinator, entry, field_name, field_cfg)
        for field_name, field_cfg in CONFIG_FIELDS.items()
    )


class LinkBMSNumberEntity(CoordinatorEntity[LinkBMSCoordinator], NumberEntity):
    """
    Parametr konfiguracyjny BMS.

    Zapis obsługuje koordynator: wszystkie zmiany (z dowolnych encji) czekają
    na wspólny 4-sekundowy timer i idą do BMS jednym POST-em. Encja tylko
    wyświetla wartość: oczekującą na zapis → zapisaną (do potwierdzenia) → z BMS.
    """

    _attr_has_entity_name = True
    _attr_mode = NumberMode.BOX
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self,
        coordinator: LinkBMSCoordinator,
        entry: ConfigEntry,
        field_name: str,
        field_cfg: dict,
    ) -> None:
        super().__init__(coordinator)
        self._field_name = field_name
        self._attr_unique_id = f"{entry.entry_id}_config_{field_name}"
        self._attr_name = field_cfg["name"]
        self._attr_native_min_value = field_cfg["min"]
        self._attr_native_max_value = field_cfg["max"]
        self._attr_native_step = field_cfg["step"]
        self._attr_native_unit_of_measurement = field_cfg.get("unit")
        self._attr_icon = field_cfg.get("icon")
        self._attr_device_info = system_device_info(entry, coordinator.data)

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.data is not None

    @property
    def native_value(self) -> float | None:
        pending = self.coordinator.pending_value(self._field_name)
        if pending is not None:
            return float(pending)
        cfg = self.coordinator.data.get("config", {}) if self.coordinator.data else {}
        return _num(cfg.get(self._field_name))

    async def async_set_native_value(self, value: float) -> None:
        """Dodaj zmianę do kolejki zapisu; błąd walidacji widać od razu w UI."""
        try:
            self.coordinator.async_queue_write(self._field_name, value)
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        self.async_write_ha_state()
