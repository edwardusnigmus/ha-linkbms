"""Integracja rozmawia tylko z BMS o ID zapisanym przy dodawaniu."""
from __future__ import annotations

from datetime import timedelta

import pytest
from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from .conftest import CONFIG, DATA, HOST, serve

OTHER = "D4E5F6"
CHARGE_V = "number.linkbms_a1b2c3_cell_charge_disable_voltage_soc_100"
RESET = "button.linkbms_a1b2c3_reset_bms"
SOC = "sensor.linkbms_a1b2c3_state_of_charge"


def _posts(mock):
    return [c for c in mock.mock_calls if c[0] == "POST"]


def _notes(hass, kind):
    notes = persistent_notification._async_get_or_create_notifications(hass)
    return [n for k, n in notes.items() if k.startswith(f"linkbms_{kind}")]


async def _set_and_flush(hass, value=3.47):
    await hass.services.async_call(
        "number", "set_value", {"entity_id": CHARGE_V, "value": value}, blocking=True
    )
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=5))
    await hass.async_block_till_done()


async def _press(hass):
    await hass.services.async_call("button", "press", {"entity_id": RESET}, blocking=True)


async def test_other_bms_on_read(hass, aioclient_mock, setup_entry):
    """Obce dane nie trafiają do encji; po powrocie właściwego BMS wszystko wraca."""
    c = setup_entry.runtime_data
    serve(aioclient_mock, data={**DATA, "id": OTHER, "SOC": "11.0"})
    for _ in range(3):
        await c.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(SOC).state == "unavailable"   # od razu, bez 30 s
    assert c.last_raw_data["id"] == "A1B2C3"
    assert len(_notes(hass, "wrong_device")) == 1

    serve(aioclient_mock)
    await c.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(SOC).state == "75.0"
    assert not _notes(hass, "wrong_device")


async def test_write_stopped(hass, aioclient_mock, setup_entry):
    """Zamiana urządzeń między odczytem a zapisem."""
    serve(aioclient_mock, data={**DATA, "id": OTHER}, config={**CONFIG, "id": OTHER, "OCP": "33"})
    await _set_and_flush(hass)
    assert not _posts(aioclient_mock)
    assert _notes(hass, "write_error") and _notes(hass, "wrong_device")
    c = setup_entry.runtime_data
    assert not c._pending_writes
    assert c._cached_config["OCP"] == CONFIG["OCP"]   # obca konfiguracja nie w cache


async def test_reset_stopped(hass, aioclient_mock, setup_entry):
    serve(aioclient_mock, data={**DATA, "id": OTHER})
    with pytest.raises(HomeAssistantError):
        await _press(hass)
    assert not _posts(aioclient_mock)
    assert _notes(hass, "wrong_device")


async def test_reset_stopped_when_unverified(hass, aioclient_mock, setup_entry):
    serve(aioclient_mock, data={k: v for k, v in DATA.items() if k != "id"})
    with pytest.raises(HomeAssistantError):
        await _press(hass)
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"http://{HOST}/data.json", exc=TimeoutError())
    aioclient_mock.post(f"http://{HOST}/config", status=200)
    with pytest.raises(HomeAssistantError):
        await _press(hass)
    assert not _posts(aioclient_mock)


@pytest.mark.parametrize(("data_id", "posts"), [("A1B2C3", 1), (OTHER, 0), (None, 0)])
async def test_config_without_id(hass, aioclient_mock, setup_entry, data_id, posts):
    """/config.json bez ID — o zapisie decyduje ID z /data.json."""
    serve(
        aioclient_mock,
        data={**DATA, "id": data_id},
        config={k: v for k, v in CONFIG.items() if k != "id"},
    )
    await _set_and_flush(hass)
    assert len(_posts(aioclient_mock)) == posts


async def test_other_bms_at_startup(hass, aioclient_mock, mock_entry):
    serve(aioclient_mock, data={**DATA, "id": OTHER})
    mock_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_entry.state is ConfigEntryState.SETUP_RETRY
    assert len(_notes(hass, "wrong_device")) == 1

    serve(aioclient_mock)
    await hass.config_entries.async_reload(mock_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_entry.state is ConfigEntryState.LOADED
    assert not _notes(hass, "wrong_device")


@pytest.mark.parametrize("unique_id", [None, HOST, "a1b2c3"])
async def test_existing_entries_still_work(hass, aioclient_mock, unique_id):
    """Wpis bez ID, z adresem zamiast ID lub z inną wielkością liter działa dalej."""
    serve(aioclient_mock)
    entry = MockConfigEntry(
        domain="linkbms", title="LinkBMS A1B2C3", unique_id=unique_id,
        data={"host": HOST, "scan_interval": 5},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await _set_and_flush(hass)
    await _press(hass)
    assert len(_posts(aioclient_mock)) == 2
