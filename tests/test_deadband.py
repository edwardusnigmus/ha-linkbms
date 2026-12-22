"""Filtr szumu pomiaru: szum nie zmienia stanów, realne zmiany przechodzą."""
from __future__ import annotations

import copy
import re

from homeassistant.core import callback

from pytest_homeassistant_custom_component.common import MockConfigEntry

from .conftest import DATA, DEVICE_ID, HOST, noisy_samples, serve

NO_FILTER = {"cell_deadband_mv": 0, "temp_deadband_c": 0, "module_deadband_v": 0,
             "avg_window_s": 0}


async def _setup(hass, aioclient_mock, mock_entry, options):
    serve(aioclient_mock)
    mock_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(mock_entry, options=options)
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    return mock_entry


async def _refresh(hass, aioclient_mock, entry, data):
    serve(aioclient_mock, data=data)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


def _kind(eid: str) -> str:
    if "cell_delta" in eid or "cell_voltage_delta" in eid:
        return "delta"
    if ("_cell_" in eid and eid.endswith("_voltage")) or "cell_voltage" in eid:
        return "cell"
    if "temperature" in eid:
        return "temp"
    if re.fullmatch(r"sensor\.linkbms_bat\d_\d_voltage", eid):
        return "module_v"
    if eid.endswith(("_power", "_current")) and "_bat" not in eid:
        return "power_current"
    if eid.endswith("_pack_voltage"):
        return "pack_v"
    return "other"


async def _replay(hass, aioclient_mock, entry) -> dict:
    changes = {"cell": 0, "delta": 0, "temp": 0, "module_v": 0, "power_current": 0,
               "pack_v": 0, "other": 0}

    @callback
    def _on(ev):
        old, new = ev.data["old_state"], ev.data["new_state"]
        if old and new and old.state != new.state and "linkbms" in new.entity_id:
            changes[_kind(new.entity_id)] += 1

    unsub = hass.bus.async_listen("state_changed", _on)
    for d in noisy_samples():
        serve(aioclient_mock, data=d)
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
    unsub()
    return changes


async def _run_fresh(hass, aioclient_mock, options) -> dict:
    """Czysta instalacja → odtworzenie serii odczytów → usunięcie integracji."""
    entry = MockConfigEntry(domain="linkbms", title=f"LinkBMS {DEVICE_ID}", unique_id=DEVICE_ID,
                            data={"host": HOST, "scan_interval": 5}, options=options)
    serve(aioclient_mock)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    changes = await _replay(hass, aioclient_mock, entry)
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    return changes


async def test_noise_filtered_vs_unfiltered(hass, aioclient_mock):
    raw = await _run_fresh(hass, aioclient_mock, NO_FILTER)
    filt = await _run_fresh(hass, aioclient_mock, {})   # domyślne opcje, ta sama seria
    assert raw["cell"] > 100 and raw["temp"] > 5 and raw["module_v"] > 50, raw
    assert raw["power_current"] > 80, raw
    # szum ogniw, temperatur, napięć modułów i pakietu nie zmienia stanów
    assert filt["cell"] == 0 and filt["temp"] == 0 and filt["module_v"] == 0, filt
    assert filt["pack_v"] == 0, filt
    assert filt["delta"] < raw["delta"], (filt, raw)
    # moc i prąd: średnia z okna 30 s — seria trwa krócej niż okno, więc bez zmian
    assert filt["power_current"] == 0, filt
    # SOC, status itd. — bez filtra
    assert filt["other"] == raw["other"]


async def test_real_cell_change_passes(hass, aioclient_mock, mock_entry):
    """Domyślny próg 2 mV: zmiana o 2 mV pomijana, o 3 mV przechodzi."""
    entry = await _setup(hass, aioclient_mock, mock_entry, {})
    eid = "sensor.linkbms_bat1_1_cell_1_voltage"
    base = float(hass.states.get(eid).state)
    for delta, expect_change in ((0.002, False), (0.003, True)):
        d = copy.deepcopy(DATA)
        d["bat1-1"]["cv1"] = f"{base + delta:.3f}"
        await _refresh(hass, aioclient_mock, entry, d)
        changed = abs(float(hass.states.get(eid).state) - base) > 1e-6
        assert changed == expect_change, (delta, hass.states.get(eid).state)


async def test_pack_voltage_threshold(hass, aioclient_mock, mock_entry):
    entry = await _setup(hass, aioclient_mock, mock_entry, {})
    eid = "sensor.linkbms_a1b2c3_pack_voltage"
    base = float(hass.states.get(eid).state)
    for delta, expect_change in ((0.2, False), (0.3, True)):
        d = copy.deepcopy(DATA)
        d["PTV"] = f"{base + delta:.1f}"
        await _refresh(hass, aioclient_mock, entry, d)
        changed = abs(float(hass.states.get(eid).state) - base) > 1e-6
        assert changed == expect_change, (delta, hass.states.get(eid).state)


async def test_power_average_and_jump(hass, aioclient_mock, mock_entry, freezer):
    """Moc: średnia z okna 30 s; skok > 300 W od razu."""
    entry = await _setup(hass, aioclient_mock, mock_entry, {})
    eid = "sensor.linkbms_a1b2c3_power"
    assert hass.states.get(eid).state == "255"
    # szum w oknie — stan bez zmian, po 30 s średnia
    for watts in (200, 300, 250, 350, 400):
        freezer.tick(5)
        await _refresh(hass, aioclient_mock, entry, {**DATA, "PAc": watts})
        assert hass.states.get(eid).state == "255"
    freezer.tick(6)
    await _refresh(hass, aioclient_mock, entry, {**DATA, "PAc": 300})
    assert hass.states.get(eid).state == str(round((200 + 300 + 250 + 350 + 400 + 300) / 6))
    # skok obciążenia — od razu
    freezer.tick(2)
    await _refresh(hass, aioclient_mock, entry, {**DATA, "PAc": 2500})
    assert hass.states.get(eid).state == "2500"


async def test_average_window_zero_every_reading(hass, aioclient_mock, mock_entry):
    entry = await _setup(hass, aioclient_mock, mock_entry, {"avg_window_s": 0})
    eid = "sensor.linkbms_a1b2c3_current"
    await _refresh(hass, aioclient_mock, entry, {**DATA, "CAc": "1.3"})
    assert hass.states.get(eid).state == "1.3"
