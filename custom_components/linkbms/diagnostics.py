"""Diagnostyka LinkBMS — Ustawienia → Urządzenia i usługi → LinkBMS → ⋮ → Pobierz diagnostykę."""
from __future__ import annotations

import ipaddress
import re
from typing import Any

from homeassistant.components.diagnostics import REDACTED
from homeassistant.core import HomeAssistant

from . import LinkBMSConfigEntry
from .coordinator import _get_manifest_version


# Pola maskowane w całości, niezależnie od wartości
_REDACT_KEYS = {"host", "id", "ip", "title"}
# Pola z danymi dostępowymi, gdyby firmware je podawał. „passreq” to tylko przełącznik.
_SECRET_KEY = re.compile(r"pass(?!req$)|pwd|psk|ssid|secret|token|user", re.IGNORECASE)
_IPV4 = re.compile(r"(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?![\d.])")


def _mask_private_ip(match: re.Match[str]) -> str:
    try:
        private = ipaddress.ip_address(match[0]).is_private
    except ValueError:
        return match[0]
    return REDACTED if private else match[0]


def _redact(value: Any, identifiers: re.Pattern[str] | None) -> Any:
    """Kopia danych bez adresu i ID BMS — po nazwie pola i wewnątrz tekstów."""
    if isinstance(value, dict):
        return {
            key: (
                REDACTED
                if item not in (None, "")
                and (str(key).lower() in _REDACT_KEYS or _SECRET_KEY.search(str(key)))
                else _redact(item, identifiers)
            )
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_redact(item, identifiers) for item in value]
    if isinstance(value, str):
        if identifiers:
            value = identifiers.sub(REDACTED, value)
        return _IPV4.sub(_mask_private_ip, value)
    return value


def _identifiers(entry: LinkBMSConfigEntry, raw: dict[str, Any]) -> re.Pattern[str] | None:
    """Wzorzec z adresem i ID tej instalacji."""
    known = {str(v) for v in (entry.unique_id, entry.data.get("host"), raw.get("id"), raw.get("ip")) if v}
    # Bardzo krótki tekst pasowałby do przypadkowych wartości
    known = {v for v in known if len(v) >= 4}
    if not known:
        return None
    return re.compile(
        "|".join(re.escape(v) for v in sorted(known, key=len, reverse=True)), re.IGNORECASE
    )


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: LinkBMSConfigEntry
) -> dict[str, Any]:
    """Zwraca odpowiedzi BMS i stan integracji, bez adresu i ID urządzenia."""
    coordinator = entry.runtime_data
    diagnostics = {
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
        # Odpowiedzi BMS — bez przetwarzania przez integrację (poza maskowaniem)
        "raw_data_json": coordinator.last_raw_data,
        "raw_config_json": coordinator._cached_config,
        # Dane po przetworzeniu (to, co widzą encje)
        "parsed": coordinator.data,
    }
    return _redact(diagnostics, _identifiers(entry, coordinator.last_raw_data or {}))
