"""Sensory LinkBMS — system, moduły, ogniwa."""
from __future__ import annotations

import dataclasses
import time
from dataclasses import dataclass, field
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfPower,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DEVICE_MANUFACTURER, DEVICE_MODEL, DOMAIN
from .coordinator import LinkBMSCoordinator, _get_manifest_version


@dataclass(frozen=True)
class LinkBMSSensorDescription(SensorEntityDescription):
    data_key: str = ""
    precision: int | None = 1   # suggested_display_precision, None = nie ustawiaj (sensory tekstowe)


# -----------------------------------------------------------------------
# Sensory systemowe
# Precyzja = liczba miejsc po przecinku wyświetlana w HA (i w historii)
# Wartości zaokrąglone już w coordinator._f() — tu tylko hint dla UI
# -----------------------------------------------------------------------
SYSTEM_SENSORS: tuple[LinkBMSSensorDescription, ...] = (
    # SOC
    LinkBMSSensorDescription(
        key="soc", data_key="soc", name="State of charge",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:battery",
        precision=1,
    ),
    # Napięcia pakietu / PDU
    LinkBMSSensorDescription(
        key="voltage", data_key="voltage", name="Pack voltage",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        precision=1,
    ),
    LinkBMSSensorDescription(
        key="vin", data_key="vin", name="PDU voltage in",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        precision=1,
    ),
    LinkBMSSensorDescription(
        key="vout", data_key="vout", name="PDU voltage out",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        precision=1,
    ),
    LinkBMSSensorDescription(
        key="vcc", data_key="vcc", name="VCC supply",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:power-plug-outline",
        precision=1,
    ),
    # Prąd i moc
    LinkBMSSensorDescription(
        key="current", data_key="current", name="Current",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        precision=1,
    ),
    LinkBMSSensorDescription(
        key="power", data_key="power", name="Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        precision=0,
    ),
    # Ogniwa globalne
    LinkBMSSensorDescription(
        key="cell_min_v", data_key="cell_min_v", name="Cell voltage min",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:battery-minus-outline",
        precision=3,
    ),
    LinkBMSSensorDescription(
        key="cell_max_v", data_key="cell_max_v", name="Cell voltage max",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:battery-plus-outline",
        precision=3,
    ),
    LinkBMSSensorDescription(
        key="cell_dv", data_key="cell_dv", name="Cell voltage delta",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:scale-unbalanced",
        precision=3,
    ),
    # Temperatury
    LinkBMSSensorDescription(
        key="temp_min", data_key="temp_min", name="Temperature min",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        precision=1,
    ),
    LinkBMSSensorDescription(
        key="temp_max", data_key="temp_max", name="Temperature max",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        precision=1,
    ),
    # Energia / pojemność
    LinkBMSSensorDescription(
        key="ah_total", data_key="ah_total", name="Capacity remaining",
        native_unit_of_measurement="Ah",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:battery-heart-variant",
        precision=1,
    ),
    LinkBMSSensorDescription(
        key="ah_in", data_key="ah_in", name="Energy in",
        native_unit_of_measurement="Ah",
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:battery-arrow-up-outline",
        precision=2,
    ),
    LinkBMSSensorDescription(
        key="ah_out", data_key="ah_out", name="Energy out",
        native_unit_of_measurement="Ah",
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:battery-arrow-down-outline",
        precision=2,
    ),
    LinkBMSSensorDescription(
        key="capacity", data_key="capacity", name="Nominal capacity",
        native_unit_of_measurement="Ah",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:battery-outline",
        precision=1,
    ),
    # Statystyki (int)
    LinkBMSSensorDescription(
        key="cycle_count", data_key="cycle_count", name="Cycle count",
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:counter",
        precision=0,
    ),
    LinkBMSSensorDescription(
        key="cell_count_total", data_key="cell_count_total", name="Total cell count",
        icon="mdi:apps",
        precision=0,
    ),
    LinkBMSSensorDescription(
        key="module_count", data_key="module_count", name="Module count",
        icon="mdi:view-grid",
        precision=0,
    ),
    # Statusy (enum)
    LinkBMSSensorDescription(
        key="status", data_key="status", name="Status",
        icon="mdi:information-outline",
        precision=None,
    ),
    LinkBMSSensorDescription(
        key="status_bms1", data_key="status_bms1", name="String 1 status",
        icon="mdi:battery-check-outline",
        precision=None,
    ),
    LinkBMSSensorDescription(
        key="status_bms2", data_key="status_bms2", name="String 2 status",
        icon="mdi:battery-check-outline",
        precision=None,
    ),
    # Limity CAN
    LinkBMSSensorDescription(
        key="charge_current_limit", data_key="charge_current_limit",
        name="Charge current limit (CAN)",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:current-dc",
        precision=1,
    ),
    LinkBMSSensorDescription(
        key="discharge_current_limit", data_key="discharge_current_limit",
        name="Discharge current limit (CAN)",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:current-dc",
        precision=1,
    ),
    LinkBMSSensorDescription(
        key="charge_voltage_limit", data_key="charge_voltage_limit",
        name="Charge voltage limit (CAN)",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        precision=1,
    ),
    LinkBMSSensorDescription(
        key="discharge_voltage_limit", data_key="discharge_voltage_limit",
        name="Discharge voltage limit (CAN)",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        precision=1,
    ),
    # WiFi
    LinkBMSSensorDescription(
        key="wifi_rssi", data_key="wifi_rssi", name="WiFi RSSI",
        native_unit_of_measurement="dBm",
        state_class=SensorStateClass.MEASUREMENT,
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        precision=0,
    ),
)


def _device_info_fields() -> frozenset[str]:
    """Pola, które zna DeviceInfo w tej wersji HA.

    HA 2026.12+: DeviceInfo to dataclass (pola z dataclasses.fields()).
    Starsze HA: DeviceInfo to TypedDict (klucze z __required_keys__/__optional_keys__).
    Odczyt tych atrybutów TypedDict na HA 2026.12+ jest przestarzały — stąd rozgałęzienie.
    """
    if dataclasses.is_dataclass(DeviceInfo):
        return frozenset(f.name for f in dataclasses.fields(DeviceInfo))
    return DeviceInfo.__required_keys__ | DeviceInfo.__optional_keys__


# HA 2026.9+ łączy urządzenie z nadrzędnym przez via_device_id (ID urządzenia w rejestrze);
# via_device=(domena, identyfikator) jest przestarzałe i przestanie działać w HA 2027.8.
# Starsze HA (< 2026.9) znają tylko via_device — wybór po polach DeviceInfo, nie po numerze wersji.
_HAS_VIA_DEVICE_ID = "via_device_id" in _device_info_fields()

# DeviceInfo budujemy zawsze z gotowego słownika argumentów: DeviceInfo(**kwargs).
# Działa tak samo dla TypedDict (stare HA) i dataclass (HA 2026.12+), bez słownikowego
# odczytu/zapisu pól, który w HA 2026.12+ jest przestarzały (koniec w 2027.12).


def system_device_kwargs(entry: ConfigEntry, data: dict) -> dict[str, Any]:
    """Opis urządzenia pakietu — dla DeviceInfo i dla device_registry.async_get_or_create."""
    return {
        "identifiers": {(DOMAIN, entry.entry_id)},
        "name": f"LinkBMS {data.get('id', '')}",
        "manufacturer": DEVICE_MANUFACTURER,
        "model": DEVICE_MODEL,
        "sw_version": _get_manifest_version(),  # wersja integracji z manifest.json
        "hw_version": data.get("fw"),           # firmware BMS
        "configuration_url": f"http://{entry.data.get('host', 'bms.local')}",
    }


def system_device_info(entry: ConfigEntry, data: dict) -> DeviceInfo:
    return DeviceInfo(**system_device_kwargs(entry, data))


def module_device_info(
    entry: ConfigEntry, module_id: str, pack_device_id: str | None = None
) -> DeviceInfo:
    """Urządzenie modułu (slave), podłączone do urządzenia pakietu."""
    kwargs: dict[str, Any] = {
        "identifiers": {(DOMAIN, f"{entry.entry_id}_{module_id}")},
        "name": f"LinkBMS {module_id}",
        "manufacturer": DEVICE_MANUFACTURER,
        "model": DEVICE_MODEL,
    }
    if _HAS_VIA_DEVICE_ID:
        if pack_device_id:
            kwargs["via_device_id"] = pack_device_id
    else:
        kwargs["via_device"] = (DOMAIN, entry.entry_id)
    return DeviceInfo(**kwargs)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: LinkBMSCoordinator = entry.runtime_data
    entities: list[SensorEntity] = []

    # Sensory systemowe
    for desc in SYSTEM_SENSORS:
        entities.append(LinkBMSSystemSensor(coordinator, entry, desc))

    # Sensory per moduł
    for module_id, module_data in coordinator.data["modules"].items():

        # Napięcie modułu — 2 miejsca po przecinku (53.20)
        entities.append(LinkBMSModuleSensor(
            coordinator, entry, module_id,
            key="sv", name="Voltage",
            unit=UnitOfElectricPotential.VOLT,
            device_class=SensorDeviceClass.VOLTAGE,
            icon="mdi:flash",
            precision=2,
        ))
        # dV per moduł — 1 miejsce (mV)
        entities.append(LinkBMSModuleSensor(
            coordinator, entry, module_id,
            key="dv_mv", name="Cell delta voltage",
            unit="mV",
            icon="mdi:scale-unbalanced",
            precision=1,
        ))
        # Prąd balansowania — 1 miejsce
        entities.append(LinkBMSModuleSensor(
            coordinator, entry, module_id,
            key="ic", name="Balance current",
            unit=UnitOfElectricCurrent.AMPERE,
            device_class=SensorDeviceClass.CURRENT,
            icon="mdi:scale-balance",
            precision=1,
        ))

        # Temperatury ogniw pt1–pt3
        for pt_key in module_data["temps_cell"]:
            idx = pt_key.replace("pt", "")
            entities.append(LinkBMSTempSensor(
                coordinator, entry, module_id, pt_key,
                name=f"Cell temperature {idx}", temp_type="cell",
            ))

        # Temperatury slave pt4–pt5
        for pt_key in module_data["temps_slave"]:
            idx = pt_key.replace("pt", "")
            entities.append(LinkBMSTempSensor(
                coordinator, entry, module_id, pt_key,
                name=f"Slave temperature {idx}", temp_type="slave",
            ))

        # Napięcia ogniw cv1–cvN — 3 miejsca po przecinku (3.344)
        for cv_key in module_data["cells"]:
            idx = cv_key.replace("cv", "")
            entities.append(LinkBMSCellSensor(
                coordinator, entry, module_id, cv_key,
                name=f"Cell {idx} voltage",
            ))

    async_add_entities(entities)


# -----------------------------------------------------------------------
# Próg zmiany (histereza) — ogranicza zapis szumu pomiaru do bazy HA.
# Encja zmienia stan dopiero, gdy nowa wartość różni się od pokazywanej
# o WIĘCEJ niż próg z opcji integracji. Próg 0 = każda zmiana.
# -----------------------------------------------------------------------
# Sensory systemowe objęte progiem: klucz → (rodzaj progu, mnożnik jednostki)
_SYSTEM_DEADBAND: dict[str, tuple[str, float]] = {
    "cell_min_v": ("cell", 1.0),   # V
    "cell_max_v": ("cell", 1.0),   # V
    "cell_dv":    ("cell", 1.0),   # V
    "temp_min":   ("temp", 1.0),   # °C
    "temp_max":   ("temp", 1.0),   # °C
    # Stały próg dla encji diagnostycznych (wartość = próg w jednostce encji)
    "voltage":    ("fixed", 0.2),  # V  — napięcie pakietu, szum ±0,1 V
    "vin":        ("fixed", 0.5),  # V  — PDU, szum ±0,1–0,3 V
    "vout":       ("fixed", 0.5),  # V
    "vcc":        ("fixed", 0.3),  # V  — zasilanie 12 V
    "wifi_rssi":  ("fixed", 5.0),  # dBm — wahania ±2–4 dBm
    # Uśrednianie (okno z opcji) + natychmiastowa aktualizacja przy skoku
    "power":      ("average", 300.0),  # W
    "current":    ("average", 1.0),    # A
}

# Sensory systemowe domyślnie wyłączone w NOWYCH instalacjach
# (rzadko potrzebne albo stałe; w istniejących instalacjach stan się nie zmienia).
# Użytkownik włącza je w UI: encja → Ustawienia → Włączona.
_SYSTEM_DISABLED_BY_DEFAULT = {
    "vin", "vout", "vcc", "wifi_rssi",
    "cell_count_total", "module_count", "capacity",
    "ah_in", "ah_out",
    "charge_current_limit", "discharge_current_limit",
    "charge_voltage_limit", "discharge_voltage_limit",
}

# Sensory systemowe w kategorii "Diagnostyka" (strona urządzenia w HA)
_SYSTEM_DIAGNOSTIC = {
    "vin", "vout", "vcc", "wifi_rssi",
    "cycle_count", "cell_count_total", "module_count",
    "capacity", "ah_in", "ah_out",
    "status_bms1", "status_bms2",
    "charge_current_limit", "discharge_current_limit",
    "charge_voltage_limit", "discharge_voltage_limit",
}


class _DeadbandSensor(CoordinatorEntity, SensorEntity):
    """Wspólna logika: wartość z koordynatora przepuszczona przez próg zmiany."""

    _attr_has_entity_name = True
    _deadband_kind: str | None = None   # "cell" | "temp" | "module" | "fixed" | "average" | None
    _deadband_scale: float = 1.0        # mnożnik progu z opcji; "fixed" — sam próg; "average" — skok
    _shown: Any = None
    _shown_attrs: dict[str, Any] | None = None
    # uśrednianie (tylko _deadband_kind == "average")
    _avg_buf: list[float]
    _avg_start: float = 0.0

    def _raw_value(self) -> Any:
        raise NotImplementedError

    def _raw_attrs(self) -> dict[str, Any] | None:
        """Atrybuty zapamiętywane razem z pokazaną wartością (domyślnie brak)."""
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        # Zmieniają się tylko razem ze stanem — nie dokładają zapisów do bazy
        return self._shown_attrs

    def _threshold(self) -> float:
        if self._deadband_kind == "cell":
            return self.coordinator.cell_deadband_v * self._deadband_scale
        if self._deadband_kind == "temp":
            return self.coordinator.temp_deadband_c * self._deadband_scale
        if self._deadband_kind == "module":
            return self.coordinator.module_deadband_v * self._deadband_scale
        if self._deadband_kind == "fixed":
            return self._deadband_scale
        return 0.0

    def _set_shown(self, value: Any) -> None:
        self._shown = value
        self._shown_attrs = self._raw_attrs() if value is not None else None

    def _update_shown(self) -> None:
        raw = self._raw_value()
        if self._deadband_kind == "average":
            self._update_average(raw)
            return
        th = self._threshold()
        if (
            raw is None
            or self._shown is None
            or th <= 0
            or not isinstance(raw, (int, float))
            or abs(raw - self._shown) > th + 1e-9
        ):
            self._set_shown(raw)

    def _update_average(self, raw: Any) -> None:
        """Średnia z okna czasowego; skok większy niż _deadband_scale — od razu.

        Integracja czyta BMS co kilka sekund, ale do HA (i do bazy) trafia średnia
        z okna — szum pomiaru znika, a energia liczona z mocy zostaje zachowana.
        """
        window = self.coordinator.avg_window_s
        now = time.monotonic()
        if raw is None or not isinstance(raw, (int, float)) or window <= 0 or self._shown is None:
            self._set_shown(raw)
            self._avg_buf = []
            self._avg_start = now
            return
        if not hasattr(self, "_avg_buf"):
            self._avg_buf = []
        self._avg_buf.append(float(raw))
        if abs(raw - self._shown) > self._deadband_scale:
            # skok obciążenia — pokaż od razu, nowe okno od tej chwili
            self._set_shown(raw)
            self._avg_buf = []
            self._avg_start = now
        elif now - self._avg_start >= window:
            mean = sum(self._avg_buf) / len(self._avg_buf)
            precision = getattr(self.entity_description, "precision", 1) or 0
            self._set_shown(round(mean) if precision == 0 else round(mean, precision))
            self._avg_buf = []
            self._avg_start = now

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._update_shown()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._update_shown()
        super()._handle_coordinator_update()

    @property
    def native_value(self) -> Any:
        return self._shown


class LinkBMSSystemSensor(_DeadbandSensor):

    def __init__(self, coordinator, entry, description: LinkBMSSensorDescription):
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        if description.precision is not None:
            self._attr_suggested_display_precision = description.precision
        self._attr_device_info = system_device_info(entry, coordinator.data)
        self._deadband_kind, self._deadband_scale = _SYSTEM_DEADBAND.get(
            description.data_key, (None, 1.0)
        )
        if description.key in _SYSTEM_DIAGNOSTIC:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        if description.key in _SYSTEM_DISABLED_BY_DEFAULT:
            self._attr_entity_registry_enabled_default = False

    def _raw_value(self):
        return self.coordinator.data.get(self.entity_description.data_key)

    def _raw_attrs(self):
        # Min/max ogniwa pakietu: które ogniwo (np. "bat1-3 #7")
        if self.entity_description.key == "cell_min_v":
            cell = self.coordinator.data.get("cell_min_location")
        elif self.entity_description.key == "cell_max_v":
            cell = self.coordinator.data.get("cell_max_location")
        else:
            return None
        return {"ogniwo": cell} if cell else None


class LinkBMSModuleSensor(_DeadbandSensor):
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator, entry, module_id, key, name,
                 unit=None, device_class=None, icon=None, precision=1):
        super().__init__(coordinator)
        self._module_id = module_id
        self._key = key
        self._attr_unique_id = f"{entry.entry_id}_{module_id}_{key}"
        self._attr_name = name
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = device_class
        self._attr_icon = icon
        self._attr_suggested_display_precision = precision
        self._attr_device_info = module_device_info(entry, module_id, coordinator.pack_device_id)
        if key == "dv_mv":
            # delta ogniw w module jest w mV — próg ogniw (V) × 1000
            self._deadband_kind, self._deadband_scale = "cell", 1000.0
        elif key == "sv":
            self._deadband_kind = "module"
        if key == "ic":
            # prąd balansowania — rzadko potrzebny, domyślnie wyłączony w nowych instalacjach
            self._attr_entity_registry_enabled_default = False

    def _raw_value(self):
        return self.coordinator.data["modules"].get(self._module_id, {}).get(self._key)


class LinkBMSTempSensor(_DeadbandSensor):
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1
    _deadband_kind = "temp"

    def __init__(self, coordinator, entry, module_id, pt_key, name, temp_type):
        super().__init__(coordinator)
        self._module_id = module_id
        self._pt_key = pt_key
        self._attr_unique_id = f"{entry.entry_id}_{module_id}_{pt_key}"
        self._attr_name = name
        self._attr_icon = "mdi:thermometer" if temp_type == "cell" else "mdi:chip"
        self._attr_device_info = module_device_info(entry, module_id, coordinator.pack_device_id)
        if temp_type == "slave":
            # temperatura płytki slave — diagnostyka, nie stan baterii;
            # domyślnie wyłączona w nowych instalacjach
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
            self._attr_entity_registry_enabled_default = False

    def _raw_value(self):
        module = self.coordinator.data["modules"].get(self._module_id, {})
        all_temps = {**module.get("temps_cell", {}), **module.get("temps_slave", {})}
        return all_temps.get(self._pt_key)


class LinkBMSCellSensor(_DeadbandSensor):
    """Napięcie pojedynczego ogniwa — 3 miejsca po przecinku."""
    _attr_native_unit_of_measurement = UnitOfElectricPotential.VOLT
    _attr_device_class = SensorDeviceClass.VOLTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:battery-outline"
    _attr_suggested_display_precision = 3
    _deadband_kind = "cell"

    def __init__(self, coordinator, entry, module_id, cv_key, name):
        super().__init__(coordinator)
        self._module_id = module_id
        self._cv_key = cv_key
        self._attr_unique_id = f"{entry.entry_id}_{module_id}_{cv_key}"
        self._attr_name = name
        self._attr_device_info = module_device_info(entry, module_id, coordinator.pack_device_id)

    def _raw_value(self):
        return (
            self.coordinator.data["modules"]
            .get(self._module_id, {})
            .get("cells", {})
            .get(self._cv_key)
        )
