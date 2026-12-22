"""Plik diagnostyki."""
from __future__ import annotations

import json

from custom_components.linkbms.diagnostics import async_get_config_entry_diagnostics


async def test_diagnostics(hass, setup_entry):
    d = await async_get_config_entry_diagnostics(hass, setup_entry)
    json.dumps(d)  # musi dać się zapisać jako JSON
    assert d["raw_data_json"]["id"] == "A1B2C3"
    assert d["raw_config_json"]["chargeV"] == "3.45"
    assert d["parsed"]["module_count"] == 4
    assert d["coordinator"]["last_update_success"] is True
    assert d["integration_version"] != "unknown"
