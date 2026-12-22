"""Test dymny: prawdziwy start Home Assistant z integracją LinkBMS i udawanym BMS.

Testy pytest korzystają z pytest-homeassistant-custom-component, który bywa o 1–2 wersje
HA w tyle. Ten skrypt uruchamia zainstalowany (najnowszy) Home Assistant, tak jak `hass -c`,
z lokalnym serwerem HTTP podającym dane z tests/fixtures/, i kończy się błędem, gdy:
  - integracja się nie załaduje,
  - moduły nie są podpięte pod urządzenie pakietu,
  - zmiana adresu BMS (⋮ → Zmień konfigurację) nie działa,
  - w logu jest jakiekolwiek ostrzeżenie lub błąd dotyczący linkbms
    (np. „Detected that custom integration 'linkbms' calls … deprecated …”).

Użycie:
    pip install homeassistant home-assistant-frontend==<wersja z manifestu frontend>
    python scripts/smoke_real_ha.py . /tmp/linkbms-smoke

Aktualizacja (ta sama konfiguracja HA, nowa wersja integracji): KEEP=1 przy drugim uruchomieniu.
"""
from __future__ import annotations

import asyncio
import json
import logging
import pathlib
import shutil
import sys

from aiohttp import web

REPO = pathlib.Path(sys.argv[1]).resolve()
WORK = pathlib.Path(sys.argv[2]).resolve()

records: list[logging.LogRecord] = []


class Collect(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        records.append(record)


async def fake_bms() -> tuple[web.AppRunner, int]:
    data = json.loads((REPO / "tests/fixtures/data.json").read_text())
    config = json.loads((REPO / "tests/fixtures/config.json").read_text())
    app = web.Application()
    app.router.add_get("/data.json", lambda r: web.json_response(data))
    app.router.add_get("/config.json", lambda r: web.json_response(config))
    app.router.add_post("/config", lambda r: web.Response(text="OK"))
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]  # noqa: SLF001
    return runner, port


async def main() -> None:
    from homeassistant import bootstrap, runner
    from homeassistant.config_entries import ConfigEntry, ConfigEntryState
    from homeassistant.const import __version__
    from homeassistant.helpers import device_registry as dr, entity_registry as er

    import os
    keep = os.environ.get("KEEP") == "1"   # aktualizacja: ta sama konfiguracja HA, nowa integracja
    if not keep:
        shutil.rmtree(WORK, ignore_errors=True)
    shutil.rmtree(WORK / "custom_components", ignore_errors=True)
    (WORK / "custom_components").mkdir(parents=True)
    shutil.copytree(REPO / "custom_components/linkbms", WORK / "custom_components/linkbms")
    (WORK / "configuration.yaml").write_text(
        "homeassistant:\n  name: test\n  latitude: 52\n  longitude: 21\n"
        "  unit_system: metric\n  time_zone: Europe/Warsaw\n"
        "recorder:\n  commit_interval: 1\n"
    )

    sys.path.insert(0, str(WORK))  # jak hass -c: katalog konfiguracji na ścieżce importu
    runner_bms, port = await fake_bms()
    rc = runner.RuntimeConfig(config_dir=str(WORK), skip_pip=True)
    hass = await bootstrap.async_setup_hass(rc)
    assert hass is not None, "HA nie wystartował"
    logging.getLogger().addHandler(Collect())
    await hass.async_start()

    existing = hass.config_entries.async_entries("linkbms")
    if existing:
        entry = existing[0]
        hass.config_entries.async_update_entry(entry, data={**entry.data, "host": f"127.0.0.1:{port}"})
        await hass.config_entries.async_reload(entry.entry_id)
    else:
        entry = ConfigEntry(
            version=1, minor_version=1, domain="linkbms", title="LinkBMS A1B2C3",
            data={"host": f"127.0.0.1:{port}", "scan_interval": 5}, options={},
            source="user", unique_id="A1B2C3", discovery_keys={}, subentries_data=None,
        )
        await hass.config_entries.async_add(entry)
    await hass.async_block_till_done()

    # Formularz opcji (jak w UI) i skracanie historii na prawdziwym recorderze
    options_ok = history_ok = None
    if hasattr(entry, "runtime_data") and entry.state is ConfigEntryState.LOADED:
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        fields = [str(k) for k in flow["data_schema"].schema]
        values = {k: v for k, v in dict(entry.options).items() if k in fields}
        res = await hass.config_entries.options.async_configure(flow["flow_id"], values)
        await hass.async_block_till_done()
        options_ok = res["type"] == "create_entry"
        print("formularz opcji:", "OK" if options_ok else res, "| pola:", ", ".join(fields))
        try:
            from custom_components.linkbms.history import async_purge_history
            done = await async_purge_history(hass, entry, entry.runtime_data.pack_device_id)
            await hass.async_block_till_done()
            history_ok = True
            print("skracanie historii:", done or "brak (0 dni)")
        except ImportError:
            print("skracanie historii: brak w tej wersji")

    # Zmiana adresu, jak w UI: ten sam udawany BMS pod inną nazwą hosta
    address_ok = None
    if entry.state is ConfigEntryState.LOADED:
        old_coordinator = entry.runtime_data
        new_host = f"localhost:{port}"
        flow = await hass.config_entries.flow.async_init(
            "linkbms", context={"source": "reconfigure", "entry_id": entry.entry_id}
        )
        res = await hass.config_entries.flow.async_configure(flow["flow_id"], {"host": new_host})
        await hass.async_block_till_done()
        address_ok = (
            res.get("reason") == "reconfigure_successful"
            and entry.state is ConfigEntryState.LOADED
            and entry.runtime_data is not old_coordinator
            and entry.runtime_data.host == new_host
        )
        print("zmiana adresu:", "OK" if address_ok else res)

    devs = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    ents = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    pack = next((d for d in devs if d.name == "LinkBMS A1B2C3"), None)
    linked = sum(1 for d in devs if pack and d.via_device_id == pack.id)
    print("HA", __version__)
    print("stan integracji:", entry.state, "| encje:", len(ents), "| urządzenia:", len(devs),
          "| moduły podpięte pod pakiet:", linked)
    warn = [r for r in records if r.levelno >= logging.WARNING
            and ("linkbms" in r.getMessage() or "linkbms" in r.name)
            and "has not been tested by Home Assistant" not in r.getMessage()]
    print("ostrzeżenia/błędy linkbms:", len(warn))
    for r in warn:
        print(f"  [{r.levelname}] {r.getMessage()[:400]}")
    ids = sorted((e.unique_id, e.entity_id, bool(e.disabled_by)) for e in ents)
    (WORK / f"entities_{os.environ.get('TAG','x')}.json").write_text(json.dumps(ids))
    print("ID urządzeń:", sorted(d.id for d in devs)[:2], "…")
    await hass.async_stop()
    await runner_bms.cleanup()

    problems = []
    if entry.state is not ConfigEntryState.LOADED:
        problems.append(f"integracja nie załadowana: {entry.state}")
    if len(devs) < 2 or linked != len(devs) - 1:
        problems.append(f"moduły niepodpięte pod pakiet: {linked}/{len(devs) - 1}")
    if warn:
        problems.append(f"ostrzeżenia/błędy w logu: {len(warn)}")
    if options_ok is False:
        problems.append("formularz opcji nie zapisuje")
    if address_ok is False:
        problems.append("zmiana adresu nie działa")
    if problems:
        print("WYNIK: BŁĄD —", "; ".join(problems))
        sys.exit(1)
    print("WYNIK: OK")


asyncio.run(main())
