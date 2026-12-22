"""Diagnostyka LinkBMS — Ustawienia → Urządzenia i usługi → LinkBMS → ⋮ → Pobierz diagnostykę."""
from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from . import LinkBMSConfigEntry
from .coordinator import _get_manifest_version


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: LinkBMSConfigEntry
) -> dict[str, Any]:
    """Zwraca surowe odpowiedzi BMS i stan integracji."""
    coordinator = entry.runtime_data
    return {
        "integration_version": _get_manifest_version(),
        "entry": {
            "title": entry.title,
            "data": dict(entry.data),
            "options": dict(entry.options),
        },
        "coordinator": {
            "last_update_success": coordinator.last_update_success,
            "update_interval_s": (
                coordinator.update_interval.total_seconds()
                if coordinator.update_interval else None
            ),
            "pending_writes": dict(coordinator._pending_writes),
            "awaiting_confirmation": {
                k: v for k, (v, _deadline) in coordinator._confirmed.items()
            },
        },
        # Surowe odpowiedzi BMS — bez przetwarzania przez integrację
        "raw_data_json": coordinator.last_raw_data,
        "raw_config_json": coordinator._cached_config,
        # Dane po przetworzeniu (to, co widzą encje)
        "parsed": coordinator.data,
    }
