const SERVERS = __SERVERS__;
const RAW_TILE = __TILE__;
const RAW_DARK_TILE = __DARK_TILE__;
const RAW_OVERLAY = __OVERLAY__;
const OVERLAY_SERVERS = __OVERLAY_SERVERS__;
const SCHEME = __SCHEME__;
const DARK_FILTER = __DARK_FILTER__;

const pick = (list) => list[Math.floor(Math.random() * list.length)];
const absolute = (url) => (url.startsWith("/") ? location.origin + url : url);
const withSrv = (template, servers) =>
  template.includes("{srv}") && servers.length ? template.replace("{srv}", pick(servers)) : template;

const TILE = absolute(withSrv(RAW_TILE, SERVERS));
const DARK_TILE = RAW_DARK_TILE ? absolute(withSrv(RAW_DARK_TILE, SERVERS)) : "";
const OVERLAY = RAW_OVERLAY ? absolute(withSrv(RAW_OVERLAY, OVERLAY_SERVERS)) : "";

const flipY = (z, y) => 2 ** z - 1 - y;

const fill = (template, z, x, y) =>
  template
    .replace("{z}", z)
    .replace("{x}", x)
    .replace("{y}", SCHEME === "tms" ? flipY(z, y) : y);

const buildStyle = (tile, overlay) => {
  const sources = {
    base: { type: "raster", tileSize: 256, maxzoom: 18, scheme: SCHEME, tiles: [tile] },
  };
  const layers = [{ id: "base", type: "raster", source: "base" }];
  if (overlay) {
    sources.labels = { type: "raster", tileSize: 256, maxzoom: 18, scheme: SCHEME, tiles: [overlay] };
    layers.push({ id: "labels", type: "raster", source: "labels" });
  }
  return JSON.stringify({ version: 8, sources, layers });
};

const LIGHT_STYLE = buildStyle(TILE, OVERLAY);
const DARK_STYLE = DARK_TILE ? buildStyle(DARK_TILE, "") : LIGHT_STYLE;

let dark = false;
const currentTile = () => (dark && DARK_TILE ? DARK_TILE : TILE);
const tileUrl = (z, x, y) => fill(currentTile(), z, x, y);

const originalFetch = window.fetch;
window.fetch = (input, init) => {
  const url = new URL(input instanceof Request ? input.url : input, location.href);
  const match = url.pathname.match(/^\/static\/map\/(light|dark)\.json$/);
  if (!match) return originalFetch.call(window, input, init);
  dark = match[1] === "dark";
  const body = dark ? DARK_STYLE : LIGHT_STYLE;
  return Promise.resolve(new Response(body, { headers: { "Content-Type": "application/json" } }));
};

const originalSrc = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, "src");
const seenTiles = new Set();

const tileObserver = new MutationObserver((mutations) => {
  for (const mutation of mutations) for (const node of mutation.addedNodes) {
    const imgs = node instanceof HTMLImageElement ? [node] : node.querySelectorAll?.("img") || [];
    for (const img of imgs) {
      if (!img._cnTile) continue;
      const [z, x, y] = img._cnTile;
      delete img._cnTile;

      const scale = 2 ** Math.max(0, z - 18);
      const level = Math.min(z, 18);
      const srcX = Math.floor(x / scale);
      const srcY = Math.floor(y / scale);
      const url = tileUrl(level, srcX, srcY);

      if (scale > 1) {
        const key = `${srcX},${srcY},18,${z}`;
        if (seenTiles.has(key)) {
          img.style.display = "none";
          continue;
        }
        img._cnTileKey = key;
        seenTiles.add(key);

        const m = img.style.transform.match(/translate3d\(([^,]+),\s*([^,]+),\s*([^)]+)\)/);
        if (m) {
          const tx = parseFloat(m[1]) - (x % scale) * 256;
          const ty = parseFloat(m[2]) - (y % scale) * 256;
          img.style.transform =
            img.style.transform.replace(/translate3d\([^)]+\)/, `translate3d(${tx}px,${ty}px,0)`) + ` scale(${scale})`;
        }
        img.style.width = img.style.height = "256px";
        img.style.backgroundSize = "256px 256px";
        img.style.transformOrigin = "top left";
      }

      img.style.backgroundImage = `url("${url}")`;
      originalSrc.set.call(img, url);
    }
  }

  for (const mutation of mutations) for (const node of mutation.removedNodes) {
    const imgs = node instanceof HTMLImageElement ? [node] : node.querySelectorAll?.("img") || [];
    for (const img of imgs) {
      if (img._cnTileKey) seenTiles.delete(img._cnTileKey);
    }
  }
});

tileObserver.observe(document, { childList: true, subtree: true });

const originalAttachShadow = Element.prototype.attachShadow;
Element.prototype.attachShadow = function (init) {
  const root = originalAttachShadow.call(this, init);
  tileObserver.observe(root, { childList: true, subtree: true });
  if (this.localName === "ha-map") {
    const style = document.createElement("style");
    style.textContent =
      (DARK_FILTER && !DARK_TILE
        ? "#map.dark .maplibregl-canvas{filter:invert(.9) hue-rotate(170deg) brightness(1.5) contrast(1.2) saturate(.3)}"
        : "") + ".leaflet-control-attribution{display:none!important}";
    root.append(style);
  }
  return root;
};

Object.defineProperty(HTMLImageElement.prototype, "src", {
  ...originalSrc,
  set(value) {
    const m = String(value).match(/\/api\/map_tiles\/raster\/(\d+)\/(\d+)\/(\d+)\.png/);
    if (m) {
      this._cnTile = m.slice(1).map(Number);
      value = "data:image/gif;base64,R0lGODlhAQABAAD/ACwAAAAAAQABAAACADs=";
    }
    originalSrc.set.call(this, value);
  },
});
