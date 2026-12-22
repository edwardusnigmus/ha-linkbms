"""Wspólne fixture'y testów LinkBMS.

Dane testowe w tests/fixtures/ są syntetyczne (fikcyjny BMS „A1B2C3”):
struktura kluczy jak w firmware LinkBMS, wartości wygenerowane.
"""
from __future__ import annotations

import copy
import json
import pathlib
import random

import pytest

import custom_components

# pytest-homeassistant-custom-component ma własny pakiet custom_components —
# dopinamy katalog z repo na początek ścieżki, żeby HA widział integrację linkbms.
_REPO_CC = str(pathlib.Path(__file__).resolve().parents[1] / "custom_components")
if _REPO_CC not in custom_components.__path__:
    custom_components.__path__.insert(0, _REPO_CC)

from pytest_homeassistant_custom_component.common import MockConfigEntry  # noqa: E402

pytest_plugins = "pytest_homeassistant_custom_component"

FIXTURES = pathlib.Path(__file__).parent / "fixtures"
HOST = "192.168.1.100"
BASE = f"http://{HOST}"
DEVICE_ID = "A1B2C3"


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


DATA = load_fixture("data.json")
CONFIG = load_fixture("config.json")


def noisy_samples(n: int = 60, seed: int = 1) -> list[dict]:
    """Seria odczytów /data.json z szumem pomiaru w proporcjach jak w BMS w spoczynku:
    ~8% odczytów ogniwa skacze o ±1 mV, ~3% temperatur o ±0,1 °C,
    napięcie modułu waha się o 0,01–0,03 V, prąd/moc/VCC/RSSI zmienne."""
    rnd = random.Random(seed)

    def jitter(p: float, step: float) -> float:
        return rnd.choice((-step, step)) if rnd.random() < p else 0.0

    out = []
    for _ in range(n):
        d = copy.deepcopy(DATA)
        for key, mod in d.items():
            if not (key.startswith("bat") and isinstance(mod, dict)):
                continue
            for i in range(1, 17):
                v = float(DATA[key][f"cv{i}"]) + jitter(0.08, 0.001)
                mod[f"cv{i}"] = f"{v:.3f}"
            for i in range(1, 6):
                t = float(DATA[key][f"pt{i}"]) + jitter(0.03, 0.1)
                mod[f"pt{i}"] = f"{t:.1f}"
            mod["sv"] = f"{float(DATA[key]['sv']) + rnd.choice((-0.01, 0, 0.01, 0.02)):.2f}"
        d["CAc"] = f"{1.2 + rnd.choice((-0.1, 0, 0.1)):.1f}"
        d["PAc"] = 255 + rnd.randint(-20, 20)
        d["VCC"] = f"{12.1 + rnd.choice((-0.1, 0, 0.1)):.1f}"
        d["WIFI"] = -60 + rnd.randint(-2, 2)
        out.append(d)
    return out


def serve(aioclient_mock, data: dict | None = None, config: dict | None = None,
          host: str = HOST) -> None:
    """Podmień odpowiedzi BMS w mocku HTTP."""
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"http://{host}/data.json", json=data if data is not None else DATA)
    aioclient_mock.get(f"http://{host}/config.json", json=config if config is not None else CONFIG)
    aioclient_mock.post(f"http://{host}/config", status=200)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture
def mock_entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain="linkbms",
        title=f"LinkBMS {DEVICE_ID}",
        unique_id=DEVICE_ID,
        data={"host": HOST, "scan_interval": 5},
    )


@pytest.fixture
async def setup_entry(hass, aioclient_mock, mock_entry):
    """Zainstalowana integracja z domyślnymi opcjami."""
    serve(aioclient_mock)
    mock_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    return mock_entry
