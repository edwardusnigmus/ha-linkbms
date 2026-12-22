"""Integracja LinkBMS dla Home Assistant."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_SCAN_INTERVAL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .const import (
    CONF_AVG_WINDOW,
    CONF_CELL_DEADBAND,
    CONF_MODULE_DEADBAND,
    CONF_TEMP_DEADBAND,
    DEFAULT_AVG_WINDOW,
    DEFAULT_CELL_DEADBAND,
    DEFAULT_MODULE_DEADBAND,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TEMP_DEADBAND,
)
from .coordinator import LinkBMSCoordinator
from .history import async_purge_history, async_setup_history
from .sensor import system_device_kwargs

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.NUMBER,
    Platform.BUTTON,
]

# Config entry z koordynatorem w entry.runtime_data (wzorzec HA 2024.6+)
type LinkBMSConfigEntry = ConfigEntry[LinkBMSCoordinator]


def _scan_interval(entry: ConfigEntry) -> int:
    """Opcje mają pierwszeństwo nad interwałem wpisanym przy instalacji."""
    return entry.options.get(
        CONF_SCAN_INTERVAL,
        entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
    )


def _apply_deadband(coordinator: LinkBMSCoordinator, entry: ConfigEntry) -> None:
    """Próg zmiany z opcji (mV → V dla ogniw)."""
    coordinator.cell_deadband_v = (
        float(entry.options.get(CONF_CELL_DEADBAND, DEFAULT_CELL_DEADBAND)) / 1000
    )
    coordinator.temp_deadband_c = float(
        entry.options.get(CONF_TEMP_DEADBAND, DEFAULT_TEMP_DEADBAND)
    )
    coordinator.module_deadband_v = float(
        entry.options.get(CONF_MODULE_DEADBAND, DEFAULT_MODULE_DEADBAND)
    )
    coordinator.avg_window_s = float(entry.options.get(CONF_AVG_WINDOW, DEFAULT_AVG_WINDOW))


async def async_setup_entry(hass: HomeAssistant, entry: LinkBMSConfigEntry) -> bool:
    """Konfiguracja integracji z config entry."""
    coordinator = LinkBMSCoordinator(
        hass, entry, entry.data[CONF_HOST], _scan_interval(entry)
    )
    _apply_deadband(coordinator, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    # Urządzenie pakietu musi istnieć, zanim powstaną urządzenia modułów,
    # bo moduły wskazują na nie przez jego ID (via_device_id).
    pack_device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        **system_device_kwargs(entry, coordinator.data),
    )
    coordinator.pack_device_id = pack_device.id

    entry.async_on_unload(entry.add_update_listener(_async_entry_updated))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Krótsza historia ogniw / modułów (opcje „Historia … (dni)”)
    async_setup_history(hass, entry, coordinator.pack_device_id)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: LinkBMSConfigEntry) -> bool:
    """Usuń integrację."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_entry_updated(hass: HomeAssistant, entry: LinkBMSConfigEntry) -> None:
    """Zmiana adresu przeładowuje integrację, zmiana opcji działa bez przeładowania."""
    coordinator = entry.runtime_data
    if entry.data[CONF_HOST] != coordinator.host:
        hass.config_entries.async_schedule_reload(entry.entry_id)
        return
    coordinator.update_interval_seconds(_scan_interval(entry))
    _apply_deadband(coordinator, entry)
    await coordinator.async_refresh()
    # Nowe ustawienie historii działa od razu, nie dopiero w nocy
    await async_purge_history(hass, entry, coordinator.pack_device_id)
