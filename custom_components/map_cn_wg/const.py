

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

DOMAIN: Final = "map_cn_wg"

VERSION: Final = json.loads(
    (Path(__file__).parent / "manifest.json").read_text(encoding="utf-8")
)["version"]

CONF_PROVIDER: Final = "provider"
CONF_LATITUDE: Final = "onboarding_latitude"
CONF_LONGITUDE: Final = "onboarding_longitude"
CONF_ZOOM: Final = "onboarding_zoom"
CONF_UPDATE_BASES: Final = "update_base_urls"
CONF_VERSION_URLS: Final = "version_urls"

LEGACY_CONF_UPDATE_URL: Final = "update_base_url"
LEGACY_CONF_VERSION_URL: Final = "version_url"

PROVIDER_SPECS: Final = {
    "gaode": {
        "tile": "https://webrd0{srv}.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}",

        "low_tile": "https://webrd0{srv}.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=7&x={x}&y={y}&z={z}",
        "servers": ["1", "2", "3", "4"],
        "scheme": "xyz",
        "dark_filter": True,
    },    "gaode_satellite": {
        "tile": "https://webst0{srv}.is.autonavi.com/appmaptile?style=6&x={x}&y={y}&z={z}",
        "overlay": "https://webst0{srv}.is.autonavi.com/appmaptile?style=8&x={x}&y={y}&z={z}",
        "servers": ["1", "2", "3", "4"],
        "scheme": "xyz",
        "dark_filter": False,
    },
    "tencent": {

        "tile": "https://rt{srv}.map.gtimg.com/tile?z={z}&x={x}&y={y}&type=vector&styleid=0",
        "dark_tile": "https://rt{srv}.map.gtimg.com/tile?z={z}&x={x}&y={y}&type=vector&styleid=4",
        "servers": ["0", "1", "2", "3"],
        "scheme": "tms",
        "dark_filter": False,
    },

    "tencent_satellite": {
        "tile": f"/api/{DOMAIN}/tile/tencent_satellite/{{z}}/{{x}}/{{y}}.jpg",
        "servers": ["0"],
        "scheme": "xyz",
        "dark_filter": False,
    },
}
PROVIDERS: Final = tuple(PROVIDER_SPECS)
DEFAULT_PROVIDER: Final = "gaode"

DEFAULT_LOW_TILE: Final = (
    "https://webrd0{srv}.is.autonavi.com/appmaptile"
    "?lang=zh_cn&size=1&scale=1&style=7&x={x}&y={y}&z={z}"
)
DEFAULT_LOW_SERVERS: Final = ("1", "2", "3", "4")
DEFAULT_LOW_SCHEME: Final = "xyz"

TENCENT_SATELLITE_URL: Final = "https://p{srv}.map.gtimg.com/sateTiles/{z}/{xq}/{yq}/{xt}_{yt}.jpg"
TENCENT_SATELLITE_SERVERS: Final = ("0", "1", "2", "3")

MODULE_URL: Final = f"/api/{DOMAIN}/map.js"

CONFIG_URL: Final = f"/api/{DOMAIN}/config.json"
PATCH_MARKER: Final = f"/* {DOMAIN}:onboarding */"

LOADER_MARKER: Final = f"<!-- {DOMAIN}:onboarding-loader -->"

LEGACY_PATCH_MARKERS: Final = ("/* map_cn:onboarding */",)
ANCHOR: Final = "<script>function _ls(d,e)"

DEFAULT_LATITUDE: Final = 29.2
DEFAULT_LONGITUDE: Final = 110.2
DEFAULT_ZOOM: Final = 1.6

DEFAULT_VERSION_URLS: Final = (
    "https://raw.gitcode.com/wgihaos/map_cn_wg/raw/main/custom_components/map_cn_wg/manifest.json",
    "https://raw.githubusercontent.com/waxgourd-ha/map_cn_wg/main/custom_components/map_cn_wg/manifest.json",
)
DEFAULT_UPDATE_BASES: Final = (
    "http://ota.wghaos.com/wgi/map_cn_wg",
    "https://github.com/waxgourd-ha/map_cn_wg/releases/download/v{version}",
)

TEMP_PATH: Final = "/tmp"
INSTALL_PATH: Final = f"/config/custom_components/{DOMAIN}"

UPDATE_INTERVAL_HOURS: Final = 6
