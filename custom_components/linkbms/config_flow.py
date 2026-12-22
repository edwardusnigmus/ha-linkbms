"""Config flow i Options flow dla LinkBMS."""
from __future__ import annotations

import aiohttp
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_SCAN_INTERVAL
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
)

from .const import (
    CONF_AVG_WINDOW,
    CONF_CELL_DEADBAND,
    CONF_CELL_HISTORY_DAYS,
    CONF_MODULE_HISTORY_DAYS,
    CONF_MODULE_DEADBAND,
    CONF_TEMP_DEADBAND,
    DEFAULT_AVG_WINDOW,
    DEFAULT_CELL_DEADBAND,
    DEFAULT_CELL_HISTORY_DAYS,
    DEFAULT_MODULE_HISTORY_DAYS,
    DEFAULT_MODULE_DEADBAND,
    DEFAULT_HOST,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TEMP_DEADBAND,
    DOMAIN,
    URL_DATA,
)

SCAN_INTERVAL_MIN = 1
SCAN_INTERVAL_MAX = 30


class CannotConnect(Exception):
    """BMS nie odpowiada lub zwraca błąd."""


async def _async_get_device_id(hass, host: str) -> str:
    """Odpytaj /data.json i zwróć ID urządzenia (pole 'id')."""
    session = async_get_clientsession(hass)
    try:
        async with session.get(
            f"http://{host}{URL_DATA}", timeout=aiohttp.ClientTimeout(total=10)
        ) as resp:
            if resp.status != 200:
                raise CannotConnect
            data = await resp.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise CannotConnect from err
    if not isinstance(data, dict):
        raise CannotConnect
    return str(data.get("id") or host)


class LinkBMSConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Dodawanie integracji przez UI."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            try:
                device_id = await _async_get_device_id(self.hass, host)
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                errors["base"] = "unknown"
            else:
                # Poza try — AbortFlow nie może być złapany jako "unknown"
                await self.async_set_unique_id(device_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"LinkBMS {device_id}",
                    data={
                        CONF_HOST: host,
                        CONF_SCAN_INTERVAL: user_input.get(
                            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
                        ),
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=DEFAULT_HOST): str,
                vol.Optional(
                    CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL
                ): vol.All(int, vol.Range(min=SCAN_INTERVAL_MIN, max=SCAN_INTERVAL_MAX)),
            }
        )
        return self.async_show_form(
            step_id="user", data_schema=schema, errors=errors
        )

    async def async_step_reconfigure(self, user_input=None):
        """Zmiana adresu BMS bez usuwania integracji (encje i historia zostają)."""
        entry = self._get_reconfigure_entry()
        errors = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            try:
                device_id = await _async_get_device_id(self.hass, host)
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                errors["base"] = "unknown"
            else:
                # Pod nowym adresem musi być ten sam BMS
                await self.async_set_unique_id(device_id)
                self._abort_if_unique_id_mismatch(reason="wrong_device")
                changed = self.hass.config_entries.async_update_entry(
                    entry, data={**entry.data, CONF_HOST: host}
                )
                # Działającą integrację przeładowuje jej listener (__init__.py).
                # Tu tylko wtedy, gdy listenera nie ma, bo integracja nie wstała
                # (np. stary adres nie odpowiada), albo adres się nie zmienił.
                if not (changed and entry.update_listeners):
                    self.hass.config_entries.async_schedule_reload(entry.entry_id)
                return self.async_abort(reason="reconfigure_successful")

        schema = vol.Schema(
            {vol.Required(CONF_HOST, default=entry.data.get(CONF_HOST, DEFAULT_HOST)): str}
        )
        return self.async_show_form(
            step_id="reconfigure", data_schema=schema, errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return LinkBMSOptionsFlow(config_entry)


class LinkBMSOptionsFlow(config_entries.OptionsFlow):
    """Zmiana opcji integracji (np. interwał) bez reinstalacji."""

    def __init__(self, config_entry):
        self._entry = config_entry

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        opts = self._entry.options
        current_interval = opts.get(
            CONF_SCAN_INTERVAL,
            self._entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        )

        schema = vol.Schema(
            {
                vol.Optional(CONF_SCAN_INTERVAL, default=current_interval): vol.All(
                    int, vol.Range(min=SCAN_INTERVAL_MIN, max=SCAN_INTERVAL_MAX)
                ),
                vol.Optional(
                    CONF_AVG_WINDOW,
                    default=opts.get(CONF_AVG_WINDOW, DEFAULT_AVG_WINDOW),
                ): NumberSelector(NumberSelectorConfig(
                    min=0, max=120, step=1, unit_of_measurement="s",
                    mode=NumberSelectorMode.BOX,
                )),
                vol.Optional(
                    CONF_CELL_DEADBAND,
                    default=opts.get(CONF_CELL_DEADBAND, DEFAULT_CELL_DEADBAND),
                ): NumberSelector(NumberSelectorConfig(
                    min=0, max=10, step=1, unit_of_measurement="mV",
                    mode=NumberSelectorMode.BOX,
                )),
                vol.Optional(
                    CONF_MODULE_DEADBAND,
                    default=opts.get(CONF_MODULE_DEADBAND, DEFAULT_MODULE_DEADBAND),
                ): NumberSelector(NumberSelectorConfig(
                    min=0, max=1, step=0.01, unit_of_measurement="V",
                    mode=NumberSelectorMode.BOX,
                )),
                vol.Optional(
                    CONF_TEMP_DEADBAND,
                    default=opts.get(CONF_TEMP_DEADBAND, DEFAULT_TEMP_DEADBAND),
                ): NumberSelector(NumberSelectorConfig(
                    min=0, max=2, step=0.1, unit_of_measurement="°C",
                    mode=NumberSelectorMode.BOX,
                )),
                vol.Optional(
                    CONF_CELL_HISTORY_DAYS,
                    default=opts.get(CONF_CELL_HISTORY_DAYS, DEFAULT_CELL_HISTORY_DAYS),
                ): NumberSelector(NumberSelectorConfig(
                    min=0, max=30, step=1, unit_of_measurement="d",
                    mode=NumberSelectorMode.BOX,
                )),
                vol.Optional(
                    CONF_MODULE_HISTORY_DAYS,
                    default=opts.get(CONF_MODULE_HISTORY_DAYS, DEFAULT_MODULE_HISTORY_DAYS),
                ): NumberSelector(NumberSelectorConfig(
                    min=0, max=30, step=1, unit_of_measurement="d",
                    mode=NumberSelectorMode.BOX,
                )),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
