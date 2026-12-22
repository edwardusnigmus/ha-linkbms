"""Instalacja, przeładowanie, encje, urządzenia, obsługa błędów sieci."""
from __future__ import annotations

import asyncio
import copy
import logging

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .conftest import BASE, DATA, serve

# 4 moduły × (16 ogniw + 5 temperatur + napięcie + delta + prąd balansu + balansowanie)
# + 27 sensorów systemowych + 3 binary + 9 number + 1 button
EXPECTED_ENTITIES = 4 * (16 + 5 + 3 + 1) + 27 + 3 + 9 + 1


# Domyślnie wyłączone w nowych instalacjach: 13 systemowych + na moduł prąd balansowania
# i 2 temperatury płytki slave
EXPECTED_DISABLED = 13 + 4 * 3


async def test_setup_entities(hass, setup_entry):
    reg = er.async_get(hass)
    ents = [e for e in reg.entities.values() if e.config_entry_id == setup_entry.entry_id]
    assert len(ents) == EXPECTED_ENTITIES
    disabled = [e for e in ents if e.disabled_by is er.RegistryEntryDisabler.INTEGRATION]
    assert len(disabled) == EXPECTED_DISABLED
    assert "sensor.linkbms_a1b2c3_wifi_rssi" in {e.entity_id for e in disabled}
    enabled = [e for e in ents if e.disabled_by is None]
    states = [hass.states.get(e.entity_id) for e in enabled]
    bad = [s.entity_id for s in states
           if s.state in ("unavailable", "unknown") and not s.entity_id.startswith("button.")]
    assert not bad
    # nieużywane wejścia cv17 (0,000 V) i cv18 (0,085 V) nie tworzą encji
    assert hass.states.get("sensor.linkbms_bat1_1_cell_17_voltage") is None
    assert hass.states.get("sensor.linkbms_a1b2c3_state_of_charge").state == "75.0"
    assert hass.states.get("sensor.linkbms_bat2_2_cell_16_voltage") is not None


async def test_cell_location_attribute(hass, setup_entry):
    """Min/max ogniwa pakietu wskazują, które to ogniwo."""
    from .conftest import DATA
    cells = [
        (float(v), f"{m} #{k[2:]}")
        for m, mod in sorted(DATA.items()) if m.startswith("bat")
        for k, v in mod.items() if k.startswith("cv") and float(v) > 0.5
    ]
    lo = min(cells, key=lambda c: c[0])[1]
    hi = max(cells, key=lambda c: c[0])[1]
    assert hass.states.get("sensor.linkbms_a1b2c3_cell_voltage_min").attributes["ogniwo"] == lo
    assert hass.states.get("sensor.linkbms_a1b2c3_cell_voltage_max").attributes["ogniwo"] == hi


async def test_device_info(hass, setup_entry):
    devs = dr.async_entries_for_config_entry(dr.async_get(hass), setup_entry.entry_id)
    assert len(devs) == 5  # system + 4 moduły
    for d in devs:
        assert d.manufacturer == "ENIGMA"
        assert d.model == "LinkBMS HA Integration"
    system = next(d for d in devs if d.name == "LinkBMS A1B2C3")
    assert system.hw_version == "3000"


async def test_entity_categories(hass, setup_entry):
    reg = er.async_get(hass)
    cat = {}
    for e in reg.entities.values():
        if e.config_entry_id == setup_entry.entry_id:
            cat.setdefault(e.entity_category, []).append(e.entity_id)
    assert len(cat[er.EntityCategory.CONFIG]) == 10  # 9 parametrów + Reset
    diag = cat[er.EntityCategory.DIAGNOSTIC]
    assert "sensor.linkbms_a1b2c3_wifi_rssi" in diag
    assert "sensor.linkbms_bat1_1_slave_temperature_4" in diag
    assert "sensor.linkbms_a1b2c3_state_of_charge" in cat[None]


async def test_reload_unload(hass, setup_entry):
    assert await hass.config_entries.async_reload(setup_entry.entry_id)
    await hass.async_block_till_done()
    assert setup_entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    assert setup_entry.state is ConfigEntryState.NOT_LOADED


async def test_setup_retry_when_offline(hass, aioclient_mock, mock_entry):
    aioclient_mock.get(f"{BASE}/data.json", exc=asyncio.TimeoutError())
    mock_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_entry.entry_id)
    assert mock_entry.state is ConfigEntryState.SETUP_RETRY


async def test_single_failed_read_keeps_entities(hass, freezer, aioclient_mock, setup_entry):
    """Pojedynczy nieudany odczyt nie zmienia encji na „niedostępne”."""
    soc = "sensor.linkbms_a1b2c3_state_of_charge"
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{BASE}/data.json", exc=asyncio.TimeoutError())
    coordinator = setup_entry.runtime_data
    freezer.tick(5)
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert coordinator.last_update_success is True
    assert hass.states.get(soc).state == "75.0"
    # awaria dłuższa niż FAILURE_GRACE (30 s) → niedostępne
    freezer.tick(31)
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert coordinator.last_update_success is False
    assert hass.states.get(soc).state == "unavailable"


async def test_poll_timeout_no_traceback(hass, freezer, aioclient_mock, setup_entry, caplog):
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{BASE}/data.json", exc=asyncio.TimeoutError())
    coordinator = setup_entry.runtime_data
    freezer.tick(31)   # poza tolerancją pojedynczych błędów
    await coordinator.async_refresh()
    assert coordinator.last_update_success is False
    # W logu widocznym dla użytkownika (WARNING+) tylko jednolinijkowy komunikat, bez tracebacku.
    # HA 2026.10+ dopisuje pełny traceback wyłącznie na poziomie DEBUG — to zachowanie HA, nie błąd.
    visible = [r for r in caplog.records if r.levelno >= logging.WARNING and "linkbms" in r.name]
    assert visible and all(r.exc_info is None and "Traceback" not in r.getMessage() for r in visible)
    # BMS wraca
    serve(aioclient_mock)
    await coordinator.async_refresh()
    assert coordinator.last_update_success is True


async def test_bad_values_do_not_crash(hass, aioclient_mock, setup_entry):
    d = copy.deepcopy(DATA)
    d["PAc"] = "n/a"
    d["bat1-1"]["cv3"] = "err"
    serve(aioclient_mock, data=d)
    await setup_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert setup_entry.runtime_data.last_update_success is True


async def test_no_deprecation_warnings(hass, aioclient_mock, mock_entry, caplog):
    """Brak ostrzeżeń HA o przestarzałych wywołaniach (np. via_device → via_device_id)."""
    serve(aioclient_mock)
    mock_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    deprecations = [
        r.getMessage() for r in caplog.records
        if "custom integration 'linkbms'" in r.getMessage() or "deprecated" in r.getMessage().lower()
    ]
    assert not deprecations, deprecations


async def test_module_devices_linked_to_pack(hass, setup_entry):
    """Moduły są podłączone do urządzenia pakietu (via device)."""
    reg = dr.async_get(hass)
    devs = dr.async_entries_for_config_entry(reg, setup_entry.entry_id)
    pack = next(d for d in devs if d.name == "LinkBMS A1B2C3")
    modules = [d for d in devs if d.id != pack.id]
    assert len(modules) == 4
    assert all(d.via_device_id == pack.id for d in modules)
