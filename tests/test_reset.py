"""Reset BMS: nie w trakcie zapisu, bez powtórzeń, bez fałszywego błędu po restarcie."""
from __future__ import annotations

import asyncio
import pathlib
from datetime import timedelta
from unittest.mock import Mock

import aiohttp
import pytest
import yaml
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

from .conftest import BASE, CONFIG, DATA

CHARGE_V = "number.linkbms_a1b2c3_cell_charge_disable_voltage_soc_100"
RESET = "button.linkbms_a1b2c3_reset_bms"


class PostLog:
    """Kolejność żądań POST; opcjonalnie zatrzymuje wybrane żądanie w połowie."""

    def __init__(self, mock):
        self.log: list[str] = []
        self.hold: dict[str, asyncio.Event] = {}
        self.reset_error: Exception | None = None
        self.reset_status = 200
        self.config = dict(CONFIG)
        mock.clear_requests()
        mock.get(f"{BASE}/data.json", json=DATA)
        mock.get(f"{BASE}/config.json", side_effect=self._config)
        mock.post(f"{BASE}/config", side_effect=self._post)

    async def _config(self, method, url, data):
        return AiohttpClientMockResponse(method, url, json=self.config)

    async def _post(self, method, url, data):
        form = {f[0]["name"]: f[2] for f in data._fields}
        kind = "reset" if "resetBms" in form else "zapis"
        self.log.append(f"{kind} start")
        if kind in self.hold:
            await self.hold[kind].wait()
        self.log.append(f"{kind} koniec")
        if kind == "zapis":
            self.config["chargeV"] = form["chargeV"]
            return AiohttpClientMockResponse(method, url, status=200)
        if self.reset_error:
            raise self.reset_error
        return AiohttpClientMockResponse(method, url, status=self.reset_status)


@pytest.fixture
def bms(aioclient_mock, setup_entry):
    return PostLog(aioclient_mock)


async def _press(hass):
    await hass.services.async_call("button", "press", {"entity_id": RESET}, blocking=True)


async def _set(hass, value):
    await hass.services.async_call(
        "number", "set_value", {"entity_id": CHARGE_V, "value": value}, blocking=True
    )


async def _spin():
    for _ in range(30):
        await asyncio.sleep(0)


async def test_reset_waits_for_write(hass, bms):
    bms.hold["zapis"] = asyncio.Event()
    await _set(hass, 3.47)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=5))
    await _spin()
    assert bms.log == ["zapis start"]
    press = hass.async_create_task(_press(hass))
    await _spin()
    assert bms.log == ["zapis start"]
    bms.hold["zapis"].set()
    await press
    await hass.async_block_till_done()
    assert bms.log == ["zapis start", "zapis koniec", "reset start", "reset koniec"]


async def test_reset_refused_when_change_is_queued(hass, bms):
    await _set(hass, 3.47)
    with pytest.raises(HomeAssistantError, match="waiting to be written"):
        await _press(hass)
    # Zmiana nie przepada, a Reset po zapisie działa
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=5))
    await hass.async_block_till_done()
    assert bms.log == ["zapis start", "zapis koniec"]
    await _press(hass)
    assert bms.log[-1] == "reset koniec"


async def test_second_press_ignored(hass, bms):
    bms.hold["reset"] = asyncio.Event()
    first = hass.async_create_task(_press(hass))
    await _spin()
    with pytest.raises(HomeAssistantError):
        await _press(hass)
    bms.hold["reset"].set()
    await first
    assert bms.log == ["reset start", "reset koniec"]


@pytest.mark.parametrize("error", [
    TimeoutError(), aiohttp.ServerDisconnectedError(), aiohttp.ClientOSError(104, "reset by peer"),
])
async def test_no_answer_is_not_an_error(hass, bms, caplog, error):
    bms.reset_error = error
    await _press(hass)
    assert "no answer from BMS" in caplog.text
    await _press(hass)      # blokada zwolniona


async def test_real_errors_still_reported(hass, bms):
    bms.reset_error = aiohttp.ClientConnectorError(
        Mock(ssl=None, host="x", port=80), OSError(111, "refused")
    )
    with pytest.raises(HomeAssistantError):
        await _press(hass)
    bms.reset_error, bms.reset_status = None, 500
    with pytest.raises(HomeAssistantError):
        await _press(hass)


def test_example_dashboard_asks_before_reset():
    """Każde użycie przycisku Reset w przykładzie musi mieć potwierdzenie."""
    path = pathlib.Path(__file__).resolve().parents[1] / "examples" / "lovelace_dashboard.yaml"
    rows = []

    def walk(node):
        if isinstance(node, dict):
            if str(node.get("entity", "")).endswith("_reset_bms"):
                rows.append(node)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(yaml.safe_load(path.read_text(encoding="utf-8")))
    assert rows
    for row in rows:
        assert row["type"] == "button"
        assert row["tap_action"]["perform_action"] == "button.press"
        assert row["tap_action"]["confirmation"]["text"]
