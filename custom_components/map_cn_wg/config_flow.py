

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_PROVIDER,
    CONF_UPDATE_BASES,
    CONF_VERSION_URLS,
    CONF_ZOOM,
    DEFAULT_LATITUDE,
    DEFAULT_LONGITUDE,
    DEFAULT_PROVIDER,
    DEFAULT_UPDATE_BASES,
    DEFAULT_VERSION_URLS,
    DEFAULT_ZOOM,
    DOMAIN,
    PROVIDERS,
)

PROVIDER_SELECTOR = selector.SelectSelector(
    selector.SelectSelectorConfig(
        options=list(PROVIDERS),
        mode=selector.SelectSelectorMode.DROPDOWN,
        translation_key=CONF_PROVIDER,
    )
)

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_PROVIDER, default=DEFAULT_PROVIDER): PROVIDER_SELECTOR,
        vol.Optional(CONF_LATITUDE, default=DEFAULT_LATITUDE): vol.Coerce(float),
        vol.Optional(CONF_LONGITUDE, default=DEFAULT_LONGITUDE): vol.Coerce(float),
        vol.Optional(CONF_ZOOM, default=DEFAULT_ZOOM): vol.Coerce(float),
    }
)

def _as_lines(value: object, default: tuple[str, ...]) -> str:
    if isinstance(value, str) and value.strip():
        return value
    if isinstance(value, (list, tuple)) and value:
        return "\n".join(str(item) for item in value)
    return "\n".join(default)

class MapCnConfigFlow(ConfigFlow, domain=DOMAIN):

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        if user_input is None:
            return self.async_show_form(step_id="user", data_schema=STEP_USER_SCHEMA)

        return self.async_create_entry(title="中国地图（冬瓜版）", data=user_input)

    async def async_step_import(self, import_data: dict[str, Any]) -> ConfigFlowResult:
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        data = {**STEP_USER_SCHEMA({}), **import_data}
        return self.async_create_entry(title="中国地图（冬瓜版）", data=data)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return MapCnOptionsFlow()

class MapCnOptionsFlow(OptionsFlow):

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(step_id="init", data_schema=self._schema())

    def _schema(self) -> vol.Schema:
        current = {**self.config_entry.data, **self.config_entry.options}
        provider = current.get(CONF_PROVIDER, DEFAULT_PROVIDER)
        return vol.Schema(
            {
                vol.Required(
                    CONF_PROVIDER,
                    default=provider if provider in PROVIDERS else DEFAULT_PROVIDER,
                ): PROVIDER_SELECTOR,
                vol.Optional(
                    CONF_LATITUDE, default=current.get(CONF_LATITUDE, DEFAULT_LATITUDE)
                ): vol.Coerce(float),
                vol.Optional(
                    CONF_LONGITUDE,
                    default=current.get(CONF_LONGITUDE, DEFAULT_LONGITUDE),
                ): vol.Coerce(float),
                vol.Optional(
                    CONF_ZOOM, default=current.get(CONF_ZOOM, DEFAULT_ZOOM)
                ): vol.Coerce(float),
                vol.Optional(
                    CONF_VERSION_URLS,
                    default=_as_lines(current.get(CONF_VERSION_URLS), DEFAULT_VERSION_URLS),
                ): selector.TextSelector(
                    selector.TextSelectorConfig(multiline=True, type=selector.TextSelectorType.URL)
                ),
                vol.Optional(
                    CONF_UPDATE_BASES,
                    default=_as_lines(current.get(CONF_UPDATE_BASES), DEFAULT_UPDATE_BASES),
                ): selector.TextSelector(
                    selector.TextSelectorConfig(multiline=True, type=selector.TextSelectorType.URL)
                ),
            }
        )
