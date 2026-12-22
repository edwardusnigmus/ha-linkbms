"""DataUpdateCoordinator dla LinkBMS."""
from __future__ import annotations

import asyncio
import json as _json
import logging
import math
import os as _os
import time
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

import aiohttp

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CELL_ACTIVE_THRESHOLD,
    CONFIG_FIELDS,
    CONFIG_POLL_INTERVAL,
    DEFAULT_TIMEOUT,
    DOMAIN,
    URL_CONFIG,
    URL_CONFIG_POST,
    URL_DATA,
)

_LOGGER = logging.getLogger(__name__)

# Opóźnienie zapisu: każda zmiana dowolnego parametru resetuje wspólny timer,
# po jego upływie wszystkie zmiany idą do BMS jednym POST-em.
WRITE_DEBOUNCE_DELAY = 4
# Po zapisie /config.json jest czytany co CONFIRM_INTERVAL sekund, aż BMS potwierdzi
# wartości. Odczyt po CONFIRM_TIMEOUT, który ich nie zawiera, oznacza odrzucenie.
CONFIRM_INTERVAL = 3
CONFIRM_TIMEOUT = 30

# Pojedyncze nieudane odczyty: przez tyle sekund od ostatniego udanego odczytu
# encje trzymają ostatnie wartości, zamiast przechodzić na „niedostępne”.
FAILURE_GRACE = 30

# Błędy sieciowe, które mogą wystąpić przy komunikacji z BMS.
# TimeoutError NIE dziedziczy po aiohttp.ClientError — musi być osobno.
_NET_ERRORS = (aiohttp.ClientError, TimeoutError, ValueError)


# Czytaj manifest raz przy imporcie — poza event loop HA
try:
    _manifest_path = _os.path.join(_os.path.dirname(__file__), "manifest.json")
    with open(_manifest_path) as _mf:
        _MANIFEST_VERSION: str = _json.load(_mf).get("version", "unknown")
except Exception:  # noqa: BLE001
    _MANIFEST_VERSION = "unknown"


def _get_manifest_version() -> str:
    """Zwraca wersję integracji — czytana raz przy imporcie modułu."""
    return _MANIFEST_VERSION


def _num(v: Any) -> float | None:
    """Bezpieczna konwersja na float — None przy złych danych."""
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _f(raw: dict, key: str, decimals: int) -> float | None:
    v = _num(raw.get(key))
    return None if v is None else round(v, decimals)


def _i(raw: dict, key: str, default: int = 0) -> int:
    """Bezpieczna konwersja na int (akceptuje też '12.0')."""
    v = _num(raw.get(key))
    return default if v is None else int(v)


def format_config_value(field: str, value: float) -> int | float:
    """Pola z krokiem >= 1 wysyłamy jako int ('50', nie '50.0')."""
    step = CONFIG_FIELDS.get(field, {}).get("step", 0.001)
    if step >= 1:
        return int(round(value))
    decimals = max(0, len(f"{step:.6f}".rstrip("0").split(".")[1]))
    return round(value, decimals)


def validate_value(field: str, value: Any) -> None:
    """Pojedyncza wartość do zapisu: liczba skończona, w zakresie pola.

    HA porównuje wartość z min/max, ale NaN przechodzi każde takie porównanie
    (np. szablon z sensora o stanie „nan”) — dlatego osobne sprawdzenie.
    """
    number = _num(value)
    if number is None or not math.isfinite(number):
        raise ValueError(f"{field}: {value} is not a valid number")
    limits = CONFIG_FIELDS[field]
    if not limits["min"] <= number <= limits["max"]:
        raise ValueError(
            f"{field}: {number} is outside the range {limits['min']}–{limits['max']}"
        )


def _values_equal(field: str, a: Any, b: Any) -> bool:
    fa, fb = _num(a), _num(b)
    if fa is None or fb is None:
        return False
    step = CONFIG_FIELDS.get(field, {}).get("step", 0.001)
    return abs(fa - fb) < step / 2


def parse_modules(data: dict) -> dict:
    modules = {}
    for key, raw in data.items():
        if not (key.startswith("bat") and isinstance(raw, dict)):
            continue
        cells = {}
        for i in range(1, 19):
            v = _num(raw.get(f"cv{i}"))
            if v is not None and v > CELL_ACTIVE_THRESHOLD:
                cells[f"cv{i}"] = round(v, 3)

        temps_cell = {}
        temps_slave = {}
        for i in range(1, 6):
            t = _num(raw.get(f"pt{i}"))
            if t is None:
                continue
            (temps_cell if i <= 3 else temps_slave)[f"pt{i}"] = round(t, 1)

        dv_mv = 0.0
        if len(cells) >= 2:
            voltages = list(cells.values())
            dv_mv = round((max(voltages) - min(voltages)) * 1000, 1)

        modules[key] = {
            "sv":           _f(raw, "sv", 2) or 0.0,
            "cells":        cells,
            "temps_cell":   temps_cell,
            "temps_slave":  temps_slave,
            "dv_mv":        dv_mv,
            "cb":           _i(raw, "cb"),
            "ic":           _f(raw, "ic", 1) or 0.0,
        }
    return modules


def _cell_extremes(modules: dict) -> dict:
    """Położenie najniższego i najwyższego ogniwa, np. 'bat1-3 #7'."""
    cells = [
        (v, f"{module_id} #{cv_key[2:]}")
        for module_id, mod in sorted(modules.items())
        for cv_key, v in mod["cells"].items()
    ]
    if not cells:
        return {"cell_min_location": None, "cell_max_location": None}
    return {
        "cell_min_location": min(cells, key=lambda c: c[0])[1],
        "cell_max_location": max(cells, key=lambda c: c[0])[1],
    }


class WriteUncertainError(ValueError):
    """Żądanie zapisu wysłane, ale bez odpowiedzi — BMS mógł zapisać wartości."""


class WrongDeviceError(UpdateFailed):
    """Pod skonfigurowanym adresem odpowiada inny BMS."""


class LinkBMSCoordinator(DataUpdateCoordinator[dict]):
    """Polling /data.json + /config.json oraz kolejka zapisu konfiguracji."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        host: str,
        scan_interval: int,
    ) -> None:
        self.host = host
        self._base_url = f"http://{host}"
        self.session = async_get_clientsession(hass)
        self._timeout = aiohttp.ClientTimeout(total=DEFAULT_TIMEOUT)
        self._cached_config: dict = {}
        # None = jeszcze nie czytano. Nie 0.0: time.monotonic() liczy od startu hosta,
        # więc przez pierwszą minutę po włączeniu 0.0 oznaczałoby „czytano przed chwilą”.
        self._last_config_fetch: float | None = None
        self.last_raw_data: dict = {}
        # ID urządzenia pakietu w rejestrze HA — moduły wskazują na nie przez via_device_id
        self.pack_device_id: str | None = None
        # Próg zmiany dla sensorów — ustawiany z opcji integracji
        self.cell_deadband_v: float = 0.0
        self.temp_deadband_c: float = 0.0
        self.module_deadband_v: float = 0.0
        # Okno uśredniania mocy i prądu (s), 0 = każdy odczyt
        self.avg_window_s: float = 0.0
        # Tolerancja pojedynczych nieudanych odczytów
        self._last_success: float | None = None
        self._failed_reads: int = 0
        # ID BMS z config entry. None = nieznane (BMS nie podał ID przy dodawaniu,
        # wtedy unique_id to adres) — nie ma z czym porównać.
        unique_id = entry.unique_id
        self._device_id: str | None = (
            str(unique_id) if unique_id and unique_id != host else None
        )
        self._wrong_device_notified = False

        # Kolejka zapisu
        self._pending_writes: dict[str, int | float] = {}
        # Wartości, których HA spodziewa się w BMS dla zmienianych pól: ta sprzed zmiany
        # i te wysłane przez HA. Każda inna oznacza zmianę spoza HA (panel WWW).
        self._known_values: dict[str, list[Any]] = {}
        self._confirmed: dict[str, tuple[int | float, float]] = {}  # field -> (value, deadline)
        self._write_lock = asyncio.Lock()
        self._cancel_write_timer: Callable[[], None] | None = None
        self._cancel_confirm_timer: Callable[[], None] | None = None
        # Ostatni zapis się nie udał — potwierdzenie innego pola nie usuwa powiadomienia
        self._write_failed = False
        self._reset_running = False

        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval),
        )

    def update_interval_seconds(self, seconds: int) -> None:
        self.update_interval = timedelta(seconds=seconds)

    # ------------------------------------------------------------------
    # Polling
    # ------------------------------------------------------------------

    async def _async_update_data(self) -> dict:
        """Odczyt z tolerancją pojedynczych błędów.

        BMS co jakiś czas nie odpowiada na pojedyncze zapytanie. Bez tolerancji
        wszystkie encje przechodziły wtedy na 2 s w „niedostępne” i z powrotem
        (dwa zbędne wpisy w bazie na encję i dziura na wykresach). Teraz przez
        FAILURE_GRACE sekund od ostatniego udanego odczytu zwracane są ostatnie dane.
        """
        try:
            data = await self._async_fetch_data()
        except WrongDeviceError as err:
            # Bez tolerancji: dane innego BMS nie mogą uchodzić za chwilowy brak odczytu
            self._failed_reads += 1
            self._notify_wrong_device(str(err))
            raise
        except UpdateFailed as err:
            self._failed_reads += 1
            if (
                self.data is not None
                and self._last_success is not None
                and time.monotonic() - self._last_success < FAILURE_GRACE
            ):
                _LOGGER.debug(
                    "LinkBMS read failed (%s in a row), keeping last data: %s",
                    self._failed_reads, err,
                )
                return self.data
            raise
        if self._failed_reads:
            _LOGGER.debug("LinkBMS read OK after %s failed read(s)", self._failed_reads)
        self._failed_reads = 0
        if self._wrong_device_notified or self._last_success is None:
            self._wrong_device_notified = False
            persistent_notification.async_dismiss(self.hass, self._wrong_device_notification_id)
        self._last_success = time.monotonic()
        return data

    # ------------------------------------------------------------------
    # Tożsamość BMS
    # ------------------------------------------------------------------

    def _check_device_id(self, payload: dict) -> bool:
        """Porównaj pole „id” odpowiedzi z BMS dodanym do integracji.

        True — zgodne (albo nie ma z czym porównać), False — odpowiedź bez ID.
        Rzuca WrongDeviceError, gdy odpowiada inny BMS.
        """
        if self._device_id is None:
            return True
        reported = str(payload.get("id") or "").strip()
        if not reported:
            return False
        if reported.casefold() != self._device_id.casefold():
            raise WrongDeviceError(
                f"BMS at {self.host} has ID {reported}, expected {self._device_id}"
            )
        return True

    async def _async_verify_device(self) -> None:
        """Sprawdź na świeżym /data.json, że to właściwy BMS. Rzuca ValueError."""
        try:
            verified = self._check_device_id(await self._async_fetch_raw_data())
        except WrongDeviceError as err:
            self._notify_wrong_device(str(err))
            raise ValueError(str(err)) from err
        except UpdateFailed as err:
            raise ValueError(f"Cannot verify BMS ID: {err}") from err
        if not verified:
            raise ValueError("Cannot verify BMS ID: no ID in /data.json")

    @property
    def _wrong_device_notification_id(self) -> str:
        return f"{DOMAIN}_wrong_device_{self.config_entry.entry_id}"

    def _notify_wrong_device(self, message: str) -> None:
        """Jedno powiadomienie na zdarzenie, nie przy każdym odczycie."""
        if self._wrong_device_notified:
            return
        self._wrong_device_notified = True
        persistent_notification.async_create(
            self.hass,
            "Pod adresem skonfigurowanym w integracji odpowiada inny BMS. "
            "Odczyt, zapis parametrów i Reset są wstrzymane.\n\n"
            f"{message}\n\n"
            "Podaj właściwy adres: LinkBMS → ⋮ → Zmień konfigurację.",
            title="LinkBMS — inne urządzenie",
            notification_id=self._wrong_device_notification_id,
        )

    # ------------------------------------------------------------------
    # Odczyt
    # ------------------------------------------------------------------

    async def _async_fetch_raw_data(self) -> dict:
        """Pobierz surowy /data.json."""
        url_data = f"{self._base_url}{URL_DATA}"
        try:
            async with self.session.get(url_data, timeout=self._timeout) as resp:
                if resp.status != 200:
                    raise UpdateFailed(f"HTTP {resp.status} from {url_data}")
                raw = await resp.json(content_type=None)
        except TimeoutError as err:
            raise UpdateFailed(f"Timeout connecting to {url_data}") from err
        except (aiohttp.ClientError, ValueError) as err:
            raise UpdateFailed(f"Error reading {url_data}: {err}") from err

        if not isinstance(raw, dict):
            raise UpdateFailed(f"Unexpected payload from {url_data}")
        return raw

    async def _async_fetch_data(self) -> dict:
        """Pobiera /data.json i /config.json (co CONFIG_POLL_INTERVAL sekund)."""
        raw = await self._async_fetch_raw_data()
        self._check_device_id(raw)
        self.last_raw_data = raw  # surowy /data.json — do diagnostyki

        # --- /config.json — co CONFIG_POLL_INTERVAL (po zapisie czyta _async_confirm_writes) ---
        now = time.monotonic()
        if (
            self._last_config_fetch is None
            or now - self._last_config_fetch >= CONFIG_POLL_INTERVAL
        ):
            # Timestamp aktualizowany przed próbą — brak zapętlenia przy offline BMS
            self._last_config_fetch = now
            try:
                self._store_config(await self.async_fetch_config(), now)
            except ValueError as err:
                _LOGGER.debug("Cannot fetch /config.json: %s", err)

        modules = parse_modules(raw)
        return {
            # Identyfikacja
            "id":                       raw.get("id"),
            "fw":                       raw.get("fw"),
            "sfw":                      raw.get("sfw"),
            # Status
            "status":                   raw.get("St", "UNKNOWN"),
            "status_bms1":              raw.get("Bs1", "OFF"),
            "status_bms2":              raw.get("Bs2", "OFF"),
            # Elektryczne
            "soc":                      _f(raw, "SOC", 1),
            "voltage":                  _f(raw, "PTV", 1),
            "current":                  _f(raw, "CAc", 1),
            "power":                    _i(raw, "PAc"),
            # Ogniwa globalne
            "cell_min_v":               _f(raw, "CMn", 3),
            "cell_max_v":               _f(raw, "CMx", 3),
            "cell_dv":                  _f(raw, "DV",  3),
            # Temperatury
            "temp_min":                 _f(raw, "CTm", 1),
            "temp_max":                 _f(raw, "CTx", 1),
            # Energia
            # 0,1 Ah wystarcza (pakiet ~100 Ah) — 0,01 Ah dawało zapis co kilka sekund
            "ah_total":                 _f(raw, "Aht", 1),
            "ah_in":                    _f(raw, "AhI", 2),
            "ah_out":                   _f(raw, "AhO", 2),
            "capacity":                 _f(raw, "Cty", 1),
            # Statystyki
            "cycle_count":              _i(raw, "CCn"),
            "cell_count_total":         _i(raw, "CCt"),
            "module_count":             _i(raw, "PNm"),
            # Limity CAN
            "charge_current_limit":     _f(raw, "CCh", 1),
            "discharge_current_limit":  _f(raw, "DCh", 1),
            "charge_voltage_limit":     _f(raw, "CVg", 1),
            "discharge_voltage_limit":  _f(raw, "DVg", 1),
            # PDU
            "vin":                      _f(raw, "VIN",  1),
            "vout":                     _f(raw, "VOUT", 1),
            "vcc":                      _f(raw, "VCC",  1),
            # Łączność
            "wifi_rssi":                _i(raw, "WIFI"),
            "eth_connected":            bool(raw.get("ETH", False)),
            "mqtt_connected":           bool(raw.get("MQTT", False)),
            "contactors_ok":            bool(_i(raw, "VCX")),
            "temp_sensor_count":        _i(raw, "Ten"),
            # Moduły
            "modules":                  modules,
            # Które ogniwo jest najniższe / najwyższe (atrybut min/max ogniwa)
            **_cell_extremes(modules),
            # Konfiguracja z nałożonymi wartościami czekającymi na potwierdzenie
            "config":                   self._config_with_confirmed(),
        }

    def _config_with_confirmed(self) -> dict:
        """
        Zwraca NOWY słownik configu.

        Wartości wysłane przez HA, których BMS jeszcze nie potwierdził,
        są nakładane na cache — dzięki temu polling nie cofa ich w UI.
        """
        return {
            **self._cached_config,
            **{field: value for field, (value, _deadline) in self._confirmed.items()},
        }

    def _changed_outside(self, field: str, config: dict) -> bool:
        """BMS podaje wartość inną niż sprzed zmiany i niż wysłane przez HA."""
        known = self._known_values.get(field)
        reported = config.get(field)
        if not known or _num(reported) is None:
            return False
        return not any(_values_equal(field, reported, value) for value in known)

    def _forget_known(self, field: str) -> None:
        if field not in self._pending_writes and field not in self._confirmed:
            self._known_values.pop(field, None)

    def _store_config(self, config: dict, read_at: float) -> None:
        """
        Zapamiętaj udany odczyt /config.json i rozlicz wysłane wartości.

        O odrzuceniu decyduje odczyt rozpoczęty po terminie albo wcześniejszy, w którym
        BMS podaje jeszcze inną wartość (zmiana w panelu WWW, korekta w BMS).
        Brak odczytu ani stary cache nie są dowodem, że BMS nie zapisał wartości.
        """
        self._cached_config = config
        if not self._confirmed:
            return
        rejected: dict[str, int | float] = {}
        for field, (value, deadline) in list(self._confirmed.items()):
            if _values_equal(field, config.get(field), value):
                del self._confirmed[field]
                _LOGGER.info("LinkBMS: %s = %s confirmed by BMS", field, value)
            elif read_at >= deadline or self._changed_outside(field, config):
                del self._confirmed[field]
                rejected[field] = value
            self._forget_known(field)
        if rejected:
            self._notify_rejected(rejected)
        elif not self._confirmed and not self._write_failed:
            persistent_notification.async_dismiss(self.hass, self._notification_id)

    # ------------------------------------------------------------------
    # Kolejka zapisu konfiguracji (wspólny debounce dla wszystkich pól)
    # ------------------------------------------------------------------

    def pending_value(self, field: str) -> int | float | None:
        return self._pending_writes.get(field)

    @callback
    def async_queue_write(self, field: str, value: float) -> None:
        """
        Dodaj zmianę do kolejki i zresetuj timer zapisu.

        Rzuca ValueError od razu, jeśli nowa wartość nie jest liczbą z zakresu pola
        albo razem z pozostałymi oczekującymi zmianami łamie reguły BMS — błąd trafia do UI.
        """
        validate_value(field, value)
        value = format_config_value(field, value)

        base = self.data.get("config", {}) if self.data else {}
        if all(k in base for k in ("chargeV", "chargeVen", "dischV", "dischVen")):
            validate_config({**base, **self._pending_writes, field: value})

        if field not in self._pending_writes and self._cached_config.get(field) is not None:
            self._known_values.setdefault(field, []).append(self._cached_config[field])
        self._pending_writes[field] = value
        if self._cancel_write_timer:
            self._cancel_write_timer()
        self._cancel_write_timer = async_call_later(
            self.hass, WRITE_DEBOUNCE_DELAY, self._async_flush_writes
        )

    async def _async_flush_writes(self, _now: datetime | None = None) -> None:
        """Wyślij wszystkie oczekujące zmiany jednym POST-em."""
        self._cancel_write_timer = None
        async with self._write_lock:
            changes = dict(self._pending_writes)
            if not changes:
                return

            def _drop_sent() -> None:
                # Usuń tylko te pola, których użytkownik nie zmienił w trakcie zapisu
                for k, v in changes.items():
                    # „is” — NaN nie jest równy samemu sobie i zostałby w kolejce
                    queued = self._pending_writes.get(k)
                    if queued is v or queued == v:
                        del self._pending_writes[k]
                    self._forget_known(k)

            # Świeży config — web panel mógł coś zmienić od ostatniego pollu.
            # Musi pochodzić z tego samego BMS, który dodano do integracji.
            read_at = time.monotonic()
            try:
                fresh = await self.async_fetch_config()
                if not self._check_device_id(fresh):
                    await self._async_verify_device()
            except ValueError as err:
                _drop_sent()
                self._notify_write_error(f"Cannot read config from BMS: {err}")
                return

            # Cache = stan raportowany przez BMS; zapisane wartości idą przez _confirmed.
            # Poprzedni zapis, którego BMS jeszcze nie pokazuje, też musi być w tym
            # zapisie — formularz zawiera wszystkie pola i cofnąłby go do starej wartości.
            self._store_config(fresh, read_at)
            # Ta sama wartość ustawiona w panelu i w HA nie jest konfliktem
            conflicts = [
                k for k, v in changes.items()
                if self._changed_outside(k, fresh) and not _values_equal(k, fresh.get(k), v)
            ]
            if conflicts:
                _drop_sent()
                self._last_config_fetch = read_at
                self._notify_conflict({k: changes[k] for k in conflicts}, fresh)
                return
            cfg = {**self._config_with_confirmed(), **changes}
            try:
                for k, v in changes.items():
                    validate_value(k, v)
                validate_config(cfg)
            except ValueError as err:
                _drop_sent()
                self._notify_write_error(f"Config rejected: {err}")
                return

            _LOGGER.debug("LinkBMS writing config changes: %s", changes)
            try:
                await self.async_post_config(cfg)
            except WriteUncertainError as err:
                _LOGGER.warning(
                    "LinkBMS: no answer to config write (%s), checking what BMS saved: %s",
                    err, changes,
                )
            except ValueError as err:
                _drop_sent()
                self._last_config_fetch = None  # stan BMS przy najbliższym odczycie
                self._notify_write_error(str(err))
                return
            else:
                _LOGGER.info("LinkBMS config sent: %s", changes)

            self._write_failed = False
            deadline = time.monotonic() + CONFIRM_TIMEOUT
            for k, v in {**{f: v for f, (v, _) in self._confirmed.items()}, **changes}.items():
                self._confirmed[k] = (v, deadline)
                self._known_values.setdefault(k, []).append(v)
            _drop_sent()
            # Od razu pokaż zapisane wartości (bez mignięcia starych przed pollingiem)
            self._publish_config()

        await self._async_confirm_writes()

    @callback
    def _publish_config(self) -> None:
        if self.data is not None:
            self.data = {**self.data, "config": self._config_with_confirmed()}
        self.async_update_listeners()

    async def _async_confirm_writes(self, _now: datetime | None = None) -> None:
        """Czytaj /config.json, aż BMS potwierdzi wysłane wartości albo minie termin."""
        self._cancel_confirm_timers()
        async with self._write_lock:
            if self._shutdown_requested or not self._confirmed:
                return
            read_at = time.monotonic()
            self._last_config_fetch = read_at
            try:
                fresh = await self.async_fetch_config()
            except ValueError as err:
                _LOGGER.debug("Cannot read /config.json after write: %s", err)
                if read_at >= max(deadline for _, deadline in self._confirmed.values()):
                    # Rozliczy to pierwszy udany odczyt w zwykłym pollingu
                    self._last_config_fetch = None
                    self._notify_unverified()
                    return
            else:
                self._store_config(fresh, read_at)
                self._publish_config()
            if self._confirmed and not self._shutdown_requested:
                self._cancel_confirm_timers()
                self._cancel_confirm_timer = async_call_later(
                    self.hass, CONFIRM_INTERVAL, self._async_confirm_writes
                )

    @callback
    def _cancel_confirm_timers(self) -> None:
        if self._cancel_confirm_timer:
            self._cancel_confirm_timer()
            self._cancel_confirm_timer = None

    @property
    def _notification_id(self) -> str:
        return f"{DOMAIN}_write_error_{self.config_entry.entry_id}"

    def _notify_rejected(self, rejected: dict[str, int | float]) -> None:
        """BMS odpowiada, ale po CONFIRM_TIMEOUT nadal podaje inne wartości."""
        self._write_failed = True
        lines = []
        for field, value in rejected.items():
            reported = self._cached_config.get(field)
            _LOGGER.warning(
                "LinkBMS: %s = %s not confirmed by BMS (BMS reports %s)",
                field, value, reported,
            )
            lines.append(f"- {CONFIG_FIELDS[field]['name']}: wysłano {value}, BMS podaje {reported}")
        persistent_notification.async_create(
            self.hass,
            "BMS podaje inne wartości niż wysłane z HA. HA pokazuje wartości z BMS.\n\n"
            + "\n".join(lines),
            title="LinkBMS — błąd zapisu",
            notification_id=self._notification_id,
        )

    def _notify_conflict(self, conflicts: dict[str, int | float], fresh: dict) -> None:
        """Ten sam parametr zmieniono w BMS poza HA — zapis z HA wstrzymany."""
        self._write_failed = True
        lines = []
        for field, value in conflicts.items():
            reported = fresh.get(field)
            _LOGGER.warning(
                "LinkBMS: write stopped, %s changed outside HA (BMS reports %s, HA wanted %s)",
                field, reported, value,
            )
            lines.append(f"- {CONFIG_FIELDS[field]['name']}: w BMS {reported}, z HA {value}")
        persistent_notification.async_create(
            self.hass,
            "Zapis z HA wstrzymany, bo te parametry zmieniono w międzyczasie w panelu WWW BMS. "
            "HA pokazuje teraz wartości z BMS. Jeśli zmiana z HA ma obowiązywać, "
            "ustaw ją jeszcze raz.\n\n" + "\n".join(lines),
            title="LinkBMS — parametr zmieniony w panelu WWW",
            notification_id=self._notification_id,
        )
        self._publish_config()

    def _notify_unverified(self) -> None:
        """Po zapisie nie udał się żaden odczyt — wynik jest nieznany."""
        fields = ", ".join(CONFIG_FIELDS[f]["name"] for f in self._confirmed)
        _LOGGER.warning("LinkBMS: result of config write unknown, BMS does not answer")
        persistent_notification.async_create(
            self.hass,
            "Nie wiadomo, czy BMS zapisał zmianę, bo nie odpowiada na odczyt parametrów. "
            "Wynik zostanie sprawdzony przy najbliższym udanym odczycie.\n\n"
            f"Dotyczy: {fields}",
            title="LinkBMS — zapis niepotwierdzony",
            notification_id=self._notification_id,
        )

    def _notify_write_error(self, message: str) -> None:
        self._write_failed = True
        _LOGGER.error("LinkBMS config write failed: %s", message)
        persistent_notification.async_create(
            self.hass,
            f"Zmiana parametrów nie została zapisana w BMS.\n\n{message}",
            title="LinkBMS — błąd zapisu",
            notification_id=self._notification_id,
        )
        # Encje wrócą do wartości z BMS
        self.async_update_listeners()

    async def async_shutdown(self) -> None:
        """Anuluj zaplanowany zapis i potwierdzanie przy wyładowaniu integracji."""
        self._cancel_confirm_timers()
        if self._cancel_write_timer:
            self._cancel_write_timer()
            self._cancel_write_timer = None
        if self._pending_writes:
            _LOGGER.warning(
                "LinkBMS unloaded with unsaved changes: %s", self._pending_writes
            )
            self._pending_writes.clear()
        await super().async_shutdown()

    # ------------------------------------------------------------------
    # HTTP API BMS
    # ------------------------------------------------------------------

    async def async_fetch_config(self) -> dict:
        """Pobierz aktualną konfigurację z /config.json (tylko z właściwego BMS)."""
        url = f"{self._base_url}{URL_CONFIG}"
        try:
            async with self.session.get(url, timeout=self._timeout) as resp:
                if resp.status != 200:
                    raise ValueError(f"HTTP {resp.status}")
                data = await resp.json(content_type=None)
        except TimeoutError as err:
            raise ValueError("timeout") from err
        except aiohttp.ClientError as err:
            raise ValueError(f"Cannot fetch config: {err}") from err
        if not isinstance(data, dict):
            raise ValueError("Unexpected /config.json payload")
        try:
            self._check_device_id(data)
        except WrongDeviceError as err:
            self._notify_wrong_device(str(err))
            raise ValueError(str(err)) from err
        return data

    async def async_post_config(self, config: dict) -> None:
        """Wyślij zmodyfikowany config do BMS jako form POST."""
        url = f"{self._base_url}{URL_CONFIG_POST}"
        form = aiohttp.FormData()
        for k, v in config.items():
            if k == "TempSensor":
                form.add_field(k, _json.dumps(v))
            elif v is not None:
                form.add_field(k, str(v))
        form.add_field("save", "")
        try:
            async with self.session.post(url, data=form, timeout=self._timeout) as resp:
                if resp.status not in (200, 302):
                    raise ValueError(f"POST failed: HTTP {resp.status}")
        except TimeoutError as err:
            raise WriteUncertainError("POST timeout") from err
        except aiohttp.ClientConnectorError as err:
            # Połączenie nie powstało — BMS nic nie dostał
            raise ValueError(f"Cannot post config: {err}") from err
        except aiohttp.ClientError as err:
            raise WriteUncertainError(f"connection lost: {err}") from err

    async def async_reset_bms(self) -> None:
        """
        Wyślij komendę resetu BMS — tylko do BMS dodanego do integracji.

        Wspólna blokada z zapisem: Reset czeka na koniec trwającego zapisu.
        Rzuca ValueError, gdy reset nie został wysłany albo BMS odpowiedział błędem.
        """
        if self._reset_running:
            raise ValueError("reset already in progress")
        self._reset_running = True
        try:
            async with self._write_lock:
                if self._pending_writes:
                    raise ValueError(
                        "parameter changes are waiting to be written, try again in a few seconds"
                    )
                await self._async_verify_device()
                await self._async_post_reset()
                # Po restarcie odczytaj parametry od razu, nie po 60 s
                self._last_config_fetch = None
        finally:
            self._reset_running = False

    async def _async_post_reset(self) -> None:
        url = f"{self._base_url}{URL_CONFIG_POST}"
        form = aiohttp.FormData()
        form.add_field("resetBms", "")
        try:
            async with self.session.post(url, data=form, timeout=self._timeout) as resp:
                if resp.status not in (200, 302):
                    raise ValueError(f"HTTP {resp.status}")
        except aiohttp.ClientConnectorError as err:
            # Połączenie nie powstało — BMS nic nie dostał
            raise ValueError(str(err)) from err
        except (TimeoutError, aiohttp.ClientError) as err:
            # Restartujący się BMS może nie zdążyć odpowiedzieć
            _LOGGER.warning(
                "LinkBMS reset command sent, no answer from BMS (%s) — "
                "it may be restarting", err or "timeout",
            )
        else:
            _LOGGER.info("LinkBMS reset command accepted")


def validate_config(cfg: dict) -> None:
    """Walidacja relacji między polami konfiguracji — odwzorowanie JS z /config."""
    try:
        charge_v    = float(cfg.get("chargeV", 0))
        charge_ven  = float(cfg.get("chargeVen", 0))
        disch_v     = float(cfg.get("dischV", 0))
        disch_ven   = float(cfg.get("dischVen", 0))
        charge_curr = float(cfg.get("chargeCurr", 0))
        disch_curr  = float(cfg.get("dischCurr", 0))
        ocp         = float(cfg.get("OCP", 0))
    except (TypeError, ValueError) as err:
        raise ValueError(f"Invalid config value: {err}") from err

    # NaN przechodzi każde porównanie poniżej, więc musi być odrzucony wcześniej
    if not all(
        math.isfinite(v)
        for v in (charge_v, charge_ven, disch_v, disch_ven, charge_curr, disch_curr, ocp)
    ):
        raise ValueError("Invalid config value: not a finite number")

    if charge_v <= charge_ven:
        raise ValueError(f"Charge disable ({charge_v} V) must be > charge enable ({charge_ven} V)")
    if disch_v >= disch_ven:
        raise ValueError(f"Discharge disable ({disch_v} V) must be < discharge enable ({disch_ven} V)")
    if disch_v >= charge_v:
        raise ValueError(f"Discharge disable ({disch_v} V) must be < charge disable ({charge_v} V)")
    if disch_ven >= charge_v:
        raise ValueError(f"Discharge enable ({disch_ven} V) must be < charge disable ({charge_v} V)")
    if charge_ven <= disch_v:
        raise ValueError(f"Charge enable ({charge_ven} V) must be > discharge disable ({disch_v} V)")
    if ocp < charge_curr + 5 or ocp < disch_curr + 5:
        raise ValueError(
            f"OCP ({ocp} A) must be at least 5 A above charge ({charge_curr} A) "
            f"and discharge ({disch_curr} A) current"
        )
