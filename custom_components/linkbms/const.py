DOMAIN = "linkbms"

# Opis urządzeń w rejestrze HA (Ustawienia → Urządzenia)
DEVICE_MANUFACTURER = "ENIGMA"
DEVICE_MODEL = "LinkBMS HA Integration"
DEFAULT_HOST = "bms.local"
DEFAULT_SCAN_INTERVAL = 10
DEFAULT_TIMEOUT = 15

# Próg zmiany (histereza) — zmiany mniejsze lub równe progowi nie trafiają do HA
CONF_CELL_DEADBAND = "cell_deadband_mv"   # mV
CONF_TEMP_DEADBAND = "temp_deadband_c"    # °C
CONF_MODULE_DEADBAND = "module_deadband_v"  # V
# Szum ±1 mV wokół powoli zmieniającego się napięcia daje wahania o 2 mV —
# dopiero próg 2 mV je usuwa.
DEFAULT_CELL_DEADBAND = 2                 # mV
DEFAULT_TEMP_DEADBAND = 0.1               # °C — wycina szum ±0,1 °C
DEFAULT_MODULE_DEADBAND = 0.05            # V — wycina szum napięcia modułu

# Moc i prąd: średnia z okna zamiast każdego odczytu (skok > 300 W / 1 A — od razu)
CONF_AVG_WINDOW = "avg_window_s"
DEFAULT_AVG_WINDOW = 30                   # s, 0 = każdy odczyt

# Krótsza historia szczegółowych encji (dni), 0 = jak cała baza HA
CONF_CELL_HISTORY_DAYS = "cell_history_days"
CONF_MODULE_HISTORY_DAYS = "module_history_days"
DEFAULT_CELL_HISTORY_DAYS = 1
DEFAULT_MODULE_HISTORY_DAYS = 0
CONFIG_POLL_INTERVAL = 60  # sekundy — jak często odpytywać /config.json

URL_DATA = "/data.json"
URL_CONFIG = "/config.json"
URL_CONFIG_POST = "/config"

CELL_ACTIVE_THRESHOLD = 0.5

CONFIG_FIELDS = {
    "chargeV": {
        "name": "Cell charge disable voltage (SOC 100%)",
        "min": 3.0, "max": 4.25, "step": 0.01,
        "unit": "V", "icon": "mdi:battery-charging-high",
    },
    "chargeVen": {
        "name": "Cell charge enable voltage",
        "min": 3.0, "max": 4.25, "step": 0.01,
        "unit": "V", "icon": "mdi:battery-charging",
    },
    "dischV": {
        "name": "Cell discharge disable voltage (SOC 0%)",
        "min": 2.2, "max": 4.2, "step": 0.01,
        "unit": "V", "icon": "mdi:battery-alert",
    },
    "dischVen": {
        "name": "Cell discharge enable voltage",
        "min": 2.2, "max": 4.2, "step": 0.01,
        "unit": "V", "icon": "mdi:battery-low",
    },
    "chargeCurr": {
        "name": "Max charge current",
        "min": 0.0, "max": 50.0, "step": 0.1,
        "unit": "A", "icon": "mdi:current-dc",
    },
    "dischCurr": {
        "name": "Max discharge current",
        "min": 0.0, "max": 50.0, "step": 0.1,
        "unit": "A", "icon": "mdi:current-dc",
    },
    "OCP": {
        "name": "Overcurrent protection",
        "min": 0.0, "max": 60.0, "step": 0.1,
        "unit": "A", "icon": "mdi:flash-alert",
    },
    "Bstart": {
        "name": "Balance start cell voltage",
        "min": 2.0, "max": 4.5, "step": 0.01,
        "unit": "V", "icon": "mdi:scale-balance",
    },
    "dVB": {
        "name": "Balance cell voltage difference",
        "min": 0.005, "max": 4.5, "step": 0.001,
        "unit": "V", "icon": "mdi:scale-unbalanced",
    },
}
