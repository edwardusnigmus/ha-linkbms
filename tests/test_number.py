"""Zapis parametrów BMS: wspólna kolejka, walidacja, potwierdzenie, błędy."""
from __future__ import annotations

from datetime import timedelta

import pytest
from homeassistant.setup import async_setup_component
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.linkbms.const import CONFIG_FIELDS
from custom_components.linkbms.coordinator import validate_value

from .conftest import BASE, CONFIG, DATA, serve

CHARGE_V = "number.linkbms_a1b2c3_cell_charge_disable_voltage_soc_100"
CHARGE_CURR = "number.linkbms_a1b2c3_max_charge_current"


async def _set(hass, entity_id, value):
    await hass.services.async_call(
        "number", "set_value", {"entity_id": entity_id, "value": value}, blocking=True
    )


async def _flush(hass):
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=5))
    await hass.async_block_till_done()


def _posts(aioclient_mock):
    return [c for c in aioclient_mock.mock_calls if c[0] == "POST"]


def _form(call) -> dict:
    return {f[0]["name"]: f[2] for f in call[2]._fields}


async def test_two_fields_one_post(hass, aioclient_mock, setup_entry):
    await _set(hass, CHARGE_V, 3.47)
    await _set(hass, CHARGE_CURR, 30)
    assert hass.states.get(CHARGE_V).state == "3.47"   # od razu w UI
    assert not _posts(aioclient_mock)                   # jeszcze nic nie wysłano
    await _flush(hass)
    posts = _posts(aioclient_mock)
    assert len(posts) == 1
    body = _form(posts[0])
    assert body["chargeV"] == "3.47" and body["chargeCurr"] == "30.0"
    # pozostałe pola z BMS przekazane bez zmian
    assert body["dischV"] == CONFIG["dischV"] and body["OCP"] == CONFIG["OCP"]
    assert "save" in body
    # BMS jeszcze raportuje starą wartość — UI trzyma zapisaną
    assert hass.states.get(CHARGE_V).state == "3.47"


async def test_validation_error_immediate(hass, setup_entry, aioclient_mock):
    # napięcie wyłączenia ładowania poniżej napięcia włączenia (3,40 V)
    with pytest.raises(ServiceValidationError):
        await _set(hass, CHARGE_V, 3.30)
    assert hass.states.get(CHARGE_V).state == "3.45"
    await _flush(hass)
    assert not _posts(aioclient_mock)


async def test_confirmation_clears(hass, aioclient_mock, setup_entry):
    await _set(hass, CHARGE_V, 3.47)
    await _flush(hass)
    c = setup_entry.runtime_data
    assert c._confirmed
    serve(aioclient_mock, config={**CONFIG, "chargeV": "3.47"})
    c._last_config_fetch = None
    await c.async_refresh()
    await hass.async_block_till_done()
    assert not c._confirmed
    assert hass.states.get(CHARGE_V).state == "3.47"


async def test_confirmation_timeout(hass, aioclient_mock, setup_entry, freezer, caplog):
    await _set(hass, CHARGE_V, 3.47)
    await _flush(hass)
    c = setup_entry.runtime_data
    freezer.tick(31)
    c._last_config_fetch = None
    await c.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(CHARGE_V).state == "3.45"
    assert "not confirmed" in caplog.text


async def test_post_failure_reverts_and_notifies(hass, aioclient_mock, setup_entry):
    """BMS odpowiada błędem na zapis."""
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{BASE}/data.json", json=DATA)
    aioclient_mock.get(f"{BASE}/config.json", json=CONFIG)
    aioclient_mock.post(f"{BASE}/config", status=500)
    await _set(hass, CHARGE_V, 3.47)
    await _flush(hass)
    assert hass.states.get(CHARGE_V).state == "3.45"
    from homeassistant.components import persistent_notification
    notes = persistent_notification._async_get_or_create_notifications(hass)
    assert any("linkbms_write_error" in k for k in notes)


async def test_unload_cancels_pending_write(hass, aioclient_mock, setup_entry):
    await _set(hass, CHARGE_V, 3.47)
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    await _flush(hass)
    assert not _posts(aioclient_mock)


async def test_reset_button(hass, aioclient_mock, setup_entry):
    await hass.services.async_call(
        "button", "press", {"entity_id": "button.linkbms_a1b2c3_reset_bms"}, blocking=True
    )
    posts = _posts(aioclient_mock)
    assert len(posts) == 1 and "resetBms" in _form(posts[0])


ALL_FIELDS = sorted(CONFIG_FIELDS)


@pytest.mark.parametrize("field", ALL_FIELDS)
@pytest.mark.parametrize("bad", ["nan", "inf", "-inf"])
async def test_not_a_number_rejected(hass, aioclient_mock, setup_entry, field, bad):
    """NaN przechodzi porównania min/max w HA — musi go odrzucić integracja."""
    entity_id = er.async_get(hass).async_get_entity_id(
        "number", "linkbms", f"{setup_entry.entry_id}_config_{field}"
    )
    before = hass.states.get(entity_id).state
    with pytest.raises(ServiceValidationError):
        await _set(hass, entity_id, bad)
    await _flush(hass)
    assert not _posts(aioclient_mock)
    assert hass.states.get(entity_id).state == before


@pytest.mark.parametrize("template", [
    "{{ states('sensor.zrodlo') }}",
    "{{ states('sensor.zrodlo') | float }}",
    "{{ states('sensor.zrodlo') | float(3.45) }}",
])
async def test_nan_from_template_rejected(hass, aioclient_mock, setup_entry, template):
    hass.states.async_set("sensor.zrodlo", "nan")
    assert await async_setup_component(hass, "script", {"script": {"zapis": {"sequence": [{
        "action": "number.set_value",
        "target": {"entity_id": CHARGE_V},
        "data": {"value": template},
    }]}}})
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call("script", "zapis", {}, blocking=True)
    await _flush(hass)
    assert not _posts(aioclient_mock)


@pytest.mark.parametrize("field", ALL_FIELDS)
def test_value_range(field):
    limits = CONFIG_FIELDS[field]
    validate_value(field, limits["min"])
    validate_value(field, limits["max"])
    for bad in (limits["min"] - limits["step"], limits["max"] + limits["step"], None, "abc"):
        with pytest.raises(ValueError):
            validate_value(field, bad)


@pytest.mark.parametrize("bad", [float("nan"), 9.99])
async def test_bad_value_stopped_before_post(hass, aioclient_mock, setup_entry, bad):
    """Druga kontrola: zła wartość w kolejce nie wychodzi do BMS."""
    await _set(hass, CHARGE_CURR, 30)
    setup_entry.runtime_data._pending_writes["chargeV"] = bad
    await _flush(hass)
    assert not _posts(aioclient_mock)
    assert not setup_entry.runtime_data._pending_writes
    assert hass.states.get(CHARGE_V).state == "3.45"


async def test_nan_in_bms_config_stops_write(hass, aioclient_mock, setup_entry):
    serve(aioclient_mock, config={**CONFIG, "dischCurr": "nan"})
    await _set(hass, CHARGE_V, 3.47)
    await _flush(hass)
    assert not _posts(aioclient_mock)
