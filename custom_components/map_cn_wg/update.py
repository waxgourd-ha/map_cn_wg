

from __future__ import annotations

import logging
import os
from typing import Any

from homeassistant.components.update import (
    UpdateDeviceClass,
    UpdateEntity,
    UpdateEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_UPDATE_BASES,
    DEFAULT_UPDATE_BASES,
    DOMAIN,
    INSTALL_PATH,
    LEGACY_CONF_UPDATE_URL,
    TEMP_PATH,
)
from .coordinator import MapCnVersionCoordinator, split_sources
from .file_helpers import (
    copytree,
    format_url,
    read_version,
    remove_path,
    safe_extract,
    sha256_file,
)

_LOGGER = logging.getLogger(__name__)

DEVICE_NAME = "中国地图（冬瓜版）"
DEVICE_IDENTIFIER = "map_cn_wg_release"
MARKETPLACE_STORE = "marketplace.repositories"
UPDATE_UNIQUE_ID = f"{DOMAIN}_update"

def _installed_version() -> str | None:
    return read_version(os.path.join(INSTALL_PATH, "manifest.json"))

async def _marketplace_manages(hass: HomeAssistant) -> bool:
    try:
        store: Store = Store(hass, 1, MARKETPLACE_STORE)
        data = await store.async_load()
    except Exception:
        return False
    if not isinstance(data, dict):
        return False
    for record in data.values():
        if isinstance(record, dict) and record.get("installed") is True:
            if record.get("domain") == DOMAIN:
                return True
    return False

def _drop_own_entity(hass: HomeAssistant, entry: ConfigEntry) -> None:
    from homeassistant.helpers import entity_registry as er

    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("update", DOMAIN, UPDATE_UNIQUE_ID)
    if entity_id:
        registry.async_remove(entity_id)

async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    if await _marketplace_manages(hass):
        _LOGGER.info(
            "中国地图（冬瓜版）由 Marketplace 管理，跳过自建更新实体以免出现两个更新入口"
        )
        _drop_own_entity(hass, entry)
        return

    coordinator: MapCnVersionCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]

    installed = await hass.async_add_executor_job(_installed_version)
    async_add_entities([MapCnUpdateEntity(coordinator, entry, installed)])

class MapCnUpdateEntity(CoordinatorEntity[MapCnVersionCoordinator], UpdateEntity):

    _attr_has_entity_name = True
    _attr_name = None
    _attr_device_class = UpdateDeviceClass.FIRMWARE
    _attr_supported_features = (
        UpdateEntityFeature.INSTALL
        | UpdateEntityFeature.PROGRESS
        | UpdateEntityFeature.SPECIFIC_VERSION
    )

    def __init__(
        self,
        coordinator: MapCnVersionCoordinator,
        entry: ConfigEntry,
        installed_version: str | None,
    ) -> None:
        super().__init__(coordinator)
        self.entry = entry
        self._attr_unique_id = UPDATE_UNIQUE_ID
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, DEVICE_IDENTIFIER)},
            name=DEVICE_NAME,
            manufacturer="WaxGourd",
            model="中国地图（冬瓜版）",
        )
        self._attr_installed_version = installed_version

    @property
    def update_bases(self) -> list[str]:
        configured = (
            split_sources(self.entry.options.get(CONF_UPDATE_BASES))
            or split_sources(self.entry.data.get(CONF_UPDATE_BASES))
            or split_sources(self.entry.options.get(LEGACY_CONF_UPDATE_URL))
            or split_sources(self.entry.data.get(LEGACY_CONF_UPDATE_URL))
        )
        return [base.rstrip("/") for base in (configured or list(DEFAULT_UPDATE_BASES))]

    @property
    def preferred_index(self) -> int:
        data = self.coordinator.data or {}
        index = data.get("index")
        return index if isinstance(index, int) else 0

    @property
    def latest_version(self) -> str | None:
        version = (self.coordinator.data or {}).get("version")
        return version if isinstance(version, str) else None

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success

    async def async_install(
        self, version: str | None, backup: bool, **kwargs: Any
    ) -> None:
        target_version = version or self.latest_version
        if not target_version:
            raise HomeAssistantError("no release version is known")

        archive = f"{DOMAIN}-{target_version}.zip"
        archive_path = os.path.join(TEMP_PATH, archive)
        work_dir = os.path.join(TEMP_PATH, f"{DOMAIN}-{target_version}")
        source_path = os.path.join(work_dir, "custom_components", DOMAIN)
        backup_path = os.path.join(TEMP_PATH, f"{DOMAIN}-backup")

        self._attr_in_progress = 5
        self.async_write_ha_state()

        try:
            await self._download_any(target_version, archive_path)

            self._attr_in_progress = 40
            self.async_write_ha_state()

            await self.hass.async_add_executor_job(remove_path, work_dir)
            await self.hass.async_add_executor_job(safe_extract, archive_path, work_dir)

            if not await self.hass.async_add_executor_job(os.path.isdir, source_path):
                raise HomeAssistantError(f"archive has no custom_components/{DOMAIN}")

            self._attr_in_progress = 70
            self.async_write_ha_state()

            await self.hass.async_add_executor_job(remove_path, backup_path)
            try:
                await self.hass.async_add_executor_job(copytree, INSTALL_PATH, backup_path)
            except OSError:
                _LOGGER.warning("No current install to back up at %s", INSTALL_PATH)

            try:
                await self.hass.async_add_executor_job(remove_path, INSTALL_PATH)
                await self.hass.async_add_executor_job(copytree, source_path, INSTALL_PATH)
            except OSError as err:
                _LOGGER.error("Install failed, rolling back: %s", err)
                await self.hass.async_add_executor_job(remove_path, INSTALL_PATH)
                if await self.hass.async_add_executor_job(os.path.isdir, backup_path):
                    await self.hass.async_add_executor_job(
                        copytree, backup_path, INSTALL_PATH
                    )
                raise HomeAssistantError(f"install failed, rolled back: {err}") from err

            self._attr_in_progress = 90
            self.async_write_ha_state()

            self._attr_installed_version = target_version
            self._attr_latest_version = target_version
            _LOGGER.info("中国地图（冬瓜版）已更新到 %s", target_version)
        finally:
            await self.hass.async_add_executor_job(remove_path, archive_path)
            await self.hass.async_add_executor_job(remove_path, work_dir)
            await self.hass.async_add_executor_job(remove_path, backup_path)
            self._attr_in_progress = False
            self.async_write_ha_state()

        await self.hass.services.async_call("homeassistant", "restart", blocking=False)

    async def _download_any(self, version: str, path: str) -> None:
        bases = self.update_bases
        start = self.preferred_index % len(bases) if bases else 0
        archive = os.path.basename(path)
        failures: list[str] = []

        for offset in range(len(bases)):
            base = bases[(start + offset) % len(bases)]
            url = format_url(base, version, archive)
            try:
                await self._download(url, path)
            except HomeAssistantError as err:
                failures.append(f"{url} -> {err}")
                if offset:
                    _LOGGER.debug("Archive source #%d failed: %s", offset + 1, err)
                continue

            if offset:
                _LOGGER.warning("Archive mirror #1 unavailable, used #%d (%s)", offset + 1, url)
            return

        raise HomeAssistantError("no archive source answered: " + "; ".join(failures))

    async def _download(self, url: str, path: str) -> None:
        from homeassistant.helpers.aiohttp_client import async_get_clientsession

        session = async_get_clientsession(self.hass)
        try:
            async with session.get(url, timeout=120) as response:
                if response.status != 200:
                    raise HomeAssistantError(
                        f"download failed: {response.status} for {url}"
                    )
                payload = await response.read()
        except HomeAssistantError:
            raise
        except Exception as err:
            raise HomeAssistantError(f"download failed: {err}") from err

        await self.hass.async_add_executor_job(_write_bytes, path, payload)

        checksum = await self._fetch_checksum(url)
        if checksum:
            actual = await self.hass.async_add_executor_job(sha256_file, path)
            if actual != checksum:
                await self.hass.async_add_executor_job(remove_path, path)
                raise HomeAssistantError("checksum mismatch, archive rejected")

    async def _fetch_checksum(self, url: str) -> str | None:
        from homeassistant.helpers.aiohttp_client import async_get_clientsession

        session = async_get_clientsession(self.hass)
        try:
            async with session.get(f"{url}.sha256", timeout=15) as response:
                if response.status != 200:
                    return None
                body = (await response.text()).strip()
        except Exception:
            return None
        token = body.split()[0] if body else ""
        return token.lower() if len(token) == 64 else None

def _write_bytes(path: str, payload: bytes) -> None:
    with open(path, "wb") as handle:
        handle.write(payload)

