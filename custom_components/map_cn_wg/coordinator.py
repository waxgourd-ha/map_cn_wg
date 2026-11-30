

from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_VERSION_URLS,
    DEFAULT_VERSION_URLS,
    DOMAIN,
    LEGACY_CONF_VERSION_URL,
    UPDATE_INTERVAL_HOURS,
)

_LOGGER = logging.getLogger(__name__)

SESSION_TIMEOUT = 15

def split_sources(value: object) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [line.strip() for line in value.splitlines() if line.strip()]
    if isinstance(value, (list, tuple)):
        return [str(item).strip() for item in value if str(item).strip()]
    return []

def version_sources(entry: ConfigEntry) -> list[str]:
    configured = (
        split_sources(entry.options.get(CONF_VERSION_URLS))
        or split_sources(entry.data.get(CONF_VERSION_URLS))
        or split_sources(entry.options.get(LEGACY_CONF_VERSION_URL))
        or split_sources(entry.data.get(LEGACY_CONF_VERSION_URL))
    )
    return configured or list(DEFAULT_VERSION_URLS)

class MapCnVersionCoordinator(DataUpdateCoordinator[dict[str, object]]):

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_version",
            update_interval=timedelta(hours=UPDATE_INTERVAL_HOURS),
        )
        self.entry = entry

    @property
    def sources(self) -> list[str]:
        return version_sources(self.entry)

    async def _fetch(self, url: str) -> str:
        session = async_get_clientsession(self.hass)
        async with session.get(url, timeout=SESSION_TIMEOUT) as response:
            if response.status != 200:
                raise UpdateFailed(f"HTTP {response.status}")
            payload = await response.json(content_type=None)
        version = payload.get("version")
        if not isinstance(version, str) or not version:
            raise UpdateFailed("manifest has no version")
        return version

    async def _async_update_data(self) -> dict[str, object]:
        sources = self.sources
        failures: list[str] = []

        for index, url in enumerate(sources):
            try:
                version = await self._fetch(url)
            except Exception as err:
                failures.append(f"{url} -> {err}")
                continue

            if index:
                _LOGGER.warning(
                    "Version source #1 unavailable, using fallback #%d (%s)",
                    index + 1,
                    url,
                )
            _LOGGER.debug("Published version %s from %s", version, url)
            return {"version": version, "index": index, "url": url}

        raise UpdateFailed("no release channel answered: " + "; ".join(failures))
