const SERVERS = __SERVERS__;
const RAW_TILE = __TILE__;
const RAW_LOW_TILE = __LOW_TILE__;
const LOW_SERVERS = __LOW_SERVERS__;
const LOW_SCHEME = __LOW_SCHEME__;
const RAW_DARK_TILE = __DARK_TILE__;
const RAW_OVERLAY = __OVERLAY__;
const OVERLAY_SERVERS = __OVERLAY_SERVERS__;
const SCHEME = __SCHEME__;
const DARK_FILTER = __DARK_FILTER__;
const REVISION = __REVISION__;

const pick = (list) => list[Math.floor(Math.random() * list.length)];
const absolute = (url) => (url.startsWith("/") ? location.origin + url : url);
const withSrv = (template, servers) =>
  template.includes("{srv}") && servers.length ? template.replace("{srv}", pick(servers)) : template;
const expand = (template, servers) => (template ? absolute(withSrv(template, servers)) : "");

const CFG = {
  revision: REVISION,
  scheme: SCHEME,
  lowScheme: LOW_SCHEME,
  darkFilter: DARK_FILTER,
  tile: expand(RAW_TILE, SERVERS),
  lowTile: expand(RAW_LOW_TILE, LOW_SERVERS),
  darkTile: expand(RAW_DARK_TILE, SERVERS),
  overlay: expand(RAW_OVERLAY, OVERLAY_SERVERS),
};

const flipY = (z, y) => 2 ** z - 1 - y;

const fill = (template, z, x, y) =>
  template
    .replace("{z}", z)
    .replace("{x}", x)
    .replace("{y}", CFG.scheme === "tms" ? flipY(z, y) : y);

const BASE_MIN_ZOOM = 3;
const LOW_MAX_ZOOM = 2;

const buildStyle = (cfg, tile, overlay) => {
  const sources = {};
  const layers = [];
  if (cfg.lowTile) {
    sources.world = {
      type: "raster",
      tileSize: 256,
      minzoom: 0,
      maxzoom: LOW_MAX_ZOOM,
      scheme: cfg.lowScheme,
      tiles: [cfg.lowTile],
    };
    layers.push({ id: "world", type: "raster", source: "world" });
  }
  sources.base = {
    type: "raster",
    tileSize: 256,
    minzoom: BASE_MIN_ZOOM,
    maxzoom: 18,
    scheme: cfg.scheme,
    tiles: [tile],
  };
  layers.push({ id: "base", type: "raster", source: "base" });
  if (overlay) {
    sources.labels = {
      type: "raster",
      tileSize: 256,
      minzoom: BASE_MIN_ZOOM,
      maxzoom: 18,
      scheme: cfg.scheme,
      tiles: [overlay],
    };
    layers.push({ id: "labels", type: "raster", source: "labels" });
  }
  return JSON.stringify({ version: 8, sources, layers });
};

const makeStyles = (cfg) => ({
  light: buildStyle(cfg, cfg.tile, cfg.overlay),
  dark: cfg.darkTile ? buildStyle(cfg, cfg.darkTile, "") : buildStyle(cfg, cfg.tile, cfg.overlay),
});

let styles = makeStyles(CFG);

let dark = false;
const currentTile = () => (dark && CFG.darkTile ? CFG.darkTile : CFG.tile);
const tileUrl = (z, x, y) => fill(currentTile(), z, x, y);

const originalFetch = window.fetch;
window.fetch = (input, init) => {
  const url = new URL(input instanceof Request ? input.url : input, location.href);
  const match = url.pathname.match(/^\/static\/map\/(light|dark)\.json$/);
  if (!match) return originalFetch.call(window, input, init);
  dark = match[1] === "dark";
  const body = dark ? styles.dark : styles.light;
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

const filterCss = () =>
  (CFG.darkFilter && !CFG.darkTile
    ? "#map.dark .maplibregl-canvas{filter:invert(.9) hue-rotate(170deg) brightness(1.5) contrast(1.2) saturate(.3)}"
    : "") + ".leaflet-control-attribution{display:none!important}";

const filterStyles = new Set();
const applyFilter = () => {
  for (const style of filterStyles) style.textContent = filterCss();
};

const originalAttachShadow = Element.prototype.attachShadow;
Element.prototype.attachShadow = function (init) {
  const root = originalAttachShadow.call(this, init);
  tileObserver.observe(root, { childList: true, subtree: true });
  if (this.localName === "ha-map") {
    const style = document.createElement("style");
    style.textContent = filterCss();
    filterStyles.add(style);
    root.append(style);
  }
  return root;
};

const findMaps = () => {
  const maps = [];
  const visit = (root) => {
    for (const el of root.querySelectorAll("ha-map")) {
      const map = el._engine && el._engine._map;
      if (map) maps.push(map);
    }
    for (const el of root.querySelectorAll("*")) if (el.shadowRoot) visit(el.shadowRoot);
  };
  visit(document);
  return maps;
};

const syncConfig = async () => {
  try {
    const resp = await originalFetch.call(window, "/api/map_cn_wg/config.json", {
      cache: "no-store",
    });
    if (!resp.ok) return;
    const next = await resp.json();
    if (!next || next.revision === CFG.revision) return;
    CFG.revision = next.revision;
    CFG.scheme = next.scheme;
    CFG.lowScheme = next.lowScheme;
    CFG.darkFilter = next.darkFilter;
    CFG.tile = expand(next.tile, next.servers);
    CFG.lowTile = expand(next.lowTile, next.lowServers);
    CFG.darkTile = expand(next.darkTile, next.servers);
    CFG.overlay = expand(next.overlay, next.servers);
    styles = makeStyles(CFG);
    applyFilter();
    for (const map of findMaps()) {
      try {
        map.setStyle(dark ? styles.dark : styles.light);
      } catch (err) {

      }
    }
  } catch (err) {

  }
};

setInterval(syncConfig, 15000);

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
