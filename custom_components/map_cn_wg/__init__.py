

from __future__ import annotations

import hashlib
import json
import logging
import re
from pathlib import Path

import voluptuous as vol
from aiohttp import web

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.typing import ConfigType

from .const import (
    ANCHOR,
    DEFAULT_LATITUDE,
    DEFAULT_LONGITUDE,
    DEFAULT_LOW_SCHEME,
    DEFAULT_LOW_SERVERS,
    DEFAULT_LOW_TILE,
    DEFAULT_PROVIDER,
    DEFAULT_ZOOM,
    DOMAIN,
    LEGACY_PATCH_MARKERS,
    LOADER_MARKER,
    MODULE_URL,
    CONFIG_URL,
    PATCH_MARKER,
    PROVIDER_SPECS,
    PROVIDERS,
    VERSION,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_PROVIDER,
    CONF_ZOOM,
)
from .coordinator import MapCnVersionCoordinator
from .tiles import TILE_BUILDERS

PLATFORMS = ["update"]

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = vol.Schema(
    {

        DOMAIN: vol.Any(
            None,
            vol.Schema(
                {
                    vol.Optional(CONF_PROVIDER, default=DEFAULT_PROVIDER): vol.In(PROVIDERS),
                    vol.Optional(CONF_LATITUDE, default=DEFAULT_LATITUDE): vol.Coerce(float),
                    vol.Optional(CONF_LONGITUDE, default=DEFAULT_LONGITUDE): vol.Coerce(float),
                    vol.Optional(CONF_ZOOM, default=DEFAULT_ZOOM): vol.Coerce(float),
                },
                extra=vol.ALLOW_EXTRA,
            ),
        )
    },
    extra=vol.ALLOW_EXTRA,
)

class MapCnJsView(HomeAssistantView):

    url = MODULE_URL
    name = f"api:{DOMAIN}:map"
    requires_auth = False

    async def get(self, request: web.Request) -> web.Response:
        entry_id = request.app["hass"].data[DOMAIN]["active"]
        return web.Response(
            text=request.app["hass"].data[DOMAIN][entry_id]["js"],
            content_type="application/javascript",
            headers={"Cache-Control": "no-store"},
        )

class MapCnConfigView(HomeAssistantView):

    url = CONFIG_URL
    name = f"api:{DOMAIN}:config"
    requires_auth = False

    async def get(self, request: web.Request) -> web.Response:
        entry_id = request.app["hass"].data[DOMAIN]["active"]
        return web.json_response(
            request.app["hass"].data[DOMAIN][entry_id]["config"],
            headers={"Cache-Control": "no-store"},
        )

class MapCnTileRedirectView(HomeAssistantView):

    url = f"/api/{DOMAIN}/tile/{{provider}}/{{z}}/{{x}}/{{y}}.jpg"
    name = f"api:{DOMAIN}:tile"
    requires_auth = False

    async def get(
        self, request: web.Request, provider: str, z: str, x: str, y: str
    ) -> web.Response:
        builder = TILE_BUILDERS.get(provider)
        if builder is None:
            return web.Response(status=404)
        try:
            return web.HTTPFound(builder(int(z), int(x), int(y)))
        except ValueError:
            return web.Response(status=400)

def _config_payload(options: dict, spec: dict) -> dict:
    return {
        "revision": _revision(options),
        "tile": spec["tile"],
        "servers": list(spec["servers"]),
        "lowTile": spec.get("low_tile", DEFAULT_LOW_TILE),
        "lowServers": list(spec.get("low_servers", DEFAULT_LOW_SERVERS)),
        "lowScheme": spec.get("low_scheme", DEFAULT_LOW_SCHEME),
        "darkTile": spec.get("dark_tile", ""),
        "overlay": spec.get("overlay", ""),
        "scheme": spec["scheme"],
        "darkFilter": spec["dark_filter"],
    }

def _revision(options: dict) -> str:
    raw = json.dumps(options, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:12]

def _build_js(options: dict, config: dict, revision: str) -> str:
    root = Path(__file__).parent / "frontend"
    provider = options.get(CONF_PROVIDER, DEFAULT_PROVIDER)
    if provider not in PROVIDERS:
        _LOGGER.warning("Unknown basemap provider %s, using %s", provider, DEFAULT_PROVIDER)
        provider = DEFAULT_PROVIDER
    spec = PROVIDER_SPECS[provider]

    script = (root / "map.js").read_text(encoding="utf-8")
    for placeholder, value in (
        ("__REVISION__", json.dumps(revision)),
        ("__SERVERS__", json.dumps(spec["servers"])),
        ("__TILE__", json.dumps(spec["tile"])),
        ("__LOW_TILE__", json.dumps(config["lowTile"])),
        ("__LOW_SERVERS__", json.dumps(config["lowServers"])),
        ("__LOW_SCHEME__", json.dumps(config["lowScheme"])),
        ("__DARK_TILE__", json.dumps(spec.get("dark_tile", ""))),
        ("__OVERLAY__", json.dumps(spec.get("overlay", ""))),
        ("__OVERLAY_SERVERS__", json.dumps(spec.get("servers", []) if spec.get("overlay") else [])),
        ("__SCHEME__", json.dumps(spec["scheme"])),
        ("__DARK_FILTER__", "true" if spec["dark_filter"] else "false"),
    ):
        script = script.replace(placeholder, value)

    view = (root / "onboarding-view.js").read_text(encoding="utf-8")
    view = (
        view.replace("__LATITUDE__", str(options.get(CONF_LATITUDE, DEFAULT_LATITUDE)))
        .replace("__LONGITUDE__", str(options.get(CONF_LONGITUDE, DEFAULT_LONGITUDE)))
        .replace("__ZOOM__", str(options.get(CONF_ZOOM, DEFAULT_ZOOM)))
    )
    return f"{script}\n{view}"

def _onboarding_html(html: str) -> tuple[str, bool]:
    block = f'{LOADER_MARKER}<script src="{MODULE_URL}"></script>'
    inline_markers = "|".join(
        re.escape(marker) for marker in (PATCH_MARKER, *LEGACY_PATCH_MARKERS)
    )

    pattern = rf"{re.escape(LOADER_MARKER)}<script[^>]*></script>|<script>(?:{inline_markers}).*?</script>"
    matches = list(re.finditer(pattern, html, re.S))

    patched = html
    for match in reversed(matches):
        patched = patched[: match.start()] + patched[match.end() :]
    return patched.replace(ANCHOR, block + ANCHOR, 1), bool(matches)

def _patch_onboarding() -> None:
    try:
        import hass_frontend
    except ImportError:
        _LOGGER.warning("hass_frontend is unavailable, onboarding map untouched")
        return

    target = Path(hass_frontend.__file__).parent / "onboarding.html"
    try:
        html = target.read_text(encoding="utf-8")
    except OSError as err:
        _LOGGER.warning("Cannot read %s: %s", target, err)
        return

    if ANCHOR not in html:
        _LOGGER.warning("Unexpected %s layout, patch skipped", target.name)
        return

    patched, replaced_existing = _onboarding_html(html)
    if patched == html:
        _disable_precompressed(target)
        return

    if not replaced_existing:
        _backup_once(target, html)

    try:
        target.write_text(patched, encoding="utf-8")
    except OSError as err:
        _LOGGER.warning("Cannot write %s: %s", target, err)
        return
    _LOGGER.info("Onboarding map patched")
    _disable_precompressed(target)

def _backup_once(target: Path, html: str) -> None:
    backup = target.parent / f"{target.name}.orig"
    if backup.exists():
        return
    try:
        backup.write_text(html, encoding="utf-8")
    except OSError as err:
        _LOGGER.warning("Cannot back up %s: %s", target, err)

def _disable_precompressed(target: Path) -> None:
    for suffix in (".gz", ".br"):
        squeezed = target.parent / f"{target.name}{suffix}"
        if not squeezed.exists():
            continue
        try:
            squeezed.rename(target.parent / f"{target.name}{suffix}.disabled")
        except OSError as err:
            _LOGGER.warning("Cannot disable %s: %s", squeezed, err)

async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    if DOMAIN not in config or hass.config_entries.async_entries(DOMAIN):
        return True

    domain_config = config.get(DOMAIN) or {}
    hass.async_create_task(
        hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "import"}, data=dict(domain_config)
        )
    )
    return True

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    options = {**entry.data, **entry.options}
    provider = options.get(CONF_PROVIDER, DEFAULT_PROVIDER)
    spec = PROVIDER_SPECS.get(provider, PROVIDER_SPECS[DEFAULT_PROVIDER])
    config = _config_payload(options, spec)
    script = await hass.async_add_executor_job(
        _build_js, options, config, config["revision"]
    )

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = {
        "js": script,
        "config": config,
        "provider": provider,
    }
    hass.data[DOMAIN]["active"] = entry.entry_id

    if not hass.data[DOMAIN].get("view"):
        hass.http.register_view(MapCnJsView())
        hass.http.register_view(MapCnConfigView())
        hass.http.register_view(MapCnTileRedirectView())
        hass.data[DOMAIN]["view"] = True

    add_extra_js_url(hass, f"{MODULE_URL}?v={VERSION}")
    await hass.async_add_executor_job(_patch_onboarding)

    coordinator = MapCnVersionCoordinator(hass, entry)

    await coordinator.async_refresh()
    hass.data[DOMAIN][entry.entry_id]["coordinator"] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        if hass.data[DOMAIN].get("active") == entry.entry_id:
            hass.data[DOMAIN].pop("active", None)
    return unloaded
