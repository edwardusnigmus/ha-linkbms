"""Binary sensory LinkBMS."""
from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity


from .coordinator import LinkBMSCoordinator
from .sensor import module_device_info, system_device_info


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: LinkBMSCoordinator = entry.runtime_data

    entities = [
        LinkBMSBinarySensor(
            coordinator, entry, key="eth_connected",
            name="Ethernet connected",
            device_class=BinarySensorDeviceClass.CONNECTIVITY,
            icon_on="mdi:ethernet", icon_off="mdi:ethernet-off", diagnostic=True,
        ),
        LinkBMSBinarySensor(
            coordinator, entry, key="mqtt_connected",
            name="Cloud connected",
            device_class=BinarySensorDeviceClass.CONNECTIVITY,
            icon_on="mdi:cloud-check", icon_off="mdi:cloud-off-outline", diagnostic=True,
        ),
        LinkBMSBinarySensor(
            coordinator, entry, key="contactors_ok",
            name="Contactors closed",
            device_class=BinarySensorDeviceClass.POWER,
            icon_on="mdi:electric-switch-closed", icon_off="mdi:electric-switch",
        ),
    ]

    # Balansowanie per moduł
    for module_id in coordinator.data["modules"]:
        entities.append(
            LinkBMSBalanceSensor(coordinator, entry, module_id)
        )

    async_add_entities(entities)


class LinkBMSBinarySensor(CoordinatorEntity, BinarySensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, key, name,
                 device_class=None, icon_on=None, icon_off=None, diagnostic=False):
        super().__init__(coordinator)
        self._key = key
        self._icon_on = icon_on
        self._icon_off = icon_off
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_name = name
        self._attr_device_class = device_class
        self._attr_device_info = system_device_info(entry, coordinator.data)
        if diagnostic:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def is_on(self):
        return bool(self.coordinator.data.get(self._key))

    @property
    def icon(self):
        return self._icon_on if self.is_on else self._icon_off


class LinkBMSBalanceSensor(CoordinatorEntity, BinarySensorEntity):
    """Czy balansowanie jest aktywne w module."""

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.RUNNING
    _attr_icon = "mdi:scale-balance"

    def __init__(self, coordinator, entry, module_id):
        super().__init__(coordinator)
        self._module_id = module_id
        self._attr_unique_id = f"{entry.entry_id}_{module_id}_balancing"
        self._attr_name = "Balancing active"
        self._attr_device_info = module_device_info(entry, module_id, coordinator.pack_device_id)

    @property
    def is_on(self):
        return bool(
            self.coordinator.data["modules"].get(self._module_id, {}).get("cb", 0)
        )
