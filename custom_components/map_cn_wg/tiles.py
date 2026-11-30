

from __future__ import annotations

import random

from .const import TENCENT_SATELLITE_URL, TENCENT_SATELLITE_SERVERS

def tencent_satellite_url(z: int, x: int, y: int) -> str:
    flipped = (1 << z) - 1 - y
    return TENCENT_SATELLITE_URL.format(
        srv=random.choice(TENCENT_SATELLITE_SERVERS),
        z=z,
        xq=x >> 4,
        yq=flipped >> 4,
        xt=x,
        yt=flipped,
    )

TILE_BUILDERS = {
    "tencent_satellite": tencent_satellite_url,
}
