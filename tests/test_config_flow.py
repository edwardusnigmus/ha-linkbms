"""Dodawanie integracji, zmiana adresu, opcje."""
from __future__ import annotations

import asyncio
from unittest.mock import patch

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType

from .conftest import DATA, DEVICE_ID, HOST, serve


async def _start_user(hass):
    return await hass.config_entries.flow.async_init(
        "linkbms", context={"source": config_entries.SOURCE_USER}
    )


async def test_user_creates_entry(hass, aioclient_mock):
    serve(aioclient_mock)
    r = await _start_user(hass)
    assert r["type"] is FlowResultType.FORM
    r = await hass.config_entries.flow.async_configure(
        r["flow_id"], {"host": HOST, "scan_interval": 7}
    )
    assert r["type"] is FlowResultType.CREATE_ENTRY
    assert r["result"].unique_id == DEVICE_ID
    assert r["data"] == {"host": HOST, "scan_interval": 7}
    await hass.async_block_till_done()


async def test_user_cannot_connect(hass, aioclient_mock):
    aioclient_mock.get(f"http://{HOST}/data.json", exc=asyncio.TimeoutError())
    r = await _start_user(hass)
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"host": HOST, "scan_interval": 5})
    assert r["type"] is FlowResultType.FORM
    assert r["errors"] == {"base": "cannot_connect"}


async def test_user_already_configured(hass, setup_entry):
    r = await _start_user(hass)
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"host": HOST, "scan_interval": 5})
    assert r["type"] is FlowResultType.ABORT
    assert r["reason"] == "already_configured"


async def test_reconfigure_new_address(hass, aioclient_mock, setup_entry):
    serve(aioclient_mock, host="192.168.1.200")
    r = await setup_entry.start_reconfigure_flow(hass)
    assert r["step_id"] == "reconfigure"
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"host": "192.168.1.200"})
    await hass.async_block_till_done()
    assert r["type"] is FlowResultType.ABORT and r["reason"] == "reconfigure_successful"
    assert setup_entry.data["host"] == "192.168.1.200"
    assert setup_entry.data["scan_interval"] == 5
    assert setup_entry.runtime_data.host == "192.168.1.200"


async def _change_address(hass, entry, host):
    """Formularz zmiany adresu; zwraca wynik i liczbę przeładowań."""
    r = await entry.start_reconfigure_flow(hass)
    reload = hass.config_entries.async_schedule_reload
    with patch.object(
        hass.config_entries, "async_schedule_reload", side_effect=reload
    ) as spy:
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {"host": host})
        await hass.async_block_till_done()
    return r, spy.call_count


async def test_reconfigure_one_reload_no_warning(hass, aioclient_mock, setup_entry, caplog):
    serve(aioclient_mock, host="192.168.1.200")
    old = setup_entry.runtime_data
    r, reloads = await _change_address(hass, setup_entry, "192.168.1.200")
    assert r["reason"] == "reconfigure_successful"
    assert reloads == 1
    assert setup_entry.state is ConfigEntryState.LOADED
    assert setup_entry.runtime_data is not old
    assert "update listener" not in caplog.text


async def test_reconfigure_same_address_reloads(hass, setup_entry, caplog):
    old = setup_entry.runtime_data
    r, reloads = await _change_address(hass, setup_entry, HOST)
    assert r["reason"] == "reconfigure_successful"
    assert reloads == 1 and setup_entry.runtime_data is not old
    assert "update listener" not in caplog.text


async def test_reconfigure_when_old_address_is_dead(hass, aioclient_mock, mock_entry):
    """Główny przypadek: BMS dostał nowy adres, a HA wystartował ze starym."""
    aioclient_mock.get(f"http://{HOST}/data.json", exc=asyncio.TimeoutError())
    mock_entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(mock_entry.entry_id)
    assert mock_entry.state is ConfigEntryState.SETUP_RETRY
    serve(aioclient_mock, host="192.168.1.200")
    r, reloads = await _change_address(hass, mock_entry, "192.168.1.200")
    assert r["reason"] == "reconfigure_successful"
    assert reloads == 1
    assert mock_entry.state is ConfigEntryState.LOADED
    assert mock_entry.runtime_data.host == "192.168.1.200"


async def test_reconfigure_wrong_device(hass, aioclient_mock, setup_entry):
    aioclient_mock.get("http://192.168.1.201/data.json", json={**DATA, "id": "OTHER1"})
    r = await setup_entry.start_reconfigure_flow(hass)
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"host": "192.168.1.201"})
    assert r["type"] is FlowResultType.ABORT and r["reason"] == "wrong_device"
    assert setup_entry.data["host"] == HOST


async def test_reconfigure_cannot_connect(hass, aioclient_mock, setup_entry):
    aioclient_mock.get("http://192.168.1.202/data.json", exc=asyncio.TimeoutError())
    r = await setup_entry.start_reconfigure_flow(hass)
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"host": "192.168.1.202"})
    assert r["type"] is FlowResultType.FORM
    assert r["errors"] == {"base": "cannot_connect"}


async def test_options_apply_live(hass, setup_entry):
    before = setup_entry.runtime_data
    r = await hass.config_entries.options.async_init(setup_entry.entry_id)
    assert [str(k) for k in r["data_schema"].schema] == [
        "scan_interval", "avg_window_s", "cell_deadband_mv", "module_deadband_v",
        "temp_deadband_c", "cell_history_days", "module_history_days",
    ]
    await hass.config_entries.options.async_configure(
        r["flow_id"],
        {"scan_interval": 7, "avg_window_s": 60, "cell_deadband_mv": 3,
         "module_deadband_v": 0.05, "temp_deadband_c": 0.5,
         "cell_history_days": 2, "module_history_days": 3},
    )
    await hass.async_block_till_done()
    assert setup_entry.runtime_data is before   # opcje bez przeładowania
    c = setup_entry.runtime_data
    assert c.update_interval.total_seconds() == 7
    assert abs(c.cell_deadband_v - 0.003) < 1e-9
    assert c.module_deadband_v == 0.05
    assert c.avg_window_s == 60
    assert c.temp_deadband_c == 0.5
