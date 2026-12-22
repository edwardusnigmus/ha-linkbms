"""Plik diagnostyki: komplet danych do diagnozy, bez danych instalacji."""
from __future__ import annotations

import json

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.linkbms.diagnostics import async_get_config_entry_diagnostics

from .conftest import CONFIG, DATA, HOST

REDACTED = "**REDACTED**"


async def _diagnostics(hass, entry):
    return await async_get_config_entry_diagnostics(hass, entry)


async def test_diagnostics(hass, setup_entry):
    d = await _diagnostics(hass, setup_entry)
    json.dumps(d)  # musi dać się zapisać jako JSON
    assert d["raw_data_json"]["SOC"] == DATA["SOC"]
    assert d["raw_data_json"]["bat1-1"] == DATA["bat1-1"]
    # poza ID konfiguracja BMS zostaje w całości
    assert {k: v for k, v in d["raw_config_json"].items() if k != "id"} == {
        k: v for k, v in CONFIG.items() if k != "id"
    }
    assert d["parsed"]["module_count"] == 4
    assert d["entry"]["data"]["scan_interval"] == 5
    assert d["coordinator"]["last_update_success"] is True
    assert d["integration_version"] != "unknown"


async def test_no_address_or_id(hass, setup_entry):
    d = await _diagnostics(hass, setup_entry)
    text = json.dumps(d).lower()
    assert "a1b2c3" not in text
    assert HOST not in text and DATA["ip"] not in text
    assert d["raw_data_json"]["id"] == d["raw_data_json"]["ip"] == REDACTED
    assert d["entry"]["title"] == d["entry"]["data"]["host"] == REDACTED


async def test_originals_untouched(hass, setup_entry):
    await _diagnostics(hass, setup_entry)
    coordinator = setup_entry.runtime_data
    assert coordinator.last_raw_data["id"] == "A1B2C3"
    assert setup_entry.data["host"] == HOST
    await coordinator.async_refresh()
    assert coordinator.last_update_success


@pytest.mark.parametrize("host", ["bms.local", "192.168.1.201"])
async def test_unknown_fields_masked(hass, aioclient_mock, host):
    """Pola, których integracja nie zna: teksty z ID i adresem oraz hasła."""
    data = {
        **DATA,
        "topic": "linkbms/a1b2c3/state",
        "url": f"http://{host}/config",
        "gw": "192.168.1.202",
        "log": [{"msg": "peer 192.168.1.200 ok"}],
        "wifiPass": "tajne", "ssid": "Dom",
        "sfw": "1.2.3.4",
    }
    base = f"http://{host}"
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{base}/data.json", json=data)
    aioclient_mock.get(f"{base}/config.json", json=CONFIG)
    entry = MockConfigEntry(
        domain="linkbms", title="Bateria garaż", unique_id="A1B2C3",
        data={"host": host, "scan_interval": 5},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    d = await _diagnostics(hass, entry)
    text = json.dumps(d, ensure_ascii=False).lower()
    for secret in ("a1b2c3", host, "192.168.1.202", "192.168.1.200", "tajne", "dom\"", "garaż"):
        assert secret not in text, secret
    assert d["raw_data_json"]["topic"] == f"linkbms/{REDACTED}/state"
    assert d["raw_data_json"]["sfw"] == "1.2.3.4"       # wersja, nie adres prywatny
    assert d["raw_config_json"]["passreq"] == CONFIG["passreq"]
