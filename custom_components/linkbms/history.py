"""Krótsza historia szczegółowych encji (ogniwa, moduły).

Home Assistant ma jeden, globalny czas przechowywania historii (recorder: purge_keep_days,
domyślnie 10 dni) i nie pozwala ustawić go dla pojedynczej encji. Integracja raz na dobę
(oraz kilka minut po starcie) wywołuje usługę `recorder.purge_entities` z parametrem
`keep_days` dla wybranych grup swoich encji.

`purge_entities` usuwa tylko zapisane stany (tabela `states`). Statystyki długoterminowe
(godzinowe min/średnia/max w tabeli `statistics`) zostają, więc wykresy z długiego okresu
dalej działają.
"""
from __future__ import annotations

from datetime import datetime
import logging
import re

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later, async_track_time_change

from .const import (
    CONF_CELL_HISTORY_DAYS,
    CONF_MODULE_HISTORY_DAYS,
    DEFAULT_CELL_HISTORY_DAYS,
    DEFAULT_MODULE_HISTORY_DAYS,
)

_LOGGER = logging.getLogger(__name__)

# Codziennie o 03:47 czasu lokalnego (poza pełną godziną — mniej kolizji z innymi zadaniami)
PURGE_HOUR, PURGE_MINUTE = 3, 47
# Pierwsze skracanie po starcie (s) — po załadowaniu HA, bez obciążania startu
FIRST_PURGE_DELAY = 600

_CELL_UID = re.compile(r"_cv\d+$")


def history_days(entry: ConfigEntry) -> tuple[int, int]:
    """(dni historii ogniw, dni historii modułów); 0 = bez skracania."""
    return (
        int(entry.options.get(CONF_CELL_HISTORY_DAYS, DEFAULT_CELL_HISTORY_DAYS)),
        int(entry.options.get(CONF_MODULE_HISTORY_DAYS, DEFAULT_MODULE_HISTORY_DAYS)),
    )


def history_groups(
    hass: HomeAssistant, entry: ConfigEntry, pack_device_id: str | None
) -> tuple[list[str], list[str]]:
    """Encje ogniw i pozostałe encje modułów (urządzenia slave) tej integracji.

    Encje pakietu (SOC, moc, min/max ogniw…) nie należą do żadnej grupy —
    zawsze mają pełną historię.
    """
    ent_reg = er.async_get(hass)
    cells: list[str] = []
    modules: list[str] = []
    for ent in er.async_entries_for_config_entry(ent_reg, entry.entry_id):
        if ent.device_id is None or ent.device_id == pack_device_id:
            continue
        if ent.domain == "sensor" and _CELL_UID.search(ent.unique_id or ""):
            cells.append(ent.entity_id)
        else:
            modules.append(ent.entity_id)
    return sorted(cells), sorted(modules)


async def async_purge_history(
    hass: HomeAssistant, entry: ConfigEntry, pack_device_id: str | None
) -> dict[str, int]:
    """Skróć historię grup według opcji. Zwraca {grupa: liczba encji} dla wywołanych."""
    if "recorder" not in hass.config.components or not hass.services.has_service(
        "recorder", "purge_entities"
    ):
        return {}
    cell_days, module_days = history_days(entry)
    cells, modules = history_groups(hass, entry, pack_device_id)
    done: dict[str, int] = {}
    for name, days, entity_ids in (
        ("cells", cell_days, cells),
        ("modules", module_days, modules),
    ):
        if days <= 0 or not entity_ids:
            continue
        await hass.services.async_call(
            "recorder",
            "purge_entities",
            {"entity_id": entity_ids, "keep_days": days},
            blocking=False,
        )
        done[name] = len(entity_ids)
        _LOGGER.debug(
            "LinkBMS: history of %s %s entities trimmed to %s day(s)",
            len(entity_ids), name, days,
        )
    return done


@callback
def async_setup_history(
    hass: HomeAssistant, entry: ConfigEntry, pack_device_id: str | None
) -> None:
    """Zaplanuj skracanie historii: kilka minut po starcie i codziennie w nocy."""

    async def _run(_now: datetime | None = None) -> None:
        await async_purge_history(hass, entry, pack_device_id)

    entry.async_on_unload(async_call_later(hass, FIRST_PURGE_DELAY, _run))
    entry.async_on_unload(
        async_track_time_change(
            hass, _run, hour=PURGE_HOUR, minute=PURGE_MINUTE, second=0
        )
    )
