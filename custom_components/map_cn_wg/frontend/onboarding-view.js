(function () {
  if (!location.pathname.includes("onboarding")) return;

  const LATITUDE = __LATITUDE__;
  const LONGITUDE = __LONGITUDE__;
  const ZOOM = __ZOOM__;
  const FALLBACK = { latitude: LATITUDE, longitude: LONGITUDE };

  const COMPONENT_ZOOM = ZOOM + 1;

  const findDescriptor = (ctor, key) => {
    for (let proto = ctor.prototype; proto; proto = Object.getPrototypeOf(proto)) {
      const descriptor = Object.getOwnPropertyDescriptor(proto, key);
      if (descriptor) return descriptor;
    }
    return null;
  };

  const HA_DEFAULT = { latitude: 52.3731339, longitude: 4.8903147 };
  const isUnset = (value) =>
    value.latitude == null ||
    value.longitude == null ||
    (Math.abs(value.latitude) < 1e-6 && Math.abs(value.longitude) < 1e-6) ||
    (Math.abs(value.latitude - HA_DEFAULT.latitude) < 1e-4 &&
      Math.abs(value.longitude - HA_DEFAULT.longitude) < 1e-4);

  const patchConfig = (ctor) => {
    const base = findDescriptor(ctor, "_config");
    if (!base || base.__mapCn) return;
    const descriptor = {
      ...base,
      get() {
        const value = base.get ? base.get.call(this) : this.__mapCnConfig;
        if (value == null) return FALLBACK;
        if (!isUnset(value)) return value;
        if (this.__mapCnSource !== value) {
          this.__mapCnSource = value;
          this.__mapCnView = { ...value, latitude: LATITUDE, longitude: LONGITUDE };
        }
        return this.__mapCnView;
      },
      set(value) {
        if (base.set) base.set.call(this, value);
        else this.__mapCnConfig = value;
      },
    };
    descriptor.__mapCn = true;
    Object.defineProperty(ctor.prototype, "_config", descriptor);
  };

  const isUnsetLocation = (loc) =>
    !Array.isArray(loc) ||
    loc.length < 2 ||
    loc[0] == null ||
    loc[1] == null ||
    (Math.abs(loc[0]) < 1e-6 && Math.abs(loc[1]) < 1e-6) ||
    (Math.abs(loc[0] - HA_DEFAULT.latitude) < 1e-4 &&
      Math.abs(loc[1] - HA_DEFAULT.longitude) < 1e-4);

  const patchMarkers = (ctor) => {
    const base = findDescriptor(ctor, "editableLocations");
    if (!base || base.__mapCn) return;
    const descriptor = {
      ...base,
      get() {
        const list = base.get ? base.get.call(this) : this.__mapCnLocations;
        if (!Array.isArray(list)) return list;
        if (this.__mapCnLocSource !== list) {
          this.__mapCnLocSource = list;
          this.__mapCnLocView = list.map((entry) =>
            entry && isUnsetLocation(entry.location)
              ? { ...entry, location: [LATITUDE, LONGITUDE] }
              : entry
          );
        }
        return this.__mapCnLocView;
      },
      set(value) {
        if (base.set) base.set.call(this, value);
        else this.__mapCnLocations = value;
      },
    };
    descriptor.__mapCn = true;
    Object.defineProperty(ctor.prototype, "editableLocations", descriptor);
  };

  const centerOnce = (el) => {
    if (el.__mapCnCentered) return;
    const map = el._engine && el._engine._map;
    if (!map || typeof map.jumpTo !== "function") return;
    el.__mapCnCentered = true;
    try {
      map.jumpTo({ center: [LONGITUDE, LATITUDE], zoom: ZOOM });
    } catch (err) {

      el.__mapCnCentered = false;
    }
  };

  const centerWhenReady = (el) => {
    if (el.__mapCnWatch) return;
    el.__mapCnWatch = true;
    let tries = 0;
    const tick = () => {
      centerOnce(el);
      if (!el.__mapCnCentered && tries++ < 50) setTimeout(tick, 100);
    };
    setTimeout(tick, 100);
  };

  const prepare = (el) => {
    if (!el || el.tagName !== "HA-MAP") return;

    patchConfig(el.constructor);
    patchMarkers(el.constructor);
    el.zoom = COMPONENT_ZOOM;
    centerWhenReady(el);
  };

  const originalDefine = customElements.define.bind(customElements);
  customElements.define = function (name, ctor, options) {
    const result = originalDefine(name, ctor, options);
    if (name === "ha-map") {
      patchConfig(ctor);
      patchMarkers(ctor);
    }
    return result;
  };
  const existing = customElements.get("ha-map");
  if (existing) {
    patchConfig(existing);
    patchMarkers(existing);
  }

  const pierce = (selector, test) => {
    const found = [];
    const visit = (root) => {
      for (const el of root.querySelectorAll(selector)) if (!test || test(el)) found.push(el);
      for (const el of root.querySelectorAll("*")) if (el.shadowRoot) visit(el.shadowRoot);
    };
    visit(document);
    return found;
  };

  const isZh = () => (document.documentElement.lang || "").toLowerCase().startsWith("zh");

  const ensure = (parent, attr, text, css) => {
    if (parent.querySelector(`[${attr}]`)) return;
    const note = document.createElement("span");
    note.setAttribute(attr, "1");
    note.textContent = text;
    if (css) note.style.cssText = css;
    parent.append(note);
  };

  const annotate = () => {

    const [link] = pierce('a[href*="openstreetmap.org"]');
    const line = link && link.closest("p");
    if (line) {
      ensure(line, "data-map-cn-note", isZh() ? "（中国地区优化）" : " (China region optimized)");
    }

    const [about] = pierce("p", (el) =>
      /存储在您的 Home Assistant|stored in your Home Assistant/i.test(el.textContent || ""));
    if (about) {
      ensure(
        about,
        "data-map-cn-hint",
        isZh()
          ? "（中国地区不建议使用文字地址搜索，请用右侧定位按钮）"
          : " (Text address search often fails in China — use the locate button on the right instead.)"
      );
    }

    return Boolean(line && about);
  };

  let timer = null;
  const start = () => {
    if (timer !== null) return;
    let tries = 0;
    timer = setInterval(() => {
      if (annotate() || ++tries > 60) {
        clearInterval(timer);
        timer = null;
      }
    }, 500);
  };

  if (!annotate()) start();
  new MutationObserver(start).observe(document.documentElement, {
    attributeFilter: ["lang"],
  });

  const originalAttachShadow = Element.prototype.attachShadow;
  Element.prototype.attachShadow = function (init) {
    const root = originalAttachShadow.call(this, init);
    prepare(this);
    return root;
  };

  document.querySelectorAll("ha-map").forEach(prepare);
})();
