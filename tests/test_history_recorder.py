"""Na prawdziwym recorderze HA: skracanie historii usuwa stany, statystyki zostają."""
from __future__ import annotations

from datetime import timedelta

import pytest
from homeassistant.components.recorder import history, statistics
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_purge_done,
    async_wait_recording_done,
    do_adhoc_statistics,
)

from custom_components.linkbms.history import async_purge_history

from .conftest import DATA, serve

CELL = "sensor.linkbms_bat1_1_cell_1_voltage"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(recorder_mock, enable_custom_integrations):
    """Baza recordera musi powstać przed testowym HA (kolejność fixture'ów)."""
    yield

SOC = "sensor.linkbms_a1b2c3_state_of_charge"


@pytest.mark.parametrize("recorder_config", [{"commit_interval": 0}])
async def test_purge_keeps_statistics(
    recorder_mock, hass, freezer, aioclient_mock, mock_entry
):
    start = dt_util.utcnow().replace(minute=0, second=0, microsecond=0) - timedelta(days=3)
    freezer.move_to(start)
    serve(aioclient_mock)
    mock_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(mock_entry, options={"avg_window_s": 0})
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    coordinator = mock_entry.runtime_data

    # 3 dni temu: kilka różnych napięć ogniwa w jednej godzinie
    for minute, mv in ((5, 3.300), (20, 3.310), (40, 3.320)):
        freezer.move_to(start + timedelta(minutes=minute))
        d = {**DATA, "bat1-1": {**DATA["bat1-1"], "cv1": f"{mv:.3f}"}}
        serve(aioclient_mock, data=d)
        await coordinator.async_refresh()
        await hass.async_block_till_done()
    await async_wait_recording_done(hass)

    # statystyki godzinowe za tamtą godzinę
    freezer.move_to(start + timedelta(hours=1, minutes=5))
    for i in range(12):   # najpierw statystyki 5-minutowe, z nich godzinowe
        do_adhoc_statistics(hass, start=start + timedelta(minutes=5 * i), period="5minute")
    do_adhoc_statistics(hass, start=start, period="hour")
    await async_wait_recording_done(hass)

    def _rows():
        states = history.get_significant_states(
            hass, start - timedelta(hours=1), None, [CELL, SOC],
            significant_changes_only=False,
        )
        stats = statistics.statistics_during_period(
            hass, start, None, {CELL}, "hour", None, {"mean", "min", "max"}
        )
        return states, stats

    states, stats = await recorder_mock.async_add_executor_job(_rows)
    assert len(states[CELL]) >= 3
    assert stats[CELL] and stats[CELL][0]["min"] == pytest.approx(3.300)
    stats_before = stats[CELL]

    # teraz: skrócenie historii ogniw do 1 dnia (domyślne ustawienie)
    freezer.move_to(start + timedelta(days=3))
    done = await async_purge_history(hass, mock_entry, coordinator.pack_device_id)
    assert done == {"cells": 16 * 4}
    await hass.async_block_till_done()
    await async_wait_purge_done(hass)
    await async_wait_recording_done(hass)

    states, stats = await recorder_mock.async_add_executor_job(_rows)
    old_cell = [s for s in states.get(CELL, []) if s.last_updated < start + timedelta(days=2)]
    assert not old_cell, "stare stany ogniwa powinny zniknąć"
    # encja pakietu (SOC) nie jest skracana
    assert any(s.last_updated < start + timedelta(days=2) for s in states[SOC])
    # statystyki długoterminowe ogniwa zostają bez zmian
    assert stats[CELL] == stats_before
