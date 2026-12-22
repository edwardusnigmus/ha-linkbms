"""Krótsza historia ogniw i modułów (recorder.purge_entities)."""
from __future__ import annotations

from datetime import timedelta

from homeassistant.core import ServiceCall
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.linkbms.history import FIRST_PURGE_DELAY, history_groups

from .conftest import serve


def _fake_recorder(hass) -> list[ServiceCall]:
    """Zastępcza usługa recorder.purge_entities zapisująca wywołania."""
    calls: list[ServiceCall] = []

    async def _handler(call: ServiceCall) -> None:
        calls.append(call)

    hass.config.components.add("recorder")
    hass.services.async_register("recorder", "purge_entities", _handler)
    return calls


async def _setup(hass, aioclient_mock, mock_entry, options):
    serve(aioclient_mock)
    mock_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(mock_entry, options=options)
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    return mock_entry


async def test_groups(hass, aioclient_mock, mock_entry):
    entry = await _setup(hass, aioclient_mock, mock_entry, {})
    cells, modules = history_groups(hass, entry, entry.runtime_data.pack_device_id)
    assert len(cells) == 64 and all("_cell_" in e and e.endswith("_voltage") for e in cells)
    # na moduł: napięcie, delta, prąd balansowania, 5 temperatur, balansowanie (binary)
    assert len(modules) == 4 * 9
    assert "sensor.linkbms_bat1_1_voltage" in modules
    assert "binary_sensor.linkbms_bat1_1_balancing_active" in modules
    # encje pakietu nie należą do żadnej grupy
    assert not [e for e in cells + modules if "a1b2c3" in e]


async def test_default_purges_cells_only(hass, aioclient_mock, mock_entry):
    calls = _fake_recorder(hass)
    await _setup(hass, aioclient_mock, mock_entry, {})
    assert not calls
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=FIRST_PURGE_DELAY + 1))
    await hass.async_block_till_done()
    assert len(calls) == 1
    assert calls[0].data["keep_days"] == 1
    assert len(calls[0].data["entity_id"]) == 64


async def test_both_groups_and_nightly(hass, aioclient_mock, mock_entry, freezer):
    calls = _fake_recorder(hass)
    freezer.move_to("2026-12-20 12:00:00+01:00")
    await _setup(hass, aioclient_mock, mock_entry,
                 {"cell_history_days": 2, "module_history_days": 5})
    freezer.move_to("2026-12-21 03:47:00+01:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    by_days = {c.data["keep_days"]: len(c.data["entity_id"]) for c in calls}
    assert by_days == {2: 64, 5: 36}


async def test_zero_days_no_purge(hass, aioclient_mock, mock_entry):
    calls = _fake_recorder(hass)
    await _setup(hass, aioclient_mock, mock_entry, {"cell_history_days": 0})
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=FIRST_PURGE_DELAY + 1))
    await hass.async_block_till_done()
    assert not calls


async def test_options_change_purges_now(hass, aioclient_mock, mock_entry):
    calls = _fake_recorder(hass)
    entry = await _setup(hass, aioclient_mock, mock_entry, {"cell_history_days": 0})
    hass.config_entries.async_update_entry(entry, options={"module_history_days": 3})
    await hass.async_block_till_done()
    by_days = {c.data["keep_days"]: len(c.data["entity_id"]) for c in calls}
    assert by_days == {1: 64, 3: 36}


async def test_unload_cancels_schedule(hass, aioclient_mock, mock_entry):
    calls = _fake_recorder(hass)
    entry = await _setup(hass, aioclient_mock, mock_entry, {})
    assert await hass.config_entries.async_unload(entry.entry_id)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=FIRST_PURGE_DELAY + 1))
    await hass.async_block_till_done()
    assert not calls
