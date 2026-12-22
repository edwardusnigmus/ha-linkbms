"""Wynik zapisu wynika z odczytu BMS, nie z odpowiedzi na POST ani z jednego odczytu."""
from __future__ import annotations

import copy
import time
from unittest.mock import Mock

import aiohttp
import pytest
from homeassistant.components import persistent_notification
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

from custom_components.linkbms.const import CONFIG_FIELDS

from .conftest import BASE, CONFIG, DATA

CHARGE_V = "number.linkbms_a1b2c3_cell_charge_disable_voltage_soc_100"
CHARGE_CURR = "number.linkbms_a1b2c3_max_charge_current"
NEVER = 10**9


class FakeBms:
    """BMS ze stanem: zapisuje formularz, z opóźnieniem pokazuje go w /config.json."""

    def __init__(self, mock):
        self.saved = copy.deepcopy(CONFIG)      # co BMS naprawdę ma
        self.visible = copy.deepcopy(CONFIG)    # co pokazuje /config.json
        self.show_at = 0.0
        self.show_delay = 0.0
        self.accept = True
        self.post_error: Exception | None = None
        self.config_fail_until = 0.0
        self.reads_down_after_post = 0.0
        self.posts: list[dict] = []
        self.config_reads = 0
        mock.clear_requests()
        mock.get(f"{BASE}/data.json", side_effect=self._data)
        mock.get(f"{BASE}/config.json", side_effect=self._config)
        mock.post(f"{BASE}/config", side_effect=self._post)

    async def _data(self, method, url, data):
        return AiohttpClientMockResponse(method, url, json=DATA)

    async def _config(self, method, url, data):
        self.config_reads += 1
        if time.monotonic() < self.config_fail_until:
            raise TimeoutError
        if time.monotonic() >= self.show_at:
            self.visible = copy.deepcopy(self.saved)
        return AiohttpClientMockResponse(method, url, json=self.visible)

    async def _post(self, method, url, data):
        form = {f[0]["name"]: f[2] for f in data._fields}
        self.posts.append(form)
        if self.accept:
            self.saved.update({k: form[k] for k in CONFIG_FIELDS})
            self.show_at = time.monotonic() + self.show_delay
        if self.reads_down_after_post:
            self.config_fail_until = time.monotonic() + self.reads_down_after_post
        if self.post_error:
            raise self.post_error
        return AiohttpClientMockResponse(method, url, status=200)


@pytest.fixture
def bms(aioclient_mock, setup_entry):
    return FakeBms(aioclient_mock)


def _notes(hass):
    notes = persistent_notification._async_get_or_create_notifications(hass)
    return [n for k, n in notes.items() if k.startswith("linkbms_write_error")]


def _state(hass, entity_id=CHARGE_V):
    return hass.states.get(entity_id).state


async def _run(hass, freezer, seconds):
    """Upływ czasu sekunda po sekundzie (timery zapisu, potwierdzania i pollingu)."""
    seen = []
    for _ in range(seconds):
        freezer.tick(1)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
        seen.append(_state(hass))
    return seen


async def _set(hass, value, entity_id=CHARGE_V):
    await hass.services.async_call(
        "number", "set_value", {"entity_id": entity_id, "value": value}, blocking=True
    )


@pytest.mark.parametrize("delay", [0, 1, 3, 10, 25])
async def test_slow_bms_never_reverts(hass, freezer, bms, delay):
    """BMS pokazuje nową wartość z opóźnieniem — HA nie wraca do starej."""
    bms.show_delay = delay
    await _set(hass, 3.47)
    seen = await _run(hass, freezer, 90)
    assert set(seen) == {"3.47"}
    assert len(bms.posts) == 1
    assert not _notes(hass)


async def test_reading_stops_after_confirmation(hass, freezer, bms):
    await _set(hass, 3.47)
    await _run(hass, freezer, 8)
    reads = bms.config_reads
    await _run(hass, freezer, 40)
    assert bms.config_reads == reads    # dalej tylko odczyt co 60 s


@pytest.mark.parametrize("error", [TimeoutError(), aiohttp.ServerDisconnectedError()])
async def test_no_answer_but_saved(hass, freezer, bms, error):
    bms.post_error = error
    await _set(hass, 3.47)
    seen = await _run(hass, freezer, 90)
    assert set(seen) == {"3.47"}
    assert not _notes(hass)


async def test_no_answer_and_not_saved(hass, freezer, bms):
    bms.post_error, bms.accept = TimeoutError(), False
    await _set(hass, 3.47)
    await _run(hass, freezer, 45)
    assert _state(hass) == "3.45"
    assert len(_notes(hass)) == 1


async def test_rejected_value(hass, freezer, bms):
    bms.accept = False
    await _set(hass, 3.47)
    seen = await _run(hass, freezer, 45)
    assert seen[-1] == "3.45"
    note, = _notes(hass)
    assert "3.47" in note["message"] and "3.45" in note["message"]
    # Następny udany zapis usuwa powiadomienie
    bms.accept = True
    await _set(hass, 3.46)
    await _run(hass, freezer, 8)
    assert _state(hass) == "3.46" and not _notes(hass)


async def test_connection_refused_is_definite(hass, freezer, bms):
    bms.accept = False
    bms.post_error = aiohttp.ClientConnectorError(Mock(ssl=None, host="x", port=80), OSError(111, "refused"))
    await _set(hass, 3.47)
    await _run(hass, freezer, 5)
    assert _state(hass) == "3.45" and len(_notes(hass)) == 1


async def test_failed_reads_do_not_mean_rejection(hass, freezer, bms):
    """/config.json nie odpowiada ponad 30 s — wynik nieznany, potem rozstrzygnięty."""
    bms.reads_down_after_post = 50
    await _set(hass, 3.47)
    seen = await _run(hass, freezer, 45)
    assert set(seen) == {"3.47"}
    note, = _notes(hass)
    assert "niepotwierdzony" in note["title"]
    seen = await _run(hass, freezer, 80)
    assert set(seen) == {"3.47"}
    assert not _notes(hass)


async def test_second_write_keeps_first(hass, freezer, bms):
    """BMS jeszcze nie pokazuje pierwszej zmiany, gdy wychodzi druga."""
    bms.show_delay = 20
    await _set(hass, 3.47)
    await _run(hass, freezer, 6)
    await _set(hass, 20, CHARGE_CURR)
    await _run(hass, freezer, 40)
    assert len(bms.posts) == 2
    assert bms.posts[1]["chargeV"] == "3.47"
    assert float(bms.saved["chargeV"]) == 3.47 and float(bms.saved["chargeCurr"]) == 20
    assert _state(hass) == "3.47" and not _notes(hass)


async def test_unload_stops_reading(hass, freezer, bms, setup_entry):
    bms.show_delay = NEVER
    await _set(hass, 3.47)
    await _run(hass, freezer, 8)
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    reads = bms.config_reads
    for _ in range(40):
        freezer.tick(1)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert bms.config_reads == reads and not _notes(hass)


async def test_config_read_right_after_boot(hass, aioclient_mock, mock_entry, monkeypatch):
    """time.monotonic() liczy od startu hosta — 20 s po włączeniu odczyt też musi być."""
    from custom_components.linkbms import coordinator as module

    start = time.monotonic()
    monkeypatch.setattr(
        module, "time", Mock(monotonic=lambda: time.monotonic() - start + 20)
    )
    FakeBms(aioclient_mock)
    mock_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    assert _state(hass) == "3.45"


# --- Zmiana w panelu WWW w trakcie zapisu z HA ---------------------------------


async def test_panel_changes_same_field(hass, freezer, bms):
    await _set(hass, 3.47)
    await _run(hass, freezer, 2)
    bms.saved["chargeV"] = "3.42"
    await _run(hass, freezer, 6)
    assert not bms.posts
    assert _state(hass) == "3.42"
    note, = _notes(hass)
    assert "panelu WWW" in note["title"]
    assert "3.42" in note["message"] and "3.47" in note["message"]
    # Ponowna zmiana, już po obejrzeniu wartości z panelu, przechodzi
    await _set(hass, 3.47)
    await _run(hass, freezer, 8)
    assert float(bms.saved["chargeV"]) == 3.47
    assert _state(hass) == "3.47" and not _notes(hass)


async def test_panel_change_not_yet_seen_by_ha(hass, freezer, bms):
    """Panel zmienił parametr przed zmianą w HA, ale HA jeszcze tego nie odczytał."""
    bms.saved["chargeV"] = "3.42"
    assert _state(hass) == "3.45"
    await _set(hass, 3.47)
    await _run(hass, freezer, 6)
    assert not bms.posts and _state(hass) == "3.42" and len(_notes(hass)) == 1


async def test_panel_changes_other_field(hass, freezer, bms):
    await _set(hass, 3.47)
    bms.saved["chargeCurr"] = "10.0"
    await _run(hass, freezer, 8)
    assert len(bms.posts) == 1
    assert float(bms.saved["chargeV"]) == 3.47 and float(bms.saved["chargeCurr"]) == 10
    assert _state(hass, CHARGE_CURR) == "10.0" and not _notes(hass)


async def test_conflict_stops_whole_queue(hass, freezer, bms, setup_entry):
    """Parametry są od siebie zależne — nie wysyłamy połowy zmian."""
    await _set(hass, 3.47)
    await _set(hass, 20, CHARGE_CURR)
    bms.saved["chargeV"] = "3.42"
    await _run(hass, freezer, 6)
    assert not bms.posts
    assert _state(hass, CHARGE_CURR) == str(float(CONFIG["chargeCurr"]))
    c = setup_entry.runtime_data
    assert not c._pending_writes and not c._known_values


async def test_panel_sets_same_value(hass, freezer, bms):
    """Panel i HA ustawiły to samo — cel osiągnięty, bez alarmu."""
    await _set(hass, 3.47)
    bms.saved["chargeV"] = "3.47"
    await _run(hass, freezer, 8)
    assert _state(hass) == "3.47" and not _notes(hass)


async def test_repeated_writes_are_not_a_conflict(hass, freezer, bms, setup_entry):
    """Kolejne zmiany tego samego pola z HA, gdy BMS pokazuje je z opóźnieniem."""
    bms.show_delay = 7
    for value in (3.46, 3.47, 3.48):
        await _set(hass, value)
        seen = await _run(hass, freezer, 6)
        assert set(seen) == {str(value)}
    await _run(hass, freezer, 40)
    assert float(bms.saved["chargeV"]) == 3.48
    assert _state(hass) == "3.48" and not _notes(hass)
    assert not setup_entry.runtime_data._known_values


async def test_panel_change_during_confirmation(hass, freezer, bms):
    """Panel zmienia parametr po zapisie z HA — HA nie przywraca swojej wartości."""
    bms.show_delay = 10
    await _set(hass, 3.47)
    await _run(hass, freezer, 6)
    bms.saved["chargeV"], bms.show_at = "3.42", 0
    await _set(hass, 20, CHARGE_CURR)
    await _run(hass, freezer, 40)
    assert float(bms.saved["chargeV"]) == 3.42
    assert float(bms.saved["chargeCurr"]) == 20
    assert _state(hass) == "3.42"
